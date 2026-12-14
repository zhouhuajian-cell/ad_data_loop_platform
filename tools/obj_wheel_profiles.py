import json
import math
from pathlib import Path


def load_profiles():
    path = Path(__file__).resolve().parents[1] / 'config' / 'obj_wheel_profiles.json'
    with path.open(encoding='utf-8') as source:
        return json.load(source)


def asset_profile(asset, profiles):
    profile = profiles.get(asset.get('uid'))
    return profile if profile and profile['model_sha256'] == asset.get('model_sha256') else None


def track_distances(positions, stems):
    distances, previous, total = {}, None, 0.0
    for stem in stems:
        point = positions.get(stem)
        if point is None:
            continue
        if previous is not None:
            total += math.hypot(point[0] - previous[0], point[1] - previous[1])
        distances[stem] = total
        previous = point
    return distances
