"""Stage the independently sampled CZ diagnostic, without annotations."""
from rc15_freeze import *
import zipfile

def main():
    local()
    out=ROOT/'rc16/fresh'
    check(out==out.resolve(),'local destination')
    out.mkdir(exist_ok=True)
    with zipfile.ZipFile(ROOT/'code/samples.zip')as z:
        a=z.read('manifest.jsonl')
        check(sha(a)=='9afb3c8949dc28fa88dfa11f5635b7b54c8f51b7001519975839d0962414d68e','manifest drift')
        rows=list(map(json.loads,a.splitlines()))
        check(len(rows)==60==len(set(t['sha']for t in rows)),'count')
        prev=existing()
        for name in ['road','transfer','cal','auxiliary','hold','extended','mine']:
            for r in read(ROOT/'locked'/(name+'.inputs')):prev[r['sha']].add(name)
        inputs=[]
        for i,r in enumerate(rows):
            q='%03d.jpg'%i
            blob=z.read(q)
            check(sha(blob)==r['sha'] and r['sha'] not in prev and r['country']=='CZ','duplicate or change')
            write(out/q,blob)
            inputs.append(dict(sha=r['sha'],path=str(out/q),country=r['country']))
    save(ROOT/'locked/fresh.inputs',inputs)
    print('staged',len(inputs))

if __name__=='__main__':main()
