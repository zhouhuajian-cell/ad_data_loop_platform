#!/usr/bin/env python3
"""Standalone Modular TSR 35-Class Semantic Engine (RC16sem).

Design:
- Default mode='lite': loads lightweight SignNet/whole/3x3-ensemble/weak experts (~0.8 GB VRAM, ~1.5 ms/box).
  Never loads DINOv2-Giant in lite mode.
- On-demand mode='full': lazy-loads DINOv2-Giant + visual-head.npz for offline precision mining / delivery
  (adds +10% recall on 3 rare weak classes), and supports release_giant() / context manager to immediately
  free ~2.3 GB VRAM back to CUDA when the batch finishes.
"""
import argparse
import gc
import json
import sys
from contextlib import contextmanager
from tsr_lite_v3 import refine_lite, regional, recover_zone
from pathlib import Path
import cv2
import numpy as np
import torch
import torch.nn.functional as F

RC15_ROOT = Path("/data/models/tsr_sign_global/runs/rc15-20261229")
GIANT_DIR = Path("/data/models/dinov2-giant")
PAIR_SHAS = (
    "83e3d7735aadf68139a5a7691129187e90111f2f171a6cd97fe13de28bed109c",
    "c12e527df856ac1341ea109542150cc7a4fdfd78d67c14b7147303568af8a04d",
)


def _wire_paths():
    for p in (
        RC15_ROOT / "code",
        RC15_ROOT / "weak",
        RC15_ROOT / "rare16",
        Path("/data/models/tsr_sign_global/runs/rc12_small_20261229/sign/code"),
        Path("/data/models/tsr_sign_global/runs/rc12_small_20261229/code"),
        Path("/data/models/tsr_sign_global/runs/tsr-recovery-rc8-20261227/pkg01"),
        Path("/data/models/tsr_sign_global/runs/v4-rc3-20261226"),
        Path("/data/models/tsr_sign_global/runs/v3-ro-20261226"),
    ):
        sp = str(p)
        if p.exists() and sp not in sys.path:
            sys.path.insert(0, sp)


