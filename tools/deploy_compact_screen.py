"""Publish versioned assets without invalidating old SPA tabs."""
import hashlib
import os
from pathlib import Path

release = Path(__file__).resolve().parent
web = Path("/opt/ue5_synth/dashboard/v2")
index = web / "index.html"
old = index.read_bytes()
backup = release / "review-before.html"
if not backup.exists():
    if hashlib.sha256(old).hexdigest() != "0b307bc382375bd08d7ab6ab1c592b8811af875ae62501e9898e6df5ab3e60db":
        raise ValueError("unexpected entry")
    backup.write_bytes(old)
elif old != (release / "review-after.html").read_bytes():
    raise ValueError("concurrent deployment")


def asset(source, ext):
    raw = (release / source).read_bytes()
    name = "FrameScreen-" + hashlib.sha256(raw).hexdigest()[:12] + ext
    (web / "assets" / name).write_bytes(raw)
    return name.encode()


js = asset("compact.mjs", ".js")
css = asset("compact_frame_screen.css", ".css")
new = backup.read_bytes().replace(b"FrameScreen-7c03b300.js", js).replace(
    b"</head>", b'<link rel="stylesheet" href="/v2/assets/' + css + b'">\n  </head>')
(release / "review-after.html").write_bytes(new)
tmp = release / "next-index.html"
tmp.write_bytes(new)
os.replace(tmp, index)
print(js, css)
