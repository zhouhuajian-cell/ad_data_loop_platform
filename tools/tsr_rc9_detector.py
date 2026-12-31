"""One foreground class. Preserve the RC5 localizer and all shared feature tensors."""
NAME="traffic sign"
VERSION="tsr-front-single-4.0-rc9"
ACTIVE=(0,1,2,3,4)


def check(model):
    from torch import nn
    head=model.model[-1]
    if (head.nc!=1 or list(model.names.values())!=[NAME] or
            [int(v) for v in model.stride]!=[4,8,16,32] or
            len(head.cv3)!=4 or any(not isinstance(layer[-1],nn.Sequential) or
            len(layer[-1])!=4 or layer[-1][0].out_channels!=len(ACTIVE) or
            not isinstance(layer[-1][2],nn.MaxPool3d) or
            layer[-1][2].kernel_size!=(len(ACTIVE),1,1) for layer in head.cv3)):
        raise ValueError("not a single-foreground P2 detector")


def transfer(parent):
    from torch import nn
    from ultralytics.nn.tasks import DetectionModel
    from tsr_rc5_detector import architecture,check_model
    check_model(parent)
    child=DetectionModel(architecture(),nc=1,verbose=False)
    child.names={0:NAME}
    old=parent.state_dict()
    new=child.state_dict()
    keys={f"model.{len(child.model)-1}.cv3.{level}.2.{part}"
          for level in range(4) for part in ("weight","bias")}
    if set(old)!=set(new) or {k for k in new if old[k].shape!=new[k].shape}!=keys:
        raise ValueError("unexpected transfer topology")
    # Maxout preserves the best active logit at each location exactly at transfer.
    # Pool across channels only. The loss and inference see one foreground channel.
    for i,branch in enumerate(child.model[-1].cv3):
        key=f"model.{len(child.model)-1}.cv3.{i}.2."
        width=branch[-1].in_channels
        branch[-1]=nn.Sequential(nn.Conv2d(width,len(ACTIVE),1),
                                 nn.Unflatten(1,(1,len(ACTIVE))),
                                 nn.MaxPool3d((len(ACTIVE),1,1)),nn.Flatten(1,2))
        for part in ("weight","bias"):
            x=old.pop(key+part)
            if x.shape[0]!=7:
                raise ValueError("unexpected source head")
            old[key+"0."+part]=x[list(ACTIVE)]
    child.load_state_dict(old,strict=True)
    check(child)
    return child
