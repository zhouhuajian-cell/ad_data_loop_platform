"""Versioned country-specific TSR inference. No fallback to another country's head."""
import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path

VERSION = "tsr-country-1.0-rc3"
PRIORITY = ("AT","BR","CZ","DE","ID","RU","SK","TH","CN")
COUNTRIES = tuple("AT BR CN CZ DE ID RU SK TH".split())
DEFAULT = Path(__file__).resolve().parents[1]/"configs/tsr/taxonomy_35.json"
# Only explicit mappings. A template directory or a fuzzy filename match is not approval.
MATERIALS = {
    "Ban_NoEntry":"prohibition_no_entry_circ.png",
    "Ban_Overtaking":"prohibition_no_overtaking_circ.png",
    "Ban_TurnLeft":"prohibition_no_left_circ.png",
    "Ban_TurnRight":"prohibition_no_right_circ.png",
    "Ban_Turn":"prohibition_no_u_turn_circ.png",
    "Warning_Child":"warning_children_tri.png",
}


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for buf in iter(lambda:fh.read(1<<20),b""):
            sha.update(buf)
    return sha.hexdigest()


def country(path="", explicit=""):
    parts = re.split(r"[\\/]",str(path))
    # Prefer ISO directory components, then explicit camera / batch tokens.
    codes = {p.upper() for p in parts if p.upper() in COUNTRIES and p not in ("id","at")}
    codes.update(t for p in parts for t in re.split("[-_ .]",p) if t in COUNTRIES)
    if explicit:
        codes.add(str(explicit).upper())
    if len(codes)>1:
        raise ValueError("标牌国家冲突，请按采集来源拆分任务")
    code = next(iter(codes),"")
    if code and code not in COUNTRIES:
        raise ValueError("未登记标牌国家")
    return code


def taxonomy(path=DEFAULT):
    data=json.loads(Path(path).read_bytes())
    classes={c["code"]:c for c in data["classes"]}
    if (len(classes)!=35 or len(data["classes"])!=35 or classes["Other"]["id"]!=0
            or {c["id"] for c in classes.values()}!=set(range(35))):
        raise ValueError("无效的标牌类别表")
    return classes


def canonical(code):
    return "Other" if code in ("Other","OTHER") else code


def xml_attributes(entry):
    parts=[s.strip() for s in entry["xml_tag"].split("|")]
    fields=["firstAttribute","LimitType","type","LimitTypeOverseas","TrafficReduceType"]
    return dict(zip(fields,parts))


def checked(root, record):
    path=(root/record["file"]).resolve(strict=True)
    path.relative_to(root.resolve())
    if digest(path)!=record["sha256"]:
        raise ValueError("标牌发布文件摘要不一致 "+path.name)
    return path


class Release:
    def __init__(self, manifest, expected, *, evaluation=False, approval=None):
        self.path=Path(manifest).resolve()
        self.root=self.path.parent
        if not expected or digest(self.path)!=expected:
            raise ValueError("标牌发布清单不一致")
        self.data=json.loads(self.path.read_bytes())
        if self.data["version"]!=VERSION or not self.data["routes"] or set(self.data["routes"])-set(COUNTRIES):
            raise ValueError("标牌版本或国家路由无效")
        self.scope=None
        self.pin=expected
        self.evaluation=evaluation
        if not evaluation:
            for file,sha in self.data["backbone_hashes"].items():
                if digest(file)!=sha:
                    raise ValueError("标牌特征权重变化")
        self.classes=taxonomy(checked(self.root,self.data["taxonomy"]))
        for name,sha in self.data["code"].items():
            if digest(Path(__file__).with_name(name))!=sha:
                raise ValueError("标牌算法版本不匹配 "+name)
        if not evaluation:
            if __package__:
                from .tsr_acceptance import require_gate
            else:
                from tsr_acceptance import require_gate
            if approval is None:
                require_gate(self)
            else:
                if __package__:
                    from .tsr_rollout import validate
                else:
                    from tsr_rollout import validate
                self.scope=validate(self,approval)

    def check_scope(self,cc):
        if self.scope is not None and cc!=self.scope:
            raise ValueError("国家授权不匹配")

    def detector(self,cc):
        self.check_scope(cc)
        name=self.data["routes"][cc]["detector"]
        record=self.data["detectors"][name]
        return str(checked(self.root,record)),record["sha256"]

    def asset(self,cc,code):
        self.check_scope(cc)
        if code=="Other" or code not in self.classes:
            raise ValueError("不可交付的标牌类别")
        spec=self.data["routes"][cc]["assets"].get(code)
        if not spec or Path(spec["file"]).parts[:2]!=("assets",cc):
            raise ValueError("缺少本国已映射素材")
        if not self.evaluation and not spec.get("approved"):
            raise ValueError("素材未通过人工验收")
        return checked(self.root,spec)


