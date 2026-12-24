#!/bin/bash
# Fresh deployment only. Never run this on the existing live installation.
set -euo pipefail
export LC_ALL=C.UTF-8
umask 022
fail() { echo "$*" >&2; exit 1; }
[[ $EUID == 0 && $# == 1 ]] || fail 'Usage: sudo bash deploy/pi/install.sh /path/to/offline-cache'
repo=$(cd "$(dirname "$0")/../.." && pwd)
setup="$repo/deploy/pi"
cache=$(realpath -e "$1")
app=/opt/voice-vi
[[ $(uname -m) == aarch64 && $(uname -r) == 6.6.44-current-sunxi64 ]] || fail 'Review AC200 driver on this kernel first'
[[ $(tr -d '\0' </proc/device-tree/model) == 'OrangePi 3 LTS' ]] || fail 'Wrong board'
[[ -c /dev/i2c-1 && -x /usr/sbin/i2ctransfer ]] || fail 'Missing i2c-1 or i2c-tools'
grep -qF 'R8194(0x2002) mask 0x4' '/sys/kernel/debug/asoc/ac200-audio/ac200-codec/dapm/RST SYS ADC' || fail 'Check ADC driver and debugfs'
/usr/bin/python3 -I -c 'import sys, audioop; sys.exit(sys.version_info[:2] != (3,9))'
for bin in amixer arecord mosquitto_passwd runuser systemctl; do command -v "$bin" >/dev/null; done
getent passwd mosquitto >/dev/null
if getent passwd voicevi >/dev/null || getent group voicevi >/dev/null; then fail 'Existing voicevi account or group'; fi
for path in "$app" /etc/voice-vi /usr/local/sbin/opi3-mic /etc/systemd/system/voice-vi.service \
    /root/logicmachine-mqtt.secret /etc/mosquitto/voice-vi.{passwd,acl} \
    /etc/systemd/system/mosquitto.service.d/voice-lan.conf; do
    [[ ! -e $path && ! -L $path ]] || fail "Already installed: $path"
done
# Only support a stock, dedicated Debian broker.
grep -Eq '^include_dir[[:space:]]+/etc/mosquitto/conf.d/?[[:space:]]*$' /etc/mosquitto/mosquitto.conf || fail 'Missing Debian conf.d include'
if compgen -G '/etc/mosquitto/conf.d/*.conf' >/dev/null || grep -Eq '^[[:space:]]*(listener|port|password_file|acl_file|allow_anonymous)[[:space:]]' /etc/mosquitto/mosquitto.conf; then
    fail 'Broker already configured. Review manually.'
fi
(cd "$repo" && sha256sum -c deploy/pi/installed.sha256)
(cd "$cache" && sha256sum -c "$setup/models.sha256")
install -d -m 0755 "$app" "$app/model"
install -m 0644 "$repo"/voice-command/{commands,voice_vi,voice_supervisor,test_voice_vi}.py "$app/"
install -m 0644 "$cache/silero_vad.onnx" "$app/"
tar -xjf "$cache/sherpa-onnx-zipformer-vi-30M-int8-2026-02-09.tar.bz2" \
    --strip-components=1 --no-same-owner --no-same-permissions -C "$app/model"
/usr/bin/python3 -I -m pip --isolated --disable-pip-version-check install \
    --no-index --find-links "$cache" --ignore-installed --only-binary=:all: --require-hashes \
    --no-compile --target "$app/lib" -r "$setup/requirements-arm64.txt"
useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin voicevi
# Replay upstream test audio only. Never open the mic or send MQTT in this test.
(cd "$app" && runuser -u voicevi -- env VI_MODEL_TEST=1 OPENBLAS_NUM_THREADS=1 \
    /usr/bin/python3 -I -B -m unittest discover -s "$app" -p test_voice_vi.py -v)
install -m 0700 "$repo/voice-command/opi3_mic.py" /usr/local/sbin/opi3-mic
install -d -m 0750 -g voicevi /etc/voice-vi
printf 'preview\n' > /etc/voice-vi/mode
chgrp voicevi /etc/voice-vi/mode
chmod 0640 /etc/voice-vi/mode
# Avoid exposing credentials in shell history, output or process arguments.
(
    umask 077
    /usr/bin/python3 -I - <<'PY'
from pathlib import Path
import secrets, subprocess, tempfile
voice, lm = secrets.token_hex(24), secrets.token_hex(24)
with tempfile.TemporaryDirectory(dir="/run") as directory:
    path = Path(directory) / "users"
    path.write_text(f"voicevi:{voice}\nlogicmachine:{lm}\n")
    subprocess.run(["mosquitto_passwd", "-U", str(path)], check=True)
    with open("/etc/mosquitto/voice-vi.passwd", "xb") as out:
        out.write(path.read_bytes())
for filename, password in (("/etc/voice-vi/mqtt.secret", voice), ("/root/logicmachine-mqtt.secret", lm)):
    with open(filename, "x") as out:
        out.write(password + "\n")
PY
)
chgrp voicevi /etc/voice-vi/mqtt.secret
chgrp mosquitto /etc/mosquitto/voice-vi.passwd
chmod 0640 /etc/voice-vi/mqtt.secret /etc/mosquitto/voice-vi.passwd
install -m 0640 -g mosquitto "$repo/voice-command/voice-vi.acl" /etc/mosquitto/
install -m 0644 "$repo/voice-command/voice-vi.conf" /etc/mosquitto/conf.d/
install -D -m 0644 "$setup/voice-lan.conf" /etc/systemd/system/mosquitto.service.d/voice-lan.conf
install -m 0644 "$repo/voice-command/voice-vi.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable mosquitto voice-vi
systemctl restart mosquitto
systemctl start voice-vi
echo 'Started in PREVIEW. Check LISTENING, MQTT credentials and the network before enabling actuation.'
