set -eu
p=/opt/ad_mining/venv/bin/python
$p -B sample10.py
cd v10
taskset -c 14,15 $p -B ../detect5.py parta.json &
pid=$!
taskset -c 18,19 $p -B ../detect5.py partb.json
wait $pid
$p -B ../semantic.py
cd ..
$p -B refine5.py v10
$p -B baseline6.py v10
$p -B expand6.py v10
