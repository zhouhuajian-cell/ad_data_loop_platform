"""Read-only country and class coverage for a pinned TSR evaluation package."""
import argparse
import csv
import io
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys

if __package__:
    from . import tsr_country as country
else:
    import tsr_country as country


def _local_mount(path):
    """Fail closed on unrecognized storage. Never probe a destination by writing."""
    if os.name == "nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) != 3:  # DRIVE_FIXED
            raise ValueError("a fixed local drive is required")
    elif sys.platform.startswith("linux"):
        mounts = {}
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            left, right = line.split(" - ", 1)
            mount = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), left.split()[4])
            mounts[Path(mount)] = right.split()[0]
        local = {"ext2", "ext3", "ext4", "xfs", "btrfs", "tmpfs", "ramfs", "overlay", "zfs", "f2fs"}
        if any(mounts[p] not in local for p in (*path.parents, path) if p in mounts) or Path("/") not in mounts:
            raise ValueError("non-local or unrecognized output mount")
    else:
        raise ValueError("cannot verify local output storage on this platform")


def _destination(destination):
    raw = os.fspath(destination)
    windows = PureWindowsPath(raw)
    if (not raw or raw.startswith(("//", "\\")) or "://" in raw or ".." in windows.parts
            or (windows.drive and (os.name != "nt" or not windows.is_absolute()))):
        raise ValueError("network, drive-relative and indirect output paths are not allowed")
    path = Path(raw).absolute()
    _local_mount(path)
    for parent in (*reversed(path.parents), path):
        try:
            info = parent.lstat()
        except FileNotFoundError:
            continue
        if (not stat.S_ISDIR(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("output path must not contain symlinks or junctions")
    return path


def _verify_file(root, record, prefix):
    if not isinstance(record, dict) or not record.get("file"):
        return "missing"
    name = Path(record["file"])
    if name.parts[:-1] != prefix:
        return "invalid_path"
    path = root/name
    if not path.is_file():
        return "missing_file"
    if path.resolve().parent != root.joinpath(*prefix):
        return "invalid_path"
    if country.digest(path) != record.get("sha256"):
        return "digest_mismatch"
    return "ok"


def _head(release, cc):
    route = release.data["routes"][cc]
    try:
        record = route.get("head")
        status = _verify_file(release.root, record, ("heads",))
        if status != "ok":
            return status, set()
        # The actual CPU loader validates country, backbones, taxonomy, and both state dicts.
        _, _, prototypes, _, labels = country.FineHeads(release, None).load(cc)
        if list(labels) != route.get("labels") or tuple(prototypes.shape) != (len(labels), 1920):
            return "label_mismatch", set()
        if not prototypes.isfinite().all().item():
            return "invalid_prototypes", set()
        return "ok", set(labels)
    except Exception as exc:
        return "unreadable_" + type(exc).__name__, set()


def _material(path, code, spec):
    """Check static rendering prerequisites; source shape and JPEG replay remain job checks."""
    import cv2
    import numpy as np
    if __package__:
        from . import tsr_shape_guard as guard, tsr_engine
    else:
        import tsr_shape_guard as guard
        import tsr_engine
    image = cv2.imdecode(np.frombuffer(path.read_bytes(), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if not guard.allowed_material(path) or not guard.is_single_sign(image):
        return "invalid_material"
    # pipeline6 modifies sys.path at import time. Keep the caller's package resolution intact.
    paths = sys.path[:]
    try:
        if __package__:
            from .pipeline6 import _guess_asset_shape
        else:
            from pipeline6 import _guess_asset_shape
    finally:
        sys.path[:] = paths
    shape = _guess_asset_shape(image)
    if shape not in tsr_engine.FAMILY or (shape == "triangle" and guard.asset_triangle_orientation(image) != "up"):
        return "invalid_shape"
    if code == "Ban_NoEntry" and (np.min(cv2.resize(image, (64, 64))[29:35, 13:51, :3], axis=2) > 180).mean() < .8:
        return "missing_white_bar"
    speed = spec.get("speed")
    if ((code == "max_speed" and speed is None)
            or (speed is not None and (type(speed) is not int or not 0 < speed <= 200))):
        return "invalid_speed"
    return "ok"


def _asset(release, cc, code):
    if code == "Other":
        return "not_applicable", False
    spec = release.data["routes"][cc].get("assets", {}).get(code)
    approved = isinstance(spec, dict) and spec.get("approved") is True
    try:
        status = _verify_file(release.root, spec, ("assets", cc))
        if status == "ok":
            status = _material(release.asset(cc, code), code, spec)
        return status, approved
    except Exception as exc:
        return "unreadable_" + type(exc).__name__, approved


def _summary(rows):
    targets = [r for r in rows if r["code"] != "Other"]
    n = len(targets)
    counts = dict(classified=sum(r["classified"] for r in targets),
                  approved_assets=sum(r["approved"] and r["asset"] == "ok" for r in targets),
                  simulation_ready=sum(r["simulation_ready"] for r in targets))
    return dict(total_classes=35, target_classes=34, target_slots=n, **counts,
                classification_coverage=counts["classified"]/n,
                simulation_coverage=counts["simulation_ready"]/n)


def audit(manifest):
    manifest = Path(manifest)
    release = country.Release(manifest, country.digest(manifest), evaluation=True)
    countries = {}
    rows = []
    for cc,route in sorted(release.data["routes"].items()):
        head, labels = _head(release, cc)
        try:
            release.detector(cc)
            detector = "ok"
        except (KeyError, OSError, TypeError, ValueError) as exc:
            detector = "invalid_" + type(exc).__name__
        group = []
        for code,entry in sorted(release.classes.items(), key=lambda pair: pair[1]["id"]):
            status, approved = _asset(release, cc, code)
            issues = []
            if detector != "ok":
                issues.append("detector_" + detector)
            if head != "ok":
                issues.append("head_" + head)
            elif code not in labels:
                issues.append("missing_class")
            if code == "Other":
                issues.append("other_excluded")
            else:
                if status != "ok":
                    issues.append("asset_" + status)
                if not approved and status != "missing":
                    issues.append("not_approved")
            group.append(dict(country=cc, id=entry["id"], code=code, name=entry["cn_name"],
                              classified=code in labels, asset=status, approved=approved,
                              simulation_ready=not issues, issues=issues))
        summary = _summary(group)
        countries[cc] = dict(summary, head=head, detector=detector, route=route["detector"],
                             head_classes=len(labels))
        for row in group:
            row.update(classification_coverage=summary["classification_coverage"],
                       simulation_coverage=summary["simulation_coverage"], evaluation_only=True)
        rows.extend(group)
    return dict(release=release.pin, evaluation_only=True, production_verified=False,
                summary=_summary(rows), countries=countries, rows=rows)


def save(report, out):
    out = _destination(out)
    csv_text = io.StringIO(newline="")
    writer = csv.DictWriter(csv_text, fieldnames=list(report["rows"][0]))
    writer.writeheader()
    for row in report["rows"]:
        values = dict(row, issues="|".join(row["issues"]))
        for key,value in values.items():
            if isinstance(value,str) and value.lstrip().startswith(("=", "+", "-", "@")):
                values[key] = "'" + value
        writer.writerow(values)
    payloads = {"coverage.json": json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2).encode("utf8"),
                "coverage.csv": csv_text.getvalue().encode("utf-8-sig")}
    out.mkdir(parents=True, exist_ok=True)
    out = _destination(out)
    for name in payloads:
        if (out/name).exists() or (out/name).is_symlink():
            raise FileExistsError(out/name)
    for name,content in payloads.items():
        with (out/name).open("xb") as stream:
            stream.write(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = _destination(args.out)
    report = audit(args.manifest)
    save(report,out)
    print(json.dumps(dict(evaluation_only=True,release=report["release"],summary=report["summary"])))


if __name__=="__main__":
    main()
