from pathlib import Path
import sys,json,re,urllib.request
sys.path.append('/opt/ue5_synth/tools')
import frame_screen as s
def current():
    with urllib.request.urlopen('http://localhost:8010/api/tasks/summary',timeout=10) as r:
        return {t['job']:t['screen'] for t in json.load(r)['unified_tasks'] if t.get('screen')}
root=s.ROOT
reg=root/'strategy-versions.json'
stamp=reg.stat().st_mtime_ns
rows=s.task_rows()
a=current()
assert set(a)=={t['job'] for t in rows}
for t in rows:
    sc=t['screen']
    cfg=s.load(root/t['job']/'status.json')['config']
    assert sc['strategy_version']==s._strategy_release(dict(cfg,confidence=.83,stride=50,group='test',expand=True))['strategy_version']
    assert re.fullmatch(r'v\d+\.\d+\.\d+',sc['strategy_version'])
    if 'live' in sys.argv:
        assert sc['strategy_version']==a[t['job']]['strategy_version']
        assert sc['strategy_name']==a[t['job']]['strategy_name']
    print(a[t['job']].get('strategy_version'),sc['strategy_name'],sc['strategy_version'])
assert not s._strategy_release({'policy':'unknown'})
assert len({v for n,v in s._STRATEGY_RELEASES.values() if n=='标牌挖掘'})==4
assert reg.stat().st_mtime_ns==stamp
print('tasks',len(rows),'registry unchanged')
