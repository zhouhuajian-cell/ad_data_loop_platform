import subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def mount(p,key):
 return subprocess.check_output(['findmnt','-T',str(p),'-no',key],text=True).strip()
if mount('/mnt/logs_new','SOURCE')!='//192.168.20.206/logs_new' or 'ro' not in mount('/mnt/logs_new','VFS-OPTIONS').split(','):
 sys.exit("expected read-only logs_new mapping unavailable")
if root.resolve()!=Path('/data/avsynth/state/visual-country-v1') or mount(root,'FSTYPE')!='ext4':
 sys.exit('expected local storage unavailable')
