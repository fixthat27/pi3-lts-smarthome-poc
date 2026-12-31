"""Expanded Multilingual E5 Small semantic router for TechnicalOffice 608."""
import os,sys,logging,hashlib
from collections import OrderedDict
from language import *

root=Path(__file__).resolve().parent/'e5'
sys.path.append(str(root))
os.environ['TOKENIZERS_PARALLELISM']='false'

classes={
'on':['bật đèn ở đây lên','ở đây tối om cần ánh sáng','cho khu vực này sáng lên','thiếu ánh sáng ở đây','mở đèn chỗ này giúp anh'],
'off':['tắt đèn ở đây đi','ngắt điện đèn khu vực này','cho đèn chỗ này tắt hẳn','đèn ở đây chói mắt quá tắt đi'],
'bright_up':['cho đèn chỗ này sáng hơn một chút','tăng độ sáng khu vực này lên'],
'bright_down':['cho đèn ở đây dịu xuống chút','giảm độ sáng đèn khu vực này đi','chói quá hạ đèn xuống bớt'],
'warm':['chuyển đèn chỗ này sang ánh sáng vàng ấm','cho đèn ấm dịu mắt hơn'],
'cool':['chuyển đèn chỗ này sang ánh sáng trắng rõ','cho ánh sáng trắng sáng để làm việc'],
'scene_hop':['chuẩn bị phòng để họp','mọi người vào họp thôi','sắp có cuộc họp quan trọng'],
'scene_lamviec':['bắt đầu làm việc thôi','mở ánh sáng làm việc tập trung','vào ca làm việc rồi','thức dậy rồi bắt đầu ngày mới'],
'scene_thugian':['muốn thư giãn nghỉ ngơi một chút','tạo không gian nhẹ nhàng dễ chịu'],
'scene_nghitrua':['đến giờ nghỉ trưa chợp mắt chút','tối xuống cho anh ngủ trưa tí'],
'scene_tungbung':['mở tiệc thôi tưng bừng lên nào','quẩy lên cho không khí sôi động'],
'scene_tatphong':['tắt hết mọi thứ trong phòng đi về thôi','ra khỏi phòng rồi đóng điện cả phòng','đi về thôi hết giờ rồi'],
'down':['giảm âm lượng nhạc','loa ồn quá nghe nhức đầu','vặn loa nhỏ xuống','nhạc ồn kinh khủng','vặn nhạc bé lại một chút','tiếng nhạc át cả tiếng nói chuyện'],
'up':['tăng âm lượng nhạc','nhạc nhỏ quá nghe chẳng rõ','vặn loa lớn lên một chút','cho nhạc to lên','loa bé quá em ạ','vặn nhạc to hơn chút'],
'play':['mở nhạc cho tôi nghe','cho tôi nghe chút âm nhạc','phát nhạc đi'],
'pause':['dừng phát nhạc đi','cho nhạc nghỉ một lúc','tạm ngưng nhạc'],
'next':['đổi qua bài hát tiếp theo đi','bài này chán quá qua bài khác','chuyển bài hát đi em','sang bài mới đi'],
'prev':['quay lại bài nhạc vừa nghe lúc nãy','nghe lại bài trước đó','mở lại bài hát vừa rồi'],
'mute':['tắt tiếng loa ngay đi','cho loa im lặng tạm thời'],
'unmute':['mở lại tiếng cho loa đi','bỏ tắt tiếng loa'],
'volume':['âm lượng loa đang bao nhiêu','nhạc đang để mức nào'],
'status':['cho tôi biết tình trạng phòng','báo cáo các đèn đang sáng','kiểm tra các thiết bị trong phòng'],
'list':['đang nghe bài nhạc gì','tên danh sách nhạc đang phát'],
'habit':['chỉnh phòng như mọi hôm giờ này đi','bật phòng theo thói quen bình thường','chuẩn bị phòng như hàng ngày đi'],
'none':['anh đang làm việc','đèn bị hỏng rồi','nhạc hay quá','loa của hãng nào','ánh sáng vừa đẹp','nói chuyện với tôi','thời tiết hôm nay thế nào','đèn màu gì','sửa loa giúp tôi','để nguyên như vậy','hôm nay ăn cơm chưa','uống nước đi','ý là nó chỉ đi mấy cái đèn lên thôi nghỉ trưa','thời gian nghỉ trưa tối hơn thôi','đấy về nghỉ trưa','chỉ có hệ thống lưu như vậy đâu']
}

