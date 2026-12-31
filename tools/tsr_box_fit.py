"""Relative size and edge penalties for the isolated YOLOv8s refinement worker."""
from contextlib import contextmanager


def relative_fit(pred, truth):
    import torch
    import torch.nn.functional as F
    pred,truth=pred.float(),truth.float()
    size=(truth[:,2:]-truth[:,:2]).clamp(min=.5)
    ratio=(pred[:,2:]-pred[:,:2]).clamp(min=.01)/size
    # Equal penalty for half and double size. Use target scale for pixel displacements.
    delta=ratio.log()
    edges=(pred-truth)/torch.cat((size,size),1)
    def robust(values):
        return F.smooth_l1_loss(values,torch.zeros_like(values),beta=.1,reduction="none").mean(1,keepdim=True)
    return .25*robust(delta)+.25*robust(edges)


@contextmanager
def refine_boxes():
    import ultralytics
    from ultralytics.utils.loss import BboxLoss
    if ultralytics.__version__!="8.4.130":
        raise RuntimeError("Unvalidated loss API")
    original=BboxLoss.forward
    def weighted(self,pred_dist,pred_bboxes,anchor_points,target_bboxes,target_scores,
                 target_scores_sum,fg_mask,imgsz,stride):
        overlap,dfl=original(self,pred_dist,pred_bboxes,anchor_points,target_bboxes,
                             target_scores,target_scores_sum,fg_mask,imgsz,stride)
        weights=target_scores[fg_mask].sum(-1,keepdim=True)
        penalty=relative_fit(pred_bboxes[fg_mask],target_bboxes[fg_mask])
        return overlap+(weights*penalty).sum()/target_scores_sum,dfl
    BboxLoss.forward=weighted
    try:
        yield
    finally:
        BboxLoss.forward=original
