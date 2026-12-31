from stage3 import *
sys.path.append(str(T))
import candidate,torch,cv2
torch.set_num_threads(2);cv2.setNumThreads(1)
torch.cuda.set_per_process_memory_fraction(.35)
job=ID
state=json.loads((D/job/'status.json').read_bytes())
rows=json.loads((D/job/'rows.json').read_bytes())
assert state['state']=='review'
print(candidate.run_job(W/job,rows,state['config']['tsr_route']['sha256'],mode='lite'))
