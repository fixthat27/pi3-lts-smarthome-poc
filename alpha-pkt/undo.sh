#!/bin/bash
set -eu
systemctl disable --now alpha-pkt.service
systemctl enable --now voice-vi.service
systemctl is-active voice-vi.service
