import sys, tempfile, time
from pathlib import Path
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import language
import speaker
import taste
import music_chat
import habit
import cloud_planner
import client


def test_all_four_upgrades():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        jack_file = tmp_path / 'jack-level'
        jack_file.write_text('0', encoding='utf8')
        speaker.level = jack_file

        assert speaker.enabled() is False
        assert speaker.say(['ready']) is False
        assert not speaker.speaking.is_set()

        d = language.Dialogue()
        assert len(d.plan('bắt đèn')) == 14
        assert len(d.plan('bặt đèn')) == 14
        assert len(d.plan('bật đen')) == 14
        assert d.plan('bật đèn bàn hộp') == [language.action('Bàn họp', True)]
        assert d.plan('tắt đèn bằng hộp') == [language.action('Bàn họp', False)]
        assert d.plan('bật nhạt') == [language.action(language.PLAY, True)]
        assert d.plan('tắt nhạt') == [language.action(language.PLAY, False)]
        assert d.plan('tắt đền phòng lép') == [language.action('Phòng Lab', False)]
        for nxt in ('chuyển bài hát', 'đổi bài hát', 'qua bài khác', 'chuyển sang bài tiếp theo', 'bài hát tiếp theo', 'chuyến bay hát', 'chuyến bay', 'truyền bài hát', 'tiếp theo', 'chuyên bài hát', 'đội bài'):
            assert d.plan(nxt) == [language.action(language.STEP, 1)], nxt
        for prv in ('bài hát trước', 'lùi bài hát', 'quay lại bài vừa rồi', 'nghe lại bài trước'):
            assert d.plan(prv) == [language.action(language.STEP, 0)], prv
        assert d.plan('dừng bài hát') == [language.action(language.PLAY, False)]
        assert d.plan('bật đèn lap') == [language.action('Phòng Lab', True)]
        assert d.plan('sắp đến tết rồi bật nhạc tết') == [language.action(language.LIST, 8), language.action(language.PLAY, True)]
        assert d.plan('đến giờ đi ngủ rồi') == [language.action('Nghỉ trưa', 5)]
        assert d.plan('thức dậy thôi') == [language.action('Làm việc', 4)]
        assert d.plan('ngủ dậy rồi') == [language.action('Làm việc', 4)]
        assert d.plan('đi về thôi') == [language.action('Tắt phòng', 0)]
        assert d.plan('ra về thôi') == [language.action('Tắt phòng', 0)]
        assert len(d.plan('hơi tối')) == 7
        assert d.plan('tăng âm lượng lên hai ba phần trăm') == [language.action(language.VOL, 23)]
        assert d.plan('hai ba phần trăm năng lượng') == [language.action(language.VOL, 23)]
        assert d.plan('âm lượng hai lăm phần trăm') == [language.action(language.VOL, 25)]
        assert d.plan('giá âm lượng') == [language.action(language.VOL, -5, 'delta')]
        assert d.plan('ông lương mười phần trăm') == [language.action(language.VOL, 10)]
        assert d.plan('tâm lượng hai mươi phần trăm') == [language.action(language.VOL, 20)]
        assert len(d.plan('tắt điện')) == 14
        assert d.plan('tắt điện phòng lab') == [language.action('Phòng Lab', False)]
        assert len(d.plan('mặt đen')) == 14
        assert len(d.plan('bắt đi ăn')) == 14
        assert d.plan('bắt nhạc trẻ') == [language.action(language.LIST, 10), language.action(language.PLAY, True)]
        assert d.plan('bật nhắc chép') == [language.action(language.LIST, 1), language.action(language.PLAY, True)]
        assert d.plan('bật nhạc rốc') == [language.action(language.LIST, 3), language.action(language.PLAY, True)]
        d.accepted(d.plan('loa 19%'))
        assert d.plan('hai không phần trăm') == [language.action(language.VOL, 20)]
        d.accepted(d.plan('tắt đèn'))
        assert d.plan('mười lăm phần trăm') == [language.action(language.VOL, 15)]
        assert d.plan('bật la mười lăm phần trăm') == [language.action(language.VOL, 15)]
        assert d.plan('chỉ một loa mười lăm phần trăm') == [language.action(language.VOL, 15)]
        assert len(d.plan('thất điện')) == 14
        assert len(d.plan('mất đi anh')) == 14

        d.accepted(d.plan('bật đèn bàn họp'))
        assert d.plan('thêm phòng Lab nữa') == [language.action('Phòng Lab', True)]
        d.accepted(d.plan('chỉnh quanh bàn họp về 60%'))
        hc = d.plan('hơi chói')
        assert hc == [language.action('Quanh bàn họp', -15, 'delta')]
        d.accepted(hc)
        assert d.plan('cả bàn trà luôn') == [language.action('Bàn trà', -15, 'delta')]

        for bad in ('đừng bật nhạc', 'không tắt đèn', 'thôi đừng bật đèn', 'thôi không bật nhạc', 'tắt đèn lab sau 15 phút'):
            try:
                d.plan(bad)
            except language.Reject:
                pass
            else:
                raise AssertionError(f'Should reject: {bad}')

        tz = timezone(timedelta(hours=7))
        now_ts = [datetime(2026, 12, 31, 9, 0, tzinfo=tz).timestamp()]
        hb = habit.HabitLearner(tmp_path / 'habits.json', clock=lambda: now_ts[0])
        assert hb.preferred_scene() == 'Làm việc'
        hb.record([language.action('Họp', 2)])
        hb.record([language.action('Họp', 2)])
        assert hb.preferred_scene() == 'Họp'
        assert habit.match_habit('chỉnh phòng như mọi hôm') is True
        assert habit.match_habit('bật đèn phòng lab') is False

        fake_cfg = {'enabled': True, 'provider': 'gemini', 'api_key': 'test-key', 'timeout_sec': 2.0}
        assert cloud_planner.eligible('bật đèn', fake_cfg) is False
        assert cloud_planner.eligible('hôm nay ăn cơm gì chưa em', fake_cfg) is False
        assert cloud_planner.eligible('đừng tắt đèn phòng lab nhé em', fake_cfg) is False
        assert cloud_planner.eligible('sắp tiếp khách quan trọng chuẩn bị phòng trang nhã chút', fake_cfg) is True
        assert cloud_planner.validate_actions([['Phòng Ngủ', 'set', True]]) == []
        assert cloud_planner.validate_actions([['Bàn trà', 'set', 150]]) == []
        assert cloud_planner.validate_actions([['Họp', 'set', 2], ['Quanh bàn họp', 'set', 60]]) == [
            ('Họp', 'set', 2), ('Quanh bàn họp', 'set', 60)
        ]

        brain = taste.Learner(tmp_path / 'taste.json')
        chat = music_chat.Chat(lambda: 100.0)
        client.music = brain
        client.habits = hb
        client.chat = chat
        client.live = lambda: True
        client.D = language.Dialogue()
        client.async_dispatch = False
        cloud_planner.CFG_PATH = tmp_path / 'missing_cloud.json'

        sends = []

        def fake_submit(a, preview):
            if all(op == 'read' for _, op, _ in a):
                return [(n, True if n in language.lights else 25) for n, _, _ in a]
            sends.append(a)
            return [(n, v) for n, _, v in a]

        client.submit = fake_submit

        class Mic:
            def decode(self, x):
                return x

        mic = Mic()
        client.handle(mic, 'bật đèn phòng lab', time.monotonic(), None)
        assert sends[-1] == [language.action('Phòng Lab', True)]
        client.handle(mic, 'quay lại như cũ', time.monotonic(), None)
        assert sends[-1] == [language.action('Phòng Lab', False)]
        client.handle(mic, 'chỉnh phòng như mọi hôm', time.monotonic(), None)
        assert sends[-1] == [language.action('Họp', 2)]
        client.handle(mic, 'hôm nay nghe gì', time.monotonic(), None)
        assert chat.recommendation is not None
        client.handle(mic, 'thôi tắt đèn bàn hộp', time.monotonic(), None)
        assert sends[-1] == [language.action('Bàn họp', False)]
        assert chat.recommendation is None

    print('PASS test_live_fix: all upgrades verified')


if __name__ == '__main__':
    test_all_four_upgrades()
