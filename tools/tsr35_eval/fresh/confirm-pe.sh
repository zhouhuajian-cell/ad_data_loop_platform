set -e
p=/opt/ad_mining/venv/bin/python
$p pe_eval.py
$p pe_training.py
$p oldpe.py hold auxiliary cal extended site
$p outside.py
