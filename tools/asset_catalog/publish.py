from pathlib import Path
import os,sys,hashlib
base=Path(__file__).resolve().parent
web=Path('/opt/ue5_synth/dashboard/v2')
dest=web/'data-management'
def put(path,data):
    tmp=path.with_suffix('.new')
    tmp.write_bytes(data)
    tmp.chmod(0o644)
    tmp.replace(path)
def publish():
    page=(base/'data/overview.html').read_text()
    assert 'const d={' in page and 'show(0)' in page
    page=page.replace('<header>','<header><a style="float:right;color:white" href="/v2/tasks">返回任务中心</a>').replace('</header>','<div>每 15 分钟同步 · logs_new · <a style="color:white" href="index.html">刷新数据</a></div></header>')
    put(dest/'index.html',page.encode())
if __name__=='__main__':
    publish()
    if 'install' in sys.argv:
        page=web/'index.html'
        old=page.read_bytes()
        assert hashlib.sha256(old).hexdigest()=='c07f216e233e74dc52ee14de8dcb01d0e7f30ed1af55967d4cfffd0b3401db53'
        (base/'entry-before.html').write_bytes(old)
        put(dest/'nav-v1.js',(base/'nav-v1.js').read_bytes())
        put(page,old.replace(b'</body>',b'<script defer src="/v2/data-management/nav-v1.js"></script></body>'))
