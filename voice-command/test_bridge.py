import io
import json
import unittest
from unittest.mock import patch

import bridge
from commands import COMMANDS, classify


def record(**changes):
    event = dict(type="transcript", is_final=True, transcript="turn on the light",
                 confidence=None, audio_duration_ms=1280, inference_latency_ms=690,
                 timestamp_ms=2000)
    event.update(changes)
    return json.dumps(event).encode() + b"\r\n"


class CommandsTest(unittest.TestCase):
    @patch("bridge.publish")
    def test_mic_stats_are_logged_only(self, publish):
        metrics = [
            "[MIC] Idle 5000 ms | RMS -63.2 dBFS | Peak 135 | Clipped 0/80000",
            "[MIC] Clip 1400 ms | RMS -22.6 dBFS | Peak 32768 | Clipped 2/22400",
            "[STATS] Audio 1400 ms | Decode 2011 ms",
            "[STATS] Audio 1500 ms | Decode 2222 ms | Confidence 78.9%",
        ]
        data = "\r\n".join(metrics + ["[STATS] light off", "[MIC] turn on the light", ""])
        with self.assertLogs(level="INFO") as logs:
            bridge.process(io.BytesIO(data.encode()), "console", True)
        self.assertEqual([r.getMessage() for r in logs.records], metrics)
        publish.assert_not_called()

    @patch("bridge.publish")
    def test_light_recovery_keeps_original(self, publish):
        with self.assertLogs(level="INFO") as logs:
            bridge.process(io.BytesIO(b'[TRANSCRIPT] "Uh light on"\n'), "console", True)
        self.assertEqual(logs.records[0].getMessage(), '[TRANSCRIPT] "Uh light on"')
        publish.assert_called_once_with(("devices/technical-office-light/toggle", "1"))
        for polarity in ("on", "off"):
            for phrase in ("um light {}", "term the light {}", "can you turn {} the light",
                           "could you turn the lights {}"):
                self.assertEqual(classify(phrase.format(polarity)), classify("light " + polarity))

    def test_light_soundalikes(self):
        for state in ("on", "off"):
            expected = classify("light " + state)
            for name in ("line", "lines", "life", "lives", "like", "lite", "lights"):
                for text in (f"{name} {state}", f"{state} the {name}",
                             f"Turn {state} the {name}!", f"term the {name} {state}",
                             f"Uh tern {state} the {name}", f"could you turn the {name} {state}"):
                    with self.subTest(text=text):
                        self.assertEqual(classify(text), expected)
        for text in ("term the light of", "turn the light of", "turn of the life",
                     "turn of life", "turn of the light", "term the line of"):
            with self.subTest(text=text):
                self.assertEqual(classify(text), classify("light off"))

    def test_known_commands_keep_their_mapping(self):
        for text, expected in COMMANDS.items():
            with self.subTest(text=text):
                self.assertEqual(classify(text), expected)

    @patch("bridge.publish")
    def test_uncertain_polarity_device_or_negation_never_publishes(self, publish):
        for text in ("wn the light of", "like oh", "like or", "light or", "life of",
                     "line", "term", "off", "turn of the", "turnal life all", "turner light um",
                     "don the like on", "don't turn off the life", "do not turn on the line",
                     "life on and line off", "turn off the line now", "turn off the timeline",
                     "on the line of", "turn the lights of on", "of the line", "term of the music",
                     "play life", "line mode off", "uh light on off", "uh don't turn on the light",
                     "term the light on and off", "uh light on?", "um light oh"):
            with self.subTest(text=text):
                self.assertIsNone(classify(text))
                bridge.process(io.BytesIO(("[TRANSCRIPT] " + json.dumps(text) + "\n").encode()),
                               "console", True)
        publish.assert_not_called()

    def test_wire_values(self):
        cases = [
            ("light/toggle", "turn on the lights", "1"),
            ("light/toggle", "Tắt đèn!", "0"),
            ("music/toggle", "Please turn the music on.", "1"),
            ("music/toggle", "stop music", "0"),
            ("light/mode", "chế độ họp", "2"),
            ("music/mode", "bật nhạc vpop", "8"),
        ]
        for value, mode in enumerate(["off", "party", "meeting", "relax", "work", "break"]):
            cases.append(("light/mode", f"set light to {mode}", str(value)))
        stations = ["jazz", "pop", "rock", "america’s country", "ur",
                    "christmasfm", "alpha", "vpop", "usuk", "energetic"]
        for value, mode in enumerate(stations, start=1):
            cases.append(("music/mode", f"play {mode} music", str(value)))
        for suffix, phrase, payload in cases:
            with self.subTest(phrase=phrase):
                self.assertEqual(classify(phrase), ("devices/technical-office-" + suffix, payload))

    def test_reject_unrecognized_or_ambiguous(self):
        for phrase in ["", "do not turn on the light", "turn on the lights?",
                       "turn on the light and stop music", "đừng bật đèn", "rock"]:
            self.assertIsNone(classify(phrase))

    def test_skip_corrupt_partial_diagnostic_and_replay(self):
        data = b"boot\r\n{\xff}\n{}\n[]\n" + b"x" * (bridge.MAX_LINE + 1) + record()
        data += record(type="audio") + record(is_final=False) + record(is_final=1)
        data += record(timestamp_ms=True) + record(audio_duration_ms=-1)
        data += record(confidence=float("nan")) + record(transcript=" ")
        data += record(type="fixture") + record() + record(timestamp_ms=3000)[:-2]
        self.assertEqual(list(bridge.transcripts(io.BytesIO(data), "json")), [])

    def test_one_format_per_stream_and_timestamp_reset_on_boot(self):
        data = record() + b"[TRANSCRIPT] play jazz\n" + record()
        data += record(timestamp_ms=1000) + record(type="heap", stage="boot")
        data += record(timestamp_ms=1000, transcript="stop music")
        self.assertEqual(list(bridge.transcripts(io.BytesIO(data), "json")),
                         ["turn on the light", "stop music"])
        self.assertEqual(list(bridge.transcripts(io.BytesIO(data), "console")), ["play jazz"])

    def test_boot_firmware_console(self):
        data = (b'[READY] Hold BOOT to record.\r\n[LISTEN]\r\n[STOP]\r\n'
                b'[TRANSCRIPT] (empty)\r\n[TRANSCRIPT] "broken\n'
                b'[TRANSCRIPT] "turn on the light"\r\n'
                b'[STATS] Audio 1300 ms | Decode 600 ms\r\n')
        with patch("bridge.publish") as publish:
            bridge.process(io.BytesIO(data), "console", True)
            publish.assert_called_once_with(("devices/technical-office-light/toggle", "1"))

    @patch("bridge.publish")
    def test_console_logs_original_text_and_result_in_order(self, publish):
        data = (b'[TRANSCRIPT] (empty)\n[TRANSCRIPT] "turn on the life"\n'
                b'[TRANSCRIPT] "Please turn on the LIGHT!"\n')
        with self.assertLogs(level="INFO") as logs:
            bridge.process(io.BytesIO(data), "console", True)
        self.assertEqual([entry.getMessage() for entry in logs.records], [
            "[TRANSCRIPT] (empty)",
            '[TRANSCRIPT] "turn on the life"',
            "[INTENT] LIGHT_ON",
            "[MQTT] PUBACK devices/technical-office-light/toggle 1",
            '[TRANSCRIPT] "Please turn on the LIGHT!"',
            "[INTENT] LIGHT_ON",
            "[MQTT] PUBACK devices/technical-office-light/toggle 1",
        ])
        self.assertEqual(publish.call_count, 2)
        publish.assert_called_with(("devices/technical-office-light/toggle", "1"))

    def test_json_preview_logs_unicode_and_escapes_line_breaks(self):
        data = record(transcript="Chế độ\nhọp!") + record()
        with self.assertLogs(level="INFO") as logs:
            bridge.process(io.BytesIO(data), "json", False)
        self.assertEqual([entry.getMessage() for entry in logs.records], [
            '[TRANSCRIPT] "Chế độ\\nhọp!"',
            "[INTENT] LIGHT_MODE_MEETING",
            "[PREVIEW] devices/technical-office-light/mode 2",
        ])

    @patch("bridge.publish")
    def test_preview_and_recovery_after_failed_publish(self, publish):
        stream = record() + record(timestamp_ms=3000, transcript="play jazz")
        bridge.process(io.BytesIO(stream), "json", False)
        publish.assert_not_called()
        publish.side_effect = [TimeoutError("offline"), None]
        with self.assertLogs(level="INFO") as logs:
            self.assertFalse(bridge.process(io.BytesIO(stream), "json", True))
        messages = [entry.getMessage() for entry in logs.records]
        self.assertIn("[MQTT] Publish failed for devices/technical-office-light/toggle: offline", messages)
        self.assertNotIn("[MQTT] PUBACK devices/technical-office-light/toggle 1", messages)
        self.assertIn("[INTENT] MUSIC_MODE_JAZZ", messages)
        self.assertEqual(publish.call_count, 2)
        publish.assert_called_with(("devices/technical-office-music/mode", "1"))


if __name__ == "__main__":
    unittest.main()
