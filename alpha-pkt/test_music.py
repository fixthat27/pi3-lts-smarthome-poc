from taste import *
from language import Dialogue
import tempfile
import client
def run(folder):
    t=[datetime(2026,12,31,8,tzinfo=TZ).timestamp()]
    f=Path(folder)/'taste.json'
    m=Learner(f,lambda:t[0],random.Random(123))
    assert period(t[0])=='morning'
    assert period(t[0]+12*3600)=='evening'
    assert m.info('taste')==['mu_new']
    st=(5,True,False,25,4)
    def read(a,p):
        assert all(o=='read' for n,o,v in a)
        return [(n,x) for (n,o,v),x in zip(a,st)]
    assert read_status(read)==st
    for item in ids:
        for ctx in pool:
            for _ in range(10):
                x=m.pick(ctx,item)
                assert x in pool[ctx] and (x!=item or ctx=='favorite')
    assert not f.exists()
    for title,num in playlists.items():
        text='bật nhạc '+title
        assert parse_music(text)==None,(text,parse_music(text))
        assert Dialogue().plan(text)[0]==(LIST,'set',num)
    for text in ['đừng bật nhạc','không mở nhạc','nếu bật nhạc nhẹ','bật nhạc sau 5 phút','bật nhạc nhẹ rồi tắt đèn','đổi bài','tắt nhạc','anh muốn tắt nhạc','bật đèn','bật nhạc nhỏ lại','bật nhạc tết rồi giảm âm lượng xuống 20%','đừng đổi gu','bật nhạc sôi động không','mở nhạc lúc tám giờ','tạm dừng','đừng bật nhạc để tập trung','mở nhạc cho anh nghe sau mười phút']:
        assert resolve(m,text,read,False,None)[1] is None,text
    for text,ctx in [('bật nhạc','any'),('mở nhạc nhẹ nhàng đi em','relax'),('anh muốn nghe nhạc thư giãn','relax'),('cho anh tí nhạc sôi động','party'),('bật nhạc anh thích đi','favorite'),('mở nhạc gì đấy cho tỉnh ngủ','energy'),('hôm nay nghe gì khác hôm qua đi em','yesterday'),('mở nhạc chill chill đi','relax'),('bật nhạc để tập trung làm việc','work'),('bật nhạc gì cũng được','random'),('cho anh nghe nhạc anh hay nghe','favorite'),('đổi gu đi em','change'),('bật nhạc đón khách','guest'),('cho tí không khí lễ hội','holiday')]:
        a,k,_,_=resolve(m,text,read,False,None)
        assert k==ctx and a[0][2] in pool.get(ctx,ids) and a[1]==(PLAY,'set',True),(text,k)
        assert len(a)==2 and a[0][0]==LIST
    assert resolve(m,'bài này anh thích',read,True,None)[3]==['preview']
    assert not f.exists()
    assert m.vote((5,False,False,25),'like')==['mu_none']
    m.observe(st)
    assert m.vote(st,'like')==['mu_good']
    prev=f.read_bytes()
    m.vote(st,'like')
    assert f.read_bytes()==prev and Learner(f,lambda:t[0]).pick('favorite')==5
    m.info('disable')
    prev=f.read_bytes()
    m.observe((3,True,False,20))
    assert m.vote(st,'dislike')==['mu_disabled'] and prev==f.read_bytes()
    m.info('enable')
    m.sent([(LIST,'set',3),(PLAY,'set',True)],'energy',st)
    m.observe(st)
    assert m.current is None
    m.observe((3,True,False,23))
    assert m.current['ctx']=='energy'
    for i in range(7):
        t[0]+=90;m.observe((3,True,False,23))
    assert m.info('volume')==['mu_volume','n23','percent']
    assert m.score(3,t[0],'energy')>m.score(3,t[0],'work')
    m.sent([(LIST,'set',4),(PLAY,'set',True)],'change',(3,True,False,23))
    assert m.score(3,t[0],'energy')<0
    m.observe((4,True,False,20))
    t[0]+=30
    m.sent([(STEP,'set',1)],None,(4,True,False,20))
    assert m.score(4,t[0],'any')<0
    t[0]+=86400
    assert all(m.pick('yesterday') not in (3,4,5) for _ in range(50))
    assert m.score(5,t[0],'any')>m.score(5,t[0]+3600*12,'any')
    print('PASS playlist matching, negative cases, learning, clock, persistence, preview, pause and skip')
    client.music=m
    client.live=lambda:True
    sends=[];words=[]
    def fake(a,preview):
        if all(o=='read' for _,o,_ in a):return read(a,preview)
        sends.append(a);return [(n,v) for n,o,v in a]
    client.submit=fake
    if client.personal:client.personal.say=lambda k,*args:words.append(k)
    client.speaker.say=lambda k:words.append(k)
    class Mic:
        def decode(self,t):return t
    for txt in ('bật nhạc tết','bật nhạc nhẹ','phát tiếp','đổi gu','anh thích nghe nhạc gì','nhạc này anh không thích','đừng bật nhạc'):
        client.handle(Mic(),txt,time.monotonic(),None)
    assert len(sends)==4 and sends[0][0][2]==8 and sends[1][0][2] in pool['relax'] and sends[2]==[(PLAY,'set',True)] and sends[3][0][2]!=5,(sends,words)
    print('PASS integration, simulated writes only',words)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:run(tmp)
