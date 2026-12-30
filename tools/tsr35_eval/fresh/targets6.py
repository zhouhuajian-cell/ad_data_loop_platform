import json
codes=[r['code'] for r in json.load(open('/data/models/tsr_sign_global/runs/rc15-20261229/code/rc12_36.json'))['classes']]
targets=[k for k in codes if any(x in k for x in ['RESIDENTIAL_ZONE','PEDESTRIAN_ZONE','BICYCLE_STREET','PROHIBITION_SPEED_LIMIT_ZONE'])]
