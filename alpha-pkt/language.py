"""Vietnamese intent and slot parser for TechnicalOffice plan 608. No network."""
import re, time, json, unicodedata
from pathlib import Path
from collections import Counter
from math import sqrt
from functools import lru_cache

catalog=json.loads(Path(__file__).with_name('pkt.json').read_text(encoding='utf8'))
C=catalog['controls']
scenes=[n for n in C if C[n][0]=='0/0/3']
lights=[n for n in C if C[n][0].startswith(('0/2/','0/3/')) and not n.startswith('Màu')]
colors={n[6:]:n for n in C if n.startswith('Màu')}
PLAY='Phát / tạm dừng'
VOL='Âm lượng'
MUTE='Tắt / mở tiếng'
LIST='Danh sách phát'
STEP='Chuyển bài'
SP='Spotify'
def clean(t):
    return ' '.join(re.sub(r'[^\w%]+',' ',unicodedata.normalize('NFC',t.lower())).split())
def words(t):
    return re.findall(r'\w+',t)

# Examples for indirect requests. Compare character, word and bigram vectors,
# reject weak, ambiguous or out-of-domain matches before resolving any device.
samples={
'Họp':'chuẩn bị họp|chuẩn bị phòng để họp|sắp có khách vào họp|chuẩn bị họp nhé|chuẩn bị họp thôi|vào họp nào|vào họp|sắp họp rồi|vào họp thôi|mọi người vào họp đi|bắt đầu cuộc họp|đến giờ họp rồi|chuẩn bị phòng họp|sắp có cuộc họp|chuẩn bị cho cuộc họp|vào chế độ họp',
'Làm việc':'bắt đầu làm việc thôi|đến giờ làm việc rồi|tập trung làm việc|chuẩn bị làm việc|làm việc trở lại|vào việc thôi|làm việc tiếp nào',
'Nghỉ trưa':'đến giờ nghỉ trưa|đến giờ ngủ trưa|chợp mắt một chút|muốn chợp mắt một lát|mọi người nghỉ trưa thôi|cho anh chợp mắt một lát|nghỉ trưa thôi|đi ngủ trưa|nghỉ trưa rồi',
'Thư giãn':'muốn thư giãn một chút|thư giãn thôi|nghỉ ngơi một chút|chill một tí|thư giãn đi|cho anh nghỉ ngơi',
'Tưng bừng':'bắt đầu bữa tiệc|mở tiệc thôi|quẩy lên nào|tiệc tùng thôi|tưng bừng lên nào',
'vol-':'nhạc to quá|ồn quá giảm nhạc đi|nhạc lớn quá|tiếng loa to quá|nhạc hơi ồn|nhạc to quá nói chuyện không được|loa hơi ồn|nhạc hơi lớn|nhạc hơi to|loa hơi to|nhạc ồn quá|nhạc đang to quá|tiếng nhạc lớn quá|loa to quá|nhạc to quá rồi',
'vol+':'nhạc nhỏ quá|tiếng nhạc nhỏ quá|nghe không rõ nhạc|loa hơi nhỏ|nhạc bé quá|nghe nhạc không rõ|nhạc nhỏ quá nghe không rõ|tiếng nhạc bé quá',
}
def vec(t):
    w=words(t)
    v=Counter(w*3+[' '.join(z) for z in zip(w,w[1:])]*2)
    v.update(':'+t[i:i+3] for i in range(len(t)-2))
    return v
def sim(a,b):
    return sum(a[k]*v for k,v in b.items())/sqrt(sum(x*x for x in a.values())*sum(x*x for x in b.values()) or 1)
bank={k:[vec(z) for z in s.split('|')] for k,s in samples.items()}
def indirect(t):
    v=vec(t)
    ranked=sorted((max(sim(v,a) for a in b),k) for k,b in bank.items())
    score,k=ranked[-1]
    if score>=.77 and score-ranked[-2][0]>.16 and set(words(t))<=set(words(samples[k]+' anh mình mọi người sắp đã lúc này rồi quá hơi ngay nhé nha nào cùng chúng ta cần có cho xin muốn tí chút')):
        return k
    return None
