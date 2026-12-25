"""Unified Global TSR Classifier + Lightweight Per-Country Prototype Calibration (~300KB/country).

Architecture:
  - Single shared visual backbone (SigLIP-SO400M + DINOv2-Small, resident once on GPU)
  - Global unified 34+1 classifier head (shared across countries)
  - Lightweight per-country Prototype Bank (`prototypes_v1.pt`, ~300KB) that can be:
      (a) Extracted from an existing fine-tuned checkpoint (e.g. SK V3), OR
      (b) Bootstrapped zero-shot directly from a new country's `country_spec.json` PNG templates!
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image
import torch
import torch.nn.functional as F


def export_prototypes_from_ckpt(ckpt_path, out_path, country="SK"):
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    labels = ckpt["labels"]
    protos = F.normalize(ckpt["protos"].float(), dim=-1)
    payload = dict(
        version="tsr-proto-1.0.0",
        country=country,
        created_at=time.strftime("%Y-%m-%d %H:%M:%S"),
        backbone="siglip-so400m+dinov2-small",
        siglip_path=ckpt["siglip_path"],
        dino_path=ckpt["dino_path"],
        d_in=int(ckpt["d_in"]),
        temp=float(ckpt["temp"]),
        labels=labels,
        prototypes=protos.half(),
    )
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    torch.save(payload, out_p)
    kb = out_p.stat().st_size / 1024.0
    sha = hashlib.sha256(out_p.read_bytes()).hexdigest()[:16]
    print(f"Exported {country} prototype bank ({len(labels)} classes, {kb:.1f} KB, sha={sha}) -> {out_p}", flush=True)


def bootstrap_country_prototypes(spec_path, out_path, base_ckpt="/data/models/sk_tsr_v3/sk_tsr_v3.pt"):
    """Zero-shot cold-start: compute L2-normalized SigLIP+DINOv2 prototypes directly from a country's PNG templates."""
    from transformers import AutoImageProcessor, AutoModel, AutoProcessor

    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    base = torch.load(base_ckpt, map_location="cpu", weights_only=False)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    sig_proc = AutoProcessor.from_pretrained(base["siglip_path"], local_files_only=True)
    sig_model = AutoModel.from_pretrained(base["siglip_path"], local_files_only=True, torch_dtype=torch.float16).to(device).eval()
    dino_proc = AutoImageProcessor.from_pretrained(base["dino_path"], local_files_only=True)
    dino_model = AutoModel.from_pretrained(base["dino_path"], local_files_only=True, torch_dtype=torch.float16).to(device).eval()

    lib_root = Path(spec.get("template_root", "/data/tsr_library_v2"))
    labels, proto_vecs = [], []
    for cls, info in sorted((spec.get("classes") or {}).items()):
        imgs = []
        for rel in info.get("templates") or []:
            p = lib_root / rel
            if not p.is_file():
                continue
            im = Image.open(p).convert("RGBA")
            for bg_col in ((155, 168, 180, 255), (90, 105, 120, 255)):
                bg = Image.new("RGBA", (int(im.width * 1.25), int(im.height * 1.25)), bg_col)
                bg.paste(im, ((bg.width - im.width) // 2, (bg.height - im.height) // 2), im)
                imgs.append(bg.convert("RGB"))
        if not imgs:
            continue
        inp1 = sig_proc(images=imgs, return_tensors="pt").to(device)
        inp1["pixel_values"] = inp1["pixel_values"].to(torch.float16)
        inp2 = dino_proc(images=imgs, return_tensors="pt").to(device)
        inp2["pixel_values"] = inp2["pixel_values"].to(torch.float16)
        with torch.inference_mode():
            v1 = F.normalize(sig_model.get_image_features(**inp1).float(), dim=-1)
            out2 = dino_model(**inp2).last_hidden_state
            v2 = F.normalize(torch.cat([out2[:, 0], out2[:, 1:].mean(dim=1)], dim=1).float(), dim=-1)
            X = F.normalize(torch.cat([v1 * 0.75, v2 * 0.66], dim=1), dim=-1)
            proto = F.normalize(X.mean(dim=0), dim=-1).cpu()
        labels.append(cls)
        proto_vecs.append(proto)

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    torch.save(dict(
        version="tsr-proto-1.0.0-zeroshot",
        country=spec["country"],
        region=spec.get("region", ""),
        created_at=time.strftime("%Y-%m-%d %H:%M:%S"),
        backbone="siglip-so400m+dinov2-small",
        siglip_path=base["siglip_path"],
        dino_path=base["dino_path"],
        labels=labels,
        prototypes=torch.stack(proto_vecs).half(),
    ), out_p)
    print(f"Bootstrapped zero-shot prototypes for {spec['country']} ({len(labels)} classes, {out_p.stat().st_size/1024:.1f} KB) -> {out_p}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("export-from-ckpt")
    p1.add_argument("ckpt"); p1.add_argument("out"); p1.add_argument("--country", default="SK")
    p2 = sub.add_parser("bootstrap")
    p2.add_argument("spec"); p2.add_argument("out")
    args = ap.parse_args()
    if args.cmd == "export-from-ckpt":
        export_prototypes_from_ckpt(args.ckpt, args.out, args.country)
    elif args.cmd == "bootstrap":
        bootstrap_country_prototypes(args.spec, args.out)
