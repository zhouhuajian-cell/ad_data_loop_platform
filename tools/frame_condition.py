"""Open vocabulary source-frame retrieval. Ranking scores are not probabilities."""

NAMES={"停放":"parked without a rider","正在骑行":"a person riding a bicycle","骑行":"being ridden","倒地":"lying on its side on the ground","自行车":"bicycle","单车":"bicycle","摩托车":"motorcycle","电动车":"electric scooter",
       "行人":"person","货车":"truck","小车":"car","汽车":"car","狗":"dog","猫":"cat",
       "梯子":"ladder","纸箱":"cardboard box","石块":"rock","轮胎":"tire","树枝":"tree branch",
       "路牌":"traffic sign","交通标牌":"traffic sign","锥桶":"traffic cone","减速带":"speed bump"}
BIKE_POS=["a bicycle lying flat on its side on the ground","a fallen bicycle lying down on the road","a bike laying on its side on the pavement"]
BIKE_NEG=["an upright parked bicycle","a person riding a bicycle","a motorcycle or motor scooter",
          "a bicycle standing leaning against a wall","a bicycle flipped upside down with wheels pointing up",
          "a bike rack","a shadow on the road","a person standing","a bicycle painted on asphalt"]

class PoseVerifier:
    def __init__(self):
        import torch
        from transformers import AutoProcessor,Qwen2VLForConditionalGeneration
        name="Qwen/Qwen2-VL-2B-Instruct"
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


