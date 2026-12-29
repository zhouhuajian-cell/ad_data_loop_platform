"""Assemble the private, self-contained TSR review deliverable. Never touches production."""
from pathlib import Path
from urllib.parse import unquote
import json
import re
import shutil
import zipfile

from rc11_common import check,save,digest


def assemble(home):
    home=home.resolve()
    check(home==Path.home()/'ADLoop' and home.drive.upper()=='C:', 'local C drive only')
    src=home/'rc11-private/rc12'
    out=home/'platform/数据交付/TSR-20261229'
    check(src.resolve()==src and out.resolve()==out and not out.exists(),'fresh folder')
    prior=json.loads((src/'checksums-final.json').read_bytes())
    check(all(digest(src/k)==v for k,v in prior.items()),'original report changed')
    include=['final.html','verified.html','readability.json','semantics-v2.json','detection.json',
        'ro-prelabel-02/delivery.zip','ro-prelabel-02/receipt.json','ro-prelabel-02/manifest.json',
        'ro-prelabel-02/exclusions.jsonl','ro-prelabel-02/details.jsonl',
        'comparison/index.html','comparison/九国对照.csv','comparison/summary.json',
        'range/按尺寸统计.csv','range/中近景复核.csv','range/metrics.json',
        'signnet/report.json','signnet/bands.json','signnet/index.html','signnet/ro30.json',
        'semantic-audit/index.html','semantic-audit/summary.json','semantic-audit/confusion.json','semantic-audit/classes.csv']
    for item in include:
        check((src/item).resolve()==src/item and (src/item).is_file(),item)
    out.mkdir()
    for item in include:
        dest=out/('index.html' if item=='final.html' else item)
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(src/item,dest)
        check(digest(dest)==digest(src/item),'copy changed')
    for page in out.rglob('*.html'):
        for link in re.findall(r'href="([^"]+)"',page.read_text('utf8')):
            if link.startswith('#'):continue
            f=(page.parent/unquote(link)).resolve()
            check(out in f.parents and f.is_file(),'broken link '+link)
    check('ro-prelabel-02/delivery.zip' in (out/'verified.html').read_text('utf8'),'missing download')
    counts=json.loads((out/'ro-prelabel-02/receipt.json').read_bytes())['status_counts']
    with zipfile.ZipFile(out/'ro-prelabel-02/delivery.zip') as archive:
        check(not archive.testzip() and len(archive.namelist())==93,'zip error')
    files={p.relative_to(out).as_posix():digest(p) for p in out.rglob('*') if p.is_file()}
    save(out/'verification.json',dict(files=files,counts=counts,formal=0,production_changed=False))
    print('verified',len(files),counts)


if __name__=='__main__':
    assemble(Path.home()/'ADLoop')
