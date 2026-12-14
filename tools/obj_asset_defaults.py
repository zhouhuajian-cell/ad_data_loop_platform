"""Catalog defaults used by OBJ task submission and direct rendering."""

import json
from pathlib import Path


def load_defaults():
    path = Path(__file__).resolve().parents[1] / 'config' / 'obj_asset_defaults.json'
    with path.open(encoding='utf-8') as source:
        return json.load(source)


def preferred_asset(asset_class, available, defaults):
    uid = defaults.get(asset_class)
    if uid and uid not in available:
        raise ValueError('新版默认素材不可用：' + asset_class)
    return uid


def automatic_pool(available, defaults):
    return [uid for cls, uid in defaults.items()
            if uid in available and not available[uid].get('fixed_pose')
            and available[uid].get('class') == cls]
