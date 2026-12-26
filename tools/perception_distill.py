"""Job-independent detector distillation. No business labels or model paths."""
VERSION="detector-kd-1"


def transfer_loss(student,teacher):
    """Align matching feature maps and optionally omit the extra fine teacher level."""
    import torch
    from torch.nn import functional as F
    extra=len(teacher["feats"])-len(student["feats"])
    if (not student["feats"] or extra not in (0,1)
            or any(a.shape[-2:]!=b.shape[-2:] for a,b in zip(student["feats"],teacher["feats"][extra:]))):
        raise ValueError("unaligned detector pyramid")
    off=teacher["feats"][0].shape[-2]*teacher["feats"][0].shape[-1] if extra else 0
    scores=teacher["scores"][:,:,off:].detach().float()
    logits=student["scores"].float()
    if logits.shape!=scores.shape or student["boxes"].shape!=teacher["boxes"][:,:,off:].shape:
        raise ValueError("teacher/student output mismatch")
    p=scores.sigmoid()
    confidence=p.amax(dim=1)
    mask=confidence.ge(.35)
    if not mask.any():
        return logits.sum()*0
    w=confidence[mask]
    truth=p.transpose(1,2)[mask]
    loss=F.binary_cross_entropy_with_logits(logits.transpose(1,2)[mask],truth,reduction="none").sum(-1)
    def bins(value):
        return value.transpose(1,2)[mask].float().reshape(len(w),4,-1)
    loc=F.kl_div(bins(student["boxes"]).log_softmax(-1),
                 bins(teacher["boxes"][:,:,off:].detach()).softmax(-1),reduction="none").sum(-1).mean(-1)
    return ((loss+.5*loc)*w).sum()/w.sum().clamp_min(1)


class Distill:
    def __init__(self,gt,teacher,student_names=None):
        if student_names is None or tuple(student_names)!=tuple(teacher.names[i] for i in range(len(teacher.names))):
            raise ValueError("distillation requires identical ordered classes")
        if teacher.training or any(p.requires_grad for p in teacher.parameters()):
            raise ValueError("teacher must be frozen")
        self.gt,self.teacher=gt,teacher
        self.calls=self.informative=0

    def __call__(self,preds,batch):
        import torch
        regular,items=self.gt(preds,batch)
        if not torch.is_grad_enabled():
            return regular,items
        with torch.no_grad():
            raw=self.teacher(batch["img"])[1]
        value=transfer_loss(preds,raw)
        if not torch.isfinite(value):
            raise RuntimeError("invalid distillation loss")
        self.calls+=1
        self.informative+=int(value.detach()>0)
        return regular+.25*value*batch["img"].shape[0]/regular.numel(),items
