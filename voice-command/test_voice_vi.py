import os
import time
import unittest
import unicodedata
import wave
from unittest.mock import Mock, patch

import voice_vi as vi


class TestVI(unittest.TestCase):
    def test_commands(self):
        for text, intent in [
                ("BẬT ĐÈN PHÒNG KỸ THUẬT", "LIGHT_ON"),
                ("tắt đèn.", "LIGHT_OFF"), ("bật chế độ họp", "LIGHT_MODE_MEETING"),
                ("nghe nhạc jazz", "MUSIC_MODE_JAZZ"), ("tắt nhạc", "MUSIC_OFF")]:
            self.assertEqual(vi.match(unicodedata.normalize("NFD", text)).intent, intent)

    def test_reject(self):
        for text in ["on the line", "turn on the light", "đừng bật đèn",
                     "bật đèn phòng thi thuận", "không tắt nhạc",
                     "đừng dừng nhạc", "chưa cần tắt nhạc", "không ngừng phát nhạc",
                     "tắt nhạc và bật đèn", "bật nhạc rồi tắt nhạc",
                     "bật đèn tắt đèn", "bật đèn bật đèn", ""]:
            self.assertIsNone(vi.match(text))

    @patch("voice_vi.publish")
    def test_music_off_route(self, publish):
        engine = Mock()
        for text in ("TẮT NHẠC!", "tắt nhạc đi", "tắt nhạc phòng kỹ thuật",
                     "dừng nhạc", "ngừng nhạc", "dừng phát nhạc đi", "ngừng phát nhạc",
                     "tắt nhạc giúp tôi", "dừng nhạc trong phòng kỹ thuật"):
            with self.subTest(text=text):
                engine.decode.return_value = unicodedata.normalize("NFD", text)
                vi.handle(engine, range(16000), time.monotonic(), "test")
                publish.assert_called_once_with(("devices/technical-office-music/toggle", "0"), "test")
                self.assertEqual(publish.call_args.args[0].intent, "MUSIC_OFF")
                publish.reset_mock()
        self.assertEqual(vi.match("bật nhạc").payload, "1")

    @patch("voice_vi.publish")
    def test_preview_stale_and_long(self, publish):
        engine = Mock()
        engine.decode.return_value = "bật đèn"
        vi.handle(engine, range(16000), time.monotonic(), None)
        vi.handle(engine, range(16000), time.monotonic() - 8, "test")
        vi.handle(engine, range(160001), time.monotonic(), "test")
        publish.assert_not_called()
        engine.decode.assert_called_once()
        vi.handle(engine, range(16000), time.monotonic(), "test")
        publish.assert_called_once_with(vi.match("bật đèn"), "test")

    @unittest.skipUnless(os.environ.get("VI_MODEL_TEST") == "1", "Pi-only replay")
    def test_silero_zipformer(self):
        import numpy as np
        engine = vi.Engine()
        with wave.open(str(vi.BASE / "model/test_wavs/2.wav")) as f:
            self.assertEqual((f.getframerate(), f.getnchannels(), f.getsampwidth()), (16000, 1, 2))
            x = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32)/32768
        quiet = np.zeros(16000, dtype=np.float32)
        feed = np.concatenate([quiet, x, quiet, x, quiet])
        clips = [clip for i in range(0, len(feed)-vi.FRAME, vi.FRAME)
                 for clip in engine.feed(feed[i:i+vi.FRAME])]
        self.assertEqual(len(clips), 2)
        for clip in clips:
            text = engine.decode(clip)
            print("WAV:", text, len(clip))
            self.assertIn("ÂM LƯỢNG", text.upper())
            self.assertIsNone(vi.match(text))
        with patch.object(vi, "RESET_SAMPLES", 1):
            for _ in range(64):
                list(engine.feed(quiet[:vi.FRAME]))
                if engine.position == 0:
                    break
        self.assertEqual(engine.position, 0)
        clips = [clip for i in range(0, len(feed)-vi.FRAME, vi.FRAME)
                 for clip in engine.feed(feed[i:i+vi.FRAME])]
        self.assertEqual(len(clips), 2)


if __name__ == "__main__":
    unittest.main()
