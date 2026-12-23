"""Launch an isolated engine or a consumer pinned to the same release."""
import argparse
import json
import os
from pathlib import Path
import sys

import perception_pipeline as core


def bind(runtime):
    directory = Path(runtime).expanduser().resolve()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.stat().st_uid != os.getuid() or directory.stat().st_mode & 0o077:
        raise ValueError("private runtime directory required")
    build = core.release_id()
    from perception_acceptance import production_check
    production_check(build)
    sock = directory / (build[:20]+".sock")
    if len(os.fsencode(sock)) >= 108:
        raise ValueError("runtime socket path is too long")
    os.environ.update(PERCEPTION_SOCKET=str(sock), PERCEPTION_BUILD=build,
                      PERCEPTION_REQUIRE_SERVICE="1", HF_HUB_OFFLINE="1",
                      TOKENIZERS_PARALLELISM="false", YOLO_OFFLINE="1")
    return sock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True)
    parser.add_argument("action", choices=("serve", "health", "run"))
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if (args.action=="run") != bool(args.command):
        parser.error("only run requires a command")
    sock = bind(args.runtime)
    from check_perception_release import verify
    report = verify(require_models=True, probe=args.action!="serve")
    if args.action == "run":
        os.execvp(args.command[0], args.command)
    print(json.dumps(dict(report, socket=str(sock))), flush=True)
    if args.action == "serve":
        from perception_server import main as serve
        serve()


if __name__ == "__main__":
    main()
