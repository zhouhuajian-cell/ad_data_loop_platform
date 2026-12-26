"""TSR Simulation Engine v2.0.0 (tsr-sim-2.0.0).

Production-grade photorealistic traffic sign replacement built on top of
tsr_engine 1.10.0 panel geometry recovery:
  - P0 roadside slot hygiene (vehicle-overlap & fisheye-edge rejection)
  - 2x supersampled 3-vertex triangle affine & 4-corner homography (zero jaggies/skew)
  - Hue-locked luminance + backlit chroma matching + 2D directional shading
  - Leaking old-border guard & tilted-circle guard
  - Selective SD1.5 Inpainting local relighting (non-text icon classes only, fp16)
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

VERSION = "tsr-sim-2.0.0"
BASE_ENGINE = "tsr_engine 1.10.0"
SD15_MODEL_DIR = "/data/models/sd15-inpaint"
SD_PKGS_DIR = "/tmp/sd_pkgs"

# Classes containing fine text where Clean2D stays sharper than SD1.5 inpainting
TEXT_SIGN_CLASSES = frozenset({
    "City_Speed_Limit",
    "Release_City_Speed_Limit",
    "Speed_Limit_Zone",
    "Release_Speed_Limit_Zone",
    "Slow_Down_Ped",
    "Release_Slow_Down_Ped",
    "Slow_Down_Zone",
    "Release_Speed_Limit",
})

TOOLS_DIR = str(Path(__file__).resolve().parent)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from tsr_engine import FAMILY, fit, normalize_asset


def order_quad(pts):
    p = np.asarray(pts, dtype=np.float32)
    s = p.sum(axis=1)
    d = np.diff(p, axis=1).reshape(-1)
    return np.float32([p[np.argmin(s)], p[np.argmin(d)], p[np.argmax(s)], p[np.argmax(d)]])


def order_triangle(pts):
    p = np.asarray(pts, dtype=np.float32)
    apex_i = int(np.argmin(p[:, 1]))
    rest = [i for i in range(3) if i != apex_i]
    if p[rest[0], 0] <= p[rest[1], 0]:
        bl_i, br_i = rest[0], rest[1]
    else:
        bl_i, br_i = rest[1], rest[0]
    return np.float32([p[apex_i], p[bl_i], p[br_i]])


def expand_poly(poly, px=1.5):
    c = poly.mean(axis=0, keepdims=True)
    vecs = poly - c
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    return poly + vecs / np.maximum(norms, 1e-4) * px


def quad_is_straight(pts):
    if pts is None or len(pts) != 4:
        return False
    tl, tr, br, bl = order_quad(pts)
    top_ang = abs(math.degrees(math.atan2(tr[1] - tl[1], max(1.0, tr[0] - tl[0]))))
    bot_ang = abs(math.degrees(math.atan2(br[1] - bl[1], max(1.0, br[0] - bl[0]))))
    if top_ang > 8.0 or bot_ang > 8.0:
        return False
    left_ang = abs(math.degrees(math.atan2(bl[0] - tl[0], max(1.0, bl[1] - tl[1]))))
    right_ang = abs(math.degrees(math.atan2(br[0] - tr[0], max(1.0, br[1] - tr[1]))))
    if left_ang > 10.0 or right_ang > 10.0:
        return False
    w_top, w_bot = np.linalg.norm(tr - tl), np.linalg.norm(br - bl)
    h_left, h_right = np.linalg.norm(bl - tl), np.linalg.norm(br - tr)
    if min(w_top, w_bot, h_left, h_right) < 26.0:
        return False
    if max(w_top, w_bot) / max(1.0, min(w_top, w_bot)) > 1.18:
        return False
    if max(h_left, h_right) / max(1.0, min(h_left, h_right)) > 1.18:
        return False
    return True


def has_leaking_border(img, mask_full):
    k_out = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    k_in = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    ring = cv2.dilate(mask_full, k_out) - cv2.dilate(mask_full, k_in)
    ys, xs = np.where(ring > 0)
    if len(xs) < 20:
        return False
    hsv = cv2.cvtColor(img[ys, xs].reshape(-1, 1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    hue, sat, val = hsv[:, 0], hsv[:, 1], hsv[:, 2]
    vivid_yellow = (hue >= 15) & (hue <= 38) & (sat >= 145) & (val >= 110)
    vivid_red = ((hue <= 8) | (hue >= 172)) & (sat >= 155) & (val >= 80)
    vivid_blue = (hue >= 100) & (hue <= 128) & (sat >= 170) & (val >= 75)
    return float((vivid_yellow | vivid_red | vivid_blue).mean()) > 0.22


def clean_2d_render(img, bbox, fam, raw_bgra):
    H, W = img.shape[:2]
    left, top, right, bottom = [float(v) for v in bbox]
    bw, bh = right - left, bottom - top
    if bw < 32 or bh < 32:
        return None, "too_small"

    ys, xs = np.where(raw_bgra[:, :, 3] > 8)
    if len(xs) == 0:
        return None, "empty_tpl"
    tpl = raw_bgra[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    th, tw = tpl.shape[:2]

    if fam == "rect_or_square":
        if abs(math.log((bw / max(1.0, bh)) * (th / float(tw)))) > 0.35:
            return None, "aspect_mismatch"
        c_crop = img[max(0, int(top)):min(H, int(bottom)), max(0, int(left)):min(W, int(right))]
        if c_crop.size > 0:
            chsv = cv2.cvtColor(c_crop, cv2.COLOR_BGR2HSV)
            cblue = ((chsv[:, :, 0] >= 92) & (chsv[:, :, 0] <= 135) & (chsv[:, :, 1] >= 65) & (chsv[:, :, 2] >= 40)).astype(np.uint8)
            if cblue.mean() > 0.25:
                b48 = cv2.resize(cblue, (48, 48), interpolation=cv2.INTER_NEAREST)
                if (b48[:10, :10].mean() + b48[:10, 38:].mean() + b48[38:, :10].mean() + b48[38:, 38:].mean()) / 4.0 < 0.22:
                    return None, "tilted_circle"

    norm_asset = normalize_asset(raw_bgra)
    plan = fit(img, bbox, fam, norm_asset, refine=False)
    if not plan:
        return None, "fit_rejected"
    _, _, _, _, new_box, mask_iou, proj_pts = plan
    if mask_iou < 0.72:
        return None, "low_mask_iou"
    nx, ny, nr, nb = [float(v) for v in new_box]

    use_tri_affine = False
    if fam == "rect_or_square":
        if proj_pts is not None and len(proj_pts) == 4:
            if not quad_is_straight(proj_pts):
                return None, "skewed_quad"
            poly = expand_poly(order_quad(proj_pts), px=1.5)
        else:
            poly = expand_poly(np.float32([[nx, ny], [nr, ny], [nr, nb], [nx, nb]]), px=1.5)
    elif fam == "triangle_up" and proj_pts is not None and len(proj_pts) == 3:
        tri = order_triangle(proj_pts)
        base_ang = abs(math.degrees(math.atan2(tri[2, 1] - tri[1, 1], max(1.0, tri[2, 0] - tri[1, 0]))))
        base_len = float(np.linalg.norm(tri[2] - tri[1]))
        left_len = float(np.linalg.norm(tri[0] - tri[1]))
        right_len = float(np.linalg.norm(tri[0] - tri[2]))
        if base_ang > 12.0 or min(base_len, left_len, right_len) < 28.0:
            return None, "skewed_tri"
        if max(left_len, right_len) / max(1.0, min(left_len, right_len)) > 1.25:
            return None, "skewed_tri"
        poly = expand_poly(tri, px=1.8)
        use_tri_affine = True
    else:
        fw, fh = nr - nx, nb - ny
        if fw < 28 or fh < 28 or max(fw, fh) / max(1.0, min(fw, fh)) > 1.28:
            return None, "skewed_aspect"
        poly = expand_poly(np.float32([[nx, ny], [nr, ny], [nr, nb], [nx, nb]]), px=1.5)

    inter = max(0.0, min(right, nr) - max(left, nx)) * max(0.0, min(bottom, nb) - max(top, ny))
    union = bw * bh + (nr - nx) * (nb - ny) - inter
    geom_iou = inter / max(1.0, union)
    if geom_iou < 0.72:
        return None, "low_geom_iou"

    rx0 = max(0, int(math.floor(poly[:, 0].min())) - 4)
    ry0 = max(0, int(math.floor(poly[:, 1].min())) - 4)
    rx1 = min(W, int(math.ceil(poly[:, 0].max())) + 4)
    ry1 = min(H, int(math.ceil(poly[:, 1].max())) + 4)
    rw, rh = rx1 - rx0, ry1 - ry0
    if rw < 28 or rh < 28:
        return None, "small_roi"

    ss = 2
    if use_tri_affine:
        src_tri = np.float32([[tw * 0.5, 0.0], [0.0, th - 1.0], [tw - 1.0, th - 1.0]])
        dst_tri = (poly - np.float32([[rx0, ry0]])) * ss
        warped_2x = cv2.warpAffine(
            tpl, cv2.getAffineTransform(src_tri, dst_tri), (rw * ss, rh * ss),
            flags=cv2.INTER_AREA if (tw > rw * ss) else cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0),
        )
    else:
        src_pts = np.float32([[0, 0], [tw - 1, 0], [tw - 1, th - 1], [0, th - 1]])
        dst_pts = (poly - np.float32([[rx0, ry0]])) * ss
        warped_2x = cv2.warpPerspective(
            tpl, cv2.getPerspectiveTransform(src_pts, dst_pts), (rw * ss, rh * ss),
            flags=cv2.INTER_AREA if (tw > rw * ss) else cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0),
        )
    warped = cv2.resize(warped_2x, (rw, rh), interpolation=cv2.INTER_AREA)
    tpl_bgr = warped[:, :, :3].astype(np.float32)
    alpha = warped[:, :, 3].astype(np.float32) / 255.0

    mask_full = np.zeros((H, W), dtype=np.uint8)
    mask_full[ry0:ry1, rx0:rx1] = (alpha > 0.35).astype(np.uint8) * 255
    if has_leaking_border(img, mask_full):
        return None, "leaking_old_border"

    orig_roi = img[ry0:ry1, rx0:rx1].copy()
    fg = alpha > 0.55
    if fg.sum() < 50:
        return None, "small_fg"

    orig_lab = cv2.cvtColor(orig_roi, cv2.COLOR_BGR2LAB).astype(np.float32)
    tpl_lab = cv2.cvtColor(np.clip(tpl_bgr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)

    o_L, t_L = orig_lab[:, :, 0][fg], tpl_lab[:, :, 0][fg]
    o_p5, o_p95 = np.percentile(o_L, [6, 94])
    t_p5, t_p95 = np.percentile(t_L, [5, 95])
    scale_L = float(np.clip((o_p95 - o_p5) / max(20.0, (t_p95 - t_p5)), 0.45, 1.05))
    new_L = np.clip((tpl_lab[:, :, 0] - t_p5) * scale_L + o_p5, max(16.0, o_p5 - 6.0), min(242.0, o_p95 + 6.0))

    ksize = max(9, int(min(rw, rh) * 0.55) | 1)
    orig_low = cv2.GaussianBlur(orig_lab[:, :, 0], (ksize, ksize), 0)
    mean_low = max(25.0, float(orig_low[fg].mean()))
    shading = np.clip(orig_low / mean_low, 0.86, 1.14)
    tpl_lab[:, :, 0] = np.clip(new_L * (0.55 * shading + 0.45), 14.0, 245.0)

    tpl_chroma = np.hypot(tpl_lab[:, :, 1] - 128.0, tpl_lab[:, :, 2] - 128.0)
    white_weight = np.clip(1.0 - tpl_chroma / 18.0, 0.0, 1.0)
    bright = orig_lab[:, :, 0] >= np.percentile(orig_lab[:, :, 0], 80)
    a_cast = float(np.clip(orig_lab[:, :, 1][bright].mean() - 128.0, -8.0, 8.0))
    b_cast = float(np.clip(orig_lab[:, :, 2][bright].mean() - 128.0, -10.0, 10.0))
    tpl_lab[:, :, 1] = np.clip(tpl_lab[:, :, 1] + 0.25 * a_cast * white_weight, 0, 255)
    tpl_lab[:, :, 2] = np.clip(tpl_lab[:, :, 2] + 0.25 * b_cast * white_weight, 0, 255)

    o_chroma = np.hypot(orig_lab[:, :, 1][fg] - 128.0, orig_lab[:, :, 2][fg] - 128.0)
    t_chroma = np.hypot(tpl_lab[:, :, 1][fg] - 128.0, tpl_lab[:, :, 2][fg] - 128.0)
    o_c90, t_c90 = float(np.percentile(o_chroma, 90)), float(np.percentile(t_chroma, 90))
    if t_c90 > 20.0 and o_c90 > 8.0:
        sat_gain = float(np.clip((o_c90 * 1.05) / t_c90, 0.38, 0.90))
    else:
        sat_gain = 0.65 if o_p95 < 165.0 else 0.86
    tpl_lab[:, :, 1] = 128.0 + (tpl_lab[:, :, 1] - 128.0) * sat_gain
    tpl_lab[:, :, 2] = 128.0 + (tpl_lab[:, :, 2] - 128.0) * sat_gain
    lit_bgr = cv2.cvtColor(tpl_lab.astype(np.uint8), cv2.COLOR_LAB2BGR).astype(np.float32)

    o_gray = cv2.cvtColor(orig_roi, cv2.COLOR_BGR2GRAY)
    o_sharp = float(cv2.Laplacian(o_gray, cv2.CV_64F).var())
    for sigma in (0.45, 0.70, 0.95, 1.25):
        t_gray = cv2.cvtColor(np.clip(lit_bgr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
        if float(cv2.Laplacian(t_gray, cv2.CV_64F).var()) <= o_sharp * 1.12:
            break
        lit_bgr = cv2.GaussianBlur(lit_bgr, (3, 3), sigma)

    hp = o_gray.astype(np.float32) - cv2.GaussianBlur(o_gray.astype(np.float32), (5, 5), 1.0)
    noise_std = float(np.clip(np.std(hp[fg]) * 0.30, 0.8, 3.5))
    rng = np.random.default_rng(int(rx0 * 73856093 ^ ry0 * 19349663) & 0xFFFFFFFF)
    lit_bgr = np.clip(lit_bgr + rng.normal(0, noise_std, lit_bgr.shape), 0, 255)

    a3 = np.clip(alpha[:, :, None], 0.0, 1.0)
    out = img.copy()
    out[ry0:ry1, rx0:rx1] = np.clip(lit_bgr * a3 + orig_roi.astype(np.float32) * (1.0 - a3), 0, 255).astype(np.uint8)
    box_out = [
        int(round(poly[:, 0].min())),
        int(round(poly[:, 1].min())),
        int(round(poly[:, 0].max())),
        int(round(poly[:, 1].max())),
    ]
    return (out, box_out, mask_full, float(geom_iou), float(mask_iou)), "ok"


class SDRefiner:
    PROMPT = "a real automotive dashcam photo of a European roadside traffic sign, natural daylight lighting, subtle metallic reflection, realistic camera grain, sharp focus"
    NEG_PROMPT = "cartoon, illustration, sticker, neon, oversaturated, distorted text, blurry, artifacts, jagged edges, halo"

    def __init__(self, model_dir=SD15_MODEL_DIR, device="cuda"):
        if os.path.isdir(SD_PKGS_DIR) and SD_PKGS_DIR not in sys.path:
            sys.path.insert(0, SD_PKGS_DIR)
        import torch
        from diffusers import DPMSolverMultistepScheduler, StableDiffusionInpaintPipeline

        if str(device).startswith("cuda"):
            from tsr_training_guard import training_lease
            self.gpu_lease=training_lease()
        self.torch = torch
        self.device = device
        self.pipe = StableDiffusionInpaintPipeline.from_pretrained(
            model_dir,
            torch_dtype=torch.float16,
            variant="fp16",
            safety_checker=None,
            requires_safety_checker=False,
            local_files_only=True,
        )
        self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(self.pipe.scheduler.config)
        self.pipe.enable_attention_slicing()
        self.pipe = self.pipe.to(device)

    def close(self):
        if hasattr(self,"pipe"):
            del self.pipe
        if hasattr(self,"gpu_lease"):
            self.torch.cuda.empty_cache()
            self.gpu_lease.close()

    def refine(self, bgr, mask_full, box, strength=0.19, seed=20261226):
        H, W = bgr.shape[:2]
        x0, y0, x1, y1 = box
        bw, bh = x1 - x0, y1 - y0
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        side = min(min(W, H), max(140, int(max(bw, bh) * 2.6)))
        rx0 = max(0, min(W - side, cx - side // 2))
        ry0 = max(0, min(H - side, cy - side // 2))
        rx1, ry1 = rx0 + side, ry0 + side

        crop_bgr = bgr[ry0:ry1, rx0:rx1]
        crop_msk = mask_full[ry0:ry1, rx0:rx1]
        dil_msk = cv2.dilate(crop_msk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)), iterations=1)

        pil_img = Image.fromarray(cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)).resize((512, 512), Image.LANCZOS)
        pil_msk = Image.fromarray(dil_msk).resize((512, 512), Image.BILINEAR)
        eff_s = 0.17 if min(bw, bh) < 55 else strength
        gen = self.torch.Generator(device=self.device).manual_seed(seed)
        with self.torch.inference_mode():
            out_512 = self.pipe(
                prompt=self.PROMPT,
                negative_prompt=self.NEG_PROMPT,
                image=pil_img,
                mask_image=pil_msk,
                strength=eff_s,
                num_inference_steps=24,
                guidance_scale=5.0,
                generator=gen,
            ).images[0]

        ref_crop = cv2.cvtColor(np.asarray(out_512.resize((side, side), Image.LANCZOS)), cv2.COLOR_RGB2BGR)
        soft = cv2.GaussianBlur(dil_msk.astype(np.float32) / 255.0, (5, 5), 1.2)[:, :, None]
        out = bgr.copy()
        out[ry0:ry1, rx0:rx1] = np.clip(
            ref_crop.astype(np.float32) * soft + crop_bgr.astype(np.float32) * (1.0 - soft), 0, 255
        ).astype(np.uint8)
        return out
