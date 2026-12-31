#!/bin/bash
set -Eeuo pipefail
umask 022
export LC_ALL=C.UTF-8
test "$(hostname)" = orangepi3-lts
test "$(id -u)" = 0
src=$PWD
cd /opt/alpha-pkt
sha256sum -c <<'SUMS'
b6ceb3805c0bbf449063ef8f71a3346285f9155617e1465ca178cc1431a01055  voice_vi.py
193d2328152e37cc23c9423388b2815c36ac9b373afff0c434879169ec9ab6b4  voice_supervisor.py
37cb450e3c5a0e30fb644a2fd34fca3791b1b5c78d78069a26c2b2bef843f4df  client.py
bd184691b83abaad3c183d0d4dc7ee380a3855e34563b66ddb25d2b69ee850c9  language.py
SUMS
test -s speech/ready.pcm
test -s speech/n99.pcm
python3 -IB "$src/test.py"
python3 -IB "$src/test_speaker.py" --audio
bak=$(mktemp -d /opt/alpha-pkt-before-jack.XXXXXX)
echo "Backup $bak"
cp -p client.py language.py voice_vi.py voice_supervisor.py "$bak/"
test ! -e /etc/alpha-pkt/jack-level || cp -p /etc/alpha-pkt/jack-level "$bak/"
function restore_voice {
    trap - ERR
    rm -f /run/alpha-pkt-jack-test
    cp -p "$bak/"*.py .
    if [ -f "$bak/jack-level" ]; then cp -p "$bak/jack-level" /etc/alpha-pkt/; fi
    systemctl restart alpha-pkt
    echo ROLLBACK
    exit 1
}
trap restore_voice ERR
install -m644 "$src/"{speaker,client,language,voice_vi,voice_supervisor,test_speaker}.py .
printf '50\n' > /etc/alpha-pkt/jack-level
chmod 644 /etc/alpha-pkt/jack-level
runuser -u voicevi -g voicevi -G audio -- python3 -IB - <<'PY'
import sys
sys.path[:0]=['/opt/alpha-pkt','/opt/voice-vi/lib']
import client,speaker,voice_vi
a=client.Dialogue().plan('âm lượng hiện tại là bao nhiêu')
assert a==[('Âm lượng','read',None)]
r=client.direct(a,True)
k=speaker.feedback(a,r)
print('Read-only test',r,k,len(speaker.render(k,.5)))
PY
touch /run/alpha-pkt-jack-test
systemctl restart alpha-pkt
id=$(systemctl show -p InvocationID --value alpha-pkt)
function new_logs { journalctl _SYSTEMD_INVOCATION_ID="$id" -o cat --no-pager; }
for i in $(seq 1 65); do
    if new_logs | grep -qE 'JACK (ERROR|OK)|Traceback'; then break; fi
    sleep 1
done
rm -f /run/alpha-pkt-jack-test
new_logs | tail -16
new_logs | grep LISTENING
new_logs | grep 'JACK OK ready'
systemctl is-active alpha-pkt
cat /etc/alpha-pkt/mode
cat /proc/asound/card0/pcm0c/sub0/status | head -3
amixer -c ac200audio sget 'DAC I2S' | tail -2
trap - ERR
echo DONE_JACK
