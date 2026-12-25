"""Shared SigLIP vocabulary, prompts and image encoder for object retrieval."""
import perception_pipeline as core

LABELS={"锥桶":"traffic cone","减速带":"road speed bump","水马":"plastic water filled traffic barrier",
        "路桩":"traffic bollard","防撞桶":"traffic crash barrel","施工围挡":"construction barricade",
        "道路落物":"debris on road","轮胎":"discarded tire on road","三角警示牌":"warning triangle on road"}
MODEL=core.SIGLIP


class ObjectEncoder:
    def __init__(self, cfg):
        import torch
        from transformers import SiglipProcessor
        self.cfg=cfg
        self.device="cuda" if not core.service_endpoint() and torch.cuda.is_available() else "cpu"
        self.dtype=torch.float16 if self.device=="cuda" else torch.float32
        self.proc=SiglipProcessor.from_pretrained(MODEL,local_files_only=True)
        cfg.pop("inference_service",None)  # A resumed task may use a different backend.
        from perception_engine import encoder
        if core.service_endpoint():
            self.device="cpu"
            cfg["inference_service"]=core.PROTOCOL
        self.model=encoder(MODEL,self.device,self.dtype)

    def prepare_labels(self):
        import torch
        cfg = self.cfg
        self.names=list(LABELS)
        prompts=list(LABELS.values())
        negatives=["flat asphalt road","painted lane markings","zebra crossing","vehicle","road sign","shadow on road","guardrail","roadside building","pedestrian","red and white striped construction warning panel","painted road lines","thin flexible lane delineator post","fire hydrant","street lamp","trash can","traffic sign","flag pole"]
        from road_feedback import DELINEATOR
        self.delineator_index=len(prompts)+negatives.index(DELINEATOR)
        encoded=self.proc(text=["a photograph of a "+n for n in prompts+negatives],padding="max_length",return_tensors="pt")
        with torch.inference_mode():
            self.text=torch.nn.functional.normalize(self.model.get_text_features(**{k:v.to(self.device) for k,v in encoded.items()}).float(),dim=-1)

        self.expand=cfg.get("expand",False)
        if self.expand:
            import frame_recall
            self.concepts=frame_recall.encode_concepts(self)

    def features(self,images):
        import torch
        with torch.inference_mode():
            pixels=self.proc(images=images,return_tensors="pt")["pixel_values"].to(self.device,dtype=self.dtype)
            return torch.nn.functional.normalize(self.model.get_image_features(pixel_values=pixels).float(),dim=-1)


def read_image(path):
    import io, source_frames
    from PIL import Image
    raw=source_frames.read_bytes(path)
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("JPEG","PNG","WEBP") or im.width*im.height>45000000:
            raise ValueError("图片格式或尺寸无效")
        return raw,im.convert("RGB"),{"JPEG":"jpg","PNG":"png","WEBP":"webp"}[im.format]
