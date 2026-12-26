"""CPU-only, country-bound simulation on actual localized signs. Outputs await QC."""
import copy
import xml.etree.ElementTree as ET

if __package__:
    from .tsr_country import digest, xml_attributes
else:
    from tsr_country import digest, xml_attributes


def usable(hit):
    # A face-review candidate, back or noise must not be used for a front replacement.
    return not hit.get("simulation_only") and ("decision" not in hit or
        (hit["decision"]=="front" and not hit.get("needs_review",True)))


def simulate(release,image,hits,index,target,source_shape,neighbors=()):
    import cv2
    import numpy as np
    import tsr_sim_v2
    from tsr_shape_guard import allowed_material, asset_geometry, is_single_sign
    from tsr_engine import FAMILY
    hit=hits[index]
    if not usable(hit):
        raise ValueError("待核实或背面标牌禁止正面贴牌")
    cc=hit["country"]
    if hit["tsr_release"]!=release.pin or hit.get("expanded"):
        raise ValueError("标牌来源不匹配或仅有补检证据")
    if hit["fine_code"]==target:
        raise ValueError("目标与原牌相同")
    path=release.asset(cc,target)
    if not allowed_material(path):
        raise ValueError("素材已禁用")
    shape,direction=asset_geometry(str(path))
    if (shape not in FAMILY or FAMILY[shape]!=FAMILY.get(source_shape.lower())
            or (shape=="triangle" and direction!="up")):
        raise ValueError("标牌形状不匹配")
    template=cv2.imread(str(path),-1)
    if not is_single_sign(template):
        raise ValueError("素材不是独立标牌")
    if target=="Ban_NoEntry":
        # A red prohibition ring around a vertical arrow is a different class.
        icon=cv2.resize(template,(64,64))
        white=np.min(icon[29:35,13:51,:3],axis=2)>180
        if white.mean()<.80:
            raise ValueError("禁止驶入素材缺少横向白条")
    result,reason=tsr_sim_v2.clean_2d_render(image,hit["box"],FAMILY[shape],template)
    if result is None:
        raise ValueError(reason)
    out,box,mask,geom,quality=result
    for l,t,r,b in list(neighbors)+[h["box"] for i,h in enumerate(hits) if i!=index]:
        if np.any(mask[max(0,int(t)):int(b),max(0,int(l)):int(r)]):
            raise ValueError("覆盖相邻标牌")
    if not (0<=box[0]<box[2]<=image.shape[1] and 0<=box[1]<box[3]<=image.shape[0]):
        raise ValueError("仿真标牌越界")
    entry=release.classes[target]
    attributes=xml_attributes(entry)
    speed=release.data["routes"][cc]["assets"][target].get("speed")
    if target=="max_speed" and not speed:
        raise ValueError("缺少限速数字")
    if speed is not None:
        if type(speed)!=int or not 0<speed<=200:
            raise ValueError("限速值无效")
        attributes["fValue"]=str(speed)
    return out,dict(country=cc,release=release.pin,source=hit,code=target,id=entry["id"],
                    shape=shape,box=box,asset_sha256=digest(path),xml=attributes,
                    renderer=tsr_sim_v2.VERSION,geometry_iou=geom,mask_iou=quality,review_only=True)


def update_xml(document,index,record):
    """Preserve unmodified annotations; discard legacy attributes of the replaced sign."""
    doc=copy.deepcopy(document)
    obj=doc.findall(".//TrafficSign/Object")[index]
    keep={k:v for k,v in obj.attrib.items() if k in ("ID","labelType","isCovered","definition","precision")}
    obj.attrib.clear()
    obj.attrib.update(keep)
    obj.attrib.update(record["xml"])
    obj.attrib.update(shape=record["shape"].upper(),isVirtualScene="true")
    obj.attrib.update(dict(zip(("edgePts00X","edgePts00Y","edgePts01X","edgePts01Y"),map(str,record["box"]))))
    return ET.tostring(doc,encoding="utf-8",xml_declaration=True)

def verify_render(rendered,record,detect):
    """Require both localization and class agreement after the actual JPEG encoding."""
    import cv2
    if __package__:
        from .tsr_mining import iou
    else:
        from tsr_mining import iou
    ok,jpg=cv2.imencode(".jpg",rendered,[cv2.IMWRITE_JPEG_QUALITY,95])
    if not ok:
        raise ValueError("JPEG 编码失败")
    hits=detect(cv2.imdecode(jpg,cv2.IMREAD_COLOR))
    evidence=[hit for hit in hits if usable(hit) and hit.get("country")==record["country"]
              and hit.get("tsr_release")==record["release"] and not hit.get("needs_review",True)
              and hit.get("fine_code")==record["code"] and iou(hit["box"],record["box"])>=.5]
    if not evidence:
        raise ValueError("仿真后标牌位置或分类未通过复检")
    return jpg.tobytes(),dict(record,verification=max(evidence,key=lambda h:h["fine_score"]))

def produce(miner, image, source, xml, object_index, target, *, country=""):
    """Use the same detector and classifier before and after replacement."""
    from PIL import Image
    from tsr_country import country as resolve,selected
    from tsr_mining import iou
    cc=resolve(source,country)
    release=selected(miner.release,cc)
    if not cc or not release:
        raise ValueError("未绑定国家专项模型")
    def detect(bgr, verification=False):
        return miner.match([Image.fromarray(bgr[:,:,::-1])],cc,verification=verification)[0]
    hits=[h for h in detect(image) if usable(h)]
    objects=xml.findall(".//TrafficSign/Object")
    if not 0<=object_index<len(objects):
        raise ValueError("无效的底图位置")
    from tsr_geometry import bounds
    boxes=[bounds(o.attrib) for o in objects]
    index=max(range(len(hits)),key=lambda i:iou(hits[i]["box"],boxes[object_index]),default=None)
    if index is None or iou(hits[index]["box"],boxes[object_index])<.75:
        raise ValueError("原牌定位不足")
    shape=objects[object_index].get("shape","")
    neighbors=[box for j,box in enumerate(boxes) if j!=object_index]
    out,record=simulate(release,image,hits,index,target,shape,neighbors)
    jpg,record=verify_render(out,record,lambda bgr:detect(bgr,True))
    return jpg,update_xml(xml,object_index,record),record
