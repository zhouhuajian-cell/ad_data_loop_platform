"""Strict acceptance for annotated camera tasks, distinct from sensor fusion."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import cv2
import numpy as np

SCOPES = dict(tsr="camera_sign_detection", obj="camera_projected_3d", gnd="camera_lane_segmentation")


def require(value,reason):
    if not value:
        raise ValueError(reason)


def load(path):
    return json.loads(path.read_bytes())


def audit(job,module,files):
    job=Path(job)
    cfg=load(job/'config.json')
    prov=load(job/'provenance.json')
    manifest=load(job/'source_files.json')
    require(prov['module'].lower()==module and cfg==prov['config'] and
            prov.get('perception_evidence_sha256') and prov.get('source_files_sha256'),
            "missing production evidence or changed configuration")
    images={Path(i['path']) for i in manifest['files']}
    aux={Path(i['path']) for i in manifest['companions']}
    rows=[load(Path(f)) for f in files]
    require(rows and images,"empty camera task")
    if module in ('tsr','obj'):
        for row in rows:
            name=row['image'] if module=='tsr' else row['frame']+'_obj.jpg'
            require(Path(name).name==name and row.get('render_sha256')==
                    hashlib.sha256((job/name).read_bytes()).hexdigest(),"render changed or not fingerprinted")
    if module=='tsr':
        summary=load(job/'summary.json')
        require(summary['ok']==len(rows) and not summary.get('fail') and not summary.get('quota_gap')
                and not cfg.get('quotas'),"unverified TSR count or quota")
        for row in rows:
            src=Path(row['source_path'])
            xml=src.with_suffix('.xml')
            require(src in images and xml in aux and Path(row.get('source_xml') or xml)==xml,
                    "unbound TSR original")
            group=ET.parse(xml).find('LabelInfo/TrafficSign')
            require(group is not None and int(group.attrib['Amount'])==len(group.findall('Object')),
                    "missing original TrafficSign group")
            require(row['quality']['passed'] is True and row['objects'] and not row.get('tsr_prelabel')
                    and not row.get('fi_prelabel'),"TSR visual check failed")
            checks=row['quality']['objects']
            require(len(checks)==len(row['objects']),"missing per-sign checks")
            for obj,check in zip(row['objects'],checks):
                model=check.get('model_check') or check.get('full_frame_check') or {}
                require(check['pixel_check']['passed'] and model.get('class_id')==0
                        and model.get('iou',0)>=.5 and model.get('confidence',0)>=.5,
                        "sign detection confirmation failed")
                from tsr_xml_review import resolve
                old=resolve(obj['source_bbox'],group.findall('Object'))
                require(old is not None and old.get('shape')=='CIRCLE' and old.get('LimitType')=='SPEED'
                        and old.get('type')=='MAXSPEED' and old.get('isCovered')=='Level0',
                        "unverified original sign")
                asset=Path(cfg['signs_dir'])/cfg['country']/obj['material']
                digest=hashlib.sha256(asset.read_bytes()).hexdigest()
                from tsr_shape_guard import VERIFIED_SPEED
                value=VERIFIED_SPEED.get((cfg['country'],digest))
                require(value and obj['class']=='speed_limit_'+str(value) and obj['shape']=='circle'
                        and not obj.get('label_attributes') and not obj.get('xml_attributes')
                        and any(i['sha256']==digest and Path(i['path'])==asset for i in prov['assets']),
                        "material identity/semantics not verified")
        return
    meta=load(job/'trajectory_manifest.json')
    stems=[row['frame'] for row in rows]
    require(len(set(stems))==len(rows)==len(images)==meta['frames_requested']
            and set(stems)=={i.stem for i in images},"incomplete camera sequence")
    if module=='gnd':
        from gnd_lane_delivery import pair
        require(cfg.get('profile')=='lane_repaint_v1' and sorted(cfg['frames'])==sorted(stems),
                "full lane truth required")
        for stem in stems:
            src,label=pair(Path(cfg['source']),stem)
            require(src in images and label in aux,"unbound lane label")
        return
    require(meta['frames_rendered']==len(rows) and not meta['preview_first_frame']
            and not meta['training_blockers'] and not meta['occlusion_review_required']
            and meta['occlusion_policy']=='hide' and meta['alpha_coverage']['complete']
            and meta['track_count']==1 and meta['trajectory_mode'].startswith('kiss')
            and meta['plan_precheck'] and all(c['ok'] and c['collision_frames']==0
            and c['total']==len(rows) for c in meta['plan_precheck']),"unverified OBJ trajectory")
    if "material_revisions" in meta:
        from task_provenance import hash_file
        expected={a["uid"]:a.get("model_sha256") for a in prov.get("assets",[])}
        revisions={r["uid"]:r for r in meta["material_revisions"]}
        require(len(revisions)==1,"missing or ambiguous model revision")
        for uid,r in revisions.items():
            require((not expected or uid in expected) and expected.get(uid) in (None,r["sha256"])
                    and hash_file(r["path"])["sha256"]==r["sha256"],"OBJ asset revision mismatch")
        require(all(o.get("asset_id") in revisions for row in rows for o in row["objects"]
                    if o["source"]=="synthetic"),"unbound OBJ asset")
    root=Path(meta['source_clip'])
    ids=set()
    for row in rows:
        stem=row['frame']
        require(root/row['telemetry']['camera']/(stem+'.jpg') in images and
                root/'label_lidar_hs_pandar128_topmiddle'/(stem+'.xml') in aux and
                root/'lidar_hs_pandar128_topmiddle'/(stem+'.bin') in aux,"unbound sensor input")
        occ=row['occlusion']
        require(occ['occlusion_verified'] and not any(occ[k] for k in ('unknown_foreground_hidden',
                'unverified_visible_pixels','perception_unresolved_pixels','protected_visible_conflicts'))
                and .5<=occ['visible_ratio']<=1,"unresolved occlusion")
        target,=[o for o in row['objects'] if o['source']=='synthetic']
        ids.add(target['track_id'])
        if target.get("travel_direction") in ("same","opposite") and meta["target_trajectory_kind"]=="follow_road":
            heading=np.cos(np.deg2rad(float(target['box3d']['yaw_deg'])))
            require((heading if target["travel_direction"]=="same" else -heading)>0,
                    "heading disagrees with planned travel direction")
        require(not target['footprint_warning'] and target['range_quality']=='standard'
                and target['in_front'] and target['track_id'],"invalid placement")
        alpha=cv2.imread(str(job/(stem+'_alpha.png')),0)
        require(alpha is not None and alpha.shape==(row['height'],row['width']),"invalid alpha")
        x,y,w,h=cv2.boundingRect((alpha>8).astype(np.uint8))
        require(min(w,h)>=12 and [x,y,x+w,y+h]==occ['visible_bbox']==target['bbox2d_sim'],
                "visible box mismatch")
    require(len(ids)==1,"track discontinuity")
