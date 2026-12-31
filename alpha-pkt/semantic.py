import os,sys,hashlib
from language import *
root=Path(__file__).resolve().parent/'e5'
sys.path.append(str(root))
os.environ['TOKENIZERS_PARALLELISM']='false'
classes={
'on':['bật đèn ở đây lên','ở đây tối om cần ánh sáng','cho khu vực này sáng lên'],
'off':['tắt đèn ở đây đi','ngắt điện đèn khu vực này','cho đèn chỗ này tắt hẳn'],
'down':['giảm âm lượng nhạc','loa ồn quá nghe nhức đầu','vặn loa nhỏ xuống','nhạc ồn kinh khủng','vặn nhạc bé lại một chút','tiếng nhạc át cả tiếng nói chuyện'],
'up':['tăng âm lượng nhạc','nhạc nhỏ quá nghe chẳng rõ','vặn loa lớn lên một chút','cho nhạc to lên','loa bé quá em ạ','vặn nhạc to hơn chút'],
'play':['mở nhạc cho tôi nghe','cho tôi nghe chút âm nhạc','phát nhạc đi'],
'pause':['dừng phát nhạc đi','cho nhạc nghỉ một lúc','tạm ngưng nhạc'],
'volume':['âm lượng loa đang bao nhiêu','nhạc đang để mức nào'],
'status':['cho tôi biết tình trạng phòng','báo cáo các đèn đang sáng','kiểm tra các thiết bị trong phòng'],
'list':['đang nghe bài nhạc gì','tên danh sách nhạc đang phát'],
'none':['anh đang làm việc','đèn bị hỏng rồi','nhạc hay quá','loa của hãng nào','ánh sáng vừa đẹp','nói chuyện với tôi','thời tiết hôm nay thế nào','đèn màu gì','sửa loa giúp tôi','để nguyên như vậy']}
class Model:
 def __init__(self):
    import numpy as np,onnxruntime as ort
    from tokenizers import Tokenizer
    self.np=np
    cfg=ort.SessionOptions()
    cfg.intra_op_num_threads=3
    cfg.inter_op_num_threads=1
    cfg.add_session_config_entry('session.intra_op.allow_spinning','0')
    self.s=ort.InferenceSession(str(root/'model_quantized.onnx'),cfg,providers=['CPUExecutionProvider'])
    self.t=Tokenizer.from_file(str(root/'tokenizer.json'))
    self.keys=[k for k,v in classes.items() for _ in v]
    digest=hashlib.sha256(json.dumps(classes,ensure_ascii=False).encode()).hexdigest()
    file=root/('examples-'+digest+'.npy')
    self.cache_path=file
    self.mat=np.load(file,allow_pickle=False) if file.exists() else np.stack([self.embed(t) for v in classes.values() for t in v])
 def embed(self,text):
    np=self.np
    x=np.array([self.t.encode('query: '+text).ids],dtype=np.int64)
    require(x.size<=48)
    y=self.s.run(None,dict(input_ids=x,attention_mask=np.ones_like(x),token_type_ids=np.zeros_like(x)))[0][0].mean(0)
    return y/np.linalg.norm(y)
 def rank(self,t):
    scores=self.mat@self.embed(t)
    return sorted([(max(float(v) for v,n in zip(scores,self.keys) if n==k),k) for k in classes],reverse=True)

def infer(model,raw):
    t=clean(raw)
    require(2<=len(t.split())<=18 and not re.search(r'[?%\d,;]',raw))
    require(not has(t,'không|chẳng|có nên|dự định|chả|đừng|chớ|khỏi|khoan|huỷ|hủy|nếu|chưa|cấm|thôi đừng|trừ|ngoại|giữ|chừa|hay|hoặc|và|rồi|sau|trước|khi|lúc|mới|đã|từng|định|nên|có thể|mai|hôm qua|phút|giờ|giây|hẹn|lát nữa|nữa nhé|nhưng|mà|cả phòng|tất cả|toàn bộ|hết|quạt|rèm|điều hòa|điều hoà|cửa|spotify|tết|phần trăm|mười|trăm|hai|ba|bốn|năm|sáu|bảy|tám|chín'))
    found=targets.findall(t)
    require(len(found)<=1)
    q=targets.sub('ở đây',t)
    require(not has(q,'phòng khách|phòng ngủ|bếp|ban công|hành lang|ngoài trời|tầng'))
    (score,k),(second,_)=model.rank(q)[:2]
    if not found and has(t,'phòng|căn phòng|thiết bị') and has(t,'tình hình|tình trạng|trạng thái|báo cáo|kiểm tra') and not has(t,'bật|tắt|mở|nhạc|loa|đèn|giảm|tăng'):
        if k=='status' and score>=.86:
            return Dialogue().plan('kiểm tra phòng')
    require(score>=.90 and score-second>=.016 and k!='none')
    audio=has(t,'nhạc|loa|âm lượng|âm thanh')
    if k in ('volume','status','list'):
        require(not found and (audio if k!='status' else has(t,'phòng|đèn|thiết bị')))
        return Dialogue().plan(dict(volume='âm lượng là bao nhiêu',status='kiểm tra phòng',list='đang phát nhạc gì')[k])
    require(not has(t,'gì|mấy|bao nhiêu|thế nào|đâu|ai|à|sao|hả|hỏi|bảo|nói là|vẫn|bị|hỏng|thích|cứ|để nguyên|thử xem'))
    if k in ('on','off'):
        require(found and not audio and not has(q,'phòng|bàn|khu khác|màu|ấm|trắng|vàng|giảm|bớt|tăng|mờ|dịu|tranh|tường|rọi|xung quanh'))
        on=has(q,'mở|bật|sáng lên|thêm ánh sáng|thiếu sáng|tối quá|tối om|tối thui')
        off=has(q,'tắt|ngắt')
        require(on!=off and on==(k=='on') and not has(q,'đang|vừa|nghe|đọc lại'))
        return [action(aliases[found[0]],on)]
    require(audio and not found and not has(t,'đèn|phòng|bàn|đổi bài|danh sách|chuyển bài|màu|chế độ|tiếp theo'))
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
