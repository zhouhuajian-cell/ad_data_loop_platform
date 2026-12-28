"""Print the small project handoff or validate its local links, offline."""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEM = ROOT / ".project-memory"
START = [MEM / "PROJECT.md", MEM / "runtime/HANDOFF.md"]


def check():
    required = [ROOT / "AGENTS.md", *START, MEM / "ARCHITECTURE.md",
                MEM / "DECISIONS.md", MEM / "models/REGISTRY.md", MEM / "runtime/AGENTS.md"]
    pages = set(required) | set(MEM.rglob("*.md"))
    for path in sorted(pages):
        body = path.read_text(encoding="utf-8")
        if not body.strip():
            raise ValueError(f"Empty file {path}")
        for dest in re.findall(r"\]\(([^)#]+)\)", body):
            target = (path.parent / dest).resolve()
            if not target.is_relative_to(ROOT) or not target.is_file():
                raise ValueError(f"Invalid link {path} -> {dest}")
    days = sorted(date.fromisoformat(p.stem) for p in (MEM / "history").glob("*.md"))
    title = START[1].read_text(encoding="utf-8").splitlines()[0]
    if not days or days[-1].isoformat() not in title:
        raise ValueError("Handoff date must match latest history date")
    print(f"OK {len(pages)} files, latest entry {days[-1]}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        check()
    else:
        for page in START:
            print(page.read_text(encoding="utf-8"))