class Reject(ValueError):pass
def require(ok,why='Chưa rõ ý'):
    if not ok: raise Reject(why)
def replace(t,group,r=' '):
    return ' '.join(re.sub(r'(?<!\w)(?:'+group+r')(?!\w)',r,t).split())
def has(t,group):
    return bool(re.search(r'(?<!\w)(?:'+group+r')(?!\w)',t))
units='không một hai ba bốn năm sáu bảy tám chín'.split()
def vn(n):
    if n<10:return units[n]
    if n==100:return 'một trăm'
    a,b=divmod(n,10)
    return ('mười' if a==1 else units[a]+' mươi')+(' '+('lăm' if b==5 else 'mốt' if b==1 and a>1 else units[b]) if b else '')
nums={vn(n):str(n) for n in range(101)}
nums.update({'một nửa':'50','một chút':'chút','một tí':'chút','một nấc':'5','một ít':'chút','một xíu':'chút','một tẹo':'chút'})
number=re.compile(r'\b(?:'+'|'.join(sorted(nums,key=len,reverse=True))+r')\b')
aliases={clean(l):l for l in lights}
aliases.update({'phòng nghiên cứu':'Phòng Lab','nghiên cứu':'Phòng Lab','lab':'Phòng Lab','phòng láp':'Phòng Lab','phòng lát':'Phòng Lab',
'quanh khu làm việc':'Quanh bàn làm việc','rọi tranh bàn họp':'Rọi bàn họp','hắt quanh bàn họp':'Quanh bàn họp','tiền sảnh':'Đèn tiền sảnh',
'bàn đơn':'Bàn làm việc đơn','bàn đôi':'Bàn làm việc đôi','sếp':'Bàn trưởng phòng','bàn sếp':'Bàn trưởng phòng',
'tranh bàn trà':'Rọi tranh bàn trà','tranh trưởng phòng':'Rọi tranh trưởng phòng'})
for n in list(aliases):
    if n.startswith('quanh '):aliases['xung '+n]=aliases[n]
targets=re.compile(r'\b(?:'+'|'.join(sorted(aliases,key=len,reverse=True))+r')\b')
playlists={clean(v)[5:]:int(k) for k,v in catalog['playlists'].items() if k.isdigit()}
playlists.update({'hip hop':5,'âu mỹ':9,'us uk':9,'an pha':7,'al pha':7,'tết tết tết đến rồi':8,'giáng sinh':6})
spotify=['tuyển tập nhạc thư giãn','buổi sáng năng lượng','spotify chill','nhạc mở văn phòng tập trung làm việc','hot hits vietnam','piano không lời','this is sơn tùng m tp','nhạc tết','nhạc giáng sinh nước ngoài bất hủ 2026']
def simplify(t):
    t=replace(t,'phòng kỹ thuật|phòng kĩ thuật|p k t|pkt|ở đây|giùm anh|giúp anh|giúp tôi|giúp mình|giúp em|cho mình|cho anh|cho tôi|cho tui|làm ơn|phiền em|anh muốn|tôi muốn|mình muốn|nhé|nha|đi nào|đi|với ạ|ạ|hộ anh|bây giờ')
    return re.sub(r'^em ','',t)
def action(k,v=None,op='set'):
    return (k,op,v)
