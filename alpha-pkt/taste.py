"""Local contextual bandit. Actions are playlist IDs only. No audio or transcripts."""
import json,logging,random,threading,time,os,re
from pathlib import Path
from language import LIST,PLAY,VOL,MUTE,STEP,action,clean,has,Reject,playlists
from datetime import datetime,timedelta,timezone
TZ=timezone(timedelta(hours=7))
ids=tuple(range(1,11))
pool={'work':(1,4,7),'relax':(1,2,4),'energy':(3,5,9),'party':(5,3,10),'guest':(1,7,4),'holiday':(6,8),'any':ids,'favorite':ids,'random':ids}
cues={'work':'tập trung|làm việc|làm bài|đọc sách|học bài','relax':'nhẹ nhàng|chill|chiu|thư giãn|êm dịu|nhẹ|dịu|nghỉ ngơi|du dương|êm êm|dễ chịu|êm tai','energy':'tỉnh ngủ|tỉnh táo|năng lượng|tỉnh người|đỡ buồn ngủ|đỡ buồn|tập thể dục','party':'quẩy|sôi động|tưng bừng|vui vẻ|náo nhiệt|tiệc|vui lên','guest':'tiếp khách|đón khách|có khách|khách đến','holiday':'lễ hội','favorite':'anh thích|anh hay nghe|anh thường nghe|gu của anh|gu anh|yêu thích|quen thuộc','random':'ngẫu nhiên|gì cũng được|bất kỳ|bất kì|bất ngờ'}
def local(now):return datetime.fromtimestamp(now,TZ)
def period(now):
    h=local(now).hour
    return 'morning' if 5<=h<11 else 'noon' if 11<=h<14 else 'afternoon' if 14<=h<18 else 'evening' if 18<=h<23 else 'night'
def parse_music(raw):
    t=clean(raw)
    t=re.sub(r'^(?:(?:em ơi|an pha ơi|alpha ơi|em|làm ơn) )+','',t)
    t=re.sub(r'(?: (?:đi|cho anh|giúp anh|nhé|nha|em|với|ạ|hộ anh|thôi|đi nào))+$','',t)
    if t in ('anh thích bài này','bài này anh thích','nhạc này hay đấy','nhạc này hợp gu anh','gu này anh thích','anh thích nhạc này','anh thích gu này','anh thích thể loại này','đúng gu anh','bài này hay đấy','anh thích danh sách này'):return 'like'
    if t in ('anh không thích bài này','bài này anh không thích','anh không thích nhạc này','anh không thích gu này','anh không thích thể loại này','không hợp gu anh','nhạc này anh không thích'):return 'dislike'
    if t in ('anh hay nghe nhạc gì','anh thích nghe nhạc gì','gu nhạc của anh là gì','anh hay nghe thể loại gì','anh hay nghe nhạc nào','anh hay nghe gì','anh thích nhạc gì','em nhớ gu nhạc của anh không'):return 'taste'
    if t in ('anh hay nghe âm lượng bao nhiêu','anh thường nghe âm lượng bao nhiêu','âm lượng anh hay dùng là bao nhiêu'):return 'volume'
    if t in ('tạm dừng học gu nhạc','ngừng học gu nhạc'):return 'disable'
    if t in ('tiếp tục học gu nhạc','học gu nhạc trở lại'):return 'enable'
    if t in ('cho tí không khí lễ hội','cho anh tí không khí lễ hội'):return 'holiday'
    if '?' in raw or re.search(r'[\d%,;]',raw) or has(t,'đừng|không|chưa|khỏi|hủy|huỷ|nếu|khi|sau|trước|hẹn|phút|giây|và|rồi|nhưng|hoặc|trừ|tắt|dừng|ngừng|đèn|tăng|giảm|âm lượng|loa|bài hát|spotify|giữ|nhắc|tại sao|đã|định|chẳng|chớ|khoan|nên|bảo|hỏi|muốn biết|ai|chả|mai|giờ nữa|đừng có'):return None
    if t in ('đổi gu','đổi gu nhạc','đổi thể loại','chuyển gu','chuyển thể loại','đổi sang thể loại khác','bật thể loại khác','chọn thể loại khác','đổi nhạc','đổi kiểu nhạc','đổi sang nhạc khác','bật nhạc khác','chọn nhạc khác','cho anh nghe nhạc khác','nhạc khác'):return 'change'
    if t in ('hôm nay nghe gì khác hôm qua','hôm nay nghe nhạc khác hôm qua','bật nhạc khác hôm qua'):return 'yesterday'
    if t in ('phát tiếp','nghe tiếp','bật lại nhạc','phát nhạc tiếp','tiếp tục phát','cho nhạc chạy tiếp'):return 'resume'
    if t in ('bật nhạc','mở nhạc','phát nhạc','cho anh nghe nhạc','cho anh nghe chút nhạc','chọn nhạc','bật nhạc lên','mở nhạc lên','cho tí âm nhạc nghe chơi','bật nhạc phòng kỹ thuật','bật nhạc trong trivum','bật nhạc gì đấy','mở nhạc gì đấy','phòng hôm nay im ắng quá bật nhạc','bật nhạc gì đó','mở nhạc gì đó','tự chọn nhạc','bật nhạc theo gu','bật nhạc theo thói quen','mở nhạc cho anh nghe','bật nhạc cho anh nghe'):return 'any'
    if len(t.split())>18 or not has(t,'nhạc|âm nhạc') or not has(t,'bật|mở|nghe|phát|cho|chọn|lấy'):return None
    if has(t,'|'.join(playlists)):return None
    contexts=[k for k,v in cues.items() if has(t,v)]
    if len(contexts)!=1:return None
    ctx=contexts[0]
    rest=re.sub(r'\b(?:'+cues[ctx]+r')\b',' ',t)
    if re.sub(r'\b(?:bật|mở|cho|anh|tôi|mình|em|chọn|nghe|muốn|cần|phát|nhạc|âm|để|gì|đấy|đó|chút|xíu|tí|một|ít|loại|theo|với|đang|giúp|giùm|thật|nào|hơi|có|không khí|chuẩn bị|sắp|thêm|lên|đi|nào|thử|kiểu|dòng|tâm trạng|hợp|phù hợp)\b',' ',rest).strip():return None
    return ctx

