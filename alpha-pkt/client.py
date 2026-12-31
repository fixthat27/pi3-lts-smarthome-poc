import logging,socket,time,json,os,threading
import hashlib,hmac
from language import *
import speaker,taste,music_chat,talk,habit,cloud_planner
try:
    import personal
except ImportError:
    personal=None
conversation=talk.Talk(enabled=False)
chat=music_chat.Chat()
music=taste.Learner('/var/lib/alpha-pkt/taste.json')
habits=habit.HabitLearner('/var/lib/alpha-pkt/habits.json')
def live():
    return Path('/etc/alpha-pkt/mode').read_text().strip()=='live'
D=Dialogue()
ai=None
async_dispatch=False
_send_lock=threading.Lock()
_send_cond=threading.Condition(_send_lock)
_pending_job=None
_cmd_serial=0

def _sender_loop():
    global _pending_job
    while True:
        with _send_lock:
            while _pending_job is None:
                _send_cond.wait()
            a,preview,ctx,old,t=_pending_job
            _pending_job=None
        try:
            t0=time.monotonic()
            reply=submit(a,preview)
            logging.info('PKT OK %dms %s',round(1000*(time.monotonic()-t0)),reply)
            if not preview:
                try:music.sent(a,ctx,old)
                except Exception as exc:logging.error('Music save failed %s',type(exc).__name__)
                try:
                    if ctx!='undo':habits.record(a)
                except Exception:
                    pass
        except Exception as err:
            logging.warning('LM send error: %s',err)

def load_ai():
    global ai,async_dispatch
    async_dispatch=True
    threading.Thread(target=_sender_loop,daemon=True,name='lm-sender').start()
    music.start(submit,live)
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
        a=infer(ai,text,ctx=D.ctx if time.monotonic()<D.until else None)
        if a==[('__HABIT__','set',None)]:
            a=habits.plan_habit()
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
        s.settimeout(1.2)
        if Path('/sys/class/net/wlan0/operstate').read_text().strip()=='up':
            s.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,b'wlan0\0')
        s.connect(('192.0.2.253',47963))
        f=s.makefile('rb')
        nonce=f.readline(70).strip()
        require(len(nonce)==64)
        def mac(d):return hmac.new(key,d,'sha256').hexdigest().encode()
        s.settimeout(4)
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

def _say(keys,remember=True):
    if personal is not None:
        personal.say(keys,remember)
    else:
        speaker.say(keys)

def _dispatch(a,preview,ctx,old,t,ready_at):
    global last,lasttime,_pending_job,_cmd_serial
    is_repeat_ok=any(op=='delta' or n==STEP for n,op,_ in a)
    if a==last and not is_repeat_ok and ctx!='undo' and time.monotonic()-lasttime<0.6:return
    if preview!=(not live()):return
    last=a;lasttime=time.monotonic()
    _cmd_serial+=1
    D.accepted(a)
    if ctx!='undo':
        D.push_undo(a)
    if ctx and a[0][0]==LIST and not preview:
        chat.remember(ctx,a[0][2],music)
    elif any(o!='read' for n,o,v in a):
        chat.reset()
    logging.info('PKT %s ms %s (%s)',round(1000*(time.monotonic()-ready_at)),[v[0] for v in a],t)
    if async_dispatch and not speaker.enabled() and any(o!='read' for _,o,_ in a):
        with _send_lock:
            _pending_job=(a,preview,ctx,old,t)
            _send_cond.notify()
        return
    reply=submit(a,preview)
    logging.info('PKT OK %s',reply)
    if not preview:
        try:music.sent(a,ctx,old)
        except Exception as exc:logging.error('Music save failed %s',type(exc).__name__)
        try:
            if ctx!='undo':habits.record(a)
        except Exception:
            pass
    if speaker.enabled():
        try:
            if ctx and a[0][0]==LIST and not preview:
                _say(['mu_'+(ctx if ctx in ('work','relax','energy','party','guest') else 'pick'),'p'+str(a[0][2])])
            else:
                _say(personal.reply(a,reply,preview) if personal is not None else speaker.feedback(a,reply,preview))
        except Exception as e:
            logging.warning('JACK format %s',type(e).__name__)

def _resolve_command(cmd_text,preview):
    if D.is_undo(cmd_text):
        inv=D.pop_undo()
        if inv:return None,inv,'undo',None
        raise Reject('Không có lệnh để hoàn tác')
    phrase,a,ctx=chat.turn(cmd_text,music,submit,preview)
    if phrase or a:
        return phrase,a,ctx,None
    try:
        return None,D.plan(cmd_text),None,None
    except Reject:
        pass
    if habit.match_habit(cmd_text):
        return None,habits.plan_habit(),'habit',None
    a,ctx,old,phrase=taste.resolve(music,cmd_text,submit,preview,None)
    if ctx in ('disable','enable'):chat.reset()
    if phrase or a:
        return phrase,a,ctx,old
    if personal is not None:
        a=personal.query(cmd_text)
        if a:
            return None,a,None,None
    if ai is not None:
        a,ctx,old,phrase=taste.resolve(music,cmd_text,submit,preview,ai)
        if phrase or a:
            return phrase,a,ctx,old
        from semantic import infer
        a=infer(ai,cmd_text,ctx=D.ctx if time.monotonic()<D.until else None)
        if a==[('__HABIT__','set',None)]:
            return None,habits.plan_habit(),'habit',None
        logging.info('E5 accepted %s',[n for n,_,_ in a])
        return None,a,None,None
    raise Reject('Chưa rõ ý')

def _cloud_worker(raw_text,preview,serial_at_start,ready_at):
    acts=cloud_planner.plan_cloud(raw_text)
    if not acts:return
    if _cmd_serial!=serial_at_start:
        logging.info('CLOUD stale skipped (%s)',raw_text)
        return
    _dispatch(acts,preview,'cloud',None,raw_text,ready_at)

def handle(engine,samples,ready_at,password):
    global _cmd_serial
    t=''
    try:
        if time.monotonic()-ready_at>3:return
        t=engine.decode(samples)
        if not t or time.monotonic()-ready_at>5:return
        cmd_text=strip_change_prefix(t)
        preview=not live()
        phrase=a=ctx=old=None
        try:
            phrase,a,ctx,old=_resolve_command(cmd_text,preview)
        except Reject:
            if speaker.enabled() and personal is not None:
                phrase=personal.social(t) or personal.about(t,ai)
                if phrase==['pa_ack','p8']:phrase=music.info('taste')
                if phrase==['pa_personal']:
                    info=music.info('taste')
                    phrase=['mu_personal']+(info if info!=['mu_new'] else [])
            if not phrase:
                raise
        if phrase:
            if speaker.enabled():_say(phrase,phrase[:1]==['mu_suggest'])
            logging.info('PHRASE %s ms %s (%s)',round(1000*(time.monotonic()-ready_at)),phrase,t)
            return
        if time.monotonic()-ready_at>5:return
        _dispatch(a,preview,ctx,old,t,ready_at)
    except Reject as err:
        if t and cloud_planner.eligible(t):
            snap=_cmd_serial
            if async_dispatch:
                threading.Thread(target=_cloud_worker,args=(t,not live(),snap,ready_at),daemon=True).start()
            else:
                _cloud_worker(t,not live(),snap,ready_at)
            return
        logging.info('SKIP %s (%s)',err,t)
    except Exception as err:
        logging.warning('Bỏ lệnh, không phát lại. %s',type(err).__name__)
