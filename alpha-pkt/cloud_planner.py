"""Strictly gated Cloud LLM fallback (#3B) for complex multi-step requests only.
Simple commands NEVER reach this module. Dormant unless /etc/alpha-pkt/cloud.json has api_key.
"""
import json, re, time, urllib.request, logging
from pathlib import Path
from language import C, clean, has, normalize_asr, action, lights, scenes, colors, PLAY, VOL, MUTE, LIST, STEP

CFG_PATH=Path('/etc/alpha-pkt/cloud.json')

_ALLOWED_HINT=(
    'Controls: '
    +'scenes('+','.join(scenes)+'), '
    +'lights('+','.join(lights)+'), '
    +'colors('+','.join(colors.values())+'), '
    +'audio('+','.join([PLAY,VOL,MUTE,LIST,STEP])+'). '
    +'Scene values: Làm việc=4,Tưng bừng=1,Thư giãn=3,Họp=2,Nghỉ trưa=5,Tắt phòng=0. '
    +'Playlists(1..10): 1=Jazz,2=Pop,3=Rock,4=Country,5=Hiphop,6=Holiday,7=Alpha,8=Tết,9=USUK,10=Nhạc trẻ. '
    +'Return JSON ONLY: {"actions":[[target,op,val],...]} where op is "set" or "delta". Empty [] if unsafe/unclear.'
)

def load_cfg(path=CFG_PATH):
    try:
        if not path.is_file():return None
        d=json.loads(path.read_text(encoding='utf8'))
        if not d.get('enabled') or not d.get('api_key'):return None
        return d
    except Exception:
        return None

def eligible(raw,cfg=None):
    if cfg is None:cfg=load_cfg()
    if not cfg:return False
    t=normalize_asr(clean(raw))
    if len(t.split())<5 or len(t)>240:return False
    if has(t,'mật khẩu|otp|mã xác minh|token|hẹn|phút|giờ|giây|mai|spotify'):return False
    if has(t,'đừng|chớ|khỏi|hủy|huỷ|khoan|không bật|không tắt|không mở|không phát|chưa cần|không cần'):return False
    # Only escalate when utterance genuinely looks like a room/device control request.
    return has(t,'đèn|ánh sáng|sáng|tối|chói|nhạc|loa|âm lượng|phòng|bàn|khách|họp|nghỉ|làm việc|thư giãn|chỉnh|chuẩn bị|tắt|bật|mở|màu|ấm|lạnh')

def validate_actions(raw_actions):
    if not isinstance(raw_actions,list) or not (1<=len(raw_actions)<=16):
        return []
    out=[]
    seen=set()
    for item in raw_actions:
        if not isinstance(item,(list,tuple)) or len(item)!=3:return []
        n,op,v=item
        if n not in C or op not in ('set','delta'):return []
        if n in seen:return []
        seen.add(n)
        addr=C[n][0]
        if op=='delta':
            if not isinstance(v,(int,float)) or isinstance(v,bool):return []
            v=int(round(v))
            if n==VOL and abs(v)<=50:out.append(action(n,v,'delta'))
            elif n in lights and addr.startswith('0/3/') and abs(v)<=100:out.append(action(n,v,'delta'))
            elif n in colors.values() and abs(v)<=3000:out.append(action(n,v,'delta'))
            else:return []
        else:
            if n in scenes:
                if type(v)!=int or v!=int(C[n][2]):return []
            elif n in lights:
                if addr.startswith('0/3/'):
                    if type(v)==bool:v=100 if v else 0
                    if type(v)!=int or not (0<=v<=100):return []
                else:
                    if type(v)!=bool:return []
            elif n in colors.values():
                if type(v)!=int or not (2700<=v<=6500):return []
            elif n==VOL:
                if type(v)!=int or not (0<=v<=100):return []
            elif n in (PLAY,MUTE):
                if type(v)!=bool:return []
            elif n==LIST:
                if type(v)!=int or not (1<=v<=10):return []
            elif n==STEP:
                if type(v)!=int or v not in (0,1):return []
            else:
                return []
            out.append(action(n,v,'set'))
    return out

def _call_api(raw,cfg):
    provider=(cfg.get('provider') or 'gemini').lower()
    timeout=float(cfg.get('timeout_sec') or 2.5)
    prompt=_ALLOWED_HINT+'\nUser: '+raw
    if provider=='gemini':
        model=cfg.get('model') or 'gemini-2.5-flash-lite'
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={cfg['api_key']}"
        body=json.dumps({
            'contents':[{'parts':[{'text':prompt}]}],
            'generationConfig':{'temperature':0.1,'maxOutputTokens':220,'responseMimeType':'application/json'}
        }).encode('utf8')
        req=urllib.request.Request(url,data=body,headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=timeout) as resp:
            data=json.loads(resp.read().decode('utf8'))
        txt=data['candidates'][0]['content']['parts'][0]['text']
    else:
        base=(cfg.get('base_url') or 'https://api.openai.com/v1').rstrip('/')
        model=cfg.get('model') or 'gpt-4.1-mini'
        body=json.dumps({
            'model':model,
            'temperature':0.1,
            'max_tokens':220,
            'response_format':{'type':'json_object'},
            'messages':[{'role':'system','content':_ALLOWED_HINT},{'role':'user','content':raw}]
        }).encode('utf8')
        req=urllib.request.Request(base+'/chat/completions',data=body,headers={
            'Content-Type':'application/json',
            'Authorization':'Bearer '+cfg['api_key']
        })
        with urllib.request.urlopen(req,timeout=timeout) as resp:
            data=json.loads(resp.read().decode('utf8'))
        txt=data['choices'][0]['message']['content']
    m=re.search(r'\{.*\}',txt,re.S)
    parsed=json.loads(m.group(0) if m else txt)
    return validate_actions(parsed.get('actions',[]))

def plan_cloud(raw,cfg=None,caller=_call_api):
    if cfg is None:cfg=load_cfg()
    if not eligible(raw,cfg):return []
    t0=time.monotonic()
    try:
        acts=caller(raw,cfg)
        logging.info('CLOUD %dms %s',round(1000*(time.monotonic()-t0)),[a[0] for a in acts])
        return acts
    except Exception as exc:
        logging.warning('CLOUD skip %s',type(exc).__name__)
        return []
