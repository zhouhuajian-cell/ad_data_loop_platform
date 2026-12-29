"""Reproduce the isolated RC12 training runtime from the verified RC11 implementation."""
from pathlib import Path
import sys
import shutil


def change(s,old,new):
    if old not in s:
        raise ValueError('trainer drift: '+old[:60])
    return s.replace(old,new)


def build(dst):
    root=Path(__file__).resolve().parent
    dst.mkdir(exist_ok=False,parents=True)
    for name in ('rc11_common.py','rc11_schedule.py','rc11_train.py','rc11_forward.py','rc11_split_audit.py','rc12_plan.py'):
        s=(root/name).read_text('utf8')
        if name=='rc11_common.py':
            s=change(s,"R = M / 'rc11_ro_20261229'","R = M / 'rc12_small_20261229'")
        if name=='rc11_schedule.py':
            s=change(s,'PER_PASS = 34912','PER_PASS = 4096')
            s=change(s,"ARMS = ('A','B','C','D')","ARMS = ('H','S')")
        if name=='rc11_train.py':
            s=change(s,'LR = 3.0e-5','LR = 4.0e-5')
            s=change(s,'ema_tau=2000','ema_tau=200')
            s=change(s,'warmup_updates=96','warmup_updates=24')
            s=change(s,"    sim = read_ro()","    from rc12_plan import simulations\n    sim = simulations(rows)")
            s=change(s,"    if row['kind']=='sim':","    if row['kind']=='sim12':\n        check(slot=='core' and idx==-1,'unregistered hard frame')\n        return verified(R/'sim/images'/(row['name']+'.jpg'),row['image_sha']),row['targets']\n    if row['kind']=='sim':")
            s=change(s,"if k!='sim'","if k!='sim'")
            s=change(s,"    core += [[by_kind['full'],0,'target'],[by_kind['sim'],0,'target']]","    core += [[by_kind['sim12'],-1,'core']]")
            s=change(s,"meta['script']==digest(SOURCE.with_name('rc11_schedule.py'))","meta['script']==digest(SOURCE.with_name('rc12_plan.py'))")
            s=change(s,"                state[slot] += 1","                state['sim'] += int(kind=='sim12')\n                state[slot] += 1")
            s=change(s,"            check(state['core']==3*(32768+24) and state['replay']==state['target']==3180 and\n                  state['partial']==3180 and state['sim']==(3180 if arm in ('C','D') else 0),","            check(state['core']==12288 and state['negative']==258 and state['sim']==(2600 if arm=='S' else 0),")
            s=change(s,"if is_fit and (completed%8192==0", "if is_fit and (completed%2048==0")
        if name=='rc11_forward.py':
            s=change(s,'==104736','==12288')
        (dst/name).write_text(s,encoding='utf8',newline='\n')


if __name__=='__main__':
    build(Path(sys.argv[1]))
