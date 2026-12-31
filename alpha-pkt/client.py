import logging,socket,time,json,os
import hashlib,hmac
from language import *
import speaker
D=Dialogue()
ai=None
def load_ai():
    global ai
    try:
        from semantic import Model
        ai=Model()
        logging.info('E5 ready')
    except Exception as exc:
        logging.warning('E5 unavailable %s',type(exc).__name__)

def plan(text):
    try:
        return D.plan(text)
    except Reject:
        if ai is None:raise
        from semantic import infer
        a=infer(ai,text)
        logging.info('E5 accepted %s',[n for n,_,_ in a])
        return a

last=None
lasttime=0
def direct(a,preview):
    require(all(n!=SP for n,_,_ in a),'Spotify tạm khóa')
    key=Path('/etc/alpha-pkt/session').read_bytes()
    wire=[['step' if n==STEP else C[n][0],op,v] for n,op,v in a]
    b=json.dumps({'a':wire,'preview':preview},separators=(',',':')).encode()
    s=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    with s:
        s.settimeout(1.6)
        if Path('/sys/class/net/wlan0/operstate').read_text().strip()=='up':
            s.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,b'wlan0\0')
        s.connect(('192.0.2.253',47963))
        f=s.makefile('rb')
        nonce=f.readline(70).strip()
        require(len(nonce)==64)
        def mac(d):return hmac.new(key,d,'sha256').hexdigest().encode()
        s.settimeout(6)
        s.sendall(('%04d'%len(b)).encode()+mac(b'in:'+nonce+b)+b)
        raw=f.readline(7000).strip()
        require(hmac.compare_digest(raw[:64],mac(b'out:'+nonce+raw[64:])))
        res=json.loads(raw[64:])
        require(res.get('ok') and len(res['result'])==len(a),'LM chưa xác nhận')
        return [(n,entry[2] if len(entry)>2 else None) for (n,_,_),entry in zip(a,res['result'])]

def submit(a,preview):
    if Path('/etc/alpha-pkt/direct').is_file():
        return direct(a,preview)
    secret=Path('/etc/alpha-pkt/session').read_text().strip()
    q={'token':secret,'a':a,'sent':time.time(),'preview':preview}
    with socket.create_connection(('192.0.2.253',47961),timeout=1.5) as s:
        s.settimeout(10)
        s.sendall(json.dumps(q).encode()+b'\n')
        result=json.loads(s.makefile('rb').readline(12000))
        if not result.get('ok'):raise Reject(result.get('reply','Không có xác nhận'))
        return result['reply']

def handle(engine,samples,ready_at,password):
    global last,lasttime
    try:
        if time.monotonic()-ready_at>3:return
        t=engine.decode(samples)
        if not t or time.monotonic()-ready_at>5:return
        a=plan(t)
        if time.monotonic()-ready_at>5:return
        if a==last and time.monotonic()-lasttime<2:return
        preview=Path('/etc/alpha-pkt/mode').read_text().strip()!='live'
        logging.info('PKT %s ms %s',round(1000*(time.monotonic()-ready_at)),[v[0] for v in a])
        reply=submit(a,preview)
        last=a;lasttime=time.monotonic()
        logging.info('PKT OK %s',reply)
        try:
            speaker.say(speaker.feedback(a,reply,preview))
        except Exception as e:
            logging.warning('JACK format %s',type(e).__name__)
        D.accepted(a)
    except Reject as err:
        logging.info('SKIP %s',err)
        if str(err)=='Spotify tạm khóa':speaker.say(['blocked'])
        elif str(err)=='LM chưa xác nhận':speaker.say(['failure'])
    except Exception as err:
        logging.warning('Bỏ lệnh, không phát lại. %s',type(err).__name__)
        speaker.say(['failure'])
