import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,'/opt/voice-vi/lib')
from language import *
import speaker
def test():
    count=0
    clips=set(['hello','ready','blocked','failure','unknown','preview'])
    def record(actions,res):
        nonlocal count
        out=speaker.feedback(actions,res)
        assert out and 'unknown' not in out,(actions,res,out)
        clips.update(out)
        count+=1
        return out
    for t in ['âm lượng đang bao nhiêu','âm lượng hiện tại là bao nhiêu','kiểm tra âm lượng','âm lượng là bao nhiêu']:
        a=Dialogue().plan(t)
        assert a==[action(VOL,None,'read')]
        for v in range(101):
            r=record(a,[(VOL,v)])
            assert r==(['v'+str(v)] if not v%5 else ['volume','n'+str(v),'percent'])
    for t in ['kiểm tra phòng','kiểm tra phòng kỹ thuật']:
        a=Dialogue().plan(t)
        for n in range(15):
            r=record(a,[(k,i<n if k in lights else 25) for i,(k,_,_) in enumerate(a)])
            assert r[0]=='l'+str(n)
    for n in scenes:
        v=int(C[n][2])
        assert record([action(n,v)],[(n,v)])==['scene','s'+str(v)]
    for n in lights+[PLAY,MUTE,STEP]:
        for v in [True,False]:
            record([action(n,v)],[(n,v)])
            if n!=STEP:record([action(n,None,'read')],[(n,v)])
    for v in range(1,11):
        record([action(LIST,v),action(PLAY,True)],[(LIST,v),(PLAY,True)])
    for t in ('mở nhạc tết rồi giảm âm lượng xuống 20%','tắt đèn','bật hết đèn','tắt hết đèn trừ Lab','chuyển đèn bàn trà sang màu trắng','chỉnh quanh bàn họp về 40%','tắt phòng'):
        a=Dialogue().plan(t)
        record(a,[(n,v) for n,op,v in a])
        assert speaker.feedback(a,[],True)==['preview']
    assert all(k.isascii() and k.replace('_','').isalnum() for k in clips)
    if '--audio' in sys.argv:
        import numpy as np
        for k in clips:
            b=speaker.render([k],.5)
            x=np.frombuffer(b,dtype='<i2')
            assert len(x)>20000 and 500<np.max(np.abs(x))<17000 and np.all(x[::2]==x[1::2]),k
    print('PASS',count,'feedback checks,',len(clips),'clip names, PCM checked:', '--audio' in sys.argv)
if __name__=='__main__':test()