_VERSION=hashlib.sha256(json.dumps(classes,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:12]

class Model:
 def __init__(self):
    import numpy as np,onnxruntime as ort
    from tokenizers import Tokenizer
    self.np=np
    self._cache=OrderedDict()
    cfg=ort.SessionOptions()
    cfg.intra_op_num_threads=3
    cfg.inter_op_num_threads=1
    cfg.add_session_config_entry('session.intra_op.allow_spinning','0')
    self.s=ort.InferenceSession(str(root/'model_quantized.onnx'),cfg,providers=['CPUExecutionProvider'])
    self.t=Tokenizer.from_file(str(root/'tokenizer.json'))
    self.keys=[k for k,v in classes.items() for _ in v]
    cache_dir=Path('/var/lib/alpha-pkt')
    cache_file=(cache_dir if cache_dir.is_dir() else root)/f'e5_{_VERSION}.npy'
    if cache_file.exists():
        self.mat=np.load(cache_file,allow_pickle=False)
    else:
        self.mat=np.stack([self.embed(t) for v in classes.values() for t in v])
        try:np.save(cache_file,self.mat,allow_pickle=False)
        except Exception:pass
 def embed(self,text):
    hit=self._cache.get(text)
    if hit is not None:
        self._cache.move_to_end(text)
        return hit
    np=self.np
    x=np.array([self.t.encode('query: '+text).ids],dtype=np.int64)
    require(x.size<=48)
    y=self.s.run(None,dict(input_ids=x,attention_mask=np.ones_like(x),token_type_ids=np.zeros_like(x)))[0][0].mean(0)
    vec=y/np.linalg.norm(y)
    self._cache[text]=vec
    if len(self._cache)>64:
        self._cache.popitem(last=False)
    return vec
 def rank(self,t):
    scores=self.mat@self.embed(t)
    return sorted([(max(float(v) for v,n in zip(scores,self.keys) if n==k),k) for k in classes],reverse=True)

_SCENE_MAP={
'scene_hop':'Họp',
'scene_lamviec':'Làm việc',
'scene_thugian':'Thư giãn',
'scene_nghitrua':'Nghỉ trưa',
'scene_tungbung':'Tưng bừng',
'scene_tatphong':'Tắt phòng',
}

def infer(model,raw,ctx=None):
    t=normalize_asr(clean(raw))
    require(2<=len(t.split())<=18 and not re.search(r'[?%\d,;]',raw))
    require(not has(t,'không|chẳng|có nên|dự định|chả|đừng|chớ|khỏi|khoan|huỷ|hủy|nếu|chưa|cấm|thôi đừng|trừ|ngoại|giữ|chừa|hay|hoặc|và|rồi|sau|trước|khi|lúc|mới|đã|từng|định|nên|có thể|mai|hôm qua|phút|giờ|giây|hẹn|lát nữa|nữa nhé|nhưng|mà|quạt|rèm|điều hòa|điều hoà|cửa|spotify|tết|phần trăm|mười|trăm|hai|ba|bốn|năm|sáu|bảy|tám|chín'))
    found=targets.findall(t)
    require(len(found)<=1)
    q=targets.sub('ở đây',t)
    require(not has(q,'phòng khách|phòng ngủ|bếp|ban công|hành lang|ngoài trời|tầng'))
    (score,k),(second,_)=model.rank(q)[:2]
    if not found and has(t,'phòng|căn phòng|thiết bị') and has(t,'tình hình|tình trạng|trạng thái|báo cáo|kiểm tra') and not has(t,'bật|tắt|mở|nhạc|loa|đèn|giảm|tăng'):
        if k=='status' and score>=.86:
            return Dialogue().plan('kiểm tra phòng')
    require(score>=.89 and score-second>=.014 and k!='none')
    if k=='habit' and not found:
        return [('__HABIT__','set',None)]
    if k in _SCENE_MAP and not found:
        require(len(t.split())<=8 and score>=.905 and score-second>=.020)
        require(not has(t,'ý là|nghĩa là|thế là|đấy|thời gian|như vậy|vì|nó chỉ|nói chung|kiểu|nhưng mà'))
        s=_SCENE_MAP[k]
        return [action(s,int(C[s][2]))]
    audio=has(t,'nhạc|loa|âm lượng|âm thanh|bài hát|bài|ca khúc')
    if k in ('volume','status','list'):
        require(not found and (audio if k!='status' else has(t,'phòng|đèn|thiết bị')))
        return Dialogue().plan(dict(volume='âm lượng là bao nhiêu',status='kiểm tra phòng',list='đang phát nhạc gì')[k])
    require(not has(t,'gì|mấy|bao nhiêu|thế nào|đâu|ai|à|sao|hả|hỏi|bảo|nói là|vẫn|bị|hỏng|thích|cứ|để nguyên|thử xem'))
    target=aliases[found[0]] if found else (ctx if ctx in lights else None)
    if k in ('on','off'):
        require(target and not audio and not has(q,'màu|ấm|trắng|vàng|giảm|bớt|tăng|mờ|dịu|tranh|tường|rọi|xung quanh'))
        on=has(q,'mở|bật|sáng lên|thêm ánh sáng|thiếu sáng|tối quá|tối om|tối thui|sáng sủa')
        off=has(q,'tắt|ngắt')
        require(on!=off and on==(k=='on') and not has(q,'đang|vừa|nghe|đọc lại'))
        return [action(target,(100 if on else 0) if C[target][0].startswith('0/3/') else on)]
    if k in ('bright_up','bright_down') and target and C[target][0].startswith('0/3/'):
        return [action(target,15 if k=='bright_up' else -15,'delta')]
    if k in ('warm','cool') and target and target in colors:
        return [action(colors[target],3000 if k=='warm' else 5400)]
    require(audio and not found and not has(t,'đèn|phòng|bàn|màu|chế độ'))
    if k=='next':return [action(STEP,1)]
    if k=='prev':return [action(STEP,0)]
    if k in ('mute','unmute'):return [action(MUTE,k=='mute')]
    if k in ('play','pause'):
        require(has(t,'nhạc') and not has(t,'tăng|giảm|nhỏ|to|lớn|ồn|bé|đang|vặn|bớt'))
        play=has(t,'mở|bật|phát|nghe|chơi')
        pause=has(t,'ngưng|ngừng|tắt|nghỉ|dừng')
        require(pause==(k=='pause') and (pause or play) and not (pause and has(t,'mở|bật|nghe|chơi')))
        return [action(PLAY,not pause)]
    require(not has(t,'bật|tắt|dừng|ngừng|ngưng|nghỉ|mở|chuyển|phát'))
    up=has(t,'tăng|lớn lên|to lên|to hơn|lớn hơn|nhỏ quá|bé quá|khó nghe|nghe yếu|nghe bé|nghe nhỏ')
    down=has(t,'giảm|bớt|hạ|xuống|nhỏ lại|bé lại|nhỏ đi|bé đi|ồn|to quá|lớn quá|át|đau|nhức|đinh tai')
    require(up!=down and up==(k=='up') and k in ('up','down'))
    return [action(VOL,5 if up else -5,'delta')]
