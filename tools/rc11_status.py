"""Read-only reporting for the RC11 experiment queue. No remote files created."""
import argparse
import json
import subprocess
import time

PROBE = """
from pathlib import Path
import json,time
r=Path('/data/models/tsr_sign_global/runs/rc11_ro_20261229')
out=[]
for root,seed,arms in [(r,20261229,'ACBD'),(r/'pair',20261229,'EF'),(r,20261230,'ACBD'),(r,20261231,'ACBD')]:
 for arm in arms:
  d=root/('seed%d'%seed)/arm
  f=d/'progress.json'
  p=json.loads(f.read_bytes()) if f.exists() else {}
  splits=['native','external']+(['site'] if seed==20261229 and root==r else [])
  complete=[name for name in splits if (d/'predictions'/(name+'.done.json')).is_file()]
  out.append([seed,arm,p.get('samples',0),p.get('total',104736),len(complete),len(splits)])
for root in (r,r/'pair'):
 status=root/'running.json'
 if status.is_file():
  cur=json.loads(status.read_bytes())
  if cur.get('log'):
   file=root/'logs'/cur['log']
   if file.is_file():
    with file.open('rb') as stream:
     stream.seek(max(0,file.stat().st_size-2000))
     last=stream.read().decode('utf8','replace').strip().splitlines()[-1]
    out.append([cur['step'],int(time.time()-file.stat().st_mtime),last.split()[:4]])
print(json.dumps(out))
"""


def report(host):
    result=subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=6',host,'python3 -I -B -'],
                          input=PROBE.encode(),capture_output=True,timeout=16,check=True)
    lines=['RC11   '+time.strftime('%Y-%m-%d %H:%M:%S'),'A 普通    B 难例    C 仿真    D 组合    E/F 原牌对照','']
    for item in json.loads(result.stdout):
        if len(item)==6:
            seed,arm,n,total,count,num=item
            lines.append(f'{seed}  {arm}    训练 {n/total:6.1%}    评测 {count}/{num}')
        else:
            step,age,values=item
            lines.append(f'当前 {step}  日志距今 {age} 秒')
            if values[0] in ('native','external','site'):
                lines.append(f'评测 {values[0]}   {values[1]} / {values[2]}')
            if age>180:
                lines.append('日志超过三分钟未更新，需要核对进程。')
    return '\n'.join(lines)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('host')
    parser.add_argument('--watch',action='store_true')
    args=parser.parse_args()
    while True:
        try:
            print(report(args.host),flush=True)
        except (OSError,subprocess.SubprocessError,ValueError,IndexError):
            print('本次读取失败，无法判断训练状态。',flush=True)
        if not args.watch:
            break
        print('每 45 秒更新一次，关闭窗口仅退出查看。',flush=True)
        time.sleep(45)
