from pathlib import Path
import hashlib,numpy as np,faiss
faiss.omp_set_num_threads(1)
p=Path('/data/avsynth/experiments/vru-heads-20261231/private/shadow-shard')
f=p/'SQ8.faiss'
assert hashlib.sha256(f.read_bytes()).hexdigest()==__import__('json').loads((p.parent.parent/'capacity.json').read_bytes())['hashes']['SQ8.faiss']
index=faiss.read_index(str(f))
assert index.code_size==index.d==1152 and index.sq.qtype==faiss.ScalarQuantizer.QT_8bit
a=faiss.vector_to_array(index.sq.trained).reshape(2,1152)
assert np.all(a[1]>0)
b=a.astype('<f4').tobytes()
print(hashlib.sha256(b).hexdigest())
Path('sq8.cal').write_bytes(b)
x=np.memmap(p/'original.f16',mode='r',dtype='<f2').reshape(-1,1152)[:200].astype('f')
x/=np.linalg.norm(x,axis=1,keepdims=True)
z=np.clip((x-a[0])/a[1]*255,0,255).astype('uint8')
print('code difference',np.count_nonzero(z!=index.sa_encode(x)), 'decode max',float(abs(index.sa_decode(z)-(a[0]+(z.astype('f')+.5)*a[1]/255)).max()))
