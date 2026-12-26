"""RC3: local panel appearance + a wider view for ads, text and mounting hardware."""
from pathlib import Path
import numpy as np
from PIL import Image

if __package__:
    from .tsr_v4_faces import Encoder, crop, evidence, KINDS
else:
    from tsr_v4_faces import Encoder, crop, evidence, KINDS

VERSION="tsr-front-1.1-rc3"
REAR_VERSION="tsr-rear-real-1.1-rc3"


class ContextEncoder:
    def __init__(self,backbone,device):
        if __package__:
            from .perception_engine import ObjectEncoder
        else:
            from perception_engine import ObjectEncoder
        self.local=Encoder(backbone,device)
        self.context=ObjectEncoder({})

    def encode(self,panel,context):
        if len(panel)!=len(context):
            raise ValueError("unpaired context")
        if not panel:
            return np.empty((0,1920),np.float32)
        local=self.local.encode(panel)
        semantic=[]
        for i in range(0,len(context),4):
            images=[Image.fromarray(c) for c in context[i:i+4]]
            semantic.append(self.context.features(images).float().cpu().numpy())
        return np.column_stack((local*.65,np.concatenate(semantic)*.76))


class ContextVerifier:
    def __init__(self,face_path,backbone,device="cpu",rear=None):
        with np.load(Path(face_path),allow_pickle=False) as params:
            if str(params["version"])!=VERSION or tuple(params["kinds"])!=KINDS:
                raise ValueError("wrong face model")
            self.params={k:params[k] for k in ("mean","coef")}
        with np.load(Path(rear),allow_pickle=False) as params:
            if str(params["version"])!=REAR_VERSION:
                raise ValueError("wrong rear model")
            self.rear={k:params[k] for k in ("mean","coef")}
        if (self.params["coef"].shape!=(1921,4) or self.params["mean"].shape!=(1920,)
                or self.rear["coef"].shape!=(769,2) or self.rear["mean"].shape!=(768,)):
            raise ValueError("bad RC3 feature dimensions")
        self.encoder=ContextEncoder(backbone,device)

    def predict(self,bgr,hits):
        x=self.encoder.encode([crop(bgr,h["box"]) for h in hits],
                              [crop(bgr,h["box"],.48) for h in hits])
        logits=evidence(x,self.params)
        support=evidence(x[:,:768]/.65,self.rear)
        for h,r in zip(hits,support):
            h["rear_margin"]=float(r[1]-r[0])
        return logits