def read_status(submit):
    a=[action(k,None,'read') for k in (LIST,PLAY,MUTE,VOL,'Họp')]
    r=dict(submit(a,False))
    p=r.get(LIST)
    if type(p) not in (int,float) or p not in ids or type(r.get(PLAY))!=bool:raise Reject('Chưa rõ trạng thái nhạc')
    return int(p),r[PLAY],r.get(MUTE),r.get(VOL),r.get("Họp")

class Learner:
 def __init__(self,path,clock=time.time,rng=random):
    self.path=Path(path)
    self.clock,self.rng=clock,rng
    self.lock=threading.RLock()
    try:self.s=json.loads(self.path.read_text()) if self.path.exists() else {}
    except (OSError,ValueError):
        logging.error('Music profile unavailable')
        self.s={'paused':True}
    self.current=None
    self.pending=None
    self.lastvote=None
 def save(self):
    tmp=self.path.with_suffix('.tmp')
    with tmp.open('w') as f:
        json.dump(self.s,f,separators=(',',':'))
        f.flush();os.fsync(f.fileno())
    os.replace(tmp,self.path)
 def keys(self,t,ctx):
    return ['all','time:'+period(t)]+(['mood:'+ctx] if ctx in cues and ctx not in ('random','favorite') else [])
 def stats(self,key,p,t):
    a,b,stamp=self.s.get('scores',{}).get(key,{}).get(str(p),(0,0,t))
    factor=.5**(max(0,t-stamp)/(45*86400))
    return a*factor,b*factor
 def reward(self,p,v,t,ctx):
    for k in self.keys(t,ctx):
        a,b=self.stats(k,p,t)
        self.s.setdefault('scores',{}).setdefault(k,{})[str(p)]=[a+max(0,v),b+max(0,-v),t]
 def score(self,p,t,ctx):
    total=0
    for k in self.keys(t,ctx):
        a,b=self.stats(k,p,t)
        total+=(1.5 if k.startswith('mood:') else 1.3 if k.startswith('time:') else 1)*(a-b)/(2+a+b)
    return total
 def pick(self,ctx,playing=None,scene=None):
    with self.lock:
        t=self.clock()
        if ctx=='change':opts=list(ids)
        else:opts=list(pool.get(ctx,ids))
        if ctx=='yesterday':
            yesterday=(local(t).date()-timedelta(days=1)).isoformat()
            used=self.s.get('days',{}).get(yesterday,[])
            opts=[p for p in opts if p not in used] or opts
        if ctx!='favorite' and playing in opts and len(opts)>1:opts.remove(playing)
        if ctx not in ('favorite','change') and len(opts)>1 and self.s.get('last') in opts:opts.remove(self.s['last'])
        if ctx=='random':return self.rng.choice(opts)
        if ctx in ('any','change','yesterday') and not any(self.score(p,t,ctx)>0 for p in opts):
            opts=[p for p in opts if p not in (6,8)] or opts
        if ctx!='favorite' and self.rng.random()<.08:return self.rng.choice(opts)
        preferred={'morning':[2,9,10],'noon':[1,4],'afternoon':[7,2,9],'evening':[2,9,10],'night':[1,4]}[period(t)]
        scene_order={1:pool['party'],2:pool['guest'],3:pool['relax'],4:pool['work'],5:pool['relax']}.get(scene,())
        return max(opts,key=lambda p:self.score(p,t,ctx)+(.06 if p in preferred else 0)+(.12 if ctx=='any' and p in scene_order else 0))
 def observe(self,state):
    p,on,mute,vol=state[:4]
    with self.lock:
        t=self.clock()
        if self.s.get('paused') or not on or mute is not False or type(vol) not in (int,float) or not 0<vol<=100:
            self.current=None
            return
        if self.pending and t-self.pending[1]<15 and p!=self.pending[0]:return
        if not self.current or self.current['id']!=p or t-self.current['seen']>200 or (self.pending and self.pending[0]==p):
            pending=self.pending if self.pending and p==self.pending[0] and t-self.pending[1]<180 else None
            self.pending=None
            ctx=pending[2] if pending else 'any'
            self.current=dict(id=p,start=t,seen=t,ctx=ctx,long=False)
            self.lastvote=None
            self.s['last']=p
            days=self.s.setdefault('days',{})
            today=local(t).date().isoformat()
            if p not in days.setdefault(today,[]):days[today].append(p)
            for day in sorted(days)[:-2]:del days[day]
            if pending and ctx=='manual':self.reward(p,1,t,ctx)
            self.save()
        c=self.current
        c['seen']=t
        if not c['long'] and t-c['start']>=600:
            c['long']=True
            self.reward(p,.35,c['start'],c['ctx'])
            bins=self.s.setdefault('volume',{}).setdefault(period(t),[])
            bins.append(round(vol));del bins[:-30]
            self.save()
 def vote(self,state,kind):
    with self.lock:
        if self.s.get('paused'):return ['mu_disabled']
        p,on,mute,vol=state[:4]
        if not on or mute is not False or not vol:return ['mu_none']
        self.observe(state)
        if not self.current or self.current['id']!=p:return ['mu_none']
        c=self.current
        weight={'like':3,'dislike':-3,'change':-1,'skip':-.15}[kind]
        if kind=='skip' and (self.clock()-c['start']>120 or self.lastvote):return
        if kind=='skip' and not (0<=self.clock()-c['start']<=120 and c['seen']>c['start']):return
        if self.lastvote!=kind:
            if self.lastvote in ('like','dislike') and kind in ('skip','change'):return
            self.reward(p,weight,c['start'],c['ctx'])
            self.lastvote=kind
            self.save()
        return ['mu_good' if weight>0 else 'mu_bad']
 def info(self,kind):
    with self.lock:
        if kind in ('disable','enable'):
            self.s['paused']=kind=='disable'
            self.pending=self.current=None
            self.save()
            return ['mu_pause' if kind=='disable' else 'mu_resume']
        t=self.clock()
        if kind=='volume':
            arr=sorted(self.s.get('volume',{}).get(period(t),[]))
            return ['mu_volume','n'+str(arr[len(arr)//2]),'percent'] if arr else ['mu_new']
        best=max(ids,key=lambda p:self.score(p,t,'any'))
        return ['mu_fav','p'+str(best)] if self.score(best,t,'any')>0 else ['mu_new']

 def sent(self,a,ctx,previous):
    with self.lock:
        if self.s.get('paused'):return
        choice=next((v for n,o,v in a if n==LIST and o=='set'),None)
        if choice in ids:
            if ctx=='change' and previous:self.vote(previous,'change')
            self.pending=(choice,self.clock(),ctx or 'manual')
            self.current=None
            self.lastvote=None
        elif any(n==STEP and v==1 for n,o,v in a) and previous:self.vote(previous,'skip')
        elif (PLAY,'set',False) in a:self.current=None
 def start(self,submit,live):
    def monitor():
        while True:
            time.sleep(90)
            try:
                if not self.s.get('paused') and live():
                    self.observe(read_status(submit))
            except Exception as exc:
                logging.info('Music sample skipped %s',type(exc).__name__)
    threading.Thread(target=monitor,daemon=True,name='playlist-feedback').start()

def resolve(brain,t,submit,preview,model):
    ctx=parse_music(t)
    if ctx is None and has(clean(t),'gu nhạc|thích nghe|hay nghe|thường nghe|thích nhạc') and has(clean(t),'gì|nào') and not has(clean(t),'bật|mở|phát|đừng|không'):ctx='taste'
    if ctx is None and model is not None:ctx=semantic_mood(t,model)
    if ctx is None:return None,None,None,None
    if ctx in ('disable','enable','volume','taste'):
        return None,ctx,None,(['preview'] if preview else brain.info(ctx))
    if ctx=='resume':return [action(PLAY,True)],ctx,None,None
    if preview and ctx in ('like','dislike'):return None,ctx,None,['preview']
    if ctx in ('like','dislike','change'):
        try:state=read_status(submit) if not preview else None
        except Exception:return None,ctx,None,['mu_none']
        if ctx in ('like','dislike'):
            return None,ctx,state,brain.vote(state,ctx)
        choice=brain.pick(ctx,state[0] if state and (state[1] or ctx=='change') else None,state[4] if state else None)
        return [action(LIST,choice),action(PLAY,True)],ctx,state,None
    cur_id=brain.current['id'] if brain.current else brain.s.get('last')
    choice=brain.pick(ctx,cur_id if brain.current else None,None)
    return [action(LIST,choice),action(PLAY,True)],ctx,(cur_id,True,False,25,None) if cur_id else None,None

def semantic_mood(raw,model):
    t=clean(raw)
    if re.search(r'[?%;,0-9]',raw) or len(t.split())>16:return
    if not re.match(r'^(?:(?:em|an pha ơi|em ơi|anh muốn) )?(?:bật|mở|chọn|phát|cho anh nghe) (?:cho anh |chút |tí |một chút )?nhạc ',t):return
    if has(t,'|'.join(playlists)+'|đừng|không|khỏi|hủy|lại|trừ|ngoài|cấm|nếu|sau|giờ|phút|ngày|mai|lúc|khi|hẹn|rồi|và|nhưng|hay là|hoặc|đèn|chưa|ngừng|dừng|tắt|loa|âm lượng|tăng|giảm|bài|ca sĩ|spotify|giữ|bằng|tên|nào|gì|sao|nên|vừa|đang phát|nhỏ|to|bé|lớn'):return
    if not has(t,'để|giúp|cho|kiểu|nghe|cảm giác|hợp|dành'):return
    if not hasattr(model,'mood_bank'):
        examples={'work':'nhạc để tập trung xử lý công việc','relax':'nhạc cho đầu óc thoải mái dễ chịu','party':'nhạc vui nhộn cho buổi tiệc','guest':'nhạc để tiếp đón khách đến chơi','energy':'nhạc tiếp thêm năng lượng xua tan cơn buồn ngủ','none':'nghe nhạc của ca sĩ yêu thích'}
        model.mood_bank={k:model.embed(v) for k,v in examples.items()}
    v=model.embed(t)
    (a,k),(b,_)=sorted(((float(x@v),k) for k,x in model.mood_bank.items()),reverse=True)[:2]
    if k!='none' and a>=.91 and a-b>=.023:return k