class ConditionMatcher:
    def __init__(self,parent,cfg):
        import torch
        from clip_static_obstacle_worker import load_static_model
        self.parent=parent
        self.cfg=cfg
        self.vlm=PoseVerifier()
        name=self.vlm.english(cfg["target"])
        condition=cfg["condition"]
        exclude=cfg["exclude"]
        self.bike=name.lower()=="bicycle" and condition in ("倒地","侧倒","侧倒在地","倒在地上","躺在地上","fallen")
        self.parked=name.lower()=="bicycle" and condition in ("停放","停靠","停放中","parked")
        if self.bike:
            prompts=["bicycle","fallen bicycle lying flat on its side","motorcycle","person","scooter"]
            positive,negative=BIKE_POS,BIKE_NEG
            self.prompt=("Look at the bicycle in the center. Which describes it? A: a pedal bicycle lying flat on its side on the ground. "
                         "B: upright, parked, leaning, being ridden, or wheels up for repair. C: no clear pedal bicycle, other object or unclear. Answer only A, B or C.")
        else:
            phrase=name+" "+self.vlm.english(condition) if condition else name
            prompts=[name,phrase if condition else "a "+name,"background","road","building"]
            positive=["a photo of "+phrase,phrase,"a "+phrase+" on the street"]
            negative=["an empty street","a shadow on the road","road surface","a building facade"]
            self.prompt="Consider the central object. A: clearly shows "+phrase+". B: different object or state. C: missing or unclear. Answer only A, B or C."
        if self.parked:
            prompts=["bicycle","parked bicycle","person","motorcycle","scooter"]
            positive=["a parked bicycle without a rider","bicycles parked at a bike rack","a bicycle leaning against a wall"]
            negative=["a cyclist riding a bicycle","a person sitting on a bike","a motorbike","a person pushing a bicycle","a bicycle lying on its side"]
            self.prompt="What is in the center? A: parked empty pedal bicycle, no rider. B: bicycle carrying a rider or pushed by a person. C: other or unclear. Answer only A, B or C."
        if exclude:
            exclusions=self.vlm.english(exclude)
            self.prompt+=" Choose B if the target matches: "+exclusions
            negative=negative+[exclusions]
        self.context_prompt=("Which is visible? A. A pedal bicycle on the ground, frame on its side, wheels close to horizontal. "
                             "B. Only upright bicycles with vertical wheels, riding or parked. C. Motorbike, other object or unclear. Answer with one letter."
                             if self.bike else "Look at the scene around the central object. "+self.prompt)
        if self.bike and exclude:self.context_prompt+=" Choose B if the target matches: "+exclusions
        if cfg.get("expand"):
            from frame_recall import condition_bank,relation_bank
            self.description=BIKE_POS[0] if self.bike else "a parked bicycle without a rider" if self.parked else "a "+phrase
            self.relation=relation_bank(parent,self.description) if not self.bike and not self.parked else None
            if exclude and not (self.parked and exclusions.strip().lower()=="a person riding a bicycle"):
                self.description+=" excluding "+exclusions
            self.scene_bank=condition_bank(parent,self.description)
        self.detector,_=load_static_model(prompts)
        cfg.update(search_prompts=prompts,verify_prompt=self.prompt,verifier="Qwen2-VL-2B-Instruct",detector="yolov8l-worldv2.pt")
        encoded=parent.proc(text=positive+negative,padding="max_length",return_tensors="pt")
        with torch.inference_mode():
            self.text=torch.nn.functional.normalize(parent.model.get_text_features(**{k:v.cuda() for k,v in encoded.items()}).float(),dim=-1)

    def match(self,images):
        import numpy as np
        views=[]
        for image in images:
            view=image.copy()
            view.thumbnail((1600,1600))
            views.append(view)
        results=self.detector.predict([np.asarray(im)[:,:,::-1].copy() for im in views],
                                      imgsz=1280,conf=.08,verbose=False,device=self.parent.device)
        hits=[[] for _ in views]
        for i,(im,result) in enumerate(zip(views,results)):
            sx=images[i].width/im.width
            sy=images[i].height/im.height
            crops=[];boxes=[]
            for x,y,u,v,c,k in result.boxes.data.cpu().tolist():
                w,h=u-x,v-y
                if k>=2 or c<self.cfg["confidence"] or min(w,h)<16:continue
                if self.bike and (w<h*.8 or w>h*3 or max(w,h)<54):continue
                boxes.append((x,y,u,v,c))
                crops.extend(im.crop((max(0,x-w*a),max(0,y-h*a),min(im.width,u+w*a),min(im.height,v+h*a))) for a in (0,.2))
            if not boxes:continue
            features=[]
            for start in range(0,len(crops),12):
                features.append((self.parent.features(crops[start:start+12])@self.text.T).cpu().numpy())
            scores=np.vstack(features)
            for j,(x,y,u,v,c) in enumerate(boxes):
                pair=scores[2*j:2*j+2]
                margin=float((pair[:,:3].mean(1)-pair[:,3:].max(1)).mean())
                if margin<(-.015 if self.bike else -.025):continue
                w,h=u-x,v-y
                crop=im.crop((max(0,x-w*.25),max(0,y-h*.25),min(im.width,u+w*.25),min(im.height,v+h*.25)))
                evidence=self.vlm.verify(crop,self.prompt)
                if evidence<.42:continue
                context=im.crop((max(0,x-w*.45),max(0,y-h*.45),min(im.width,u+w*.45),min(im.height,v+h*.45)))
                if self.parked:
                    context=im.crop((max(0,x-w*.3),max(0,y-h),min(im.width,u+w*.3),min(im.height,v+h*.15)))
                support=self.vlm.verify(context,self.context_prompt)
                if self.parked and (support<.5 or margin<-.006):continue
                if evidence<.54 and support<.65:continue
                priority=evidence>=.54 and support>=.65 and (not self.bike or w>=h)

                score=.55*evidence+.30*c+.15*float(np.clip(.5+margin*20,0,1))
                hits[i].append(dict(label=self.cfg["target"]+" "+self.cfg["condition"],score=round(score,5),
                    detection=round(c,4),verification_margin=round(margin,5),visual_support=round(evidence,4),
                    context_support=round(support,4),priority=priority,
                    box=[round(x*sx),round(y*sy),round(u*sx),round(v*sy)]))
            hits[i].sort(key=lambda h:(not h["priority"],-h["score"]))
        if self.cfg.get("expand"):
            from frame_recall import verify_scene
            original=[list(row) for row in hits]
            verify_scene(self,images,hits)
            for i,row in enumerate(original):
                if row and not hits[i]:
                    hits[i]=[dict(h,priority=False,weak_context=True) for h in row]
        return hits
