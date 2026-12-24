"""Vision-language verification and shared query names."""
import os
from pathlib import Path

class MultiFrameJudge:
    """Offline local Qwen2-VL worker. Load once per isolated evaluation."""
    def __init__(self,model_path,quantize=True,*,precision="bf16",keep_visual=True):
        import torch
        from transformers import AutoProcessor,Qwen2VLForConditionalGeneration,BitsAndBytesConfig
        if os.getenv("PERCEPTION_CHANNEL")=="production":
            raise RuntimeError("review-only model")
        root=Path(model_path).resolve(strict=True)
        self.identity = str(root)
        self.processor=AutoProcessor.from_pretrained(str(root),local_files_only=True,
                                                   min_pixels=56*56,max_pixels=768*448)
        layout={"":0}
        if quantize and torch.cuda.mem_get_info()[0]<8*1024**3:
            layout={"model.embed_tokens":"cpu","lm_head":"cpu","model.layers":0,
                    "model.norm":0,"model.rotary_emb":0,"visual":0}
        dtype={"fp16":torch.float16,"bf16":torch.bfloat16}[precision]
        kwargs=dict(torch_dtype=dtype,device_map=layout,local_files_only=True,
                    attn_implementation="sdpa")
        if quantize:
            kwargs["quantization_config"]=BitsAndBytesConfig(load_in_4bit=True,
                bnb_4bit_compute_dtype=dtype,bnb_4bit_quant_type="nf4",
                llm_int8_skip_modules=["visual","lm_head"] if keep_visual else None,
                bnb_4bit_use_double_quant=True,llm_int8_enable_fp32_cpu_offload=True)
        self.model=Qwen2VLForConditionalGeneration.from_pretrained(str(root),**kwargs).eval()
        if keep_visual:
            validate_visual(self.model.visual,dtype)
        # The A/B/C decision only needs three rows of the output projection.
        from safetensors import safe_open
        import json
        ids=[self.processor.tokenizer.encode(c,add_special_tokens=False) for c in ("A","B","C","Yes","No")]
        if any(len(v)!=1 for v in ids):
            raise ValueError("invalid vote vocabulary")
        files=json.loads((root/"model.safetensors.index.json").read_bytes())["weight_map"]
        if layout.get("model.embed_tokens")=="cpu":
            # Accelerate normally stages the entire vocabulary on GPU for
            # each forward pass. Transfer only the requested token vectors.
            class HostEmbedding(torch.nn.Embedding):
                def forward(self, ids):
                    return super().forward(ids.cpu()).to(ids.device,dtype=dtype)
            with safe_open(str(root/files["model.embed_tokens.weight"]),framework="pt",device="cpu") as f:
                self.model.model.embed_tokens=HostEmbedding.from_pretrained(f.get_tensor("model.embed_tokens.weight"))
        with safe_open(str(root/files["lm_head.weight"]),framework="pt",device="cpu") as f:
            weights=f.get_slice("lm_head.weight")
            choices=torch.cat([weights[i:i+1] for i, in ids]).to("cuda",dtype=dtype)
        self.model.lm_head=torch.nn.Linear(choices.shape[1],len(ids),bias=False)
        self.model.lm_head.weight=torch.nn.Parameter(choices,requires_grad=False)
        self.identity += (":nf4" if quantize else "")+":"+precision+(":visual_native" if keep_visual else "")

    def vote(self,images,description,swap=False,semantic=False):
        import torch
        validate_visual(self.model.visual,self.model.visual.patch_embed.proj.weight.dtype)
        options="A = no, B = yes" if swap else "A = yes, B = no"
        prompt=("These chronological dashcam images show the trigger interval. "
                "Use numbered boxes to locate the same targets across frames. "
                "Question: "+description.rstrip("?")+"? A clear appearance in any trigger frame "
                "is sufficient for presence. For motion or interaction, require temporal evidence. "
                "Partial occlusion alone does not mean no. "+options+", C = uncertain. "
                "Respond with one letter only.")
        if semantic:
            prompt=("Chronological dashcam images. Boxes are proposals only. Check the road and lane context. "
                    +description+" Respond with one word only: "+("No or Yes." if swap else "Yes or No."))
        messages=[dict(role="user",content=[dict(type="image") for _ in images]+[dict(type="text",text=prompt)])]
        text=self.processor.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
        batch=self.processor(text=[text],images=images,return_tensors="pt").to("cuda")
        with torch.inference_mode():
            logits=self.model(**batch,use_cache=False).logits[0,-1].float()
            if semantic:
                return logits[[4,3] if swap else [3,4]].softmax(0).cpu().tolist()+[0.]
            return logits[:3].softmax(0).cpu().tolist()


