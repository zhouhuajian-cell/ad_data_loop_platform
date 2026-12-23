"""Engine adapters for the original U-Net, sign shape and Clip pilot contracts."""
import numpy as np
import perception_pipeline as core


def load_unet(device):
    import torch
    from train_gnd_seg import UNet
    state = torch.load(core.checked_path("unet"), map_location="cpu", weights_only=True)
    net = UNet(3, state.get("ncls", 4), 32)
    net.load_state_dict(state["model"])
    return net.eval().to(device)


def run(engine, op, params, arrays):
    import torch
    if (params or not 1 <= len(arrays) <= 8 or
            any(a.dtype != np.uint8 or a.ndim != 3 or a.shape[2] != 3 or min(a.shape[:2]) < 1
                for a in arrays)):
        raise ValueError("invalid perception input")
    if op == "marking_mask":
        if len(arrays) != 1 or max(arrays[0].shape) > 2048:
            raise ValueError("invalid marking crop")
        net = engine.load((op, core.checked_path("unet")), lambda: load_unet(engine.device))
        rgb = arrays[0][:,:,::-1].astype(np.float32) / 255.
        x = torch.from_numpy(((rgb-.45)/.25).transpose(2,0,1).copy()).to(engine.device)
        with torch.inference_mode():
            return {}, [net(x[None]).argmax(1)[0].byte().cpu().numpy()]
    if engine.device == "cpu":
        raise RuntimeError("vision-language generation requires GPU")
    if op not in ("sign_shape", "clip_description"):
        raise ValueError("unsupported visual task")
    from transformers import AutoProcessor, Qwen2VLForConditionalGeneration
    model = engine.load(("qwen", "bf16"), lambda:
        Qwen2VLForConditionalGeneration.from_pretrained(
            core.POSE, local_files_only=True, torch_dtype=torch.bfloat16,
            device_map="cuda", attn_implementation="sdpa").eval())
    limit = 768 if op == "sign_shape" else QWEN_MAX_PIXELS // (28*28)
    proc = engine.load(("qwen-processor",limit), lambda:
        AutoProcessor.from_pretrained(core.POSE, local_files_only=True,
                                     min_pixels=64*28*28, max_pixels=limit*28*28))
    if op == "sign_shape":
        return dict(labels=classify_local(arrays, model, proc)), []
    from PIL import Image
    frames = [Image.fromarray(a) for a in arrays]
    content = [{"type":"image"} for _ in frames]
    content.append({"type":"text", "text":QWEN_PROMPT.format(k=len(frames))})
    text = proc.apply_chat_template([{"role":"user","content":content}],
                                    tokenize=False, add_generation_prompt=True)
    inputs = proc(text=[text], images=frames, padding=True, return_tensors="pt").to("cuda")
    with torch.inference_mode():
        out = model.generate(**inputs, max_new_tokens=QWEN_MAX_NEW, do_sample=False)
    value = proc.batch_decode(out[:,inputs.input_ids.shape[1]:], skip_special_tokens=True)[0]
    return dict(value=value), []


QWEN_MAX_NEW = 300
QWEN_MAX_PIXELS = 224 * 28 * 28
QWEN_PROMPT = """你是自动驾驶数据标注助手。下面按时间顺序给出同一段行车视频的 {k} 帧画面（帧1最早，帧{k}最晚）。
只输出一个短 JSON 对象，不要 markdown，不要解释。格式：
{{"summary":"不超过30字的概括","events":[{{"label":"简短中文事件名","description":"不超过40字，写明哪个目标、做了什么、依据哪些帧","frames":[2,5],"confidence":"high|medium|low"}}],"uncertain":["不确定的点"]}}
规则：
- 只写画面中可见的动态事件（例如：车辆变道、加塞、刹车、停车等待、行人横穿、非机动车进入车道、拥堵等）。正常的“前车在行驶”不算事件。
- 最多3个事件，同一事件只写一次；没有明确事件时 events 返回空数组。
- 不要猜测车速或意图；不确定时在 uncertain 里说明。
- frames 用 1 到 {k} 的帧号。"""


ENUM = ['circle', 'triangle', 'square', 'diamond',
        'hexagon', 'octagon', 'rect', 'unknown']

# VLM-USE-BETTER: 详细提示 + 更高分辨率（实测 224px 简提示 unknown 占 6 成，
# 384~512px 详提示在 26~42px 的六边形牌上 14/14 判对）
PROMPT = (
    '图里是一块交通标志牌。请只判断牌子的外轮廓形状，忽略文字内容。\n'
    '参照：\n'
    '- 限速、禁止、指示牌多为圆形\n'
    '- 警示牌多为三角形，也有菱形\n'
    '- 指路牌、信息牌多为矩形\n'
    '规则：即使招牌有透视倾斜、模糊、部分遮挡，也请选最接近的形状；'
    '只有完全看不清时才答 unknown。\n'
    '只输出一个词：circle / triangle / square / diamond / hexagon / octagon / rect / unknown\n'
    '形状=')

def upscale(img, size=384, pad=10):
    import cv2
    h, w = img.shape[:2]
    if h < 4 or w < 4:
        return np.full((size, size, 3), 255, np.uint8)
    s = float(size - 2 * pad) / max(h, w)
    img = cv2.resize(img, (max(2, int(round(w * s))),
                           max(2, int(round(h * s)))),
                     interpolation=cv2.INTER_LANCZOS4)
    canvas = np.full((size, size, 3), 255, np.uint8)
    y = (size - img.shape[0]) // 2
    x = (size - img.shape[1]) // 2
    canvas[y:y + img.shape[0], x:x + img.shape[1]] = img
    return canvas


def classify_local(images_bgr, model, proc, batch_size=1):
    import cv2, torch
    out = []
    for i in range(0, len(images_bgr), batch_size):
        chunk = images_bgr[i:i + batch_size]
        texts, imgs = [], []
        for im in chunk:
            rgb = cv2.cvtColor(upscale(im), cv2.COLOR_BGR2RGB)
            msgs = [{'role': 'user', 'content': [
                {'type': 'image'},
                {'type': 'text', 'text': PROMPT}]}]
            texts.append(proc.apply_chat_template(
                msgs, tokenize=False, add_generation_prompt=True))
            imgs.append(rgb)
        inputs = proc(text=texts, images=imgs, return_tensors='pt',
                      padding=True).to('cuda')
        with torch.inference_mode():
            gen = model.generate(**inputs, max_new_tokens=6,
                                 do_sample=False,
                                 temperature=None, top_p=None)
        trimmed = gen[:, inputs['input_ids'].shape[1]:]
        raws = proc.batch_decode(trimmed, skip_special_tokens=True)
        for raw in raws:
            low = str(raw).strip().lower()
            hit = 'unknown'
            for e in ENUM:
                if e in low:
                    hit = e
                    break
            out.append((hit, low[:24]))
    return out
