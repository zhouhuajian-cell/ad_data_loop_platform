"""Extra local evidence for expanded object mining. No project-specific priors."""
TRI = "三角警示牌"
BUMP = "减速带"
BARREL = "防撞桶"

PROMPTS = {
    TRI: (["a portable red reflective emergency triangle standing on asphalt",
           "a hollow red warning triangle on the pavement behind a stalled car",
           "a small red emergency warning triangle on a black stand on the road shoulder"],
          ["vehicle brake lights", "an orange traffic cone", "a triangular road sign on a pole",
           "reflective tape on a truck bumper", "a red vehicle", "red paint on asphalt"]),
    BUMP: (["a raised yellow striped speed hump across the street",
            "a black and yellow rubber speed bump across asphalt",
            "a raised speed bump on the road", "a yellow striped speed bump on a rainy wet street",
            "a yellow speed hump partly hidden behind a car"],
           ["flat lane markings", "a zebra crossing", "painted chevron divider",
            "an empty straight flat road", "a shadow on asphalt", "rear of a car", "a speed hump warning sign beside a flat road", "truck bumper with reflective stripes"]),
    BARREL: (["a highway crash cushion barrel protecting a concrete divider",
              "a group of impact attenuator barrels at a highway exit"],
             ["a metal oil drum", "a garbage bin", "an orange striped construction traffic drum",
              "a traffic cone", "a plastic water barrier", "a roadside sign", "a fuel tanker", "an orange plastic channelizer drum with a handle", "a striped hazard marker on a post", "a stack of tires", "orange traffic barrels at a construction site", "an orange road work drum with a lifting handle and black base", "a single orange plastic traffic cone with a handle",
              "an orange construction barrel used for lane delineation"])
}


def contours(im, threshold):
    import cv2
    import numpy as np
    w, h = im.size
    top = int(.4*h)
    roi = np.asarray(im.crop((0, top, w, int(.91*h))))
    r, g, b = cv2.split(roi)
    mask = cv2.threshold(cv2.subtract(r, cv2.max(g, b)), threshold, 255, cv2.THRESH_BINARY)[1]
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    proposals = []
    for contour in cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, a, b = cv2.boundingRect(contour)
        if min(a,b)<7 or a>w*.15 or not .52<a/b<2:
            continue
        patch = mask[y:y+b,x:x+a]
        # Upright triangular outline, allowing for broken edges and perspective.
        small = cv2.resize(patch, (16,16), interpolation=cv2.INTER_AREA)/255.
        apex = small[:6,4:12].mean()
        base = small[11:,:].mean()
        sides = min(small[6:13,:6].mean(),small[6:13,10:].mean())
        center = small[6:10,6:10].mean()
        corners = (small[:5,:4].mean()+small[:5,12:].mean())/2
        quality = min(apex,base,sides) - corners - .35*center
        taper = small[10:].mean()-small[:5].mean()
        if quality>.05 or (apex>.12 and sides>.10 and corners<.08) or (
                apex>.1 and taper>.08 and corners<.15 and small.mean()<.68):
            proposals.append((quality,(x,y+top,x+a,y+top+b)))
    return proposals


def triangles(im):
    accepted = []
    for _,box in sorted(contours(im,18)+contours(im,10)+contours(im,45),reverse=True):
        x,y,u,v = box
        if not any(a<=(x+u)/2<=c and b<=(y+v)/2<=d for a,b,c,d in accepted):
            accepted.append(box)
        if len(accepted)==5:
            break
    return accepted


def pad(im,box,factor):
    x,y,u,v = box
    p = round(max(u-x,v-y)*factor)
    return (max(0,x-p),max(0,y-p),min(im.width,u+p),min(im.height,v+p))


def bank(m):
    import torch
    texts = [t for pair in PROMPTS.values() for group in pair for t in group]
    enc = m.proc(text=texts,padding="max_length",return_tensors="pt")
    with torch.inference_mode():
        return torch.nn.functional.normalize(m.model.get_text_features(
            **{k:v.to(m.device) for k,v in enc.items()}).float(),dim=-1)


def evaluate(m,im,row):
    if not hasattr(m,"road_bank"):
        m.road_bank = bank(m)
    w,h = im.size
    cases = []
    offset = 0
    for label,(pos,neg) in PROMPTS.items():
        if label in m.cfg["labels"]:
            if label==TRI:
                for box in triangles(im):
                    cases.append((label,box,[pad(im,box,p) for p in (.45,1.35)],offset,len(pos),len(neg)))
            elif label==BUMP:
                road = (w//8,int(.52*h),7*w//8,int(.85*h))
                cases.append((label,road,[(w//5,int(.56*h),4*w//5,int(.79*h)),road],offset,len(pos),len(neg)))
            else:
                for hit in row:
                    if hit["label"]==label:
                        box = hit["box"]
                        cases.append((label,box,[pad(im,box,p) for p in (.15,1.)],offset,len(pos),len(neg)))
        offset += len(pos)+len(neg)
    crops = [im.crop(b) for _,_,views,*_ in cases for b in views]
    for start in range(0,len(crops),8):
        scores = (m.features(crops[start:start+8])@m.road_bank.T).cpu().numpy()
        for j,(label,box,_,i,a,b) in enumerate(cases[start//2:start//2+4]):
            pair = scores[2*j:2*j+2]
            positives = pair[:,i:i+a].max(1)
            margins = positives-pair[:,i+a:i+a+b].max(1)
            yield label,box,positives.tolist(),margins.tolist()


def transverse(im):
    import cv2
    import numpy as np
    w,h = im.size
    rgb = np.asarray(im.crop((int(.23*w),int(.5*h),int(.77*w),int(.83*h))).resize((320,120)))
    r,g,b = cv2.split(rgb.astype(np.int16))
    mask = ((r-b>22)&(g-b>11)&(r>=g-3)&(r>78)).astype(np.uint8)
    spread = cv2.dilate(mask,np.ones((9,3),np.uint8)).reshape(120,10,32).sum(2)
    return int((spread>=5).sum(1).max())


def refine(m,images,hits):
    if not set(m.cfg["labels"]).intersection(PROMPTS):
        return
    for im,row in zip(images,hits):
        kept = [hit for hit in row if hit["label"] not in PROMPTS]
        for label,box,scores,margins in evaluate(m,im,row):
            if label==BARREL:
                if min(scores)>=.14 and min(margins)>=.015:
                    kept.extend(hit for hit in row if hit["label"]==label and hit["box"]==box)
                continue
            if label==TRI:
                if max(scores)<.15 or min(margins)<.012:
                    continue
            elif max(scores)<.14 or max(margins)<.01 or min(margins)<-.01 or transverse(im)<7:
                continue
            kept.append(dict(label=label,box=box,score=round(max(scores),5),
                             verification_margin=round(min(margins),5),
                             expanded=True,region=True,priority=False,scale="road-context"))
        row[:] = kept
