"""Lightweight event logger. Free-form LLM chat disabled by default for instant response."""
from pathlib import Path
import time,json,threading,logging
from language import clean,has
import speaker

home=Path('/opt/alpha-chat-local')
chat_log=Path('/var/lib/alpha-pkt/chat.log')

def record_event(kind,text,extra=''):
    try:
        line=json.dumps({'ts':round(time.time(),2),'kind':kind,'text':text,'extra':extra},ensure_ascii=False)
        with chat_log.open('a',encoding='utf8') as f:
            f.write(line+'\n')
    except Exception:
        pass

def generate(history,text):
    raise RuntimeError('disabled for low-latency mode')

def synth(text):
    return b''

def play(pcm):
    return

class Talk:
 def __init__(self,gen=None,tts=None,out=None,enabled=False):
    self.history=[];self.until=0;self.serial=0
    self.lock=threading.RLock()
    self._gen=gen;self._tts=tts;self._out=out
    self.enabled=enabled
 def available(self):
    return bool(self.enabled and self._gen is not None)
 def clear(self):
    with self.lock:
        self.history=[];self.until=0;self.serial+=1
 def cancel(self):
    with self.lock:
        self.serial+=1
 def expire(self):
    return
 def note_action(self,user_text,summary):
    return
 def can_chat(self,raw):
    return False
 def ask(self,raw):
    return False
