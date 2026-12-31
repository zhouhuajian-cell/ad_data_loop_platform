import sys,threading,urllib.request,json,time,statistics,concurrent.futures
sys.path.extend(['/opt/ue5_synth/dashboard','/opt/ue5_synth/tools'])
def test(port):
    base='http://127.0.0.1:%s/api/frame-screen?id=1f4c8401b82b42e691cc183e8aaab991&'%port
    def fetch(q):
        t=time.perf_counter()
        with urllib.request.urlopen(base+q,timeout=25) as r:
            b=r.read()
            if 'thumb' in q:assert b[:2]==b'\xff\xd8' and 'max-age' in r.headers['Cache-Control']
        return b,(time.perf_counter()-t)*1000
    def page(n):
        data,ms=fetch('page=%s&filter_label=&sort=score_desc'%n)
        job=json.loads(data)['job']
        assert job['filtered']==62461 and len(job['rows'])==(1 if n==4165 else 15)
        return job,ms
    job,_=page(1)
    def stats(v):return [round(statistics.median(v),2),round(sorted(v)[int(.95*len(v))],2),round(max(v),2)]
    print('pages',stats([page(n)[1] for n in [1,2,2100,4165]*6]))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        def images(n):
            t=time.monotonic()
            job,_=page(n)
            timings=list(pool.map(lambda row:fetch('image='+row['sha256']+'&thumb=1')[1],job['rows']))
            print('15 images',n,stats(timings),'wall ms',round((time.monotonic()-t)*1000,2))
        images(1);images(2);images(2)
if __name__=='__main__':
    if len(sys.argv)>1:test(int(sys.argv[1]))
    else:
        import server
        with server.ThreadingHTTPServer(('127.0.0.1',0),server.H) as srv:
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            test(srv.server_port)
            srv.shutdown()
