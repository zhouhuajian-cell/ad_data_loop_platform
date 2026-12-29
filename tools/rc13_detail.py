"""Second pass diagnostics. Pin input SHAs, compare detection candidates before thresholding."""
import json,sys
from pathlib import Path
from rc13_eval import load,train,assess,digest,short_side,iou,TARGET,check

MODES=['M','MLD','MLFD']
PINS={'background':'a695fa2ce5fe812a71ea463c083c3ba55c3f11d3982455813e4a30cf01de1e6f',
      'calibration':'52d37a766850367dfa8070402c5dcadbd7cd6c3305c73d2051ab970ab0ca3d22',
      'native':'ba2e3750861b1de8978507da20a81ebb999dc4575e8a35b7942ea1ea0e009d26',
      'external':'c82182934f415f191ffe0a0f73b5ae840ebae2bd7b974a02592675ae790ec692'}


def main(home):
    for name,key in PINS.items():
        check(digest(home/('detail-'+name+'.jsonl'))==key,'detail drift')
    dev=list(load(home,'calibration',True))+list(load(home,'background',True))
    cfg={m:train(dev,m) for m in MODES[1:]}
    out=dict(configs=cfg,tables={},coverage={})
    for name in ('native','external'):
        rows=list(load(home,name,True))
        tab=assess(rows,cfg,MODES)
        out['tables'][name]=tab
        for cc in TARGET:
            ceiling=[]
            for t,_,ds,l,f in rows:
                if t['country']!=cc:continue
                pool=[b['box'] for b in ds+l]+[b[:4] for b in f]
                ceiling.extend(max([iou(b,c) for c in pool] or [0])>=.5
                               for b in t['labels']['front'] if short_side(b)>=24)
            out['coverage'][name+cc]=[sum(ceiling),len(ceiling)]
            print(name,cc,'raw',sum(ceiling),len(ceiling))
            for mode in MODES:
                v=tab[cc+'/'+mode+'/combined']
                print(mode,round(v['p']*100,2),round(v['r']*100,2))
    (home/'detail.json').write_text(json.dumps(out,allow_nan=False),encoding='utf8')


if __name__=='__main__':main(Path(sys.argv[1]))
