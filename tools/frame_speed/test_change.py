import sys,json,tempfile,shutil
from pathlib import Path
sys.path.extend(['/opt/ue5_synth/dashboard','/opt/ue5_synth/tools'])
import frame_results as r,frame_screen as s,frame_speed as fs
with tempfile.TemporaryDirectory(dir='.') as tmp:
    fs.ROOT=Path(tmp).resolve()
    src=s.job('1f4c8401b82b42e691cc183e8aaab991')
    d=fs.ROOT/('a'*32)
    d.mkdir()
    shutil.copy(src/'status.json',d)
    (d/'approved.json').write_text('[]')
    rows=s.load(src/'rows.json')[:32]
    for count in (16,32):
        (d/'rows.json').write_text(json.dumps(rows[:count]))
        a=r.fast_detail(s,d,2,'','score_desc')
        assert a==r.detail(s,d,2,'','score_desc') and a['filtered']==count
        assert fs.locate(d,rows[count-1]['sha256'])==rows[count-1]['path']
        (d/'approved.json').write_text(json.dumps([a['rows'][0]['sha256']]))
        assert r.fast_detail(s,d,2,'','score_desc')['rows'][0]['decision']=='yes'
    assert len(list(fs.ROOT.glob('*.view')))==3
    print('new task, update, path index, live decision OK')