def validate_visual(tower,expected):
    """Transformers casts normalized pixel_values to get_dtype before patch embedding."""
    import torch
    if expected not in (torch.float16,torch.float32,torch.bfloat16) or tower.get_dtype()!=expected:
        raise RuntimeError("unsafe visual input dtype")
    if any(getattr(m,"weight",None) is not None and not m.weight.is_floating_point()
           for m in tower.modules()):
        raise RuntimeError("quantized vision block is not permitted for review")

NAMES={"撑伞":"holding an umbrella","打伞":"holding an umbrella","停放":"parked without a rider","正在骑行":"a person riding a bicycle","骑行":"being ridden","倒地":"lying on its side on the ground","自行车":"bicycle","单车":"bicycle","摩托车":"motorcycle","电动车":"electric scooter",
       "叉车":"forklift","水马":"plastic water filled traffic barrier","路桩":"traffic bollard",
       "行人":"person","货车":"truck","小车":"car","汽车":"car","狗":"dog","猫":"cat",
       "梯子":"ladder","纸箱":"cardboard box","石块":"rock","轮胎":"tire","树枝":"tree branch",
       "路牌":"traffic sign","交通标牌":"traffic sign","锥桶":"traffic cone","减速带":"speed bump"}
if __package__:
    from . import perception_pipeline as core
else:
    import perception_pipeline as core

class PoseVerifier:
    def __init__(self):
        import torch
        from transformers import AutoProcessor,Qwen2VLForConditionalGeneration
        name=core.POSE
        self.proc=AutoProcessor.from_pretrained(name,local_files_only=True,min_pixels=256*256,max_pixels=512*512)
        self.model=Qwen2VLForConditionalGeneration.from_pretrained(name,local_files_only=True,torch_dtype=torch.float16).cuda().eval()


    def english(self,text):
        if text in NAMES:return NAMES[text]
        if text.isascii():return text
        import torch
        msg=[dict(role="user",content="Translate the following visual search phrase to concise English. Output only the translation.\n"+text)]
        enc=self.proc.tokenizer.apply_chat_template(msg,add_generation_prompt=True,return_tensors="pt").cuda()
        with torch.inference_mode():
            result=self.model.generate(input_ids=enc,attention_mask=torch.ones_like(enc),do_sample=False,max_new_tokens=32)
        value=self.proc.tokenizer.decode(result[0,enc.shape[1]:],skip_special_tokens=True).strip()
        if not value or not value.isascii():raise ValueError("无法解析目标，请改用英文描述")
        return value

    def verify(self,crop,prompt):
        import torch
        if min(crop.size)<28:
            from PIL import ImageOps
            crop=ImageOps.pad(crop,(max(28,crop.width),max(28,crop.height)))
        msg=[dict(role="user",content=[dict(type="image"),dict(type="text",text=prompt)])]
        text=self.proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
        inputs=self.proc(text=[text],images=[crop],return_tensors="pt").to("cuda")
        with torch.inference_mode():
            logits=self.model(**inputs).logits[0,-1].float()
            ids=[self.proc.tokenizer.encode(c,add_special_tokens=False)[0] for c in "ABC"]
            return float(logits[ids].softmax(0)[0])
