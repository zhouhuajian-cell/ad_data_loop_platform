#!/usr/bin/env python3
"""Validate a TSR dataset's files, boxes, provenance and per-class quotas."""
import argparse
import collections
import json
import math
from pathlib import Path


def validate(root, manifest, asset_root=None):
    root = Path(root)
    spec = json.loads(Path(manifest).read_text(encoding='utf-8'))
    quotas = {c['class']: int(c['quota']) for c in spec['classes']}
    counts = collections.Counter()
    errors = collections.Counter()
    warnings = collections.Counter()
    examples = {}
    annotations = sorted((root / 'annotations').glob('*.json'))
    seen_images = set()

    def issue(kind, path, hard=True):
        (errors if hard else warnings)[kind] += 1
        examples.setdefault(kind, str(path))

    if asset_root is not None:
        try:
            from tsr_shape_guard import asset_geometry
        except ImportError as exc:
            raise RuntimeError('素材轮廓检查需要 OpenCV 和 tsr_shape_guard') from exc
        compatible = {'circle': {'circle'}, 'rect_or_square': {'rect', 'square'},
                      'triangle_up': {'triangle'}, 'triangle_down': {'triangle'}}
        for item in spec['classes']:
            asset = Path(asset_root) / item.get('material', '')
            if not asset.is_file():
                issue('missing_asset', asset)
                continue
            try:
                actual = asset_geometry(str(asset))[0]
                family = item.get('shape_family')
                if actual not in compatible.get(family, {family}):
                    issue('asset_shape_mismatch', str(asset) + ' 配置=' + str(family) + ' 实际=' + str(actual))
            except Exception:
                issue('asset_shape_check_failed', asset)

    for path in annotations:
        try:
            ann = json.loads(path.read_text(encoding='utf-8'))
            name = ann['image']
            if Path(name).name != name or not (root / name).is_file():
                issue('missing_or_invalid_image', path)
            if name in seen_images:
                issue('duplicate_image_reference', path)
            seen_images.add(name)
            source = ann.get('source_path')
            try:
                import source_frames
            except ImportError:
                from tools import source_frames
            if not source or not source_frames.exists(source):
                issue('missing_source', path)
            if ann.get('dataset') != spec['dataset_id']:
                issue('dataset_id_mismatch', path)
            width, height = int(ann['width']), int(ann['height'])
            objects = ann.get('objects') or []
            if not objects:
                issue('empty_objects', path)
            for obj in objects:
                cls = obj.get('quota_class') or obj.get('class')
                counts[cls] += 1
                if cls not in quotas:
                    issue('unknown_class', path)
                for field in ('bbox', 'source_bbox'):
                    box = obj.get(field)
                    if (not isinstance(box, list) or len(box) != 4 or
                        not all(isinstance(v, (int, float)) and math.isfinite(v) for v in box) or
                        not (0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height)):
                        issue('invalid_' + field, path)
            if ann.get('label_completeness') != 'verified':
                issue('labels_not_verified', path, hard=False)
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            issue('invalid_annotation', path)
    images = {p.name for p in root.glob('*_composed.jpg')}
    if images - seen_images:
        errors['images_without_annotation'] = len(images - seen_images)
        examples['images_without_annotation'] = sorted(images - seen_images)[0]
    mismatches = {k: {'actual': counts[k], 'expected': q}
                  for k, q in quotas.items() if counts[k] != q}
    if mismatches:
        errors['quota_mismatch'] = len(mismatches)
    return {'dataset_id': spec.get('dataset_id'), 'frames': len(annotations),
            'targets': sum(counts.values()), 'class_counts': dict(counts),
            'quota_mismatches': mismatches, 'errors': dict(errors),
            'warnings': dict(warnings), 'examples': examples,
            'structural_pass': not errors,
            'visual_quality_verified': False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root')
    parser.add_argument('manifest')
    parser.add_argument('--asset-root', help='素材根目录，启用素材真实轮廓检查')
    parser.add_argument('--output')
    args = parser.parse_args()
    report = validate(args.root, args.manifest, args.asset_root)
    result = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(result + '\n', encoding='utf-8')
    print(result)
    return 0 if report['structural_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
