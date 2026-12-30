set -e
p=/opt/ad_mining/venv/bin/python
$p real.py
cd real35
ln -sf ../expert2.npz expert2.npz
$p ../semantic.py >sem.log 2>&1 &
pid=$!
$p ../detect.py inputs.json
wait $pid
