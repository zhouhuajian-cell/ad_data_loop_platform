from pathlib import Path
import time,sys,subprocess,fcntl,os,json
from cycle import ensure
def spawn(script):
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='',HF_HUB_OFFLINE='1',AD_VIN_DISK_CACHE='0',
             YOLO_OFFLINE='true',YOLO_AUTOINSTALL='false',PYTHONDONTWRITEBYTECODE='1',
             OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    for k in ('TMPDIR','XDG_CACHE_HOME','YOLO_CONFIG_DIR','MPLCONFIGDIR'):env[k]=str(Path('tmp').resolve())
    return subprocess.Popen([sys.executable,'-Bu',script],env=env)
if __name__=='__main__':
    lease=open('supervise.lock','a');fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
    next_batch=0;worker=None
    while True:
        ensure()
        if worker is not None and worker.poll()!=None:
            print('batch status',worker.returncode,flush=True);worker=None
        if not Path('pause').exists():
            task=spawn('cycle.py')
            if task.wait(timeout=120)!=0:print('alert: review sync failed',flush=True)
            available=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
            if worker is None and time.monotonic()>=next_batch and available>8*1024**2 and os.getloadavg()[0]<8:
                worker=spawn('batches.py')
                next_batch=time.monotonic()+1800
        time.sleep(300)
