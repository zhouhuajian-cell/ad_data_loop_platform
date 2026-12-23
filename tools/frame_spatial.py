"""Visible spatial evidence for image retrieval. Inputs are semantic masks."""
import numpy as np


def supported(mask, surface):
    """Find targets whose lower edge touches a specified surface."""
    import cv2
    n, ids, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    found = []
    for i in range(1, n):
        x, y, w, h, area = map(int, stats[i])
        if h < 10 or area < 30 or y+h >= mask.shape[0]:
            continue
        # A small contact band allows for occlusion and gaps between stripes.
        pad = max(2, round(.2*w))
        patch = surface[y+h-1:y+h+max(3, round(.14*h)), max(0,x-pad):x+w+pad]
        if patch.size and patch.mean() >= .12:
            found.append([x,y,x+w,y+h])
    return found


def lateral(mask):
    """Generate broad pose proposals. Width alone cannot establish a fall."""
    import cv2
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    return [[int(x),int(y),int(x+w),int(y+h)] for x,y,w,h,a in stats[1:n]
            if a>=75 and w>=1.35*h]


class SpatialVerifier:
    """Load local segmentation weights once per offline verification run."""

    def __init__(self, model_path, device="cuda"):
        import torch
        from transformers import Mask2FormerForUniversalSegmentation, Mask2FormerImageProcessor
        from perception_pipeline import service_endpoint
        self.device = "cpu" if service_endpoint() else device
        self.dtype = torch.float16 if device.startswith("cuda") else torch.float32
        if __package__:
            from .perception_engine import mask_model
        else:
            from perception_engine import mask_model
        self.model = mask_model(model_path, device,self.dtype)
        self.processor = Mask2FormerImageProcessor.from_pretrained(model_path, local_files_only=True)
        self.classes = {name: int(k) for k, name in self.model.config.id2label.items()}

    def evidence(self, image, target, surfaces):
        """Return source-coordinate regions for review, never ground-truth boxes."""
        import torch
        width, height = 896, 512
        pixels = self.processor(images=image.resize((width, height)), do_resize=False,
                                return_tensors="pt")["pixel_values"]
        with torch.inference_mode():
            result = self.model(pixel_values=pixels.to(self.device, dtype=self.dtype))
            labels = self.processor.post_process_semantic_segmentation(
                result, target_sizes=[(height, width)]
            )[0].cpu().numpy()
        def scale(box):
            return [round(v * ratio) for v, ratio in zip(
                box, (image.width / width, image.height / height) * 2
            )]
        mask = labels == self.classes[target]
        support = np.isin(labels, [self.classes[name] for name in surfaces])
        return {"contact": [scale(b) for b in supported(mask, support)],
                "lateral": [scale(b) for b in lateral(mask)]}
