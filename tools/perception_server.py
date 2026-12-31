"""One offline, bounded inference process per GPU. Launch using a private runtime directory."""

import os, json, time, socketserver, threading
from collections import Counter, OrderedDict
from concurrent.futures import Future
from pathlib import Path
import numpy as np
import perception_rpc as rpc
import perception_pipeline as core
import perception_specialists as specialists


class Engine:
    def __init__(self, device=0):
        self.device = device
        self.cache = OrderedDict()
        self.counts = Counter()

    def load(self, key, loader):
        if key not in self.cache:
            if len(self.cache) >= 5:
                self.cache.popitem(last=False)
            self.cache[key] = loader()
            self.counts["loads"] += 1
        self.cache.move_to_end(key)
        return self.cache[key]

    def run(self, op, p, arrays):
        import torch

        if not any(op in operations for operations in core.CAPABILITIES.values()):
            raise ValueError("unknown operation")
        self.counts[op] += 1
        if op in ("marking_mask", "sign_shape", "clip_description"):
            from perception_legacy import run
            return run(self, op, p, arrays)
        if op in specialists.OPS:
            return specialists.run(self, op, p, arrays)
        if op in ("detect", "names"):
            if isinstance(p.get("weight"),str) and p["weight"] in rpc.WEIGHTS and core.artifacts_for(p["weight"]) != core.manifest()["artifacts"][p["weight"]]:
                raise RuntimeError("detector weights changed after startup")
            weight = p["weight"]
            prompts = p["prompts"]
            if (
                weight not in rpc.WEIGHTS
                or not isinstance(prompts, list)
                or len(prompts) > 96
                or any(not isinstance(x, str) or len(x) > 512 for x in prompts)
            ):
                raise ValueError("unregistered model or vocabulary")
            opts = p.get("options", {})
            if set(opts) - {
                "conf",
                "imgsz",
                "classes",
                "iou",
                "max_det",
                "half",
                "quantize",
                "agnostic_nms",
                "rect",
            }:
                raise ValueError("unsupported detection options")
            if self.device == "cpu":
                # Some production callers explicitly request FP16 for CUDA.
                # Do not emulate it in software during a CPU-only replay.
                opts = {k:v for k,v in opts.items() if k not in ("quantize","half")}
            if not 32 <= int(opts.get("imgsz", 640)) <= 2048:
                raise ValueError("invalid size")
            if any(a.ndim != 3 or a.shape[2] != 3 or a.dtype != np.uint8 for a in arrays):
                raise ValueError("invalid BGR")

            if op=="detect" and "fusion_bundle" in p:
                import perception_fastpath
                if weight!=core.WORLD_SMALL or opts!={"imgsz":640,"conf":.25}:
                    raise ValueError("incompatible fusion detector")
                route=perception_fastpath.resolve(p["fusion_bundle"],prompts)
                if route:
                    from ultralytics import YOLO
                    return perception_fastpath.detect(self,p["fusion_bundle"],route,arrays,YOLO)

            def create():
                if prompts:
                    if weight not in (core.WORLD, core.WORLD_SMALL):
                        raise ValueError("unexpected vocabulary")
                    from perception_engine import local_world
                    return local_world(weight, prompts)
                return rpc.detector(weight)

            # Predictors remember options. Never share a predictor between different contracts.
            key = (
                weight,
                tuple(prompts),
                json.dumps({k: v for k, v in opts.items() if k != "conf"}, sort_keys=True),
            )
            if op == "detect":
                opts = dict({"conf": 0.25}, **opts)
                if self.device == 0 and os.getenv("PERCEPTION_TRT_DIR") and not prompts:
                    from perception_trt import predict_if_ready
                    result = predict_if_ready(self, weight, arrays, opts)
                    if result is not None:
                        result[0]["backend"]="tensorrt"
                        return result
            model = self.load(key, create)
            info = dict(names=[model.names[k] for k in range(len(model.names))])
            if op == "names":
                return info, []
            out = model.predict(arrays, device=self.device, verbose=False, batch=len(arrays), **opts)
            return info, [r.boxes.data.float().cpu().numpy() for r in out]
        if op in ("image", "text"):
            keys = p["keys"]
            if (
                not keys
                or set(keys)
                - (
                    {"pixel_values"}
                    if op == "image"
                    else {"attention_mask", "input_ids", "position_ids"}
                )
                or len(keys) != len(arrays)
            ):
                raise ValueError("invalid encoder keys")
            if not all(1 <= len(a) <= 32 for a in arrays):
                raise ValueError("invalid batch")

            def load_encoder():
                from transformers import SiglipModel, CLIPModel
                MODEL = core.SIGLIP

                if p["name"] not in core.ENCODERS:
                    raise ValueError("unregistered encoder")
                cls = SiglipModel if p["name"] == MODEL else CLIPModel
                return (
                    cls.from_pretrained(p["name"], local_files_only=True, torch_dtype=torch.float32 if self.device=="cpu" else torch.float16)
                    .to(self.device)
                    .eval()
                )

            model = self.load(("encoder", p["name"]), load_encoder)
            tensors = {k: torch.from_numpy(a).to(self.device) for k, a in zip(keys, arrays)}
            if op == "image":
                x = tensors["pixel_values"]
                if x.dtype == torch.uint8:
                    x = x.float() / 127.5 - 1
                tensors["pixel_values"] = x.float() if self.device=="cpu" else x.half()
            with torch.inference_mode():
                out = (model.get_image_features if op == "image" else model.get_text_features)(**tensors)
            return {}, [out.float().cpu().numpy()]
        if op == "mask_logits":
            name = p["name"]
            keys = p["keys"]
            if name not in core.MASKS:
                raise ValueError("unregistered segmentation model")
            if (
                len(keys) != len(arrays)
                or set(keys) - {"pixel_values", "pixel_mask"}
                or "pixel_values" not in keys
            ):
                raise ValueError("invalid segmentation inputs")
            dtype = torch.float16 if p["half"] and self.device != "cpu" else torch.float32
            model = self.load(("mask", name, dtype), lambda: rpc.mask_model(name, self.device, dtype))
            with torch.inference_mode():
                batch = {k: torch.from_numpy(a).to(self.device) for k, a in zip(keys, arrays)}
                batch["pixel_values"] = batch["pixel_values"].to(dtype)
                result = model(**batch)
            return {}, [
                result.class_queries_logits.cpu().numpy(),
                result.masks_queries_logits.cpu().numpy(),
            ]
        if op in ("translate","score","verify"):
            from PIL import Image
            from perception_pose import PoseVerifier
            from frame_zero_shot import visual_check
            text = p.get("text")
            if (not isinstance(text,str) or not 0<len(text)<=2048 or
                    len(arrays)!=int(op!="translate") or any(
                    a.dtype!=np.uint8 or a.ndim!=3 or a.shape[2]!=3 for a in arrays)):
                raise ValueError("invalid visual verification request")
            if self.device=="cpu":
                raise RuntimeError("pose verification requires isolated GPU validation")
            verifier = self.load(("verifier",core.POSE), PoseVerifier)
            if op=="translate":
                return dict(value=verifier.english(text)), []
            image = Image.fromarray(arrays[0])
            value = verifier.verify(image,text) if op=="verify" else visual_check(verifier,image,text)
            if not np.isfinite(value):
                raise ValueError("invalid verifier output")
            return dict(value=float(value)), []
        if op in ("visual_prompt","segment_prompt"):
            from perception_prompt import infer
            return infer(self,op,p,arrays,"cpu" if self.device=="cpu" else "cuda")
        if op in ("describe", "ground"):
            import perception_visual as visual
            from PIL import Image

            images = [Image.fromarray(a) for a in arrays]
            if op == "describe":
                return {}, [visual.shared("cpu" if self.device=="cpu" else "cuda").describe(images)]
            return dict(hits=visual.ground(images[0], p["labels"], p["threshold"], "cpu" if self.device=="cpu" else "cuda")), []
        raise ValueError("unknown operation")


