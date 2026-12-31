"""Time-of-day room habit learner (scenes & lights) for TechnicalOffice 608."""
import json, os, threading, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from language import C, scenes, lights, action, clean, has

TZ=timezone(timedelta(hours=7))

def period(now):
    h=datetime.fromtimestamp(now,TZ).hour
    return 'morning' if 5<=h<11 else 'noon' if 11<=h<14 else 'afternoon' if 14<=h<18 else 'evening' if 18<=h<23 else 'night'

_DEFAULTS={'morning':'Làm việc','noon':'Nghỉ trưa','afternoon':'Làm việc','evening':'Thư giãn','night':'Thư giãn'}

class HabitLearner:
    def __init__(self,path,clock=time.time):
        self.path=Path(path)
        self.clock=clock
        self.lock=threading.RLock()
        try:self.s=json.loads(self.path.read_text(encoding='utf8')) if self.path.exists() else {}
        except Exception:self.s={}

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            tmp=self.path.with_suffix('.tmp')
            with tmp.open('w',encoding='utf8') as f:
                json.dump(self.s,f,separators=(',',':'),ensure_ascii=False)
                f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.path)
        except Exception:
            pass

    def record(self,actions):
        if not actions:return
        with self.lock:
            t=self.clock()
            p=period(t)
            sc=next((n for n,op,_ in actions if op=='set' and n in scenes and n!='Tắt phòng'),None)
            changed=False
            if sc:
                bucket=self.s.setdefault('scenes',{}).setdefault(p,{})
                old,stamp=bucket.get(sc,(0.0,t))
                decayed=old*(0.5**(max(0.0,t-stamp)/(30*86400)))
                bucket[sc]=[round(decayed+1.0,3),round(t,1)]
                changed=True
            light_on=[n for n,op,v in actions if op=='set' and n in lights and (v is True or (isinstance(v,(int,float)) and v>0))]
            if 1<=len(light_on)<=4:
                lb=self.s.setdefault('lights',{}).setdefault(p,{})
                for n in light_on:
                    old,stamp=lb.get(n,(0.0,t))
                    decayed=old*(0.5**(max(0.0,t-stamp)/(30*86400)))
                    lb[n]=[round(decayed+1.0,3),round(t,1)]
                changed=True
            if changed:self._save()

    def preferred_scene(self):
        with self.lock:
            t=self.clock()
            p=period(t)
            bucket=self.s.get('scenes',{}).get(p,{})
            if not bucket:
                return _DEFAULTS[p]
            best=max(bucket,key=lambda k:bucket[k][0]*(0.5**(max(0.0,t-bucket[k][1])/(30*86400))))
            return best if best in scenes else _DEFAULTS[p]

    def plan_habit(self):
        sc=self.preferred_scene()
        return [action(sc,int(C[sc][2]))]

def match_habit(raw):
    t=clean(raw)
    if t in ('như mọi hôm','chỉnh phòng như mọi hôm','bật như mọi hôm','mặc định giờ này','chuẩn bị phòng đi','chỉnh như thói quen','bật theo thói quen','như bình thường đi'):
        return True
    if has(t,'mọi hôm|thói quen|bình thường') and has(t,'chỉnh|bật|chuẩn bị|phòng') and not has(t,'đừng|không|nhạc|spotify|hẹn'):
        return True
    return False
