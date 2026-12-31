"""Analog feedback for the AC200-equipped Orange Pi 3 LTS."""
import threading,time,subprocess as sp,logging
from pathlib import Path
from language import C,lights,scenes,colors,PLAY,MUTE,STEP,VOL,LIST,SP
bank=Path('/opt/alpha-pkt/speech')
level=Path('/etc/alpha-pkt/jack-level')
speaking=threading.Event()
ignore_until=0.0

def gain_level():
    try:
        return max(0,min(100,int(level.read_text().strip())))/100
    except Exception:
        return 0.0

def enabled():
    return gain_level()>0

def pct(value,volume=False):
    if type(value) not in (float,int) or not 0<=value<=100:return ['unknown']
    v=round(value)
    if volume and v%5==0:return ['v'+str(v)]
    return (['volume'] if volume else [])+['n'+str(v),'percent']

def feedback(actions,response,preview=False):
    if preview:return ['preview']
    if not isinstance(response,list) or len(response)!=len(actions):return ['unknown']
    read=all(op=='read' for _,op,_ in actions)
    if not read and any(op=='read' for _,op,_ in actions):return ['noted']
    values=dict(response)
    if read and len(response)>1:
        active=[k for k,v in response if k in lights and v]
        if any(v is None for _,v in response):return ['unknown']
        if len(response)>=len(lights):
            if len(active)<=3 and active:
                return ['l'+str(len(active))]+['name'+str(lights.index(k)) for k in active]
            return ['l'+str(len(active))]+(pct(values[VOL],True) if VOL in values else [])
        if len(response)<=3 and all(n in lights for n,_ in response):
            return [k for n,v in response for k in ('name'+str(lights.index(n)), 'on' if v else 'off')]
        return ['l'+str(len(active))] if active else ['off']
    if not read and all(n in lights for n,_ in response):
        if all(v==0 for _,v in response):return ['lights_off']
        if all(v is True or v==100 for _,v in response):return ['lights_on']
        if len(response)==1:return ['set_light']+pct(response[0][1])
        return ['noted']
    if not read and LIST in values and set(values)<=set((PLAY,LIST,VOL)):
        return ['choose','p'+str(values[LIST])]+(['set_volume']+pct(values[VOL]) if VOL in values else [])
    if len(response)!=1:return ['noted']
    n,v=response[0]
    if v is None:return ['unknown']
    if n==VOL:return pct(v,True) if read else ['set_volume']+pct(v)
    if n in lights:
        if type(v)==bool:return ['on' if v else 'off']
        return ['light_level']+pct(v)
    if n in colors.values():return ['unknown'] if read else ['color']
    if n in scenes:return (['current'] if read else ['scene'])+['s'+str(v)] if v in range(6) else ['unknown']
    if n==PLAY:return [('playing' if v else 'paused') if read else ('play' if v else 'pause')]
    if n==MUTE:return [('muted' if v else 'audible') if read else ('mute' if v else 'unmute')]
    if n==LIST:return ['playlist','p'+str(v)] if v in range(1,11) else ['unknown']
    if n==STEP:return ['next' if v else 'prev']
    return ['unknown']

def render(keys,gain):
    import numpy as np
    chunks=[np.zeros(8500)]
    for k in keys:
        if not k.isascii() or not k.replace('_','').isalnum():raise ValueError('invalid clip')
        x=np.fromfile(bank/(k+'.pcm'),dtype='<i2')
        if len(x)<100:raise ValueError('empty audio')
        chunks.extend([np.interp(np.arange(0,len(x),22050/48000),np.arange(len(x)),x),np.zeros(3400)])
    chunks.append(np.zeros(5400))
    return np.repeat(np.clip(np.concatenate(chunks)*gain,-32767,32767),2).astype('<i2').tobytes()

def say(keys):
    global ignore_until
    try:
        gain=gain_level()
        if not gain:return False
        pcm=render(keys,gain)
        speaking.set()
        try:
            sp.run(['/usr/bin/aplay','-q','-D','hw:ac200audio,0','-t','raw','-c','2','-f','S16_LE','-r','48000'],
                   input=pcm,timeout=12,check=True)
            logging.info('JACK OK %s %.2fs',','.join(keys),len(pcm)/192000)
        finally:
            ignore_until=time.monotonic()+.38
            speaking.clear()
    except Exception as e:
        logging.warning('JACK ERROR %s',str(e)[:120])
        return False
    return True
