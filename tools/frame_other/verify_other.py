from stage_other import *
import sys,json,urllib.request,collections,gc
sys.path.extend([str(P),str(P.parent/'tools')])
import mining_order as order,frame_screen as screen,frame_delivery,frame_results as views,fine35
def test():
    for tag in ('Other','OTHER'):
        for labels in [[tag],[tag,tag],[tag,'Ban_Stop'],['Ban_Stop','Warning_Child',tag],['Ban_Stop']]:
            r={'hits':[{'label':k,'score':.95} for k in labels],'sha256':'a'*64,'path':'x.jpg'}
            keys=set(labels)-{tag} or {tag}
            assert order.frame_labels(r)==keys
            for sort in order.ORDERS:
                assert bool(order.frames([r],sort,tag))==(tag in keys)
            assert len(r['hits'])==len(labels)
    stats={}
    for db in screen.ROOT.glob('*/fine35-2.sqlite3'):
        folder=db.parent
        state=screen.status(folder)
        rows=screen.load(folder/'rows.json')
        fine35.attach(folder,state,rows)
        codes=set(state['fine35']['classes'])-{'Other'}
        assert len(codes)==34
        expected=collections.Counter()
        valid=set();mixed=0;old=0
        for r in rows:
            labels={h['label'] for h in r['hits']}
            expected.update(labels&codes)
            if 'Other' in labels:
                old+=1
                if labels&codes:mixed+=1
                elif labels=={'Other'}:valid.add(r['sha256'])
        assert len(valid)+mixed==old
        assert {r['sha256'] for r in order.frames(rows,'score_desc','Other')}==valid
        del rows
        gc.collect()
        print(folder.name,len(valid),mixed,old,flush=True)
        for fn in (views.fast_detail,views.detail):
            page=fn(screen,folder,1,'Other','score_desc')
            assert page['filtered']==page['label_counts']['Other']==len(valid)
            assert all(page['label_counts'][k]==expected[k] for k in codes)
            assert all(r['sha256'] in valid for r in page['rows'])
        excluded=set(screen.load(folder/'excluded.json')) if (folder/'excluded.json').exists() else set()
        assert set(frame_delivery.candidates(screen,folder,state['config'],'Other'))==valid-excluded
        stats[folder.name]=[len(valid),mixed,old]
    Path('counts.json').write_text(json.dumps(stats))
def live():
    for job,(n,mixed,old) in json.loads(Path('counts.json').read_bytes()).items():
        for q in ('','&sort=score_desc&page='+str(max(1,(n+14)//15))):
            with urllib.request.urlopen('http://127.0.0.1:8010/api/frame-screen?id='+job+'&filter_label=Other'+q,timeout=25) as response:
                p=json.load(response)['job']
            assert p['filtered']==p['label_counts']['Other']==n
            assert all(h['label']=='Other' for r in p['rows'] for h in r['hits'])
        print(job,n,'OK')
if __name__=='__main__':
    live() if 'live' in sys.argv else test()