def active_pin():
    path=os.getenv("TSR_COUNTRY_MANIFEST")
    sha=os.getenv("TSR_COUNTRY_SHA256")
    if bool(path)!=bool(sha):
        raise RuntimeError("标牌发布配置不完整")
    return sha


@lru_cache(1)
def active_release():
    if not active_pin():
        return None
    path=Path(os.environ["TSR_COUNTRY_MANIFEST"])
    if json.loads(path.read_bytes()).get("format")=="tsr-routes-1":
        return RouteTable(path,active_pin())
    return Release(path,active_pin())


class RouteTable:
    """Load one immutable generation. Never resolve a newer pointer during a task."""
    def __init__(self,path,expected):
        raw=Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected:
            raise ValueError("国家路由清单摘要变化")
        table=json.loads(raw)
        if table.get("format")!="tsr-routes-1" or set(table["countries"])!=set(COUNTRIES):
            raise ValueError("国家路由表不完整")
        self.pin=expected
        self.entries={}
        self.classes=taxonomy()
        for cc,entry in table["countries"].items():
            if entry=="production":
                continue
            if entry.get("country")!=cc:
                raise ValueError("国家路由错配")
            signed=Release(entry["manifest"],entry["release"],approval=entry)
            if signed.classes!=self.classes or signed.scope!=cc:
                raise ValueError("国家类别或凭证错误")
            signed.detector(cc)
            checked(signed.root,signed.data["routes"][cc]["head"])
            self.entries[cc]=signed


def selected(release,cc):
    if isinstance(release,RouteTable):
        if cc and cc not in COUNTRIES:
            raise ValueError("未知国家代码")
        return release.entries.get(cc)
    return release



class FineHeads:
    """DINO and small heads stay on CPU. SigLIP uses the existing shared image operator."""
    def __init__(self,release,vectors):
        self.release=release
        self.vectors=vectors
        self.dino=None
        self.heads={}

    def load(self,cc):
        import torch
        if cc in self.heads:
            return self.heads[cc]
        if __package__:
            from .train_per_country_heads import ResidualMLP,CosineHead
        else:
            from train_per_country_heads import ResidualMLP,CosineHead
        if __package__:
            from .perception_engine import load_country_head
        else:
            from perception_engine import load_country_head
        self.release.check_scope(cc)
        ck=load_country_head(self.release,cc)
        labels=ck["labels"]
        if (ck["country"]!=cc or len(labels)!=len(set(labels)) or not set(labels)<=self.release.classes.keys()
                or "Other" not in labels or not 0<ck["temp"]<100 or ck["d_in"]!=1920):
            raise ValueError("标牌分类头与国家或官方类别不匹配")
        if [ck["siglip_path"],ck["dino_path"]]!=self.release.data["backbones"]:
            raise ValueError("标牌特征模型不一致")
        a,b=ResidualMLP(ck["d_in"],len(labels)),CosineHead(ck["d_in"],len(labels))
        a.load_state_dict(ck["m1"]);b.load_state_dict(ck["m2"])
        self.heads[cc]=(a.eval(),b.eval(),ck["protos"].float(),ck["temp"],labels)
        return self.heads[cc]

    def features(self,images):
        import torch
        from torch.nn.functional import normalize
        if self.dino is None:
            if __package__:
                from .perception_engine import country_dino
            else:
                from perception_engine import country_dino
            self.processor,self.dino=country_dino(self.release)
        sig=normalize(torch.as_tensor(self.vectors(images),dtype=torch.float32),dim=-1)
        inputs=self.processor(images=images,return_tensors="pt")
        tokens=self.dino(**inputs).last_hidden_state
        dino=normalize(torch.cat([tokens[:,0],tokens[:,1:].mean(1)],dim=1),dim=-1)
        return normalize(torch.cat([sig*.75,dino*.66],dim=1),dim=-1)

    def classify(self,cc,image,hits):
        import torch
        if not hits:
            return hits
        a,b,proto,temp,labels=self.load(cc)
        with torch.inference_mode():
            for start in range(0,len(hits),2):
                rows=hits[start:start+2]
                crops=[]
                for hit in rows:
                    x,y,r,d=hit["box"]
                    pad=max(r-x,d-y)*.14
                    crops.append(image.crop((max(0,int(x-pad)),max(0,int(y-pad)),
                                             min(image.width,int(r+pad)),min(image.height,int(d+pad)))))
                z=self.features(crops)
                logits=.48*a(z)+.37*b(z)+.15*(z@proto.T)*14
                probs=torch.softmax(logits/temp,dim=1)
                if not torch.isfinite(probs).all():
                    raise ValueError("标牌分类分数无效")
                for hit,vec in zip(rows,probs):
                    idx=int(vec.argmax())
                    code=labels[idx]
                    confidence=float(vec[idx])
                    hit.update(country=cc,fine_code=code,fine_id=self.release.classes[code]["id"],
                               fine_score=confidence,tsr_release=self.release.pin,
                               needs_review=hit.get("decision")=="review" or confidence<.70 or code=="Other" or hit.get("expanded",False))
        return hits
