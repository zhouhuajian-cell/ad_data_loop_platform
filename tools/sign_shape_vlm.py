#!/usr/bin/env python3
"""用 Qwen2-VL-2B 对交通标牌小图做形状判别（离线批量）。

输出严格枚举：circle / triangle / square / diamond / hexagon / octagon / rect / unknown
"""
import argparse
import glob
import json
import os
import sys

import cv2
import numpy as np
import os as _os
_os.environ.setdefault('PYTORCH_CUDA_ALLOC_CONF', 'expandable_segments:True')
from perception_legacy import ENUM, PROMPT, upscale


def release():
    # The IPC service owns its LRU. An offline command may release its own cache.
    from perception_engine import release_visual
    release_visual()


def classify(images_bgr, batch_size=1):
    """images_bgr: list of BGR numpy arrays → list of (label, raw)"""
    from perception_engine import sign_shapes
    return sign_shapes(images_bgr, batch_size)


def crop_from_bbox(img, bbox, pad_ratio=0.45):
    x1, y1, x2, y2 = bbox
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    s = max(x2 - x1, y2 - y1, 6) * (1.0 + pad_ratio * 2)
    a1 = int(max(0, cx - s / 2)); b1 = int(max(0, cy - s / 2))
    a2 = int(min(img.shape[1], cx + s / 2)); b2 = int(min(img.shape[0], cy + s / 2))
    c = img[b1:b2, a1:a2]
    return c if c.size else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--jobs', nargs='*', default=[],
                    help='任务目录，从 annotations 取 source_bbox 裁剪原图')
    ap.add_argument('--limit', type=int, default=30)
    ap.add_argument('--sheet', default='/tmp/shapetest/sheet.png')
    ap.add_argument('--json-out', default='/tmp/shapetest/pred.json')
    args = ap.parse_args()

    items = []
    for job in args.jobs:
        ann = os.path.join(job, 'annotations')
        for f in sorted(glob.glob(ann + '/*.json')):
            try:
                j = json.load(open(f))
            except Exception:
                continue
            src = j.get('source_path')
            if not (src and os.path.isfile(src)):
                continue
            img = cv2.imread(src)
            if img is None:
                continue
            for o in (j.get('objects') or []):
                bb = o.get('source_bbox') or o.get('bbox')
                if not bb:
                    continue
                c = crop_from_bbox(img, bb)
                if c is None:
                    continue
                items.append({'crop': c, 'cls': str(o.get('class')),
                              'size': round(float(min(bb[2] - bb[0],
                                                      bb[3] - bb[1])), 1),
                              'src': os.path.basename(src)})
    # 去重（同一原图同一位置）
    seen = set()
    uniq = []
    for it in items:
        k = (it['src'], it['cls'], it['size'])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(it)
    items = uniq[:args.limit]
    print('待判别 %d 个裁剪' % len(items))

    preds = classify([it['crop'] for it in items])
    os.makedirs(os.path.dirname(args.sheet), exist_ok=True)
    rows = []
    recs = []
    for it, (lab, raw) in zip(items, preds):
        recs.append({'cls': it['cls'], 'size': it['size'],
                     'pred': lab, 'raw': raw, 'src': it['src']})
        c = upscale(it['crop'], 120, 4)
        tile = np.full((150, 150, 3), 30, np.uint8)
        tile[0:120, 15:135] = c
        cv2.putText(tile, '%s %spx' % (it['cls'][:12], it['size']),
                    (2, 133), cv2.FONT_HERSHEY_SIMPLEX, 0.32, (200, 200, 200), 1)
        color = (0, 220, 0) if lab != 'unknown' else (0, 120, 220)
        cv2.putText(tile, lab, (2, 147), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
        rows.append(tile)
    json.dump(recs, open(args.json_out, 'w'), ensure_ascii=False, indent=1)

    if rows:
        per = 6
        grid = []
        for i in range(0, len(rows), per):
            chunk = rows[i:i + per]
            while len(chunk) < per:
                chunk.append(np.full((150, 150, 3), 30, np.uint8))
            grid.append(np.hstack(chunk))
        sheet = np.vstack(grid)
        cv2.imwrite(args.sheet, sheet)
        print('对照表:', args.sheet, sheet.shape)
    from collections import Counter
    print('预测分布:', dict(Counter(r['pred'] for r in recs)))


if __name__ == '__main__':
    main()
