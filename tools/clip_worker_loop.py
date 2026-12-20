"""Persistent Clip worker: keep YOLO/CLIP/SigLIP models warm across bounded batches."""
import sys
import time
import traceback

import clip_review_worker as worker


def main(role):
    while True:
        try:
            worker.main(role)
        except Exception:
            traceback.print_exc()
        time.sleep(1)


if __name__ == "__main__":
    main(sys.argv[1])
