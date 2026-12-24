"""Orange Pi USB serial receiver and MQTT command publisher (Python 3.9+)."""

import argparse
import json
import logging
import math
import os
import re
import sys
import threading
import time

import paho.mqtt.client as mqtt
import serial

from commands import Command, classify


# Up to 3071 bytes, each escaped as six ASCII characters, plus metadata.
MAX_LINE = 19000
METRIC = re.compile(
    r"\[STATS\] Audio \d+ ms \| Decode \d+ ms(?: \| Confidence \d+(?:\.\d+)?%)?"
    r"|\[MIC\] (?:Idle|Clip) \d+ ms \| RMS -?\d+(?:\.\d+)? dBFS \| Peak \d+ \| Clipped \d+/\d+",
    re.ASCII,
)


def lines(stream):
    """Discard oversized records through the next newline, including their tails."""
    while True:
        line = stream.readline(MAX_LINE + 1)
        if not line:
            return
        if len(line) > MAX_LINE:
            while line and not line.endswith(b"\n"):
                line = stream.readline(MAX_LINE + 1)
            continue
        if line.endswith(b"\n"):
            yield line


def transcripts(stream, record_format):
    last_timestamp = -1
    fixture_timestamp = None
    for line in lines(stream):
        try:
            text = line.decode("utf-8").strip()
            if record_format == "console":
                if len(text) <= 160 and METRIC.fullmatch(text):
                    logging.info("%s", text)
                    continue
                if not text.startswith("[TRANSCRIPT]"):
                    continue
                value = text[len("[TRANSCRIPT]"):].strip()
                # The BOOT firmware prints a JSON-quoted string or (empty).
                if value.startswith('"'):
                    value = json.loads(value)
                if not isinstance(value, str):
                    continue
                if not value.strip() or value == "(empty)":
                    logging.info("[TRANSCRIPT] (empty)")
                else:
                    yield value
                continue
            if not text.startswith("{"):
                continue
            event = json.loads(text)
        except (ValueError, RecursionError):
            continue

        kind = event.get("type")
        if kind == "heap" and event.get("stage") == "boot":
            last_timestamp = -1
            fixture_timestamp = None
        if kind == "fixture":
            fixture_timestamp = event.get("timestamp_ms")
        if kind != "transcript" or event.get("is_final") is not True:
            continue
        timestamp = event.get("timestamp_ms")
        if type(timestamp) is not int or not 0 <= timestamp < 2**64:
            continue
        if timestamp <= last_timestamp or timestamp == fixture_timestamp:
            continue
        if not all(type(event.get(key)) is int and 0 <= event[key] < 2**32
                   for key in ("audio_duration_ms", "inference_latency_ms")):
            continue
        if "confidence" not in event:
            continue
        confidence = event["confidence"]
        if confidence is not None and (type(confidence) not in (int, float)
                                       or not 0 <= confidence <= 1):
            continue
        transcript = event.get("transcript")
        if isinstance(transcript, str) and transcript.strip():
            last_timestamp = timestamp
            yield transcript


def publish(command: Command):
    """One short-lived connection per utterance. Never queue an offline action."""
    host = os.environ["MQTT_HOST"]
    port = int(os.getenv("MQTT_PORT", "1883"))
    timeout = float(os.getenv("MQTT_CONNECT_TIMEOUT", "3"))
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("MQTT_CONNECT_TIMEOUT must be finite and positive")
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=os.getenv("MQTT_CLIENT_ID", "voice-command-orangepi"),
        reconnect_on_failure=False,
    )
    client.connect_timeout = timeout
    if os.getenv("MQTT_USERNAME"):
        client.username_pw_set(os.environ["MQTT_USERNAME"], os.getenv("MQTT_PASSWORD"))
    connected = threading.Event()

    def on_connect(client, userdata, flags, reason_code, properties):
        connected.set()

    client.on_connect = on_connect
    client.connect(host, port, int(os.getenv("MQTT_KEEPALIVE", "60")))
    client.loop_start()
    try:
        if not connected.wait(timeout) or not client.is_connected():
            raise ConnectionError(f"MQTT connection failed at {host}:{port}")
        result = client.publish(command.topic, command.payload, qos=1, retain=False)
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise ConnectionError(mqtt.error_string(result.rc))
        result.wait_for_publish(timeout=timeout)
        if not result.is_published():
            raise TimeoutError("Missing PUBACK, delivery unknown")
    finally:
        client.disconnect()
        client.loop_stop()


def process(stream, record_format, execute):
    success = True
    for transcript in transcripts(stream, record_format):
        # Preserve the text before normalization, escaping embedded line breaks.
        logging.info("[TRANSCRIPT] %s", json.dumps(transcript, ensure_ascii=False))
        command = classify(transcript)
        if command is None:
            logging.info("[INTENT] Unrecognized, skipped")
            continue
        logging.info("[INTENT] %s", command.intent)
        if execute:
            try:
                publish(command)
            except (OSError, RuntimeError, ValueError) as error:
                success = False
                logging.error("[MQTT] Publish failed for %s: %s", command.topic, error)
                continue
        logging.info("%s %s %s", "[MQTT] PUBACK" if execute else "[PREVIEW]", *command)
    return success


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=os.getenv("SERIAL_PORT", "/dev/ttyACM0"),
                        help="ESP serial device, or - for an NDJSON stream on stdin")
    parser.add_argument("--format", choices=("json", "console"),
                        default=os.getenv("SERIAL_FORMAT", "json"))
    parser.add_argument("--execute", action="store_true", help="Publish recognized commands")
    args = parser.parse_args()
    if args.execute and not os.getenv("MQTT_HOST"):
        parser.error("set MQTT_HOST before using --execute")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.port == "-":
        return 0 if process(sys.stdin.buffer, args.format, args.execute) else 1
    while True:
        try:
            with serial.Serial(args.port, 115200, exclusive=True) as device:
                logging.info("Listening on %s (%s)", args.port, args.format)
                process(device, args.format, args.execute)
        except (serial.SerialException, OSError) as error:
            logging.warning("Serial unavailable: %s", error)
        time.sleep(3)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
