"""Offline Vietnamese commands. Only final, whole, allowed phrases may leave this process."""
import argparse
from collections import deque
import logging
import os
from pathlib import Path
from queue import Queue, Full
import sys
import threading
import time
import unicodedata

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(BASE / "lib")]
from commands import COMMANDS

RATE = 16000
FRAME = 512
MAX_SECONDS = 6
MAX_AGE = 3
RESET_SAMPLES = 12 * 3600 * RATE
VI = {k: v for k, v in COMMANDS.items() if any(
    word in k.split() for word in ("đèn", "nhạc", "chế"))}


def match(text):
    key = unicodedata.normalize("NFC", text).casefold()
    return VI.get(" ".join(key.split()).strip(" .!,?"))


class Engine:
    def __init__(self):
        import sherpa_onnx as so
        self.history = deque(maxlen=RATE * (MAX_SECONDS + 3) // FRAME)
        self.position = 0
        self.quiet = 0
        cfg = so.VadModelConfig()
        cfg.sample_rate = RATE
        cfg.num_threads = 1
        cfg.silero_vad.model = str(BASE / "silero_vad.onnx")
        cfg.silero_vad.window_size = FRAME
        cfg.silero_vad.threshold = 0.62
        cfg.silero_vad.min_speech_duration = 0.20
        cfg.silero_vad.min_silence_duration = 0.40
        cfg.silero_vad.max_speech_duration = 12
        self.vad = so.VoiceActivityDetector(cfg, buffer_size_in_seconds=30)
        model = BASE / "model"
        self.asr = so.OfflineRecognizer.from_transducer(
            encoder=str(model / "encoder.int8.onnx"), decoder=str(model / "decoder.onnx"),
            joiner=str(model / "joiner.int8.onnx"), tokens=str(model / "tokens.txt"),
            num_threads=2, decoding_method="greedy_search", provider="cpu")

    def feed(self, frame):
        import numpy as np
        self.history.append(frame)
        self.position += len(frame)
        self.vad.accept_waveform(frame)
        self.quiet = 0 if self.vad.is_speech_detected() else self.quiet + len(frame)
        while not self.vad.empty():
            segment = self.vad.front
            start = segment.start
            end = start + len(segment.samples)
            self.vad.pop()
            origin = self.position - len(self.history) * FRAME
            # Silero can start late on short initial consonants. Keep context in RAM.
            if start < origin or end > self.position or end - start > RATE * MAX_SECONDS:
                logging.warning("SKIP long or invalid segment")
                continue
            left = max(0, start - origin - 4800)
            right = end - origin + 3200
            yield np.concatenate(self.history)[left:right].copy()
        # sherpa-onnx 1.13.5 uses signed 32-bit sample positions (~37 h at 16 kHz).
        # Reset the detector between utterances, leaving the ASR model loaded.
        if self.position >= RESET_SAMPLES and self.quiet >= RATE:
            self.vad.reset()
            self.history.clear()
            self.position = self.quiet = 0

    def decode(self, samples):
        stream = self.asr.create_stream()
        stream.accept_waveform(RATE, samples)
        self.asr.decode_stream(stream)
        return stream.result.text


def publish(command, password):
    # Start a clean session per utterance. Never queue an action across a reconnect.
    import paho.mqtt.client as mqtt
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="opi3-voice-vi",
                         protocol=mqtt.MQTTv5, reconnect_on_failure=False)
    client.username_pw_set("voicevi", password)
    client.connect_timeout = 1
    connected = threading.Event()

    def on_connect(c, userdata, flags, reason, properties):
        if not reason.is_failure:
            connected.set()

    accepted = threading.Event()

    def on_publish(c, userdata, mid, reason, properties):
        if reason.value == 16:
            logging.warning("Broker reports no matching subscriber")
        if not reason.is_failure:
            accepted.set()

    client.on_connect = on_connect
    client.on_publish = on_publish
    client.connect("127.0.0.1", 1883, keepalive=30)
    client.loop_start()
    try:
        if not connected.wait(1):
            raise TimeoutError("No CONNACK")
        props = mqtt.Properties(mqtt.PacketTypes.PUBLISH)
        props.MessageExpiryInterval = 3
        result = client.publish(command.topic, command.payload, qos=1, retain=False,
                                properties=props)
        if result.rc != mqtt.MQTT_ERR_SUCCESS or not accepted.wait(1.5):
            raise RuntimeError("Missing or negative PUBACK")
    finally:
        client.disconnect()
        client.loop_stop()


def handle(engine, samples, ready_at, password):
    start = time.monotonic()
    if len(samples) > RATE * MAX_SECONDS + 8000 or start - ready_at > MAX_AGE:
        logging.warning("SKIP long or stale segment")
        return
    text = engine.decode(samples)
    command = match(text)
    done = time.monotonic()
    if command is None:
        # For preview diagnostics only, show in-vocabulary tokens and mask all others.
        if not password:
            words = text.casefold().split()
            vocabulary = {"đừng", "không", "bật", "tắt", "đèn", "phòng", "kỹ", "thuật", "nhạc"}
            if {"bật", "tắt", "đèn"} & set(words):
                logging.info("PREVIEW rejected %s", " ".join(
                    w if w in vocabulary else "_" for w in words))
        logging.info("SKIP unknown duration_ms=%d", len(samples) * 1000 // RATE)
        return
    logging.info("INTENT %s duration_ms=%d decode_ms=%d", command.intent,
                 len(samples) * 1000 // RATE, (done - start) * 1000)
    if not password:
        logging.info("PREVIEW %s %s", *command)
    elif done - ready_at > MAX_AGE:
        logging.warning("SKIP late result")
    else:
        try:
            publish(command, password)
            logging.info("PUBACK %s %s", *command)
        except (OSError, RuntimeError, ValueError) as exc:
            logging.error("MQTT %s, discarded", exc)


def run(engine, password, ready_fd):
    import numpy as np
    jobs = Queue(maxsize=2)

    def decode():
        while True:
            samples, ready = jobs.get()
            handle(engine, samples, ready, password)

    worker = threading.Thread(target=decode, daemon=True)
    worker.start()
    os.write(ready_fd, b"R")
    os.close(ready_fd)
    frames = 0
    peak = 0
    while True:
        raw = sys.stdin.buffer.read(FRAME * 2)
        if len(raw) != FRAME * 2:
            return
        if not worker.is_alive():
            raise RuntimeError("Decoder stopped")
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        if frames == 0:
            logging.info("LISTENING Silero VAD + Zipformer VI (%s)",
                         "MQTT" if password else "PREVIEW")
        frames += 1
        peak = max(peak, float(np.max(np.abs(x))))
        if frames % 1875 == 0:
            logging.info("HEALTH frames=%d peak=%.3f queue=%d", frames, peak, jobs.qsize())
            if peak == 0:
                raise RuntimeError("No signal for 60 seconds")
            peak = 0
        for samples in engine.feed(x):
            try:
                jobs.put_nowait((samples, time.monotonic()))
            except Full:
                logging.warning("SKIP decoder queue full")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ready-fd", type=int, required=True)
    parser.add_argument("--mqtt", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    password = None
    if args.mqtt:
        password = Path("/etc/voice-vi/mqtt.secret").read_text().strip()
        if not password:
            raise RuntimeError("Missing MQTT password")
    run(Engine(), password, args.ready_fd)
