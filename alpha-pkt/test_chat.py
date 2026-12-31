import client,speaker,time,tempfile
from taste import *
from music_chat import Chat
with tempfile.TemporaryDirectory() as folder:
 brain=Learner(Path(folder)/'test.json')
 now=[100]
 chat=Chat(lambda:now[0])
 turn=lambda t:chat.turn(t,brain,None,False)
 assert turn('anh chưa biết nghe gì')[0]==['mu_ask']
 first=turn('nhẹ nhàng')[0]
 assert first[0]=='mu_suggest'
 assert turn('sao em chọn bài này')[0]==['mu_whyrelax']
 second=turn('còn loại khác không')[0]
 assert first[1]!=second[1]
 assert turn('nghe thử')[1]==[action(LIST,int(second[1][1:])),action(PLAY,True)]
 assert turn('nghe thử')[1] is None
 assert turn('hôm nay nghe gì')[0]
 assert turn('đừng bật')[0]==['mu_cancel']
 assert turn('bật thử')[1] is None
 assert turn('anh hơi mệt')[0]
 now[0]+=61
 assert turn('bật luôn')[1] is None
 assert turn('cảm ơn em')[1] is None
 seen=set()
 for text in ('hôm nay nghe gì','có bài nào khác không em','còn loại khác nữa không','có cái nào khác hay hơn không','thể loại khác đi anh xem','có gì nữa không','còn nhạc gì khác không nhỉ','còn gì hay hơn không'):
    w,a,c=turn(text)
    assert w and w[0]=='mu_suggest' and w[1] not in seen and not a,(text,w)
    seen.add(w[1])
 print('PASS conversation, explanation, rejection, expiration')
 if Path('/opt/alpha-pkt').exists():
    from semantic import Model
    model=Model()
    for s in ['bật nhạc để tiếp đón khách đến chơi','mở nhạc cho đầu óc thoải mái dễ chịu','mở nhạc giúp anh xử lý công việc']:
        print(s,parse_music(s) or semantic_mood(s,model))
    for s in ['đừng mở nhạc nhẹ','không bật nhạc','mở nhạc sau 5 phút','bật nhạc cho anh nghe sau mười phút','bật nhạc tết','bật nhạc nhẹ rồi tắt đèn']:
        assert not semantic_mood(s,model)
    for f in Path('/opt/alpha-pkt/speech').glob('mu_*.pcm'):
        assert 0<len(speaker.render([f.stem],.85))<192000*10
    print('PASS audio')
