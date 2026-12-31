import sys
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path[:0]=[str(base),str(base/'lib')]
import client,test
from language import *
from semantic import infer
client.load_ai()
assert client.ai
class Combined(Dialogue):
    def plan(self,t,*a,**kw):
        try:return super().plan(t,*a,**kw)
        except Reject:return infer(client.ai,t)
test.Dialogue=Combined
test.check()
for t in ['đừng bật đèn bàn trà','tắt hộ đèn phòng lab sau mười phút','nhạc nhỏ quá mà đừng tăng','đèn phòng lab bật rồi','tắt hộ đèn bàn trà và bàn họp','nếu bàn họp tối quá','cho nhạc nghỉ giải lao tí được không','loa đang bị rè','chưa cần thêm ánh sáng bàn trà','nhạc nhẹ nhàng đi','mở đèn phòng khách dùm đi','bàn trà tối quá nhưng cứ để nguyên','tắt hộ cái đèn phòng lab cái rồi bật lại']:
    try:a=client.plan(t)
    except Reject:continue
    raise AssertionError((t,a))
print('PASS negatives')
cases={'phòng lab tối om cho sáng lên tí':('Phòng Lab','set',True),'cần thêm ánh sáng bàn trà':('Bàn trà','set',True),'tắt hộ cái đèn phòng lab cái':('Phòng Lab','set',False),'nhạc đang lấn át cuộc nói chuyện':(VOL,'delta',-5),'loa nghe bé quá em ơi':(VOL,'delta',5),'cho tí âm nhạc nghe chơi':(PLAY,'set',True),'cho nhạc nghỉ giải lao tí':(PLAY,'set',False),'nhạc đang phát tên gì':(LIST,'read',None)}
for t,a in cases.items():assert client.plan(t)==[a],t
assert all(o=='read' for n,o,v in client.plan('báo cáo tình hình căn phòng xem nào'))
print('PASS E5 9')
