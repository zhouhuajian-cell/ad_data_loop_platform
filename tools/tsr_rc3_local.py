"""Fail closed on non-local writes even if a share was mounted read/write."""
from pathlib import Path
import os


def local_root(path):
    root=Path(path).resolve(strict=True)
    if not root.is_dir() or os.name!="posix" or not Path("/proc/self/mountinfo").is_file():
        raise ValueError("local Linux workspace required")
    device=os.stat(root).st_dev
    key=f"{os.major(device)}:{os.minor(device)}"
    filesystems={l.split(" - ",1)[1].split()[0] for l in Path("/proc/self/mountinfo").read_text().splitlines()
                 if l.split()[2]==key}
    if not filesystems or filesystems-{"ext4","xfs","btrfs","zfs","tmpfs"}:
        raise ValueError("refusing a network or unverified output volume")
    return root
