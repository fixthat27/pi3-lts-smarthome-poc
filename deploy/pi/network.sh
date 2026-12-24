#!/bin/bash
# Optional. Run from a local console on this Pi, after joining the original Wi-Fi.
set -euo pipefail
export LC_ALL=C
[[ $EUID == 0 && ${1:-} == --apply ]] || { echo 'Usage: sudo bash network.sh --apply' >&2; exit 2; }
[[ $(cat /sys/class/net/wlan0/address) == 14:be:2f:c6:55:52 ]] || { echo 'Unexpected wireless adapter' >&2; exit 1; }
id=$(nmcli -g GENERAL.CON-UUID device show wlan0)
[[ -n $id && $(nmcli -g 802-11-wireless.ssid connection show uuid "$id") == 'ALHA CCI HOME_5G' ]] || { echo 'Unexpected Wi-Fi network' >&2; exit 1; }
umask 077
backup=$(mktemp -d /root/wifi-before-static.XXXXXXXX)
# Keep Wi-Fi credentials on the board only.
cp -a /etc/NetworkManager/system-connections "$backup/"
echo "NetworkManager backup: $backup"
nmcli connection modify uuid "$id" \
    connection.autoconnect yes connection.autoconnect-priority 100 connection.autoconnect-retries 0 \
    ipv4.method manual ipv4.addresses 192.168.1.36/24 ipv4.gateway 192.168.1.1 \
    ipv4.dns '192.168.1.1,123.23.23.23' ipv4.dad-timeout 1500
nmcli connection up uuid "$id" ifname wlan0
ip -4 address show dev wlan0
ip -4 route
