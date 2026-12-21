import fcntl, sys, subprocess, os
import json
from task_provenance import verify_source_files, record_integrity_failure
from production_perception import prepare_task
with open(sys.argv[1],encoding='utf8') as f: cfg=json.load(f)

# GND-TASK-RUNNER: 与 OBJ 共用渲染队列锁，避免 GPU 抢占
with open('/data/render_hybrid/.objtask.lock', 'w') as lock:
    print('waiting for render queue', flush=True)
    fcntl.flock(lock, fcntl.LOCK_EX)
    print('render started', flush=True)
    try:
        verify_source_files(cfg['out'])
        prepare_task(cfg['out'])
        r = subprocess.run(
        ['/opt/ad_mining/venv/bin/python', '-u',
         '/opt/ue5_synth/tools/gnd_clip_world.py', '--config', sys.argv[1]],
        env=os.environ)
        verify_source_files(cfg['out'])
    except (OSError, ValueError) as exc:
        record_integrity_failure(cfg['out'], exc)
        print(str(exc), flush=True)
        sys.exit(1)
    sys.exit(r.returncode)
