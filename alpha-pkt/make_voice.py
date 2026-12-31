"""Prepare offline Vietnamese PCM fragments using local Sherpa ONNX and Piper."""
from pathlib import Path
import os,sys,time
sys.path.insert(0,'/opt/voice-vi/lib')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from language import vn, lights, scenes, clean
import numpy as np
import sherpa_onnx as so
p=Path('/opt/alpha-voice-vais')
out=Path(sys.argv[1])
v=so.OfflineTtsVitsModelConfig(model=str(next(p.glob('*.onnx'))),tokens=str(p/'tokens.txt'),data_dir=str(p/'espeak-ng-data'))
tts=so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=v,num_threads=3,provider='cpu')))
words={
'hello':'Xin chào anh. An Pha đã sẵn sàng.',
'sent':'Đã gửi lệnh.',
'failure':'Chưa nhận được phản hồi từ hệ thống.',
'blocked':'Chức năng này chưa khả dụng.',
'preview':'Đang ở chế độ thử.',
'on':'Đèn đang bật.',
'off':'Đèn đang tắt.',
'lights_on':'Đã gửi lệnh bật đèn.',
'lights_off':'Đã gửi lệnh tắt đèn.',
'light_level':'Độ sáng', 'set_light':'Đã gửi mức sáng',
'color':'Đã gửi lệnh chỉnh màu đèn.',
'scene':'Đã gửi lệnh chuyển cảnh.', 'current':'Cảnh hiện tại.',
'play':'Đã gửi lệnh phát nhạc.', 'pause':'Đã gửi lệnh dừng nhạc.',
'muted':'Loa đang tắt tiếng.', 'audible':'Loa đang mở tiếng.',
'mute':'Đã gửi lệnh tắt tiếng.', 'unmute':'Đã gửi lệnh mở tiếng.',
'playing':'Nhạc đang phát.', 'paused':'Nhạc đang dừng.',
'next':'Đã gửi lệnh chuyển bài.', 'prev':'Đã gửi lệnh về bài trước.',
'playlist':'Danh sách nhạc.', 'choose':'Đã gửi yêu cầu phát.',
'volume':'Âm lượng', 'set_volume':'Đã gửi mức âm lượng',
'percent':'phần trăm.', 'unknown':'Chưa có thông tin.',
'noted':'Đã gửi các lệnh.',
'ready':'Đã kết nối loa phòng kỹ thuật.',
}
for i,t in enumerate(['nhạc dét','nhạc póp','nhạc rốc','nhạc cao bồi','nhạc híp hóp','nhạc lễ hội','nhạc An Pha','nhạc Tết','nhạc Âu Mỹ','nhạc trẻ'],1):
    words['p'+str(i)]=t+'.'
for i,t in enumerate(['Tắt phòng','Tưng bừng','Họp','Thư giãn','Làm việc','Nghỉ trưa']):
    words['s'+str(i)]=t+'.'
for i in range(15):words['l'+str(i)]=('Tất cả các đèn đang tắt.' if not i else 'Đang bật '+vn(i)+' lộ đèn.')
for i in list(range(0,101,5))+list(range(1,100)):
    words['n'+str(i)]=vn(i)
for i in range(0,101,5):
    words['v'+str(i)]='Âm lượng '+vn(i)+' phần trăm.'
for i,name in enumerate(lights):
    words['name'+str(i)]=name.replace('Lab','Láp')+'.'
for i,(key,t) in enumerate(words.items()):
    fn=out/(key+'.pcm')
    if fn.exists() and fn.stat().st_size>500: continue
    audio=tts.generate(t,sid=0,speed=1.0)
    x=np.array(audio.samples,dtype=np.float32)
    assert audio.sample_rate==22050 and len(x)>500 and np.all(np.isfinite(x)) and np.max(abs(x))>.003,key
    good=np.flatnonzero(abs(x)>.004)
    x=x[max(0,good[0]-600):good[-1]+1100]
    x=x/max(np.max(abs(x)),.08)*.93
    temp=fn.with_suffix('.tmp')
    temp.write_bytes((x*32766).astype('<i2').tobytes())
    temp.chmod(0o644)
    temp.replace(fn)
    if i%10==0:print('voice',i,len(words),key,flush=True)
print('VOICE BANK OK',len(words),flush=True)
