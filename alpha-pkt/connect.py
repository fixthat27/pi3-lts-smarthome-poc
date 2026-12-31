import os,sys,subprocess as sp, time,tarfile,io,secrets
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here)
run=here/'session'
run.mkdir(exist_ok=True)
log=run/'status.txt'
log.write_text('',encoding='utf8')
def notice(s):
    print(s,flush=True)
    with log.open('a',encoding='utf8') as f:f.write(s+'\n')
host=os.environ['ALPHA_PI_HOST']
known=run/'known_hosts'
if not known.is_file():
    raise SystemExit('Set up session/known_hosts with the verified alpha-pi-pkt host key first.')
cmd="""set -eu
test "$(id -u)" = 0
test "$(hostname)" = orangepi3-lts
test -f /opt/voice-vi/voice_vi.py
test -s /opt/alpha-pkt/speech/ready.pcm
echo "Connected $(hostname) $(id -un)"
systemctl is-active voice-vi || :
systemctl --failed --no-legend | cut -c1-90
arecord -l | head -15 || :
ip -br a
echo READY
read -r size
temp=$(mktemp -d)
trap 'rm -f "$temp/pkg.tar"; rmdir "$temp" 2>/dev/null || :' EXIT
head -c "$size" > "$temp/pkg.tar"
mkdir "$temp/data"
tar -xf "$temp/pkg.tar" --no-same-owner -C "$temp/data"
cd "$temp/data"
bash install.sh
echo INSTALLED
exec journalctl -u alpha-pkt -n 8 -f --no-pager -o cat
"""
notice('Alpha PKT | SSH truc tiep toi Orange Pi 3 LTS. Nhap mat khau root cua Pi tai password: (khong hien ky tu).')
p=sp.Popen(['ssh','-T','-o','HostKeyAlias=alpha-pi-pkt','-o','UserKnownHostsFile="'+known.as_posix()+'"','-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519','-o','ServerAliveInterval=15','-o','ExitOnForwardFailure=yes','-o','ConnectTimeout=10','-o','NumberOfPasswordPrompts=2','-R','127.0.0.1:47961:127.0.0.1:47962','root@'+host,cmd],stdin=sp.PIPE,stdout=sp.PIPE)
try:
    for line in p.stdout:
        msg=line.decode(errors='replace').strip()
        notice(msg)
        if msg=='READY':
            notice('SSH OK. Dang doi goi cai da kiem thu. Giu cua so nay mo.')
            for i in range(1800):
                if (here/'READY').is_file():break
                if p.poll()!=None:raise SystemExit(1)
                time.sleep(1)
            else:raise TimeoutError()
            import bridge
            secret=secrets.token_hex(32)
            server=bridge.start(secret,notice)
            buf=io.BytesIO()
            with tarfile.open(fileobj=buf,mode='w') as tf:
                for name in ('language.py','semantic.py','test_e5.py','pkt.json','install.sh','client.py','test.py','voice_vi.py','voice_supervisor.py','alpha-pkt.service','undo.sh','speaker.py','test_speaker.py','make_voice.py'):
                    tf.add(name,arcname=name)
                tok=tarfile.TarInfo('session')
                tok.size=len(secret);tok.mode=0o600
                tf.addfile(tok,io.BytesIO(secret.encode()))
            b=buf.getvalue()
            p.stdin.write(str(len(b)).encode()+b'\n'+b)
            p.stdin.flush()
    notice('SSH ended, code '+str(p.wait()))
finally:
    if p.poll()==None:p.terminate()
