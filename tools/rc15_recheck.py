"""Real-image support from the new regional detector, no labels supplied."""
from rc15_detect import *


def main():
    setup()
    import torch
    from rc11_common import lease,guard,verified
    from ultralytics import YOLO
    dest=ROOT/'euro'
    path=dest/'candidate.pt'
    verified(path,read(dest/'fit.json')['weight'])
    with lease(),torch.inference_mode(),ThreadPoolExecutor(3)as pool:
        model=YOLO(str(path))
        for name in sys.argv[1:]:
            rows=read(ROOT/'locked'/(name+'.inputs'))
            out=dest/(name+'.json')
            if out.exists():
                check(set(read(out))=={r['sha'] for r in rows},'image order')
                continue
            result={}
            for i in range(0,len(rows),9):
                part=rows[i:i+9]
                for t,img in zip(part,pool.map(decode,part)):
                    result[t['sha']]=views(model,img)
                if i%270==0:print(name,i,guard())
            check(len(result)==len(rows),'missing')
            save(out,result)
            print('done',name,len(rows),sha(out.read_bytes()))


if __name__=='__main__':main()
