from prepare import *
sdk=D/'scene/tools'
patch(sdk/'country_reuse.py',[
 ('            phrases=sorted({t for b in plan["branches"] for t in b["targets"]})','''            import scene_raw
            terms={t for b in plan["branches"] for t in b["targets"]}
            for b in plan["branches"]:
                for field,value in b.get("tags",{}).items():
                    term=scene_raw.ENV.get(field,{}).get(value)
                    if term:terms.add(term)
                if not terms and b.get("semantic_hint"):terms.add(b["semantic_hint"])
            phrases=sorted(terms)'''),
 ('def camera_clips(pictures, original):','def camera_clips(pictures):'),
 ('    if not cursor:\n        return 0,"","",""','    if not cursor:\n        return 0,"","",""')])
patch(sdk/'scene_source.py',[('camera_clips(pictures,image_clip_records)','camera_clips(pictures)')])
cfg=json.loads((D/'candidate.json').read_bytes())
for name in ('country_reuse.py','scene_source.py'):
 cfg['files'][name]=sha(sdk/name)
(D/'candidate.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2))
