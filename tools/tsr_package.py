"""Build an immutable TSR snapshot. No activation or mutable latest symlink."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

if __package__:
    from .tsr_country import COUNTRIES, DEFAULT, VERSION, MATERIALS, digest, taxonomy
else:
    from tsr_country import COUNTRIES, DEFAULT, VERSION, MATERIALS, digest, taxonomy


def package(out, models, library, baseline, table=DEFAULT, catalog=None, sources=None, fusion=None, countries=COUNTRIES, v3_run=None, v4_run=None):
    import torch
    classes=taxonomy(table)
    from tsr_fusion import policy
    if not countries or set(countries)-set(COUNTRIES):
        raise ValueError("unknown country package")
    floors=policy({cc:v for cc,v in json.loads(fusion.read_bytes()).items() if cc in countries},
                  countries) if fusion else {}
    overrides=json.loads(sources.read_bytes()) if sources else {}
    approved=json.loads(catalog.read_bytes()) if catalog else {}
    if set(approved)-set(COUNTRIES):
        raise ValueError("unknown country in asset catalog")
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        root=Path(tmp)
        def archive(src,name):
            target=root/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,target)
            sha=digest(target)
            if sha!=digest(src):
                raise ValueError("TSR asset changed during snapshot")
            return {"file":name,"sha256":sha}
        detectors={name:archive(Path(overrides.get(name,path)),"detectors/"+name+".pt") for name,path in {
            "active":baseline,"v1":models/"tsr_sign_global/tsr_sign_global.pt",
            "v2":models/"tsr_sign_global/tsr_sign_global_v2.pt"}.items()}
        data=dict(version=VERSION,taxonomy=archive(table,"taxonomy.json"),detectors=detectors,
                  routes={},code={name:digest(Path(__file__).with_name(name)) for name in
                    ("tsr_geometry.py","tsr_rollout.py","tsr_fusion.py","tsr_country.py","tsr_mining.py","tsr_sim_v2.py","train_per_country_heads.py",
                     "tsr_production.py","tsr_shape_guard.py","tsr_engine.py","tsr_acceptance.py")})
        if v3_run:
            if fusion or "CN" in countries:
                raise ValueError("V3 overseas primary only")
            from tsr_v3 import VERSION as candidate_version
            training=json.loads((v3_run/"trained.json").read_bytes())
            if (training["version"]!=candidate_version or training["pin"]!=digest(v3_run/"global-pin.json")
                    or training["sha"]!=digest(v3_run/"tsr_sign_global_v3.pt")):
                raise ValueError("V3 training contract mismatch")
            detectors["v3"]=archive(v3_run/"tsr_sign_global_v3.pt","detectors/v3.pt")
            data["training"]=archive(v3_run/"trained.json","training.json")
            data["code"]["tsr_v3.py"]=digest(Path(__file__).with_name("tsr_v3.py"))
        if v4_run:
            if not v3_run or fusion or "CN" in countries:
                raise ValueError("need V3 parent and separate overseas routes")
            if __package__:
                from .tsr_v4 import validate, PARENT
            else:
                from tsr_v4 import validate, PARENT
            policy=json.loads((v4_run/"policy.json").read_bytes())
            validate(policy)
            if detectors["v3"]["sha256"]!=PARENT:
                raise ValueError("wrong V3 parent")
            detectors["v4"]=archive(v3_run/"tsr_sign_global_v3.pt","detectors/v4.pt")
            if detectors["v4"]["sha256"]!=PARENT:
                raise ValueError("V4 primary changed during packaging")
            files={"policy":"policy.json","face":"faces.npz","edge":"edges.npz","rear":"rear.npz"}
            data["v4"]={k:archive(v4_run/f,"v4/"+f) for k,f in files.items()}
            data["v4"]["version"]=policy["version"]
            if json.loads((root/"v4/policy.json").read_bytes())!=policy:
                raise ValueError("V4 policy changed during packaging")
            for k in ("face","edge","rear"):
                if data["v4"][k]["sha256"]!=policy["artifacts"][files[k]]:
                    raise ValueError("V4 weights inconsistent with calibration")
            for filename in ("tsr_v4.py","tsr_v4_faces.py","tsr_v4_edges.py","tsr_v4_detail.py","tsr_v4_triangle.py","tsr_v4_backs.py","tsr_rc3_classifier.py"):
                data["code"][filename]=digest(Path(__file__).with_name(filename))
        for cc in countries:
            record=archive(Path(overrides.get(cc,models/"tsr_heads"/cc/"head_v1.pt")),"heads/"+cc+".pt")
            head=torch.load(root/record["file"],map_location="cpu",weights_only=True)
            if head["country"]!=cc or not set(head["labels"])<=classes.keys() or "Other" not in head["labels"]:
                raise ValueError("wrong country or taxonomy "+cc)
            paths=[head["siglip_path"],head["dino_path"]]
            if data.setdefault("backbones",paths)!=paths:
                raise ValueError("backbone mismatch")
            assets={}
            for code in sorted(set(MATERIALS)|set(approved.get(cc,{}))):
                if code not in classes or code=="Other":
                    raise ValueError("unknown official sign code")
                entry=approved.get(cc,{}).get(code)
                if entry:
                    src=library/cc/entry["file"]
                    if (type(entry.get("reviewed")) is not bool or digest(src)!=entry["sha256"]):
                        raise ValueError("unverified material")
                else:
                    src=library/cc/MATERIALS[code]
                    if code=="Ban_NoEntry" and cc in ("BR","TH"):
                        src=library/cc/"prohibition_no_entry_v2_circ.png"
                if src.is_file():
                    src.resolve().relative_to((library/cc).resolve())
                    assets[code]=archive(src,"assets/"+cc+"/"+code+".png")
                    assets[code]["approved"]=bool(entry and entry["reviewed"])
                    if entry and "speed" in entry:
                        assets[code]["speed"]=entry["speed"]
            data["routes"][cc]=dict(detector="v4" if v4_run else "v3" if v3_run else ("v2" if cc=="CN" else "v1"),
                                     head=record,labels=head["labels"],assets=assets,addition_floor=floors.get(cc))
        data["backbone_hashes"]={str(p):digest(p) for path in paths for p in sorted(Path(path).iterdir())
                                  if p.suffix in (".safetensors",".json",".bin")}
        manifest=root/"manifest.json"
        manifest.write_text(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True),encoding="utf8")
        dest=out/digest(manifest)
        if dest.exists():
            if any(digest(dest/p.relative_to(root))!=digest(p) for p in root.rglob("*") if p.is_file()):
                raise ValueError("existing TSR snapshot corrupted")
        else:
            root.rename(dest)
        return dest/"manifest.json"


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--models",type=Path,default=Path("/data/models"))
    parser.add_argument("--library",type=Path,default=Path("/data/tsr_library_v3"))
    parser.add_argument("--baseline",type=Path,default=Path("/opt/ad_mining/tsr_sign.pt"))
    parser.add_argument("--countries",nargs="+",choices=COUNTRIES,default=COUNTRIES)
    parser.add_argument("--fusion",type=Path)
    parser.add_argument("--v3-run",type=Path)
    parser.add_argument("--v4-run",type=Path)
    parser.add_argument("--sources",type=Path)
    parser.add_argument("--catalog",type=Path)
    parser.add_argument("--taxonomy",dest="table",type=Path,default=DEFAULT)
    print(package(**vars(parser.parse_args())))
