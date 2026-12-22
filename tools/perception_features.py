"""Shared image representation and bidirectional local matching."""
import numpy as np


def describe(processor, model, device, images):
    import torch
    with torch.inference_mode():
        pixels = processor(images=images,return_tensors="pt",do_center_crop=False,
                           size={"height":224,"width":224}).pixel_values.to(device)
        tokens = model(pixel_values=pixels).last_hidden_state.float()
        return torch.nn.functional.normalize(tokens,dim=-1).cpu().numpy()


def similarities(reference, candidates):
    # Compare the same patches in both directions. A tiny matching background
    # fragment cannot explain the reference on its own.
    global_scores = candidates[:,0] @ reference[0]
    pairs = candidates[:,1:] @ reference[1:].T
    forward = pairs.max(axis=2).mean(axis=1)
    reverse = pairs.max(axis=1).mean(axis=1)
    local_scores = np.minimum(forward,reverse)
    return global_scores,local_scores


def rank(sim,appearance,local):
    return .50*sim + .25*appearance + .25*local
