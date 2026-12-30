set -eu
p=/opt/ad_mining/venv/bin/python
$p real_sim.py
cd real35
for script in anchor qa_geometry tone rerun;do $p ../$script.py;done
