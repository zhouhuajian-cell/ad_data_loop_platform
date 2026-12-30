from common import *
import pyarrow as pa,pyarrow.parquet as pq,faiss,sys
faiss.omp_set_num_threads(1)
def build():
 out=Path('private/shadow-shard');out.mkdir(exist_ok=False)
 parts=['train','dev','test03','test05'];meta=[];ids=[];spans={};paths=[];offset=0
 with (out/'original.f16').open('xb') as f:
  for k in parts:
   rows,a,_=restore(k)
   assert a.dtype==np.dtype('<f2') and len(rows)==len(a)
   a.tofile(f)
   for cc,seg,pos,st,h,path in rows:
    g=spans.setdefault(seg,len(spans))
    meta.append((offset,cc,g,pos,int(st.split(':')[0]),int(st.split(':')[1]),bytes.fromhex(h),Path(path).name))
    offset+=1
 n=len(meta);dim=1152
 schema=pa.schema([('row',pa.uint32()),('cc',pa.string()),('segment',pa.uint32()),('pos',pa.uint32()),('size',pa.uint64()),('mtime',pa.uint64()),('sha',pa.binary(32)),('name',pa.string())])
 pq.write_table(pa.Table.from_arrays(list(zip(*meta)),schema=schema),out/'frames.parquet',compression='zstd',row_group_size=32768)
 pq.write_table(pa.table({'segment':list(spans.values()),'source':list(spans)}),out/'segments.parquet',compression='zstd')
 assert pq.read_table(out/'frames.parquet').num_rows==n
 # Validate that every original source path really is recoverable from the compact columns.
 for k in parts:
  for _,seg,pos,st,h,path in read(P/(k+'.json')):
   assert path==str(Path(seg)/Path(path).name),path
 q=norm(np.load(P/'prompts.npy').astype('f'))
 x=np.memmap(out/'original.f16',dtype='<f2',shape=(n,dim),mode='r')
 start=time.monotonic();z=norm(np.array(x,dtype='f'))
 ref=np.argsort(-(q@z.T),axis=1)[:,:100]
 print('exact',time.monotonic()-start,flush=True)
 base=dict(n=n,d=dim,prompts=len(q),shards=1,version=VER,parts=parts)
 def stats(name,index):
  path=out/(name+'.faiss')
  faiss.write_index(index,str(path))
  index=faiss.read_index(str(path))
  start=time.monotonic()
  _,a=index.search(q,2000)
  search=time.monotonic()-start
  record=dict(bytes=path.stat().st_size,bulk_ms=1000*search)
  for k in [100,500,2000]:
   recalls=[];ts=time.monotonic()
   for i,r in enumerate(a[:,:k]):
    cand=norm(x[r].astype('f'));order=r[np.argsort(-(cand@q[i]))[:100]]
    recalls.append(len(set(order)&set(ref[i]))/100)
   record[str(k)]=[float(np.mean(recalls)),float(min(recalls)),(time.monotonic()-ts)*1000]
  base[name]=record;print(name,record,flush=True)
 rng=np.random.default_rng(61231);fit=z[rng.choice(n,16384,replace=False)]
 for name,idx in [('SQ8',faiss.IndexScalarQuantizer(dim,faiss.ScalarQuantizer.QT_8bit,faiss.METRIC_INNER_PRODUCT)),('PQ96',faiss.IndexPQ(dim,96,8,faiss.METRIC_INNER_PRODUCT)),('PQ192',faiss.IndexPQ(dim,192,8,faiss.METRIC_INNER_PRODUCT))]:
  if hasattr(idx,'pq'):idx.pq.cp.niter=10
  idx.train(fit);idx.add(z);stats(name,idx)
 base['files']={p.name:p.stat().st_size for p in out.iterdir()}
 base['hashes']={p.name:hashfile(p) for p in out.iterdir()}
 dump(Path('capacity.json'),base)
if __name__=='__main__':build()