def parse(t,ctx=None):
    require(t)
    if t in ('xem trạng thái phòng','kiểm tra trạng thái phòng','kiểm tra trạng thái'):
        return [action(n,None,'read') for n in lights+[VOL,PLAY,MUTE,LIST,'Họp']]
    if t in ('âm lượng hiện tại là bao nhiêu','âm lượng đang là bao nhiêu','âm lượng bây giờ là bao nhiêu','âm lượng hiện tại bao nhiêu','âm lượng đang ở mức bao nhiêu','âm lượng là bao nhiêu','âm lượng nhạc là bao nhiêu','âm lượng đang là bao nhiêu phần trăm','âm lượng hiện tại là bao nhiêu phần trăm','nhạc đang bao nhiêu phần trăm','kiểm tra âm lượng hiện tại'):
        return [action(VOL,None,'read')]
    if has(t,'đang') and t.endswith((' không',' chưa')):
        t=re.sub(r' (không|chưa)$','',t)
    if t in ('trạng thái','cập nhật trạng thái','làm mới','kiểm tra phòng','đèn nào đang bật','đang bật những đèn nào'):
        return [action(n,None,'read') for n in lights+[VOL,PLAY,MUTE,LIST,'Họp']]
    if t in ('đang phát nhạc gì','đang nghe nhạc gì','đang phát danh sách nào','nhạc gì đang phát'):return [action(LIST,None,'read')]
    if t in ('đang ở cảnh nào','đang ở chế độ nào','cảnh hiện tại'):return [action('Họp',None,'read')]
    if has(t,'spotify|xì po ti phai|sờ po ti phai'):
        title=replace(t,'mở|bật|nghe|phát|trên|danh sách|playlist|bài')
        require(not has(title,'tắt|dừng|xóa|lưu'))
        title=replace(title,'spotify|xì po ti phai|sờ po ti phai|số')
        for i,n in enumerate(spotify,1):
            if title in (replace(n,'spotify'),n.removeprefix('nhạc ') if hasattr(n,'removeprefix') else n[5:] if n.startswith('nhạc ') else n,str(i),vn(i)):
                return [action(SP,i)]
        raise Reject('Chưa xác định được preset Spotify')
    if t in ('bài tiếp','bài sau','bài tiếp theo','chuyển bài','chuyển bài tiếp theo','qua bài khác','đổi bài','bỏ qua bài này','bài kế','bài kế tiếp','sang bài khác','bài khác'):
        return [action(STEP,1)]
    if t in ('quay lại bài trước','bài trước','lùi bài','về bài trước','bài vừa rồi','phát lại bài trước'):
        return [action(STEP,0)]
    if t in ('tắt tiếng','tắt tiếng loa','tắt tiếng nhạc','im lặng','mute','cho loa im lặng'):return [action(MUTE,True)]
    if t in ('mở tiếng','bật tiếng','mở lại tiếng','bật lại tiếng','bỏ tắt tiếng','mở tiếng loa','bật tiếng loa'):return [action(MUTE,False)]
    if t in ('phát tiếp','chơi tiếp','tiếp tục phát','nghe tiếp','phát nhạc tiếp','bật lại nhạc'):return [action(PLAY,True)]
    if t in ('tạm dừng','tạm dừng nhạc','dừng nhạc','tắt nhạc','ngừng phát nhạc','ngừng nhạc','tắt loa','dừng phát nhạc'):return [action(PLAY,False)]
    if t in ('nhạc','mở loa','bật loa','nghe nhạc','phát nhạc','bật nhạc','mở nhạc','bật nhạc lên','cho nghe nhạc','mở nhạc lên','bật nhạc trong trivum'):return [action(PLAY,True)]
    title=replace(t,'bật|mở|phát|nghe|chơi|chuyển sang|chuyển qua|đổi sang|danh sách phát|danh sách|playlist|nhạc|trong|trivum|trên|thử')
    if title in playlists and (title!=t or t=='tết'):
        return [action(LIST,playlists[title]),action(PLAY,True)]
    scene=replace(t,'kích hoạt|chuyển sang|chuyển qua|chế độ|bối cảnh|ngữ cảnh|cảnh|bật|mở|đưa về')
    for n in scenes:
        if scene==clean(n) or (scene=='tắt' and n=='Tắt phòng' and has(t,'cảnh|chế độ')):
            return [action(n,int(C[n][2]))]
    if t in ('tắt cả phòng','tắt toàn phòng','tắt toàn bộ phòng'):return [action('Tắt phòng',0)]
    intent=indirect(t)
    if intent in scenes:return [action(intent,int(C[intent][2]))]
    if intent:return [action(VOL,5 if intent=='vol+' else -5,'delta')]
    t=number.sub(lambda m:nums[m[0]],t)
    require(not has(t,'không|đừng|chớ|khỏi|ngưng|chưa|hủy|huỷ|khoan|nếu|hay|hoặc|đâu|sẽ|mai|lát nữa|xong chưa|bao giờ|nên|thử|tại sao|sao|ai|khi|vừa|định|đã bảo|phút|giây|giờ'))
    vals=re.findall(r'\d+',t)
    require(len(vals)<=1)
    val=int(vals[0]) if vals else None
    read=has(t,'bao nhiêu|kiểm tra|trạng thái|đang|mấy phần trăm|chưa nhỉ')
    inc=has(t,'tăng|lớn hơn|to hơn|sáng hơn|sáng thêm|to lên|nhỏ quá|tối quá|sáng lên')
    dec=has(t,'giảm|nhỏ hơn|bé hơn|hạ|bớt|dịu hơn|tối hơn|nhỏ lại|nhỏ xuống|chói quá|sáng quá|mờ hơn|nhỏ đi')
    on=has(t,'bật|mở|bật lại')
    off=has(t,'tắt')
    require(not (on and off or inc and dec or off and (inc or dec or vals)))
    require(not (read and (inc or dec or vals)) and (not read or not(on or off) or has(t,'đang')))
    music=has(t,'âm lượng|nhạc|loa|volume|tiếng')
    if has(t,'nhỏ|bé') and (music or ctx==VOL) and not inc:dec=True
    if has(t,'to|lớn') and (music or ctx==VOL) and not dec:inc=True
    scope=t.split(' trừ ')
    require(len(scope)<=2)
    names=lambda x:list(dict.fromkeys(aliases[a] for a in targets.findall(x)))
    items=names(scope[0])
    all_lights=has(scope[0],'tất cả|toàn bộ|hết|cả phòng|mọi đèn')
    if len(scope)>1:
        exc=names(scope[1])
        require(all_lights and exc and not music and not items and not replace(targets.sub(' ',scope[1]),'đèn|và|ở|khu vực|khu|ra'))
        items=[n for n in lights if n not in exc]
    elif all_lights:
        require(not items and not music and has(t,'đèn|chiếu sáng'))
        items=lights[:]
    if music:
        require(not items and not has(t,'đèn|màu'))
        items=[(LIST if has(t,'danh sách') else PLAY if has(t,'phát') else MUTE if has(t,'tắt tiếng') else VOL) if read else VOL]
    if not items and ctx and not has(t,'đèn|cả phòng') and (not (on or off) or t in ('bật','tắt','bật lại','tắt nó','bật nó')):
        items=[ctx]
    if not items and has(t,'đèn') and (on or off):items=lights[:]
    require(items,'Thiếu vị trí hoặc đối tượng')
    temp=has(t,'ấm|trắng|vàng|trung tính|kelvin|nhiệt độ màu|lạnh') or (val is not None and val>=1000)
    if temp:
        require(all(n in colors or n in colors.values() for n in items))
        items=[colors.get(n,n) for n in items]
        warm=has(t,'ấm|vàng')
        if val is None and not read:
            if has(t,'hơn|thêm'):inc,dec=not warm,warm;val=300
            else:
                require(has(t,'trung tính|ấm|vàng|lạnh|trắng'))
                val=3000 if warm else 4000 if has(t,'trung tính') else 5400
    remain=targets.sub(' ',t)
    remain=re.sub(r'\d+|%',' ',remain)
    remain=replace(remain,'đèn|ánh sáng|chiếu sáng|âm lượng|nhạc|loa|volume|tiếng|chỉnh|đặt|để|đưa|cho|về|lên|xuống|ở|còn|mức|độ sáng|phần trăm|phần|trăm|đang|mấy|bao nhiêu|kiểm tra|trạng thái|danh sách phát|danh sách|phát|tăng|giảm|bật|mở|tắt|chút|nữa|thêm|này|nó|đó|chỗ|và|khu vực|khu|trong|phòng|lại|cả|tất cả|toàn bộ|hết|mọi|trừ|ra|trung tính|trắng|ấm|vàng|lạnh|nhiệt độ màu|màu|kelvin|chuyển|đổi|sang|hơn|nhỏ|lớn|bé|bớt|dịu|tối|sáng|quá|chói|to|hạ|mờ|vừa phải|tí|xíu|tẹo|một|nhỉ|của|giữ nguyên|thành|bằng|vẫn|chỉ')
    require(not remain,'Còn phần chưa hiểu')
    if read:return [action(n,None,'read') for n in items]
    if (on or off) and val is None and not inc and not dec and not temp:
        require(all(n in lights for n in items))
        return [action(n,(100 if on else 0) if C[n][0].startswith('0/3/') else on) for n in items]
    require(all(n==VOL or n in colors.values() or C[n][0].startswith('0/3/') for n in items),'Đèn này chỉ bật hoặc tắt')
    if inc or dec:
        if val is None or not has(t,'lên|xuống|về|còn|mức|thành'):
            amount=val if val is not None else (300 if temp else 5 if items==[VOL] else 10)
            require(0<amount<=(3000 if temp else 100))
            return [action(n,amount if inc else -amount,'delta') for n in items]
    require(val is not None and (2700<=val<=6500 if temp else 0<=val<=100))
    return [action(n,val) for n in items]

