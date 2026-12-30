from train import *
import csv,sys
def review(version):
    p=V/version
    report=load(D/'new.json')
    if report['version']!=version or report['rank_sha']!=digest('rank_heads.py'):raise ValueError('unverified')
    labels=load(D/'ranking_review.json')
    assert set(labels)==set(report['blind'])
    panel,_,_=data();cats=panel['classes']
    assert not {group(r['seg']) for r in panel['rows']}.intersection(group(r['segment']) for r in report['hits'])
    out=[]
    for cc in ['ALL','AT','RO']:
        for v in ['text','selected']:
            for j,cat in enumerate(cats):
                seq=[r for r in report['hits'] if r['variant']==v and r['category']==cat and cc in ('ALL',r['country'])]
                seen=set();yes=unknown=0
                for r in seq:
                    if len(seen) and group(r['segment']) in seen:raise ValueError('duplicate group')
                    seen.add(group(r['segment']))
                    tags,_,ambig=labels[r['sha']].partition('?')
                    yes+=int('prmct'[j] in tags);unknown+=int('prmct'[j] in ambig)
                out.append([cc,v,cat,len(seq),yes,unknown,yes/len(seq) if len(seq) else None])
    buf=io.StringIO()
    w=csv.writer(buf);w.writerow(['country','variant','category','reviewed','positive','unknown','confirmed_fraction'])
    w.writerows(out)
    put(p/'retrieval.csv',buf.getvalue().encode('utf-8-sig'))
    save(p/'retrieval.json',dict(model=version,covered=report['covered'],unique_frames=len(labels),
         groups=len({group(r['segment']) for r in report['hits']}),review=digest(D/'ranking_review.json'),
         panel=digest(D/'new.json'),report=digest(p/'retrieval.csv'),source='assistant_visual_experiment_only',
         code={n:digest(n) for n in ['rank_heads.py','new_panel.py','review_ranking.py']}))
    for row in out:print(*row)
if __name__=='__main__':review(sys.argv[1])
