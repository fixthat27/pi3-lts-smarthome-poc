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

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(BASE / "lib")]

RATE = 16000
FRAME = 512
MAX_SECONDS = 10
MAX_AGE = 3
RESET_SAMPLES = 12 * 3600 * RATE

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
        cfg.silero_vad.threshold = 0.48
        cfg.silero_vad.min_speech_duration = 0.14
        cfg.silero_vad.min_silence_duration = 0.30
        cfg.silero_vad.max_speech_duration = 10
        self.vad = so.VoiceActivityDetector(cfg, buffer_size_in_seconds=30)
        model = BASE / "model"
        self.asr = so.OfflineRecognizer.from_transducer(
            encoder=str(model / "encoder.int8.onnx"),
            decoder=str(model / "decoder.onnx"),
            joiner=str(model / "joiner.int8.onnx"),
            tokens=str(model / "tokens.txt"),
            num_threads=3,
            decoding_method="greedy_search",
            provider="cpu",
        )
        logging.info("ASR mode: greedy_search")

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
            right = end - origin + 2400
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


from client import handle, load_ai
import speaker

def run(engine, password, ready_fd):
    import numpy as np
    jobs = Queue(maxsize=3)

    def decode():
        marker=Path('/run/alpha-pkt-jack-test')
        if marker.is_file() and 0 <= time.time()-marker.stat().st_mtime < 80 and speaker.enabled():
            speaker.speaking.set()
            time.sleep(1.2)
            try:
                speaker.say(['ready'])
            finally:
                speaker.speaking.clear()
        while True:
            samples, ready = jobs.get()
            if ready > speaker.ignore_until and not speaker.speaking.is_set():
                handle(engine, samples, ready, password)

    worker = threading.Thread(target=decode, daemon=True)
    worker.start()
    os.write(ready_fd, b"R")
    os.close(ready_fd)
    frames = 0
    peak = 0
    suppressed = False
    while True:
        raw = sys.stdin.buffer.read(FRAME * 2)
        if len(raw) != FRAME * 2:
            return
        if not worker.is_alive():
            raise RuntimeError("Decoder stopped")
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        if frames == 0:
            logging.info("LISTENING Silero VAD + Zipformer VI (%s)", "PKT")
        frames += 1
        peak = max(peak, float(np.max(np.abs(x))))
        if frames % 1875 == 0:
            logging.info("HEALTH frames=%d peak=%.3f queue=%d", frames, peak, jobs.qsize())
            if peak == 0:
                raise RuntimeError("No signal for 60 seconds")
            peak = 0
        if speaker.speaking.is_set() or time.monotonic()<speaker.ignore_until:
            suppressed=True
            continue
        if suppressed:
            engine.vad.reset()
            engine.history.clear()
            engine.position=engine.quiet=0
            suppressed=False
        for samples in engine.feed(x):
            try:
                jobs.put_nowait((samples, time.monotonic()))
            except Full:
                try:
                    jobs.get_nowait()
                except Exception:
                    pass
                try:
                    jobs.put_nowait((samples, time.monotonic()))
                except Full:
                    logging.warning("SKIP decoder queue full")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ready-fd", type=int, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    load_ai()
    run(Engine(), "PKT", args.ready_fd)