class Scheduler:
    def __init__(self, engine):
        self.engine = engine
        self.cv = threading.Condition()
        self.pending = []
        self.stopped = False
        self.thread = threading.Thread(target=self.worker, daemon=True)
        self.thread.start()

    def close(self):
        with self.cv:
            self.stopped = True
            self.cv.notify_all()
        self.thread.join()

    def submit(self, info, arrays):
        if info["op"] == "detect" and not arrays:
            raise ValueError("missing detection inputs")
        future = Future()
        priority = max(0, min(2, int(info.get("priority", 1))))
        with self.cv:
            if self.stopped or len(self.pending) >= 12:
                raise RuntimeError("inference queue full")
            self.pending.append((time.monotonic(), priority, info["op"], info["params"], arrays, future))
            self.cv.notify()
        return future

    def take(self):
        with self.cv:
            self.cv.wait_for(lambda: self.pending or self.stopped)
            if not self.pending:
                return []
            # A lower priority request gains one level after 250 ms.
            index = min(
                range(len(self.pending)), key=lambda i: self.pending[i][0] + 0.25 * self.pending[i][1]
            )
            first = self.pending.pop(index)
            group = [first]
            total = len(first[4])
            if first[2] == "detect" and total and total < rpc.MAX_BATCH:
                if not self.pending:
                    self.cv.wait(timeout=0.002)
                for item in list(self.pending):
                    if (
                        item[2:4] == first[2:4]
                        and total + len(item[4]) <= rpc.MAX_BATCH
                        and all(a.shape == first[4][0].shape for a in first[4] + item[4])
                    ):
                        group.append(item)
                        self.pending.pop(next(i for i, t in enumerate(self.pending) if t is item))
                        total += len(item[4])
            return group

    def worker(self):
        while True:
            group = self.take()
            if not group:
                return
            group = [r for r in group if r[-1].set_running_or_notify_cancel()]
            if not group:
                continue
            op, params = group[0][2:4]
            arrays = [a for r in group for a in r[4]]
            meta, out = None, None
            try:
                if op == "health":
                    meta, out = dict(counts=dict(self.engine.counts), pending=len(self.pending)), []
                else:
                    meta, out = self.engine.run(op, params, arrays)
                if op == "detect" and len(out) != len(arrays):
                    raise RuntimeError("incomplete batch")
                self.engine.counts["merged"] += len(group) - 1
                for r in group:
                    n = len(r[4])
                    r[-1].set_result((meta, out[:n] if op == "detect" else out))
                    out = out[n:]
            except Exception as exc:
                if "out of memory" in str(exc).lower():
                    import torch

                    self.engine.cache.clear()
                    torch.cuda.empty_cache()
                self.engine.counts["errors"] += 1
                for r in group:
                    if not r[-1].done():
                        r[-1].set_exception(RuntimeError(str(exc)[:400]))
            finally:
                # Release input buffers even when the service goes idle.
                del arrays, group, r, meta, out


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(120)
        fut = None
        try:
            info, arrays = rpc.receive(self.request)
            if info.get("build") != core.release_id():
                raise ValueError("perception client and service builds differ")
            fut = self.server.scheduler.submit(info, arrays)
            meta, parts = fut.result(timeout=110)
            params = info["params"]
            op = info["op"]
            if op == "detect":
                rpc.validate_boxes(meta["names"], parts, arrays)
            model = params.get("weight") if op in ("detect","names") else params.get("name") if op in ("mask_logits","image","text") else None
            if op=="health":
                meta = dict(meta,manifest=core.manifest())
            model = {"verify":core.POSE,"score":core.POSE,"translate":core.POSE,
                     "sign_shape":core.POSE,"clip_description":core.POSE,
                     "ground":core.GROUND,"describe":core.DINO,"visual_prompt":"yoloe-11s-seg.pt",
                     "segment_prompt":"sam2.1_t.pt"}.get(op, model)
            record = core.release_record(op, model)
            if op in specialists.OPS or op=="marking_mask":
                record["specialist"] = op
            record["backend"] = meta.get("backend","torch")
            rpc.send(self.request, dict(meta,perception_release=record), parts)
        except Exception as exc:
            if fut:
                fut.cancel()
            try:
                rpc.send(self.request, {"error": str(exc)[:400]})
            except OSError:
                pass


