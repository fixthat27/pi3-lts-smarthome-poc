#!/bin/bash
set -euo pipefail
umask 022
export LANG=C.UTF-8
d=/opt/alpha-pkt
c=/etc/alpha-pkt
old=/opt/voice-vi
test "$(hostname)" = orangepi3-lts
test -x /usr/local/sbin/opi3-mic
test -f "$old/model/encoder.int8.onnx"
test -f "$d/speech/ready.pcm" || { echo "Install the Vietnamese voice bank first"; exit 1; }
test "$(id -u)" = 0
id voicevi
python3 -IB test.py
install -d -m755 "$d"
install -d -m750 -g "$(id -gn voicevi)" "$c"
test -f "$c/jack-level" || echo 85 > "$c/jack-level"
if [ -f "$d/language.py" ]; then
  backup=$(mktemp -d /opt/pkt-previous.XXXXXX)
  cp -a "$d/." "$backup/"
fi
install -m644 *.py pkt.json "$d/"
install -m755 undo.sh "$d/"
for f in model lib silero_vad.onnx; do ln -sfn "$old/$f" "$d/$f"; done
install -m640 -g "$(id -gn voicevi)" session "$c/session"
rm -f session
echo preview > "$c/mode"
echo ac200 > "$c/microphone"
if arecord -l | grep -qi 'USB'; then
  mic=$(arecord -l | sed -nE '/USB/s/^card ([0-9]+):.*/\1/p' | head -1)
  if [ -n "$mic" ]; then echo "plughw:$mic,0" > "$c/microphone"; fi
fi
echo "Mic $(cat "$c/microphone")"
cd "$d"
install -m644 "$OLDPWD/alpha-pkt.service" /etc/systemd/system/alpha-pkt.service
systemctl daemon-reload
ip route get 192.0.2.253 || :
ip route get 192.0.2.253 oif wlan0 || :
# Test the real network under the decoder's account. Test packets never write.
rm -f "$c/direct"
runuser -u voicevi -- python3 -IB - <<'PY'
import sys,time
sys.path.insert(0,'/opt/alpha-pkt')
from client import *
from voice_vi import Engine
import numpy
for i in range(15):
    try:
        print('Direct LM',direct([action(VOL,None,'read'),action('Phòng Lab',None,'read')],True))
        print('Preview only',direct(Dialogue().plan('mở nhạc tết rồi giảm âm lượng xuống 20%'),True))
        break
    except Exception as e:print('Direct check',type(e).__name__,str(e)[:120],flush=True);time.sleep(5)
else:sys.exit(2)
PY
touch "$c/direct"
systemctl stop voice-vi.service
trap 'echo "Restoring voice-vi"; bash /opt/alpha-pkt/undo.sh' ERR
systemctl restart alpha-pkt
ok=0
for i in $(seq 1 50); do
  if journalctl -u alpha-pkt -n 4 -o cat --no-pager | grep -q 'LISTENING'; then ok=1;break;fi
  sleep 1
done
journalctl -u alpha-pkt -n 8 --no-pager -o cat
test "$ok" = 1
systemctl is-active alpha-pkt
systemctl disable voice-vi.service
systemctl enable alpha-pkt.service
echo preview > "$c/mode"
echo 'PREVIEW | Direct LogicMachine, no PC required'
trap - ERR
