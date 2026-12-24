#!/bin/bash
# Inspect installed files and service health. No new recording or MQTT publication.
set -euo pipefail
cd "$(dirname "$0")"
failed=0
while read -r hash file; do
    case "$file" in
        voice-command/opi3_mic.py) target=/usr/local/sbin/opi3-mic ;;
        voice-command/*.py) target=/opt/voice-vi/${file##*/} ;;
        voice-command/voice-vi.service) target=/etc/systemd/system/voice-vi.service ;;
        voice-command/voice-vi.conf) target=/etc/mosquitto/conf.d/voice-vi.conf ;;
        voice-command/voice-vi.acl) target=/etc/mosquitto/voice-vi.acl ;;
        *) exit 2 ;;
    esac
    printf '%s  %s\n' "$hash" "$target" | sha256sum -c - || failed=1
done < installed.sha256
cmp voice-lan.conf /etc/systemd/system/mosquitto.service.d/voice-lan.conf || failed=1
for name in NetworkManager mosquitto voice-vi; do
    systemctl is-enabled "$name" || failed=1
    systemctl is-active "$name" || failed=1
done
echo "Current voice mode: $(cat /etc/voice-vi/mode)"
ip -4 -br address show wlan0
ss -tn state established sport = :1883
journalctl -b -u voice-vi -o cat --no-pager | grep -E 'LISTENING|HEALTH|PUBACK' | tail -6 || true
exit "$failed"
