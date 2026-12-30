set -e
p=/opt/ad_mining/venv/bin/python
$p -B finalsim5.py
cd childsim5
$p -B ../detect5.py inputs.json
$p -B ../semantic.py
