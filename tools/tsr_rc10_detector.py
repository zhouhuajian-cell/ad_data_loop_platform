"""A two-arm P2 experiment. Different initialization, same GT budget and evaluation."""
import hashlib
import sys
from pathlib import Path
from tsr_country import digest
from tsr_rc9_detector import NAME,check as check_medium

MEDIUM="c7f910fe4f4b3982e03b5ce0850875af80e880174202c20f34c59d3dc8685638"
LARGE="73931941f22bf5d7d696759f32046152ebe417cdd9a1fe21f82b10f7c0294a6f"


def transform(batch,name,epoch):
    """Keep every label; alternate native, rescaled and shifted optical centers."""
    import torch.nn.functional as fn
    seed=int(hashlib.sha256(name.encode()).hexdigest()[:8],16)
    case=(seed+epoch)%3
    if not case:
        return
    im=batch["img"]
    h,w=im.shape[-2:]
    scale=.83 if case==1 else .72
    a,b=(max(32,int(k*scale//32)*32) for k in (h,w))
    nh,nw=(a,b) if case==1 else (h,w)
    top=round((nh-a)*(.3 if seed%2 else .7))
    left=round((nw-b)*(.4 if seed%5 else .6))
    shrunk=fn.interpolate(im,size=(a,b),mode="bilinear",align_corners=False)
    batch["img"]=fn.pad(shrunk,(left,nw-b-left,top,nh-a-top),value=114/255)
    boxes=batch["bboxes"]
    boxes.mul_(boxes.new_tensor([b/nw,a/nh,b/nw,a/nh]))
    boxes[:,:2].add_(boxes.new_tensor([left/nw,top/nh]))


class Arm:
    transform=staticmethod(transform)

    def __init__(self,key):
        if key not in ("rc10m","rc10l"):
            raise ValueError(key)
        self.large=key=="rc10l"
        self.version="front-sign-rc10.1-"+key[-1]
        self.rate=.00028 if self.large else .000065
        self.size=1152 if self.large else 1536
        self.code=digest(Path(__file__))

    def arch(self):
        from tsr_rc5_detector import architecture
        return architecture().replace("v8m-","v8l-") if self.large else architecture()

    def check(self,model):
        if not self.large:
            return check_medium(model)
        if (model.model[-1].nc!=1 or list(model.names.values())!=[NAME] or
                [int(i) for i in model.stride]!=[4,8,16,32] or model.yaml.get("scale")!="l"):
            raise ValueError("expected large P2 sign model")

    def build(self,source):
        if not self.large:
            self.check(source)
            return source
        from ultralytics.nn.tasks import DetectionModel
        model=DetectionModel(self.arch(),nc=1,verbose=False)
        for i in range(10):
            if type(source.model[i])!=type(model.model[i]):
                raise ValueError("unexpected layer")
            model.model[i].load_state_dict(source.model[i].state_dict(),strict=True)
        model.names={0:NAME}
        self.check(model)
        return model

    def verify(self,data,pin):
        from tsr_rc10_data import verify10
        return verify10(data,pin)


if __name__=="__main__":
    import tempfile
    from tsr_rc10_scope import local,HOME,ROOT,new_dir
    from tsr_rc8_train import train
    local()
    temp=HOME/"ipc"
    temp.mkdir(exist_ok=True)
    if temp.resolve()!=temp or temp.stat().st_dev!=HOME.stat().st_dev:
        raise ValueError("unsafe IPC cache")
    tempfile.tempdir=str(temp)
    key,mode,pin,folder=sys.argv[1:]
    arm=Arm(key)
    if mode not in ("cpu","probe","fit"):
        raise ValueError("invalid mode")
    source=Path("/opt/ad_mining/yolov8l-worldv2.pt") if arm.large else ROOT/"tsr-single-rc9-20261227/trial1/fit/fit/weights/best.pt"
    train(HOME/"data1",pin,source,LARGE if arm.large else MEDIUM,new_dir(HOME/folder),mode,
          workers=2,single_front=True,variant=arm)
