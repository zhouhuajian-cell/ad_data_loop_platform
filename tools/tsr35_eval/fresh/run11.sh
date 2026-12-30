set -eu
p=/opt/ad_mining/venv/bin/python
$p -B sample11.py
cd v11
taskset -c 14,15 $p -B ../detect5.py parta.json &
pid=$!
taskset -c 18,19 $p -B ../detect5.py partb.json
wait $pid
$p -B ../semantic.py
cd ..
$p -B refine5.py v11
$p -B baseline6.py v11
$p -B expand6.py v11