class Server(socketserver.ThreadingMixIn, getattr(socketserver, "UnixStreamServer", object)):
    # Only instantiated on Linux. No TCP fallback.
    request_queue_size = 12
    daemon_threads = True

    def __init__(self, path, scheduler):
        self.scheduler = scheduler
        self.slots = threading.BoundedSemaphore(12)
        super().__init__(path, Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        super().process_request(request, address)

    def process_request_thread(self, *args):
        try:
            super().process_request_thread(*args)
        finally:
            self.slots.release()


def main():
    import fcntl, signal, torch
    from perception_acceptance import production_check
    production_check(core.release_id())

    path = Path(os.environ.pop("PERCEPTION_SOCKET"))
    os.environ.pop("PERCEPTION_REQUIRE_SERVICE",None)
    if os.getenv("PERCEPTION_BUILD",core.release_id()) != core.release_id():
        raise RuntimeError("unexpected perception build")
    if (
        not path.is_absolute()
        or path.parent.stat().st_uid != os.getuid()
        or path.parent.stat().st_mode & 0o077
    ):
        raise RuntimeError("private runtime directory required")
    os.umask(0o077)
    os.environ.update(HF_HUB_OFFLINE="1", YOLO_OFFLINE="1", YOLO_AUTOINSTALL="false")
    lock = open(str(path) + ".lock", "a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if path.is_socket():
        path.unlink()
    cpu = os.getenv("PERCEPTION_CPU_REPLAY")=="1"
    if cpu and os.getenv("CUDA_VISIBLE_DEVICES")!="-1":
        raise RuntimeError("CPU replay requires CUDA disabled")
    if not cpu:
        torch.cuda.set_per_process_memory_fraction(float(os.getenv("PERCEPTION_GPU_FRACTION", ".75")))
    scheduler = Scheduler(Engine("cpu" if cpu else 0))
    try:
        with Server(str(path), scheduler) as service:
            signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=service.shutdown).start())
            service.serve_forever()
    finally:
        scheduler.close()
        if path.is_socket():
            path.unlink()


if __name__ == "__main__":
    main()
