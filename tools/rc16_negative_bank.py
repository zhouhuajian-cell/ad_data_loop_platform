"""Build a versioned hard negative bank on a verified local release disk."""
from pathlib import Path
import json
import hashlib
import numpy as np
import cv2
import sys
import torch
import torch.nn.functional as F
from tsr_sem_rc16 import RC16SemanticEngine


def features(net, crops):
    x = torch.from_numpy(np.stack(crops)).to(net.device).float().flip(3) / 255
    x = F.interpolate(((x-net._dino_mean)/net._dino_std).permute(0,3,1,2),
                      (224,224), mode="bicubic", align_corners=False)
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
        y = net._dino_s(pixel_values=x).last_hidden_state.float()
        return F.normalize(torch.cat([F.normalize(y[:,0],dim=1),
                                      F.normalize(y[:,1:].mean(1),dim=1)],1),dim=1).cpu().numpy()


if __name__ == "__main__":
    from rc10_frame import isolate
    isolate()
    net = RC16SemanticEngine()
    from rc12_signnet import crop
    rows = json.loads((Path(sys.argv[1]) / "rows.json").read_bytes())
    assert len(rows) == 6
    crops, manifest = [], []
    for row in rows:
        raw = Path(row["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["sha256"]
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), 1)
        upper, lower = sorted([h["box"] for h in row["hits"]], key=lambda b:b[1])
        assert upper[1] < lower[1]
        crops.append(crop(im, upper))
        manifest.append(dict(sha=row["sha256"], box=upper, label="Other",
                             family="falling_rocks", group="RO-single-sequence"))
        print(Path(row["path"]).name, net.classify(im,[upper,lower],country="RO"))
    bank = features(net,crops)
    print((bank @ bank.T).round(3))
    Path("negatives.json").write_text(json.dumps(manifest,indent=2))
    np.save("rc16_rocks.npy", bank, allow_pickle=False)
    print(hashlib.sha256(Path("rc16_rocks.npy").read_bytes()).hexdigest())
