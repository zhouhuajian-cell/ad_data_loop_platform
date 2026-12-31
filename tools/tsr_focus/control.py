from multi import *
import panel
assert idle()
torch.cuda.set_per_process_memory_fraction(.25);torch.set_num_threads(2);cv2.setNumThreads(1)
net=Shadow()
root=Path('/mnt/to_label_new/05_tlts/overseas_tsr/20261231_overseas_tsr_pre-label_7898')
allkeys=[]
frames=0
for i,f in enumerate(sorted(Path('crop').glob('*.json'))):
 if f.stem[:2] not in ('06','08','09','07'):continue
 rec=json.load(open(f))
 path=(root/rec['file']).resolve()
 if not path.is_file() or root not in path.parents:continue
 if frames%24==0:assert idle()
 buf=path.read_bytes()
 if hashlib.sha256(buf).hexdigest()!=rec['sha']:continue
 im=cv2.imdecode(np.frombuffer(buf,np.uint8),1)
 frames+=1
 boxes=[];qs=[];ids=[]
 for j,(l,t,r,b,p,_) in enumerate(rec['boxes']):
  if min(r-l,b-t)<12:continue
  boxes.append(list(map(round,[l,t,r,b])));qs.append(p);ids.append(f.stem+'_'+str(j))
 if not ids:continue
 out=net.run(im,boxes,qs)
 allkeys.extend([[key,o,n] for key,(o,n) in zip(ids,out)])
print(frames,len(allkeys))
print(Counter((o,n) for _,o,n in allkeys if o!=n))
Path('control.local').write_text(json.dumps(allkeys))
panel.sheet('guardcheck',[k for k,o,n in allkeys if n in C and (n!=o or n==C[0])],64)
