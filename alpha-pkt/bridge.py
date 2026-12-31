"""Only expose the PKT control list over an authenticated loopback SSH tunnel."""
import os,base64,hashlib,hmac,ssl,threading,socketserver,http.client,urllib.parse,xml.etree.ElementTree as ET
from language import *
PIN=os.environ.get('ALPHA_LM_CERT_SHA256','').lower()
def call(action,**kw):
    cfg=json.loads((Path.home()/'Documents/LM5-MCP-PA/danh-sach-lm.json').read_text('utf-8-sig'))['lms']['TechnicalOffice']
    require(cfg['url'].rstrip('/')=='https://192.0.2.253')
    s=http.client.HTTPSConnection('192.0.2.253',timeout=2,context=ssl._create_unverified_context())
    try:
        s.connect()
        require(hashlib.sha256(s.sock.getpeercert(True)).hexdigest()==PIN,'LM certificate changed')
        auth=base64.b64encode((cfg['username']+':'+cfg['password']).encode()).decode()
        body=urllib.parse.urlencode(dict(action=action,token=cfg['token'],**kw))
        s.request('POST','/user/lm5-mcp.lp',body,{'Authorization':'Basic '+auth,'Content-Type':'application/x-www-form-urlencoded'})
        r=s.getresponse()
        require(r.status==200)
        data=json.loads(r.read(32000))
        require(data.get('ok')==True,'LM từ chối')
        return data
    finally:s.close()

def read(n):
    return call('read',address=C[n][1])['value']
def trivum(path):
    conn=http.client.HTTPConnection('192.0.2.254',timeout=2)
    try:
        conn.request('GET',path)
        r=conn.getresponse()
        require(r.status==200)
        xml=ET.fromstring(r.read(65536))
        require(xml.findtext("userdata[@name='rc']",default='0')=='0')
        return xml
    finally:conn.close()
def music(n,v):
    zone=trivum('/xml/zone/getAll.xml').find("./zone[id='0']")
    require(zone is not None and zone.findtext('description')=='Phòng Kỹ Thuật' and zone.findtext('groupmaster')=='255')
    if n==STEP:
        trivum('/xml/zone/runCommand.xml?zone=@0&command='+('400' if v else '401'))
        return
    entries=trivum('/api/v1/trivum/favorite.xml')
    item=next((row for row in entries.findall('row') if row.findtext('action')=='/xml/zone/set.xml?source=@f'+str(v)),None)
    require(item is not None and item.findtext('type')=='spotify.preset')
    name=urllib.parse.unquote(item.findtext('info1',''))
    require(clean(name)==spotify[v-1],'Preset Spotify đã đổi')
    # Firmware returned the wrong slot for @f2 in the last hardware test.
    raise Reject('Spotify tạm khóa vì trivum từng chọn sai preset')
def valid(n,v):
    if n in scenes:return type(v)==int and v==int(C[n][2])
    if n in (MUTE,PLAY) or n in lights and C[n][0].startswith('0/2/'):return type(v)==bool
    if type(v)!=int:return False
    if n in (STEP,LIST,SP):return v in ({STEP:range(2),LIST:range(1,11),SP:range(1,10)}[n])
    if n in colors.values():return 2700<=v<=6500
    return (n==VOL or n in lights) and 0<=v<=100
def resolve(a,reader=read):
    require(0<len(a)<=22)
    result=[]
    for n,op,v in a:
        require(n in C or n in (STEP,SP))
        if op=='read':
            require(n in C and v is None)
            result.append((n,op,reader(n)));continue
        if op=='delta':
            require(type(v)==int and (n==VOL or n in colors.values() or n in lights and C[n][0].startswith('0/3/')))
            old=reader(n)
            require(type(old) in (float,int))
            low,high=(2700,6500) if n in colors.values() else (0,100)
            require(low<=old<=high)
            v=max(low,min(high,round(old)+v))
        else:require(op=='set')
        require(valid(n,v),'Giá trị ngoài phạm vi')
        result.append((n,'set',v))
    return result
def execute(a,preview):
    if preview:return 'THỬ • '+str(a)
    require(not any(n==SP for n,_,_ in a),'Spotify đang tạm khóa')
    ready=resolve(a)
    report=[]
    for n,op,v in ready:
        if op=='read':
            if n in scenes:n='Cảnh';v=next((k for k in scenes if int(C[k][2])==v),'Chưa rõ')
            if n==LIST:v=catalog['playlists'].get(str(v),v)
            report.append(str(n)+' = '+str(v))
        else:
            if n==STEP:music(n,v)
            else:
                call('write',address=C[n][0],value=json.dumps(v),mode='write')
                if n==LIST:time.sleep(.35)
            report.append('Đã gửi '+n+' '+str(v))
    return ' | '.join(report)
def start(secret,notice):
    info=call('info')
    require(info['hostname']=='TechnicalOffice')
    notice('LM TechnicalOffice OK | '+str(read(VOL))+'% (cached)')
    config=call('run',code="""local t=db:getrow('select name,script from scripting where id=218')
    assert(t.name=='Alpha Voice PKT 608 v1' and require('encdec').sha256(t.script)==args.hash)
    storage.set('alpha.voice608.v1',args.key)
    return storage.get('alpha.voice608.v1')==args.key""",args=json.dumps({'hash':hashlib.sha256(Path('pkt.lua').read_bytes()).hexdigest(),'key':secret}))
    require(config['result'] is True)
    notice('PKT 608 paired')
    class H(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(4)
            try:
                q=json.loads(self.rfile.readline(5000))
                if not hmac.compare_digest(q['token'],secret):return
                require(abs(time.time()-q['sent']-self.server.offset)<6 if self.server.offset is not None else True)
                if self.server.offset is None:self.server.offset=time.time()-q['sent']
                res=execute(q['a'],q['preview'] is not False)
                notice(res)
                ans={'ok':True,'reply':res}
            except Exception as e:
                ans={'ok':False,'reply':str(e) if isinstance(e,Reject) else 'Kiểm tra kết nối, có thể đã gửi một phần'}
                notice(ans['reply'])
            self.wfile.write(json.dumps(ans).encode()+b'\n')
    server=socketserver.TCPServer(('127.0.0.1',47962),H)
    server.offset=None
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server
