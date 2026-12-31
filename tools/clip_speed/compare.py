import urllib.request,urllib.parse,time,json
def read(**q):
    url='http://127.0.0.1:8010/api/clip-flow?'+urllib.parse.urlencode(q)
    t=time.monotonic()
    with urllib.request.urlopen(url,timeout=25) as r:data=json.load(r)
    assert data['ok']
    return data,round((time.monotonic()-t)*1000,1)
for project in ['Oversea_南美','Oversea_东南亚','TH_2M','RU_compensate_2026']:
    for page in (1,2):
        q=dict(project=project,page=page,scope='accepted',dim='time',tag_filters='[]')
        a,t=read(**q)
        b,u=read(**q,view='cards')
        assert all(a[k]==b[k] for k in ('items','page','total','page_size','project','scope','projects'))
        print(project,page,a['total'],t,u)
    q=dict(project=project,scope='accepted',all_dims=1)
    a,t=read(**q)
    b,u=read(**q,view='options')
    assert a['dimensions']==b['dimensions']
    print('options',t,u)