class Dialogue:
    def __init__(self):
        self.ctx=None;self.until=0
    def plan(self,raw,now=None):
        now=time.monotonic() if now is None else now
        t=simplify(clean(raw))
        if clean(raw) in ('kiểm tra phòng kỹ thuật','kiểm tra phòng kĩ thuật','kiểm tra phòng kỹ thuật giúp anh','kiểm tra p k t'):
            t='kiểm tra phòng'
        t=replace(t,'vặn nhỏ|hạ bớt|giảm bớt|bớt đi',' giảm ')
        t=replace(t,'vặn to|vặn lớn|nâng lên',' tăng ')
        t=replace(t,'cho nghe|cho nghe thử',' nghe ')
        t=replace(t,'khu vực bàn làm việc đơn',' bàn làm việc đơn ')
        t=replace(t,'phòng thí nghiệm',' phòng lab ')
        t=replace(t,'để nguyên|giữ lại',' chừa lại ')
        t=replace(t,'chừa lại',' trừ ')
        previous=self.ctx if now<self.until else None
        self.ctx=None
        require('?' not in raw or has(t,'bao nhiêu|đang|trạng thái|kiểm tra'))
        require(not has(t,'đừng|chớ|khỏi|hủy|huỷ|khoan|nếu|không phải|chưa cần|không cần|không muốn|đừng có|không bật|không tắt|đừng mở|không mở|không được|không phát'))
        t=replace(t,'nhưng trừ|ngoại trừ|nhưng chừa lại|nhưng giữ lại|chừa lại|ngoại trừ mỗi|trừ mỗi',' trừ ')
        parts=re.split(r' (?:rồi |sau đó |đồng thời |và )(?=(?:bật|mở|tắt|giảm|tăng|chỉnh|phát|chuyển|đặt|hạ|cho|dừng|đổi|nghe|giữ|âm lượng|nhạc)\b)',t)
        require(len(parts)<=4)
        result=[]
        for part in parts:
            part=part.strip()
            if not part and parts[-1]==part:continue
            actions=parse(part,previous)
            result+=actions
            previous=focus(actions)
        require(result and len(set(C[n][0] if n in C else n for n,_,_ in result))==len(result),'Hai yêu cầu trùng đối tượng')
        return result
    def accepted(self,actions):
        self.ctx=focus(actions);self.until=time.monotonic()+25

def focus(a):
    if len(a)!=1:return VOL if a and a[-1][0]==PLAY else None
    n=a[0][0]
    if n in (PLAY,STEP,SP,MUTE,LIST,VOL):return VOL
    return n if n in lights or n in colors.values() else None
