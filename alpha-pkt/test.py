import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from language import *
def check():
    n=0
    for s in scenes:
        assert Dialogue().plan('chế độ '+s) == [action(s,int(C[s][2]))],s
        n+=1
    for l in lights:
        for op in ('bật','tắt'):
            a=Dialogue().plan(op+' đèn '+l)
            assert len(a)==1 and a[0][0]==l and bool(a[0][2])==(op=='bật'),l
            n+=1
        if C[l][0].startswith('0/3/'):
            assert Dialogue().plan('chỉnh '+l+' về bốn mươi phần trăm')==[action(l,40)],l
            n+=1
    for l,name in colors.items():
        assert Dialogue().plan('chuyển đèn '+l+' sang màu vàng ấm')==[action(name,3000)],l
        n+=1
    for k,v in catalog['playlists'].items():
        if k.isdigit():
            assert Dialogue().plan('cho anh nghe '+v)==[action(LIST,int(k)),action(PLAY,True)],v
            n+=1
    tests=[
    ('bật nhạc PKT cho tui',action(PLAY,True)),
    ('bài trước',action(STEP,0)),('chuyển bài',action(STEP,1)),
    ('tắt tiếng',action(MUTE,True)),('mở lại tiếng',action(MUTE,False)),
    ('nhạc hơi to',action(VOL,-5,'delta')),('nhạc nhỏ quá',action(VOL,5,'delta')),
    ('giảm âm lượng xuống 20%',action(VOL,20)),('sắp họp rồi',action('Họp',2)),
    ('cho anh chợp mắt một lát',action('Nghỉ trưa',5)),
    ('âm lượng đang bao nhiêu',action(VOL,None,'read')),
    ('đèn phòng lab đang bật',action('Phòng Lab',None,'read')),
    ('mở nhạc tết trên spotify',action(SP,8)),
    ('bật đèn phòng nghiên cứu giúp anh',action('Phòng Lab',True)),
    ('tạm dừng nhạc',action(PLAY,False))]
    for t,expected in tests:
        a=Dialogue().plan(t)
        assert a==[expected],(t,a)
        n+=1
    d=Dialogue()
    a=d.plan('tắt hết đèn trừ phòng lab',1)
    assert len(a)==13 and all(not v and l!='Phòng Lab' for l,o,v in a)
    for text in ('bật đèn','tắt đèn','bật hết đèn','tắt toàn bộ đèn','bật đèn phòng kỹ thuật','tắt đèn phòng kỹ thuật'):
        a=d.plan(text)
        assert len(a)==14 and all(bool(v)==text.startswith('bật') for _,_,v in a)
        n+=1
    a=d.plan('mở nhạc tết rồi giảm âm lượng xuống hai mươi phần trăm')
    assert a==[action(LIST,8),action(PLAY,True),action(VOL,20)]
    a=d.plan('bật đèn bàn họp và tắt đèn phòng lab')
    assert a==[action('Bàn họp',True),action('Phòng Lab',False)]
    d.accepted(d.plan('giảm âm lượng xuống 25%'))
    assert d.plan('giảm thêm chút nữa')==[action(VOL,-5,'delta')]
    d.accepted(d.plan('quanh bàn họp 40%'))
    assert d.plan('sáng hơn chút')==[action('Quanh bàn họp',10,'delta')]
    assert d.plan('tắt cả phòng',1)==[action('Tắt phòng',0)]
    try:d.plan('xác nhận',2)
    except Reject:pass
    else:raise AssertionError('unexpected confirmation')
    n+=7
    for t in ['đừng bật nhạc','không tắt đèn','nếu bật nhạc','tắt đèn ở phòng khách','tắt hết đèn trừ phòng ngủ','tắt đèn lab sau 15 phút','chưa cần tắt nhạc','mở nhạc rồi tắt quạt','giảm thêm','tắt nhạc hay bật nhạc','âm lượng 200%','đèn lab 50%','tắt đèn lab và bật đèn lab','đèn bàn họp màu vàng','tắt đèn không','theo em có nên bật nhạc','tắt hết đèn trừ Lab và phòng lạ','bật nhạc?','đang họp à','tôi đã bảo bật đèn lab','bạn đừng mở nhạc tết nhé','xác nhận','mở nhạc spotify lạ']:
        try:a=Dialogue().plan(t)
        except Reject:pass
        else:raise AssertionError((t,a))
        n+=1
    print('PASS',n,'checks | plan 608 | no bus writes')
if __name__=='__main__':check()
