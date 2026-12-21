"""Qwen2-VL second-opinion review for only the still-unknown semantic dimensions.

VLM output is stored as context.vlm_review and added to context.candidate, so it
enters the normal pending -> confirmation path. It never overwrites verified
labels and abstentions ("unknown"/null) leave the dimension untouched.
"""
import json, math, os, re, time
from collections import Counter

POLICY = "qwen2vl-unknown-review-v1"
MODEL = "Qwen/Qwen2-VL-2B-Instruct"
MAX_NEW = 300
# Compact review frames: 8 x 96 image tokens keeps Qwen2-VL-2B ~1GB under the
# memory used by the concurrent context worker on the shared 12GB GPU.
MAX_PIXELS = 96 * 28 * 28
SUPPORTED = ("weather", "time", "objects", "scene", "road_shape", "road_surface", "junction")
ALLOWED = {
    "time": ("白天", "夜晚"),
    "weather": ("晴天", "阴天", "雨天", "雪天", "雾天"),
    "scene": ("城市道路", "城市快速路", "停车场", "地下停车场", "地面停车场", "收费站", "ETC通道",
              "服务区", "加油站", "充电站", "小区", "园区", "学校", "医院", "商场周边", "隧道",
              "桥梁", "高架", "匝道", "施工区域", "乡村道路", "高速公路"),
    "road_shape": ("直路", "弯道"),
    "road_surface": ("干燥路面", "湿滑路面", "积水", "积雪"),
    "junction": ("无路口", "十字路口", "T型路口", "环岛", "汇入口", "分流区"),
    "objects": ("小车", "大车", "公交车", "行人", "两轮车", "施工机械", "火车"),
}
EN2ZH = {"car": "小车", "truck": "大车", "van": "大车", "bus": "公交车", "person": "行人",
         "pedestrian": "行人", "bicycle": "两轮车", "motorcycle": "两轮车", "train": "火车"}
ABSTAIN = {"", "null", "none", "unknown", "未知", "不确定", "看不清", "无法判断", "无"}


def strip_fences(raw):
    s = (raw or "").strip()
    s = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", s)
    s = re.sub(r"\s*```\s*$", "", s)
    return s.strip()


def parse_json(raw):
    s = strip_fences(raw)
    candidates = [s]
    i, j = s.find("{"), s.rfind("}")
    if i >= 0 and j > i:
        candidates.append(s[i:j + 1])
    for c in candidates:
        for attempt in (c, re.sub(r",\s*([\]}])", r"\1", c)):
            try:
                v = json.loads(attempt)
                if isinstance(v, dict):
                    return v
            except Exception:
                pass
    return {}


def build_prompt(dims):
    lines = [
        "你是自动驾驶数据标注的保守复核员。输入是同一段行车视频按时间顺序抽取的 8 帧。",
        "任务：只复核本次列出的、常规管线尚未判定的字段。你的首要目标是少犯错，而不是把所有字段填满。",
        "【兜底规则】只有画面证据清楚、稳定、可直接看见时才给标签；任何不确定都必须填 null：",
        "- 夜间/低照度/强逆光/过曝/雨雾遮挡/运动模糊导致看不清时，对应字段填 null；",
        "- 天气不能根据车灯、雨刷、路面反光、导航或常识猜；必须看天空、降雨/雪/雾等直接证据，且多帧一致才填；",
        "- 时段必须看连续帧的环境亮度；黄昏/黎明/隧道/地下停车场/只有车灯照明时填 null；",
        "- scene / road_shape / junction 只在有稳定的结构证据（多帧可见建筑、道路边界、车道线、交叉口）时填写；只看到普通道路、无法排除画外路口时 junction 填 null；",
        "- objects 只列清晰可辨的交通参与者；反光、阴影、远处小目标、严重遮挡的不列；没有清晰目标时填 []；",
        "- 如果只是推测、只凭一帧、或看不清，一律填 null。承认看不清是正确输出。",
        "【候选词表】只能使用以下候选词（不要自己造词）：",
    ]
    for dim in dims:
        if dim == "objects":
            lines.append("- objects: 必须是字符串数组，元素只能来自 小车、大车、公交车、行人、两轮车、施工机械、火车；例如 [\"小车\",\"行人\"]。禁止嵌套数组、禁止对象字典、每项不要写理由或置信度；没有清晰目标填 []")
        else:
            lines.append("- %s: 只能从 %s 中选一个；不确定填 null" % (dim, "、".join(ALLOWED[dim])))
    lines += [
        "【输出格式】只输出一个 JSON 对象，不要 markdown、不要解释、不要复述提示或候选列表。",
        "键必须正好是本次请求字段，另加 confidence 和 reason。confidence 是对每个请求字段的独立映射：high/medium/low；只有 high 或 medium 才允许填具体标签，low 时必须把该字段填 null；缺少 confidence 或 reason 的字段视为无效。reason 写不超过 80 字的中文可见依据或看不清原因。",
        '兜底输出示例（不是答案）：{"weather":null,"confidence":{"weather":"low"},"reason":"夜间画面偏暗且天空被遮挡，不能确认天气"}',
        "本次请求字段：" + ", ".join(dims),
        "请直接给出最终 JSON。",
    ]
    return "\n".join(lines)


