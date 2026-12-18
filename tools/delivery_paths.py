"""Resolve delivery directories against currently mounted network shares."""
import os
import posixpath
import re


def network_mounts(mounts_file="/proc/mounts"):
    mounts = []
    with open(mounts_file, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) < 3 or parts[2] not in ("cifs", "smb3", "nfs", "nfs4"):
                continue
            target = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), parts[1])
            if target.startswith("/mnt/"):
                mounts.append({"path": os.path.realpath(target), "source": parts[0]})
    return sorted(mounts, key=lambda m: m["path"])


def resolve_delivery_path(raw, mounts=None, browse_root=False):
    raw = str(raw or "").strip().strip('"').strip("'")
    if not raw:
        raise ValueError("请选择交付目标目录")
    mounts = network_mounts() if mounts is None else mounts
    clean = raw.replace("\\", "/")
    if any(part == ".." for part in clean.split("/")):
        raise ValueError("目标路径不能包含 ..")
    unc = re.match(r"^//([^/]+)/([^/]+)(?:/(.*))?$", clean)
    if unc:
        share = ("//" + unc.group(1) + "/" + unc.group(2)).lower()
        mount = next((m for m in mounts if m["source"].rstrip("/").lower() == share), None)
        if not mount:
            raise ValueError("服务器未挂载该网盘共享，请先确认服务器挂载")
        candidate = posixpath.join(mount["path"], unc.group(3) or "")
    else:
        drive = re.match(r"^([A-Za-z]):(?:/(.*))?$", clean)
        if drive:
            mapping = {"v": "/mnt/done_data_new", "w": "/mnt/Data_Platform", "z": "/mnt/Data_Platform"}
            root = mapping.get(drive.group(1).lower())
            if not root:
                raise ValueError("该盘符未配置，请使用已挂载网盘的 UNC 路径或服务器路径")
            candidate = posixpath.join(root, drive.group(2) or "")
        else:
            candidate = clean
    if not candidate.startswith("/"):
        raise ValueError("请输入完整的网盘或服务器路径")
    real = os.path.realpath(candidate)
    if real == "/data" or real.startswith("/data/"):
        return real
    if browse_root and real == "/mnt":
        return real
    if any(real == m["path"] or real.startswith(m["path"] + os.sep) for m in mounts):
        return real
    raise ValueError("目标网盘未挂载或路径不在服务器已挂载的网盘中")
