from pathlib import Path
import hashlib,sys
root=Path('/opt/ue5_synth/dashboard/v2')
old='ClipFlow-b13de3251adff5.js'
raw=(root/'assets'/old).read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(raw)=='b13de3251adff5e36aa9187f426786227c0d2ca141c4d317da4610ae572c5e3b'
s=raw.decode()
for key,batch,title in [('Hn','100','独立测试'),('Qn','50','校准')]:
    for item in [f'B.value?v("",!0):(n(),s("a",{key},"前方货车 · {title} {batch} 条")),', f'{key}={{key:{int(key=="Qn")},href:"/v2/cleaning?tab=clips&review_batch=truck{batch}"}},']:
        assert s.count(item)==1
        s=s.replace(item,'')
assert 'review_batch=truck' not in s and '场景评测' not in s and '开始挖掘' in s
name='ClipFlow-'+sha(s.encode())[:14]+'.js'
entry=root/'index.html'
backup=Path('before-truck.html')
if not backup.exists():backup.write_bytes(entry.read_bytes())
before=backup.read_bytes()
assert sha(before)=='8fa4ccc988e006a37962128c76289bd2085f7e4e756ac428be5b5ae14dede037' and before.count(old.encode())==1
after=before.replace(old.encode(),name.encode())
if 'rollback' in sys.argv:
    before,after=after,before
else:
    assert sys.argv[-1]==sha(s.encode())
    dst=root/'assets'/name
    if not dst.exists():dst.write_bytes(s.encode())
    assert dst.read_bytes()==s.encode()
tmp=root/'.truck-entry.new'
assert not tmp.exists() and entry.read_bytes()==before
tmp.write_bytes(after)
tmp.chmod(0o644)
tmp.replace(entry)
print(name)
