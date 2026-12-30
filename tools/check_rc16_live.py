"""Server integration test. Only temporary local output, no edits to the source task."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import fine35
import run_fine35_rc16 as r


def verify(source):
    rows = json.loads((source / "rows.json").read_bytes())[:3]
    cfg = json.loads((source / "status.json").read_bytes())["config"]
    sha = cfg["tsr_route"]["sha256"]
    with TemporaryDirectory(dir=r.local_folder(Path.cwd())) as tmp:
        d = Path(tmp)
        def run(version, **kw):
            summary = r.run_job(d, rows, sha, **kw)
            state = dict(config=cfg)
            fine35.attach(d, state, json.loads(json.dumps(rows)))
            info = state["fine35"]
            assert info["completed"] and info["version"] == version
            assert info["classified"] == sum(len(x["hits"]) for x in rows)
            print(summary, flush=True)

        with patch.dict(os.environ, UE5_TSR_SEM_ENGINE="legacy"):
            run("signnet-base-v1")
        with patch.object(r.model("rc16"), "classify", side_effect=RuntimeError("injected")):
            run("signnet-base-v1")
        run("rc16sem-full-v2", mode="full")
        assert r.model("rc16")._giant_net is None
        run("rc16sem-lite-v2")
        old = (d / r.DB).read_bytes()
        assert r.run_job(d, rows, sha, automatic=True) is None
        try:
            r.run_job(d, [dict(rows[0], sha256="0"*64)], sha)
        except ValueError as exc:
            assert "source changed" in str(exc)
        else:
            raise AssertionError("corrupt input accepted")
        assert old == (d / r.DB).read_bytes()
        print("PASS protection and idempotence")


if __name__ == "__main__":
    import sys
    verify(Path(sys.argv[1]))
