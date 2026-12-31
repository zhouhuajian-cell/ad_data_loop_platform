#!/bin/bash
set -eu
umask 077
cd /opt/ue5_releases/adloop-catalog-20261231
export TMPDIR=$PWD/data PYTHONDONTWRITEBYTECODE=1
python3 -B catalog.py "$@"
python3 -B report.py