def _norm_value(dim, value):
    if value is None:
        return []
    if dim == "objects":
        if isinstance(value, str):
            if value.strip().lower() in ABSTAIN:
                return []
            value = re.split(r"[,，、/;；\s]+", value)
        def flatten(x):
            if isinstance(x, dict):
                item_conf = x.get("confidence")
                if item_conf is not None and str(item_conf).strip().lower() not in ("high", "medium"):
                    return []
                v = x.get("type") or x.get("label") or x.get("name") or x.get("value") or ""
                return flatten(v) if not isinstance(v, str) else ([v] if v.strip().lower() not in ABSTAIN else [])
            if isinstance(x, (list, tuple)):
                return [v for item in x for v in flatten(item)]
            if not isinstance(x, str):
                return []
            return [x]
        if not isinstance(value, (list, tuple, dict)):
            return []
        out = []
        for x in flatten(value):
            item_conf = None
            if isinstance(x, dict):
                item_conf = x.get("confidence")
                x = x.get("type") or x.get("label") or x.get("name") or x.get("value") or ""
            if item_conf is not None and str(item_conf).strip().lower() not in ("high", "medium"):
                continue
            s = str(x).strip().lower()
            s = EN2ZH.get(s, EN2ZH.get(s.rstrip("s"), x.strip() if isinstance(x, str) else x))
            s = str(s).strip()
            if s in ALLOWED[dim]:
                out.append(s)
        return sorted(set(out))
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    s = str(value).strip() if value is not None else ""
    if s.lower() in ABSTAIN:
        return []
    return [s] if s in ALLOWED[dim] else []


def normalize_result(raw):
    parsed = parse_json(raw)
    labels = {}
    confidence = parsed.get("confidence") or {}
    if isinstance(confidence, str):
        # Qwen2-VL-2B sometimes returns one scalar confidence for all requested
        # fields instead of the requested per-dimension map; honour it only when
        # it explicitly says high/medium.
        confidence = {d: confidence for d in SUPPORTED if d in parsed}
    if not isinstance(confidence, dict):
        confidence = {}
    # Qwen2-VL-2B sometimes annotates confidence per object instead of a
    # top-level objects entry. Promote only when those per-object confidences
    # are high/medium and at least one valid object was returned.
    if "objects" in parsed and "objects" not in confidence and isinstance(parsed.get("objects"), list):
        def iter_dicts(v):
            if isinstance(v, dict):
                yield v
            elif isinstance(v, (list, tuple)):
                for x in v:
                    yield from iter_dicts(x)
        item_confs = [str(x.get("confidence") or "").strip().lower() for x in iter_dicts(parsed["objects"])]
        if any(c in ("high", "medium") for c in item_confs):
            confidence["objects"] = "high" if any(c == "high" for c in item_confs) else "medium"
    reason = str(parsed.get("reason") or "").strip()[:300]
    for dim in SUPPORTED:
        if dim not in parsed:
            continue
        conf = confidence.get(dim)
        if str(conf or "").strip().lower() not in ("high", "medium"):
            continue
        if not reason:
            continue
        vals = _norm_value(dim, parsed.get(dim))
        if vals:
            labels[dim] = vals
    return dict(policy=POLICY, model=MODEL, labels=labels, confidence=confidence,
                reason=reason, raw=strip_fences(raw)[:1200])


class Reviewer:
    def __init__(self):
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        import torch
        from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
        self.torch = torch
        self.model = Qwen2VLForConditionalGeneration.from_pretrained(
            MODEL, torch_dtype=torch.bfloat16, device_map="cuda", local_files_only=True)
        self.proc = AutoProcessor.from_pretrained(MODEL, local_files_only=True,
                                                  min_pixels=64 * 28 * 28, max_pixels=MAX_PIXELS)

    def run(self, source, detection, dims):
        dims = [d for d in SUPPORTED if d in dims]
        if not dims:
            return None
        import cv2
        from PIL import Image
        import numpy as np
        import source_frames
        frames = detection.get("frames") or []
        unique = []
        seen = set()
        for f in frames:
            key = f.get("source_sha256") or f.get("path")
            if key in seen:
                continue
            seen.add(key); unique.append(f)
        if len(unique) < 2:
            return None
        indices = sorted(set(unique[round(i * (len(unique) - 1) / 7)]["index"] for i in range(8)))
        by_idx = {f["index"]: f for f in frames}
        images, selected = [], []
        for idx in indices:
            f = by_idx.get(idx)
            if not f:
                continue
            try:
                im = source_frames.image(f["path"])
                if im.mode != "RGB":
                    im = im.convert("RGB")
                images.append(im.copy())
                selected.append(idx)
            except Exception:
                continue
        if len(images) < 2:
            return None
        prompt = build_prompt(dims)
        messages = [{"role": "user", "content": [{"type": "image"} for _ in images] + [{"type": "text", "text": prompt}]}]
        text = self.proc.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.proc(text=[text], images=images, padding=True, return_tensors="pt").to("cuda")
        start = time.time()
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=MAX_NEW, do_sample=False)
        raw = self.proc.batch_decode(out[:, inputs.input_ids.shape[1]:], skip_special_tokens=True)[0]
        result = normalize_result(raw)
        result["frames"] = selected
        result["seconds"] = round(time.time() - start, 2)
        return result
