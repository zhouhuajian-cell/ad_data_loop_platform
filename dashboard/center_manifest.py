"""Offline, single-line independent-image manifests. No filesystem or network I/O."""

import json
import re
from dataclasses import asdict, dataclass, fields
from hashlib import sha256
from typing import Iterable, Optional, Tuple


def _id(kind, *parts):
    payload = json.dumps(parts, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return kind + "_" + sha256(payload.encode()).hexdigest()


def _check_strings(record, except_names):
    for field in fields(record):
        if field.name not in except_names:
            value = getattr(record, field.name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(field.name)


@dataclass(frozen=True)
class Requirement:
    project: str
    demand_id: str
    revision: str
    line_id: str
    country: str
    target: str
    scene: str
    quantity: int
    min_real_pct: int
    max_synthetic_pct: int
    acceptance: str
    output_format: str
    owner: str
    deadline: str
    unit: str = "independent_image"
    dedup: str = "image_sha256"

    def __post_init__(self):
        _check_strings(self, {"quantity", "min_real_pct", "max_synthetic_pct"})
        if type(self.quantity) is not int or self.quantity <= 0:
            raise ValueError("quantity")
        for pct in (self.min_real_pct, self.max_synthetic_pct):
            if type(pct) is not int or not 0 <= pct <= 100:
                raise ValueError("percentage")
        if self.unit != "independent_image" or self.dedup != "image_sha256":
            raise ValueError("unsupported unit or dedup")


@dataclass(frozen=True, order=True)
class Candidate:
    source_id: str
    asset_key: str
    path: str
    camera: str
    captured_at: str
    frame: int
    asset_sha256: str
    image_sha256: str
    country: str
    origin: str
    scene: str
    target: str
    target_id: str
    task_id: str
    review_id: str
    decision: str
    readable: bool

    def __post_init__(self):
        _check_strings(self, {"frame", "readable", "path", "asset_sha256", "image_sha256"})
        if type(self.frame) is not int or self.frame < 0:
            raise ValueError("frame")
        if type(self.readable) is not bool:
            raise ValueError("readable")
        if not all(isinstance(s, str) for s in (self.path, self.asset_sha256, self.image_sha256)):
            raise ValueError("path or digest")

    @property
    def asset_id(self):
        return _id("asset", self.source_id, self.asset_key)

    @property
    def version_id(self):
        return _id("version", self.asset_id, self.asset_sha256)

    @property
    def frame_id(self):
        return _id("frame", self.version_id, self.camera, self.frame, self.image_sha256)

    @property
    def object_id(self):
        return _id("object", self.frame_id, self.task_id, self.target_id)


@dataclass(frozen=True)
class Quota:
    real: int
    synthetic: int
    gap: int
    real_needed: int
    synthetic_remaining: int


@dataclass(frozen=True)
class Manifest:
    requirement: Requirement
    included: Tuple[Candidate, ...]
    excluded: Tuple[Tuple[Candidate, str], ...]
    quota: Quota
    previous_id: Optional[str]
    withdrawn_ids: Tuple[str, ...]

    @property
    def manifest_id(self):
        return _id("manifest_v1", asdict(self))


def _reason(row, line):
    if not row.path.strip():
        return "missing_path"
    if not row.readable:
        return "unreadable"
    if not all(re.fullmatch("[0-9a-f]{64}", d) for d in (row.asset_sha256, row.image_sha256)):
        return "invalid_digest"
    if row.origin not in ("real", "synthetic"):
        return "invalid_origin"
    for name in ("country", "target", "scene"):
        if getattr(row, name) != getattr(line, name):
            return name + "_mismatch"
    if row.decision != "approved":
        return row.decision if row.decision in ("withdrawn", "rejected") else "unapproved"
    return None


def freeze(line: Requirement, candidates: Iterable[Candidate],
           previous: Optional[Manifest] = None) -> Manifest:
    """Freeze a complete current snapshot, preferring real images within quota."""
    if previous:
        old = previous.requirement
        if (old.project, old.demand_id, old.line_id) != (line.project, line.demand_id, line.line_id):
            raise ValueError("unrelated previous manifest")

    rows = sorted(candidates, key=lambda c: (c.origin != "real", c))
    versions = {}
    for row in rows:
        key = (row.source_id, row.asset_key)
        versions.setdefault(key, set()).add(row.asset_sha256)
    withdrawn = {c.object_id for c in rows if c.decision == "withdrawn"}
    rejected = {c.object_id for c in rows if c.decision == "rejected"}
    limit = line.quantity * min(line.max_synthetic_pct, 100 - line.min_real_pct) // 100
    selected, excluded = [], []
    images, frames = set(), set()
    synthetic = 0
    for row in rows:
        reason = _reason(row, line)
        # Never choose between conflicting input versions by lexical order.
        key = (row.source_id, row.asset_key, row.camera, row.frame)
        if not reason:
            if len(versions[row.source_id, row.asset_key]) > 1:
                reason = "version_conflict"
            elif row.object_id in withdrawn:
                reason = "withdrawn"
            elif row.object_id in rejected:
                reason = "rejected"
            elif key in frames:
                reason = "duplicate_frame"
            elif row.image_sha256 in images:
                reason = "duplicate_image"
            elif len(selected) >= line.quantity:
                reason = "quota_full"
            elif row.origin == "synthetic" and synthetic >= limit:
                reason = "synthetic_limit"
        if reason:
            excluded.append((row, reason))
            continue
        selected.append(row)
        images.add(row.image_sha256)
        frames.add(key)
        synthetic += int(row.origin == "synthetic")

    gap = line.quantity - len(selected)
    remaining = min(gap, limit - synthetic)
    quota = Quota(len(selected) - synthetic, synthetic, gap, gap - remaining, remaining)
    included, omissions = tuple(selected), tuple(excluded)
    if previous and (line, included, omissions) == (
            previous.requirement, previous.included, previous.excluded):
        return previous
    affected = tuple(sorted(withdrawn.intersection(
        c.object_id for c in previous.included))) if previous else ()
    return Manifest(line, included, omissions, quota,
                    previous.manifest_id if previous else None, affected)


if __name__ == "__main__":
    line = Requirement("demo", "RO", "1", "signs", "RO", "sign", "front", 10000,
                       80, 20, "manual", "jpg", "demo", "2027-01-01")

    def sample(i):
        digest = sha256(str(i).encode()).hexdigest()
        return Candidate("demo", str(i), f"{i}.jpg", "front", "2026-01-01T00:00:00Z",
                         0, digest, digest, "RO", "real" if i < 7600 else "synthetic",
                         "front", "sign", "1", "demo", str(i), "approved", True)

    print(json.dumps(asdict(freeze(line, map(sample, range(8500))).quota)))
