"""Vietnamese intent and slot parser for TechnicalOffice plan 608. No network."""
import re, time, json, unicodedata
from pathlib import Path
from collections import Counter
from math import sqrt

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

def fold_vi(t):
    s=unicodedata.normalize('NFD',t.lower().replace('đ','d').replace('Đ','d'))
    return ''.join(ch for ch in s if unicodedata.category(ch)!='Mn')

samples={
'Họp':'chuẩn bị họp|chuẩn bị phòng để họp|sắp có khách vào họp|chuẩn bị họp nhé|chuẩn bị họp thôi|vào họp nào|vào họp|sắp họp rồi|vào họp thôi|mọi người vào họp đi|bắt đầu cuộc họp|đến giờ họp rồi|chuẩn bị phòng họp|sắp có cuộc họp|chuẩn bị cho cuộc họp|vào chế độ họp',
'Làm việc':'bắt đầu làm việc thôi|đến giờ làm việc rồi|tập trung làm việc|chuẩn bị làm việc|làm việc trở lại|vào việc thôi|làm việc tiếp nào|thức dậy thôi|thức dậy rồi|dậy rồi|ngủ dậy rồi|dậy làm việc thôi',
'Nghỉ trưa':'đến giờ nghỉ trưa|đến giờ ngủ trưa|đến giờ đi ngủ|đến giờ đi ngủ rồi|đi ngủ thôi|chợp mắt một chút|muốn chợp mắt một lát|mọi người nghỉ trưa thôi|cho anh chợp mắt một lát|nghỉ trưa thôi|đi ngủ trưa|nghỉ trưa rồi',
'Thư giãn':'muốn thư giãn một chút|thư giãn thôi|nghỉ ngơi một chút|chill một tí|thư giãn đi|cho anh nghỉ ngơi',
'Tưng bừng':'bắt đầu bữa tiệc|mở tiệc thôi|quẩy lên nào|tiệc tùng thôi|tưng bừng lên nào',
'Tắt phòng':'đi về thôi|ra về thôi|về thôi|tan làm rồi|hết giờ làm rồi|đóng phòng đi về',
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
for a in range(2,10):
    nums[units[a]+' không']=str(a*10)
    for b in range(1,10):
        tail='mốt' if b==1 else 'tư' if b==4 else 'lăm' if b==5 else units[b]
        nums[units[a]+' '+tail]=str(a*10+b)
        if b==4:nums[units[a]+' bốn']=str(a*10+4)
nums.update({'một nửa':'50','một chút':'chút','một tí':'chút','một nấc':'5','một ít':'chút','một xíu':'chút','một tẹo':'chút'})
number=re.compile(r'\b(?:'+'|'.join(sorted(nums,key=len,reverse=True))+r')\b')

aliases={clean(l):l for l in lights}
aliases.update({'phòng nghiên cứu':'Phòng Lab','nghiên cứu':'Phòng Lab','lab':'Phòng Lab','lap':'Phòng Lab','phòng láp':'Phòng Lab','phòng lát':'Phòng Lab','phòng lap':'Phòng Lab','phòng lép':'Phòng Lab','phòng lắp':'Phòng Lab',
'quanh khu làm việc':'Quanh bàn làm việc','rọi tranh bàn họp':'Rọi bàn họp','hắt quanh bàn họp':'Quanh bàn họp','tiền sảnh':'Đèn tiền sảnh','tiền sản':'Đèn tiền sảnh',
'bàn đơn':'Bàn làm việc đơn','bàn đôi':'Bàn làm việc đôi','sếp':'Bàn trưởng phòng','bàn sếp':'Bàn trưởng phòng',
'bàn hợp':'Bàn họp','bàn học':'Bàn họp','bằng hộp':'Bàn họp','bàn hộp':'Bàn họp','bàn chà':'Bàn trà',
'tranh bàn trà':'Rọi tranh bàn trà','tranh trưởng phòng':'Rọi tranh trưởng phòng'})
for n in list(aliases):
    if n.startswith('quanh '):aliases['xung '+n]=aliases[n]

# Accent-folded multi-word aliases for Vietnamese ASR robustness (safe: >=2 words only).
folded_aliases={fold_vi(k):v for k,v in aliases.items() if ' ' in k}
for k,v in list(folded_aliases.items()):
    if k not in aliases:
        aliases[k]=v

targets=re.compile(r'\b(?:'+'|'.join(sorted(aliases,key=len,reverse=True))+r')\b')
playlists={clean(v)[5:]:int(k) for k,v in catalog['playlists'].items() if k.isdigit()}
playlists.update({
    'jazz':1,'da':1,'dát':1,'giát':1,'giáp':1,'chát':1,'chép':1,'gia':1,
    'pop':2,'pốp':2,'póp':2,'bốp':2,'bóp':2,
    'rock':3,'rốc':3,'rọc':3,
    'country':4,'đồng quê':4,'căn tri':4,'can tri':4,'căn chi':4,
    'hip hop':5,'híp hốp':5,
    'giáng sinh':6,'lễ hội':6,
    'an pha':7,'al pha':7,'ăn pha':7,'anh pha':7,
    'tết tết tết đến rồi':8,
    'âu mỹ':9,'us uk':9,'u ét u ca':9,
    'chẻ':10,
})
spotify=['tuyển tập nhạc thư giãn','buổi sáng năng lượng','spotify chill','nhạc mở văn phòng tập trung làm việc','hot hits vietnam','piano không lời','this is sơn tùng m tp','nhạc tết','nhạc giáng sinh nước ngoài bất hủ 2026']

CHANGE_PREFIX=re.compile(r'^(?:thôi|đổi ý|quay lại) (?=(?:bật|mở|tắt|giảm|tăng|chỉnh|chuyển|đổi|phát|dừng|ngừng|kiểm tra|check|cho|hạ|tạm dừng)\b)')
def strip_change_prefix(raw):
    c=clean(raw)
    m=CHANGE_PREFIX.match(c)
    return c[m.end():] if m else raw

# Safe ASR confusion pairs only on explicit multi-word phrases (never touch isolated words).
_ASR_PHRASE_FIXES=[
    (re.compile(r'\b(?:bặt|bậc|bực|bất|mật|vật|bắt) (?:đèn|đen|đền|điện)\b'),'bật đèn'),
    (re.compile(r'\bbật (?:đen|đền|điện)\b'),'bật đèn'),
    (re.compile(r'\b(?:mặt đen|mắt đen|bắt đi ăn|bắt đi en|bật đi ăn|mất đi anh|bắt đi anh)\b'),'bật đèn'),
    (re.compile(r'\b(?:tắc|tất|cắt|tề|thất|thắt) (?:đèn|đen|đền|điện)\b'),'tắt đèn'),
    (re.compile(r'\btắt (?:đen|đền|điện|điên)\b'),'tắt đèn'),
    (re.compile(r'\bmở (?:đen|đền|điện)\b|\bmỡ đèn\b'),'mở đèn'),
    (re.compile(r'\bđiện (?=(?:phòng|bàn|tường|rọi|tiền|quanh|xung)\b)'),'đèn '),
    (re.compile(r'\bchỉ (?:một |có )?(?=(?:loa|âm lượng|đèn|quanh|rọi|bàn|phòng|tường)\b)'),'chỉnh '),
    (re.compile(r'\b(bật|mở|chỉnh|giảm|tăng|vặn) la\b'),r'\1 loa'),
    (re.compile(r'\b(?:bặt|bậc|bực|bất|bắt|mặt|vặt) (?:nhạc|nhạt|nhắc)\b'),'bật nhạc'),
    (re.compile(r'\b(bật|mở|tắt) (?:nhạt|nhắc)\b'),r'\1 nhạc'),
    (re.compile(r'\b(?:chuyến bay hát|truyền bài hát|chuyền bài hát|chuyển bay hát|chuyển bài hat|chuyên bài hát)\b'),'chuyển bài hát'),
    (re.compile(r'\b(?:chuyến bay|chuyền bài|truyền bài|chuyển bay|chuyên bài)\b'),'chuyển bài'),
    (re.compile(r'\bđội bài hát\b'),'đổi bài hát'),
    (re.compile(r'\bđội bài\b'),'đổi bài'),
    (re.compile(r'\bgiá âm lượng\b'),'giảm âm lượng'),
    (re.compile(r'\b(?:tâm lượng|ông lương|năng lượng)\b'),'âm lượng'),
    (re.compile(r'\b(?:ban hop|ban hoc|bang hop)\b'),'bàn họp'),
    (re.compile(r'\b(?:ban tra|ban cha)\b'),'bàn trà'),
    (re.compile(r'\b(?:phong lab|phong lap|phong lep|phong lat)\b'),'phòng lab'),
]

_FOLDED_LIST=sorted(folded_aliases.items(),key=lambda kv:len(kv[0]),reverse=True)

def normalize_asr(t):
    for rx,rep in _ASR_PHRASE_FIXES:
        t=rx.sub(rep,t)
    # Only replace accent-folded multi-word device zones on spans not already matched by exact targets.
    f=fold_vi(t)
    if f!=t:
        matched=[(m.start(),m.end()) for m in targets.finditer(t)]
        tw=t.split();fw=f.split()
        if len(tw)==len(fw):
            # Map word indices covered by exact targets
            covered=set()
            pos=0
            for idx,w in enumerate(tw):
                s=t.find(w,pos);e=s+len(w);pos=e
                if any(ms<=s and e<=me for ms,me in matched):
                    covered.add(idx)
            for fk,canonical in _FOLDED_LIST:
                fkw=fk.split()
                for i in range(len(fw)-len(fkw)+1):
                    if fw[i:i+len(fkw)]==fkw and not any(j in covered for j in range(i,i+len(fkw))):
                        cw=clean(canonical).split()
                        if len(cw)==len(fkw):
                            tw[i:i+len(fkw)]=cw
                            fw[i:i+len(fkw)]=cw
                            covered.update(range(i,i+len(fkw)))
            t=' '.join(tw)
    return ' '.join(t.split())

def simplify(t):
    t=normalize_asr(t)
    t=replace(t,'phòng kỹ thuật|phòng kĩ thuật|p k t|pkt|ở đây|giùm anh|giúp anh|giúp tôi|giúp mình|giúp em|cho mình|cho anh|cho tôi|cho tui|làm ơn|phiền em|anh muốn|tôi muốn|mình muốn|nhé|nha|đi nào|đi|với ạ|ạ|hộ anh|bây giờ|một cái|cái|ngay|nhanh')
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
    if t in ('bài tiếp','bài sau','bài tiếp theo','tiếp theo','chuyển bài','chuyển bài hát','chuyển bài nhạc','chuyển bài tiếp','chuyển bài tiếp theo','chuyển bài mới','chuyển bài khác','chuyển qua bài khác','chuyển sang bài khác','chuyển sang bài tiếp theo','qua bài','qua bài khác','qua bài tiếp','qua bài tiếp theo','qua bài mới','đổi bài','đổi bài hát','đổi bài nhạc','đổi bài mới','đổi sang bài khác','đổi qua bài khác','bỏ qua bài này','bỏ qua bài','bài kế','bài kế tiếp','sang bài','sang bài khác','sang bài tiếp','sang bài mới','bài khác','bài hát khác','bài hát tiếp theo','bài hát sau','bài mới','bật bài khác','mở bài khác','bật bài tiếp','mở bài tiếp','next','next bài'):
        return [action(STEP,1)]
    if t in ('quay lại bài trước','quay lại bài','quay lại bài vừa rồi','bài trước','bài hát trước','lùi bài','lùi bài hát','lùi lại bài trước','về bài trước','bài vừa rồi','phát lại bài trước','nghe lại bài trước','mở lại bài trước','bật lại bài trước','trở lại bài trước'):
        return [action(STEP,0)]
    if t in ('tắt tiếng','tắt tiếng loa','tắt tiếng nhạc','im lặng','mute','cho loa im lặng'):return [action(MUTE,True)]
    if t in ('mở tiếng','bật tiếng','mở lại tiếng','bật lại tiếng','bỏ tắt tiếng','mở tiếng loa','bật tiếng loa'):return [action(MUTE,False)]
    if t in ('phát tiếp','chơi tiếp','tiếp tục phát','nghe tiếp','phát nhạc tiếp','bật lại nhạc','mở lại nhạc'):return [action(PLAY,True)]
    if t in ('tạm dừng','tạm dừng nhạc','tạm dừng bài hát','dừng nhạc','dừng bài hát','tắt nhạc','tắt bài hát','ngừng phát nhạc','ngừng nhạc','ngừng bài hát','tắt loa','dừng phát nhạc'):return [action(PLAY,False)]
    if t in ('nhạc','mở loa','bật loa','nghe nhạc','phát nhạc','bật nhạc','mở nhạc','bật nhạc lên','mở nhạc lên','cho nghe nhạc','bật nhạc trong trivum','phát bài hát','bật bài hát','nghe bài hát'):return [action(PLAY,True)]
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
    # Contextual relative adjustments for active light, whole room dimmers, or volume focus.
    if ctx in lights and C[ctx][0].startswith('0/3/'):
        if t in ('hơi chói','chói quá','sáng quá'):return [action(ctx,-15,'delta')]
        if t in ('hơi tối','tối quá'):return [action(ctx,15,'delta')]
    elif t in ('hơi chói','chói quá','sáng quá','hơi tối','tối quá'):
        delta=-15 if has(t,'chói|sáng') else 15
        return [action(n,delta,'delta') for n in lights if C[n][0].startswith('0/3/')]
    if ctx==VOL and t in ('hơi ồn','ồn quá','to quá'):
        return [action(VOL,-5,'delta')]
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
        require(not items and not music and (has(t,'đèn|chiếu sáng') or ((on or off) and not inc and not dec and val is None)))
        items=lights[:]
    if music:
        require(not items and not has(t,'đèn|màu'))
        items=[(LIST if has(t,'danh sách') else PLAY if has(t,'phát') else MUTE if has(t,'tắt tiếng') else VOL) if read else VOL]
    if not items and ctx and not has(t,'đèn|cả phòng') and (not (on or off) or t in ('bật','tắt','bật lại','tắt nó','bật nó')):
        items=[ctx]
    if not items and has(t,'đèn') and (on or off):items=lights[:]
    if not items and val is not None and 0<=val<=100 and has(t,'phần trăm') and not (on or off or inc or dec):
        items=[VOL]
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
    remain=replace(remain,'đèn|ánh sáng|chiếu sáng|âm lượng|nhạc|loa|volume|tiếng|chỉnh|đặt|để|đưa|cho|về|lên|xuống|ở|còn|mức|độ sáng|phần trăm|phần|trăm|đang|mấy|bao nhiêu|kiểm tra|trạng thái|danh sách phát|danh sách|phát|tăng|giảm|bật|mở|tắt|chút|nữa|thêm|này|nó|đó|chỗ|và|khu vực|khu|trong|phòng|lại|cả|tất cả|toàn bộ|hết|mọi|trừ|ra|trung tính|trắng|ấm|vàng|lạnh|nhiệt độ màu|màu|kelvin|chuyển|đổi|sang|hơn|nhỏ|lớn|bé|bớt|dịu|tối|sáng|quá|chói|to|hạ|mờ|vừa phải|tí|xíu|tẹo|một|nhỉ|của|giữ nguyên|thành|bằng|vẫn|chỉ|luôn')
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
        self.last_actions=None;self.last_until=0
        self.undo_stack=[]
    def _extend(self,t,now):
        if not self.last_actions or now>=self.last_until:return None
        if not (has(t,'thêm|cả') and has(t,'nữa|luôn') or t.endswith((' nữa',' luôn'))):return None
        if has(t,'bật|mở|tắt|giảm|tăng|chỉnh|chuyển|đổi|đừng|không|chưa|phút|giờ|nhạc|loa|âm lượng'):return None
        names=[aliases[a] for a in targets.findall(t)]
        if not names:return None
        names=list(dict.fromkeys(names))
        _,op,val=self.last_actions[0]
        if any(n not in lights for n in names):return None
        if op=='read':return [action(n,None,'read') for n in names]
        if op=='delta':
            if any(not C[n][0].startswith('0/3/') for n in names):return None
            return [action(n,val,'delta') for n in names]
        if type(val)==bool or val in (0,100):
            on=bool(val)
            return [action(n,(100 if on else 0) if C[n][0].startswith('0/3/') else on) for n in names]
        if any(not C[n][0].startswith('0/3/') for n in names):return None
        return [action(n,val) for n in names]
    def is_undo(self,raw):
        t=simplify(clean(raw))
        return t in ('quay lại như cũ','hoàn tác','trả lại như cũ','nhầm rồi trả lại','trả lại','quay lại trước đó','khôi phục lại','lùi lại')
    def pop_undo(self):
        return self.undo_stack.pop() if self.undo_stack else None
    def push_undo(self,actions):
        if not actions or all(op=='read' for _,op,_ in actions):return
        inv=[]
        for n,op,v in actions:
            if op=='delta' and isinstance(v,(int,float)):
                inv.append(action(n,-v,'delta'))
            elif n==STEP:
                inv.append(action(STEP,0 if v else 1))
            elif n in (PLAY,MUTE):
                inv.append(action(n,not v))
            elif n in lights:
                if type(v)==bool:inv.append(action(n,not v))
                elif v in (0,100):inv.append(action(n,0 if v else 100))
        if inv:
            self.undo_stack.append(inv)
            del self.undo_stack[:-5]
    def plan(self,raw,now=None):
        now=time.monotonic() if now is None else now
        raw=strip_change_prefix(raw)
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
        ext=self._extend(t,now)
        if ext:return ext
        previous=self.ctx if now<self.until else None
        self.ctx=None
        require('?' not in raw or has(t,'bao nhiêu|đang|trạng thái|kiểm tra'))
        require(not has(t,'đừng|chớ|khỏi|hủy|huỷ|khoan|nếu|không phải|chưa cần|không cần|không muốn|đừng có|không bật|không tắt|đừng mở|không mở|không được|không phát|đã bảo|phút|giây|hẹn|mai'))
        t=replace(t,'nhưng trừ|ngoại trừ|nhưng chừa lại|nhưng giữ lại|chừa lại|ngoại trừ mỗi|trừ mỗi',' trừ ')
        parts=re.split(r' (?:rồi |sau đó |đồng thời |và )(?=(?:bật|mở|tắt|giảm|tăng|chỉnh|phát|chuyển|đặt|hạ|cho|dừng|đổi|nghe|giữ|âm lượng|nhạc)\b)',t)
        require(len(parts)<=4)
        try:
            result=[]
            for part in parts:
                part=part.strip()
                if not part and parts[-1]==part:continue
                actions=parse(part,previous)
                result+=actions
                previous=focus(actions)
            require(result and len(set(C[n][0] if n in C else n for n,_,_ in result))==len(result),'Hai yêu cầu trùng đối tượng')
            return result
        except Reject:
            # If a conversational lead-in precedes an explicit command verb, parse the trailing command.
            m=re.search(r'\b(?:bật|mở|tắt|chỉnh|giảm|tăng|chuyển|đổi|phát|dừng|kiểm tra|check)\b',t)
            if m and m.start()>0 and not has(t,'không|chưa|chỉ|bị|giờ|nên|tại sao|sao|định|đâu|ai|vừa|hay|hoặc|bao giờ|xong chưa|phòng khách|phòng ngủ|bếp|ban công|hành lang|tầng|quạt|rèm|điều hòa'):
                tail=t[m.start():].strip()
                actions=parse(tail,previous)
                if actions:return actions
            raise
    def accepted(self,actions,now=None):
        now=time.monotonic() if now is None else now
        self.ctx=focus(actions);self.until=now+120
        if actions and not any(n=='Họp' or n in scenes for n,_,_ in actions):
            self.last_actions=list(actions);self.last_until=now+120

def focus(a):
    if len(a)!=1:return VOL if a and a[-1][0]==PLAY else None
    n=a[0][0]
    if n in (PLAY,STEP,SP,MUTE,LIST,VOL):return VOL
    return n if n in lights or n in colors.values() else None
