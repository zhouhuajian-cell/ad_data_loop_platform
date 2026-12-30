#!/bin/bash
set -eu
cd /data/avsynth/state/visual-country-v1
systemd-run --unit=adloop-visual-country-v1 --property=Nice=19 --property=IOSchedulingClass=idle --property=CPUWeight=10 --property=CPUQuota=450% --property=MemoryMax=7G --property=Restart=on-failure --property=RestartSec=120 --property=ReadOnlyPaths=/mnt --property=ProtectSystem=strict --property=ReadWritePaths=/data/avsynth/state/visual-country-v1 --property=PrivateTmp=true --property=NoNewPrivileges=yes --working-directory=/data/avsynth/state/visual-country-v1 /usr/bin/taskset -c 2,4,6,8,10,18 /opt/ad_mining/venv/bin/python -Bu code/supervise.py