class RC16SemanticEngine:
    """Modular 35-class TSR semantic classifier: default Lite, on-demand Full."""

    def __init__(self, default_mode: str = "lite", device: str = "cuda"):
        if default_mode not in ("lite", "full"):
            raise ValueError(f"Unsupported mode: {default_mode}")
        _wire_paths()
        from rc15_freeze import read
        from rc15_learn import OUT, load_model, SIGNS, TOP, INIT, WHOLE
        from rc15_weak import Expert
        from rc15_measure import CODES

        self.default_mode = default_mode
        self.device = torch.device(device)
        self.codes = list(CODES)

        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cuda.matmul.allow_tf32 = False

        # Load lightweight core models (~0.8 GB VRAM total)
        plan = {
            "base": (SIGNS / "run/final.pt", INIT),
            "whole": (TOP / "whole.pt", WHOLE),
        }
        for seed in (1501, 1502, 1503):
            for arm in ("control", "real", "extended"):
                key = f"{arm}{seed}"
                info = read(OUT / key / "done.json")
                plan[key] = (OUT / key / "model.pt", info["sha"])

        self.models = {k: load_model(*v).eval().to(self.device) for k, v in plan.items()}
        self.weak_models = [
            Expert(RC15_ROOT / "weak" / fname, pin).model.eval().to(self.device)
            for fname, pin in zip(("weak.pt", "second.pt"), PAIR_SHAS)
        ]

        # Lightweight DINOv2-S + linear probe-real.pt (~85 MiB VRAM) for exact fusion-guard parity
        from transformers import AutoModel

        self._dino_s = (
            AutoModel.from_pretrained(
                "/opt/ue5_releases/ae5cc6c-1797910931064/models",
                local_files_only=True,
                torch_dtype=torch.float16,
            )
            .to(self.device)
            .eval()
        )
        self._dino_mean = torch.tensor([0.485, 0.456, 0.406], device=self.device)
        self._dino_std = torch.tensor([0.229, 0.224, 0.225], device=self.device)
        probe_ck = torch.load(RC15_ROOT / "visual" / "probe-real.pt", map_location="cpu", weights_only=False)
        self._probe_mean = probe_ck["mean"].float().to(self.device)
        d_probe = self._probe_mean.numel()
        self._probe_head = torch.nn.Linear(d_probe, 36).to(self.device)
        self._probe_head.load_state_dict(probe_ck["state"])
        self._probe_head.eval()

        # Lazy-loaded DINOv2-Giant for Full mode only
        self._giant_net = None
        self._giant_head = None
        self._giant_mean = None
        self._giant_std = None
        if default_mode == "full":
            self._ensure_giant()

    def _ensure_giant(self):
        if self._giant_net is not None:
            return
        from transformers import AutoModel

        self._giant_net = (
            AutoModel.from_pretrained(
                str(GIANT_DIR),
                local_files_only=True,
                use_safetensors=True,
                torch_dtype=torch.bfloat16,
            )
            .to(self.device)
            .eval()
        )
        self._giant_head = dict(np.load(RC15_ROOT / "giant" / "visual-head.npz"))
        self._giant_mean = torch.tensor([0.485, 0.456, 0.406], device=self.device)
        self._giant_std = torch.tensor([0.229, 0.224, 0.225], device=self.device)

    def release_giant(self):
        """Immediately free DINOv2-Giant (~2.3 GB VRAM) when an offline Full batch finishes."""
        if self._giant_net is not None:
            del self._giant_net
            self._giant_net = None
            self._giant_head = None
            self._giant_mean = None
            self._giant_std = None
            gc.collect()
            if self.device.type == "cuda":
                torch.cuda.empty_cache()

    @contextmanager
    def full_session(self):
        """Context manager for offline precision mining / delivery batches using Full mode."""
        self._ensure_giant()
        try:
            yield self
        finally:
            if self.default_mode != "full":
                self.release_giant()

    @torch.inference_mode()
    def classify(self, image_bgr: np.ndarray, boxes: list, country: str = "AT", mode: str = None, qualities=None):
        """Classify detected sign boxes on a BGR image.

        Returns list of dicts: [{"box": [x0,y0,x1,y1], "code": str, "conf": float, "mode": "lite"|"full"}]
        """
        use_mode = (mode or self.default_mode).lower()
        if use_mode not in ("lite", "full"):
            raise ValueError(f"Unsupported mode: {use_mode}")
        if not boxes:
            return []

        from rc12_signnet import crop as tight_crop, normalize
        from rc15_weak_data import context as wide_crop
        from rc15_weak import tensors as weak_tensors
        from rc15_fused import recognize
        from rc15_accept import styled
        import rc16_rare

        n = len(boxes)
        crops = np.stack([tight_crop(image_bgr, b) for b in boxes], axis=0)
        wides = np.stack([wide_crop(image_bgr, b) for b in boxes], axis=0)

        sc = {}
        x_t = normalize(torch.from_numpy(crops.copy()).to(self.device))
        for k, net in self.models.items():
            sc[k] = net(x_t)[:, :36].softmax(1).cpu().numpy()
        y_t = weak_tensors(wides.copy()).to(self.device)
        for i, net in enumerate(self.weak_models):
            sc[f"weak{i}"] = net(y_t).softmax(1).cpu().numpy()

        for arm in ("real", "control", "extended"):
            sc[arm] = np.mean([sc[f"{arm}{sd}"] for sd in (1501, 1502, 1503)], axis=0)

        # Compute exact DINOv2-S linear probe score
        a_s = torch.from_numpy(crops.copy()).to(self.device).float().flip(3) / 255.0
        a_s = F.interpolate(
            ((a_s - self._dino_mean) / self._dino_std).permute(0, 3, 1, 2),
            size=(224, 224),
            mode="bicubic",
            align_corners=False,
        )
        with torch.autocast(self.device.type, dtype=torch.float16):
            y_s = self._dino_s(pixel_values=a_s).last_hidden_state.float()
        emb_s = F.normalize(
            torch.cat([F.normalize(y_s[:, 0], dim=1), F.normalize(y_s[:, 1:].mean(1), dim=1)], 1),
            dim=1,
        )
        v_s = F.normalize(emb_s - self._probe_mean, dim=1) * 16.0
        sc["probe"] = self._probe_head(v_s).softmax(1).cpu().numpy()

        if use_mode == "full":
            self._ensure_giant()
            a = torch.from_numpy(crops.copy()).to(self.device).float().flip(3) / 255.0
            a = F.interpolate(
                ((a - self._giant_mean) / self._giant_std).permute(0, 3, 1, 2),
                size=(168, 168),
                mode="bicubic",
                align_corners=False,
            )
            y = self._giant_net(pixel_values=a.bfloat16()).last_hidden_state.float()
            emb = F.normalize(
                torch.cat([F.normalize(y[:, 0], dim=1), F.normalize(y[:, 1:].mean(1), dim=1)], 1),
                dim=1,
            ).cpu().numpy().astype(np.float32)
            emb -= self._giant_head["mean"]
            emb /= np.linalg.norm(emb, axis=1, keepdims=True).clip(1e-4)
            style = np.c_[emb, np.ones(n, dtype=np.float32)] @ self._giant_head["beta"]
            raw_labels = styled(sc, boxes, style, "guarded")
        else:
            style = np.zeros((n, 36), dtype=np.float32)
            raw_labels = recognize(sc, boxes, "fusion-guard")

        row_stub = {"country": country, "boxes": [list(b) for b in boxes]}
        final_labels = rc16_rare.refine(row_stub, sc, style, raw_labels, crops)

        from rc16_abstain import bank, decide
        features = emb_s.cpu().numpy()
        similarity = (features @ bank().T).max(axis=1)
        blend_prob = 0.35 * sc["extended"] + 0.35 * sc["control"] + 0.30 * sc["real"]
        results = []
        for i, (b, code) in enumerate(zip(boxes, final_labels)):
            proposed = code
            code, reason = decide(code, self.codes, sc, i, similarity[i], style=style[i])
            if use_mode == "lite":
                code, reason = refine_lite(code, reason, self.codes, sc, i, b)
                if qualities is not None:
                    code, reason = regional(code, reason, country, image_bgr, b,
                                            features[i], qualities[i])
                    code, reason = recover_zone(code, reason, self.codes, features[i], qualities[i], country)
            cidx = self.codes.index(code) if code in self.codes else self.codes.index("Other")
            conf = float(max(blend_prob[i, cidx], sc["base"][i, cidx]))
            results.append({"box": [float(v) for v in b], "code": code, "conf": round(conf, 4),
                            "mode": use_mode, "decision": reason, "proposed": proposed})
        return results


def main():
    ap = argparse.ArgumentParser(description="RC16sem Modular TSR 35-Class Classifier (Lite/Full)")
    ap.add_argument("--image", required=True, help="Path to BGR image")
    ap.add_argument("--boxes", required=True, help="JSON list of [x0,y0,x1,y1] boxes")
    ap.add_argument("--country", default="AT")
    ap.add_argument("--mode", default="lite", choices=("lite", "full"))
    args = ap.parse_args()

    im = cv2.imread(args.image)
    if im is None:
        print(json.dumps({"ok": False, "error": f"Cannot read image: {args.image}"}, ensure_ascii=False))
        return 1
    boxes = json.loads(args.boxes)
    eng = RC16SemanticEngine(default_mode="lite")
    if args.mode == "full":
        with eng.full_session():
            res = eng.classify(im, boxes, country=args.country, mode="full")
    else:
        res = eng.classify(im, boxes, country=args.country, mode="lite")
    print(json.dumps({"ok": True, "mode": args.mode, "results": res}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
