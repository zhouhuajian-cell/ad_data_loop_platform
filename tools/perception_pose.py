"""Vision-language verification and shared query names."""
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
