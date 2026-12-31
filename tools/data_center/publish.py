"""Publish a compact read-only snapshot from the same committed catalog report."""
from pathlib import Path
import json, os
base=Path(__file__).resolve().parent
dest=Path('/opt/ue5_synth/dashboard/v2/data-management')

def generate(report,previous):
    raw=report.split('const d=',1)[1]
    obj,end=json.JSONDecoder().raw_decode(raw)
    assert raw[end:].startswith(',el=id') and obj['days'] and obj['sizes']
    stamp=obj['timestamp'][0]
    if isinstance(stamp,dict):stamp=stamp['t']
    days=obj['days']
    for row in days:
        row['pending']=row['n']-row['ready']-row['external_only']-row['errors']
        assert row['pending']>=0
    trend={r['date']:r for r in previous.get('trend',[])}
    date=stamp[:10]
    trend[date]=dict(date=date,ready=sum(r['ready'] for r in days),registered=sum(r['n'] for r in days))
    obj['trend']=[trend[k] for k in sorted(trend)[-31:]]
    obj['asof']=stamp
    return obj

def publish():
    file=dest/'catalog.json'
    old=json.loads(file.read_bytes()) if file.exists() else {}
    obj=generate((base/'data/overview.html').read_text(),old)
    tmp=file.with_suffix('.new')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
    tmp.chmod(0o644)
    tmp.replace(file)

if __name__=='__main__':publish()
