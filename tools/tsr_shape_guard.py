import cv2
import numpy as np
from functools import lru_cache
import os


def correct_asset_semantics(name, path):
    """Correct a verified library naming error for the blue roundabout sign."""
    if os.path.basename(str(path)).lower() == "warning_roundabout_v2.png":
        return "mandatory_roundabout"
    return name


def is_single_sign(image):
    if image is None or image.ndim != 3 or image.shape[2] != 4:
        return False
    mask = (image[:, :, 3] > 32).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    areas = sorted((int(row[cv2.CC_STAT_AREA]) for row in stats[1:]), reverse=True)
    return bool(areas) and not (count > 2 and areas[1] > max(32, .03 * areas[0]))


@lru_cache(maxsize=16384)
def asset_geometry(path):
    """Classify a single transparent sign by its actual outline, not its name."""
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None or image.ndim != 3 or image.shape[2] != 4:
        return '', None
    if not is_single_sign(image):
        return '', None
    from pipeline6 import _guess_asset_shape
    shape = _guess_asset_shape(image)
    direction = asset_triangle_orientation(image) if shape == 'triangle' else None
    return shape, direction


def triangle_orientation(mask):
    """Return up/down only for a sufficiently clear triangular silhouette."""
    mask = np.asarray(mask, dtype=np.uint8)
    if mask.ndim != 2 or not mask.size:
        return None
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    hull = cv2.convexHull(max(contours, key=cv2.contourArea))
    x, y, w, h = cv2.boundingRect(hull)
    if w < 8 or h < 8 or w < mask.shape[1] * .42 or h < mask.shape[0] * .42:
        return None
    filled = np.zeros(mask.shape, dtype=np.uint8)
    cv2.drawContours(filled, [hull], -1, 1, -1)
    top = float(filled[y + min(h-1, int(h*.25)), x:x+w].sum())
    bottom = float(filled[y + min(h-1, int(h*.75)), x:x+w].sum())
    score = (bottom-top) / max(1., top+bottom)
    if abs(score) < .18:
        return None
    return 'up' if score > 0 else 'down'


def _detect_line_segments(gray, min_side):
    try:
        return cv2.createLineSegmentDetector().detect(gray)[0]
    except cv2.error:
        edges = cv2.Canny(gray, 35, 110)
        min_len = max(6, int(min_side * 0.22))
        return cv2.HoughLinesP(edges, 1, np.pi / 180, max(8, min_len // 2),
                               minLineLength=min_len, maxLineGap=max(3, min_len // 3))


def triangle_edges(image, bbox):
    """Fit three independent edge lines, with consistent apex orientation."""
    x,y,r,b = np.rint(bbox).astype(int)
    w,h = r-x,b-y
    if min(w,h)<14:
        return None
    pad = int(.18*max(w,h))+2
    l,t = max(0,x-pad),max(0,y-pad)
    roi = image[t:b+pad,l:r+pad]
    if not roi.size:
        return None
    gray = cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY)
    lines = _detect_line_segments(gray, min(w, h))
    if lines is None:
        return None
    fits = []
    for direction in ('up','down'):
        sides = [[],[],[]]
        for a,c,d,e in lines.reshape(-1,4):
            a,d,c,e = (a+l-x)/w,(d+l-x)/w,(c+t-y)/h,(e+t-y)/h
            if direction=='down':
                c,e = 1-c,1-e
            u,v = (a+d)/2,(c+e)/2
            if not -.04<u<1.04 or not -.04<v<1.08:
                continue
            if abs(a-d)>.27 and abs(c-e)<.21*abs(a-d) and v>.81:
                m=(e-c)/(d-a)
                sides[2].append([m,v-m*u])
            elif abs(c-e)>.23:
                m=(d-a)/(e-c)
                if .24<abs(m)<.85 and abs(u-(.5+np.sign(m)*.5*v))<.14:
                    sides[int(m>0)].append([m,u-m*v])
        if not all(sides):
            continue
        (a,c),(d,e),(m,k)=[np.median(z,axis=0) for z in sides]
        v=(e-c)/(a-d)
        u=a*v+c
        base=[(s*k+i)/(1-s*m) for s,i in [(a,c),(d,e)]]
        if not (.32<u<.68 and -.2<v<.15 and -.2<base[0]<.16 and .84<base[1]<1.2):
            continue
        # Extend inner painted edges to the detected physical rim.
        apex = min(v,0.)
        bottom = max(1.,k+.5*m)
        corners=np.array([[u,apex],[min(0.,base[0]),bottom-.5*m],
                          [max(1.,base[1]),bottom+.5*m]])
        if direction=='down':
            corners[:,1]=1-corners[:,1]
        fits.append((direction,corners*[w,h]+[x,y]))
    return fits[0] if len(fits)==1 else None


def source_triangle_orientation(image, bbox):
    edges=triangle_edges(image,bbox)
    if edges:
        return edges[0]
    h, w = image.shape[:2]
    x1, y1, x2, y2 = map(lambda x: int(round(float(x))), bbox)
    roi = image[max(0,y1):min(h,y2), max(0,x1):min(w,x2)]
    if not roi.size:
        return None
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    red = (((hsv[:,:,0] <= 12) | (hsv[:,:,0] >= 165)) &
           (hsv[:,:,1] >= 45) & (hsv[:,:,2] >= 35))
    return triangle_orientation(red)


def asset_triangle_orientation(asset):
    if asset is None or asset.ndim != 3 or asset.shape[2] != 4:
        return None
    return triangle_orientation(asset[:,:,3] > 127)


def footprint_guard(original, rendered, shape):
    """Reject materially smaller, shifted, clipped or implausibly stretched fits."""
    try:
        x1,y1,x2,y2=map(float,original);a,b,c,d=map(float,rendered)
        w,h=x2-x1,y2-y1;rw,rh=c-a,d-b
        if min(w,h,rw,rh) <= 0:
            return 'invalid_detection_box'
        if shape == 'circle' and not .82 <= w/h <= 1.22:
            return 'source_circle_aspect_ambiguous'
        overlap=max(0.,min(x2,c)-max(x1,a))*max(0.,min(y2,d)-max(y1,b))/(w*h)
        if rw < .95*w or rh < .95*h or overlap < .96:
            return 'refined_bbox_undercoverage'
        if rw > 1.28*w or rh > 1.28*h:
            return 'refined_bbox_overgrowth'
        return None
    except (TypeError,ValueError,IndexError,ZeroDivisionError):
        return 'invalid_detection_box'



def fit_face(image, box, asset, shape, with_mask=False):
    """Measure the face in a padded crop so the detector cannot clip its corners."""
    x,y,r,b = np.rint(box).astype(int)
    w,h = r-x,b-y
    pad = max(4, int(round(min(w,h)*.18)))
    left,top = max(0,x-pad),max(0,y-pad)
    roi = image[top:b+pad,left:r+pad]
    if min(w,h)<10 or not roi.size:
        return None
    hsv = cv2.cvtColor(roi,cv2.COLOR_BGR2HSV)
    hue,sat,val = cv2.split(hsv)
    masks = [cv2.Canny(cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY),25,75)]
    for color in [(hue>=90)&(hue<=140),(hue<14)|(hue>162),(hue>=15)&(hue<90)]:
        masks.append((color & (sat>=50) & (val>=30)).astype(np.uint8))
    core = hsv[y-top:b-top,x-left:r-left]
    if not core.size or np.percentile(core[:,:,2],90)<45:
        return None
    if shape=='circle' and np.median(core[:,:,2])<42:
        return None
    if shape=='triangle':
        # The white triangle printed on a blue crossing sign is not its outline.
        blue = (core[:,:,0]>=90)&(core[:,:,0]<=140)&(core[:,:,1]>55)
        if blue.mean()>.25:
            return None
    best = None
    if shape=='circle':
        gray = cv2.GaussianBlur(cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY),(3,3),0)
        t = np.arange(96)*np.pi/48
        directions = np.column_stack((np.cos(t),np.sin(t)))
        radii = np.linspace(.84,1.16,25)
        coords = directions[:,None,:]*[w/2,h/2]*radii[None,:,None]+[(x+r)/2-left,(y+b)/2-top]
        samples = cv2.remap(gray,np.float32(coords),None,cv2.INTER_LINEAR).astype(float)
        gradients = np.abs(samples[:,2:]-samples[:,:-2])
        peaks = np.argmax(gradients,axis=1)+1
        valid = gradients.max(1)>5
        if valid.sum()>=48:
            hits = coords[np.arange(len(t)),peaks][valid]
            center,axes,angle = cv2.fitEllipse(np.float32(hits))
            rotation = cv2.getRotationMatrix2D((0,0),-angle,1)[:,:2]
            dist = np.linalg.norm((hits-center)@rotation/(np.array(axes)/2),axis=1)
            if np.mean(np.abs(dist-1)<.09)>.67 and min(axes)>.78*max(axes):
                outline = directions*(np.array(axes)/2)@rotation.T+center+[left,top]
                points = directions*(np.maximum(np.array(axes)/2, .49*min(w,h))+max(1.5,.028*min(w,h)))@rotation.T+center+[left,top]
                low = np.floor(points.min(0)).astype(int)
                high = np.ceil(points.max(0)).astype(int)+1
                target = list(map(int,[*low,*high]))
                if min(low)>=0 and np.all(high<=image.shape[1::-1]) and not footprint_guard(box,target,shape):
                    best = -1,points-low,target,np.int32(np.rint(outline-low))
    if shape=='triangle':
        # Fit in the original crop, independent of lights and adjacent panels.
        direction=source_triangle_orientation(image,box)
        if not direction:
            return None
        points=None
        red=((core[:,:,0]<15)|(core[:,:,0]>160))&(core[:,:,1]>32)&(core[:,:,2]>30)
        rcnt,_=cv2.findContours(red.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        if rcnt:
            hull=cv2.convexHull(np.vstack([c for c in rcnt if cv2.contourArea(c)>=max(8,.003*w*h)] or [max(rcnt,key=cv2.contourArea)]))
            _,_,rw,rh=cv2.boundingRect(hull)
            if rw>=.65*w and rh>=.65*h:
                peri=cv2.arcLength(hull,True)
                tri=None
                for frac in (.03,.04,.05,.06,.08,.10):
                    cand=cv2.approxPolyDP(hull,frac*peri,True).reshape(-1,2)
                    if len(cand)==3:
                        tri=cand.astype(np.float32)
                        break
                if tri is not None and .32*w*h<=cv2.contourArea(tri)<=.72*w*h:
                    apex_idx=int(np.argmax(np.abs(tri[:,1]-tri[:,1].mean())))
                    if (tri[apex_idx,1]<h/2)==(direction=='up'):
                        tri=tri+(tri-tri.mean(0))*.055
                        tw,th=tri[:,0].max()-tri[:,0].min(),tri[:,1].max()-tri[:,1].min()
                        if .90*w<=tw<=1.24*w and .90*h<=th<=1.24*h:
                            points=tri.astype(np.float32)
        if points is None:
            lines=triangle_edges(image,box)
            points=np.float32([[(w-1)/2,0],[0,h-1],[w-1,h-1]])
            if direction=='down':
                points[:,1]=h-1-points[:,1]
            if lines:
                estimate=lines[1]-[x,y]
                points[0,0]=np.clip(estimate[0,0],.25*w,.75*w)
                slope=np.clip((estimate[2,1]-estimate[1,1])/2,-.18*h,.18*h)
                points[1:,1]+=np.float32([-slope,slope])
            else:
                yy,xx=np.where(red)
                if len(xx)<.035*w*h:
                    return None
                apex=yy<.2*h if direction=='up' else yy>.8*h
                if apex.any():
                    points[0,0]=np.clip(np.median(xx[apex]),.35*w,.65*w)
        low=np.floor(points.min(0)).astype(int)
        high=np.ceil(points.max(0)).astype(int)+1
        target=list(map(int,[*(low+[x,y]),*(high+[x,y])]))
        if min(target[:2])>=0 and target[2]<=image.shape[1] and target[3]<=image.shape[0] and not footprint_guard(box,target,shape):
            best=-1,points-low,target,np.int32(np.rint(points-low))
    if shape in ('rect','square'):
        lines = _detect_line_segments(cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY), min(w, h))
        edges = [[],[]]
        if lines is not None:
            for i,j,k,l in lines.reshape(-1,4):
                if abs(k-i)<.31*w or abs(l-j)>.27*abs(k-i):
                    continue
                slope = (l-j)/(k-i)
                mid = j+top+slope*((x+r)/2-left-i)
                for index,edge in enumerate((y,b)):
                    if abs(mid-edge)<.085*h:
                        edges[index].append((slope,mid))
        if all(edges):
            (m,u),(n,v) = [np.median(group,axis=0) for group in edges]
            if abs(m-n)<.1:
                shift = -(m+n)*h/4
                half = w/2+1
                points = np.array([[x-shift-1,min(u,y)-m*half-1],
                                   [r-shift,max(y-2,min(u,y))+m*half-1],
                                   [x+shift-1,max(v,b)-n*half],
                                   [r+shift,max(v,b)+n*half]])
                low = np.floor(points.min(0)).astype(int)
                high = np.ceil(points.max(0)).astype(int)+1
                target = list(map(int,[*low,*high]))
                if min(low)>=0 and np.all(high<=image.shape[1::-1]) and not footprint_guard(box,target,shape):
                    best = -1,points-low,target,cv2.convexHull(np.int32(np.rint(points-low)))
    size = max(3, min(7, int(min(w,h)*.06)|1))
    polygon = shape in ('diamond','hexagon','octagon')
    for mask in (masks[1:]+masks[:1] if polygon else masks):
        closed = mask if polygon else cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((size,size),np.uint8))
        for contour in cv2.findContours(closed,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]:
            a,c,d,e = cv2.boundingRect(contour)
            if not (.86*w<=d<=1.22*w and .86*h<=e<=1.22*h):
                continue
            hull = cv2.convexHull(contour)
            if shape in ('diamond','hexagon','octagon'):
                count={'diamond':4,'hexagon':6,'octagon':8}[shape]
                points=cv2.approxPolyDP(hull,.021*cv2.arcLength(hull,True),True).reshape(-1,2)
                if len(points)!=count or (shape=='diamond' and cv2.contourArea(hull)>.67*d*e):
                    continue
                points=points+(points-points.mean(0))*.04
            elif shape=='triangle':
                tri = cv2.approxPolyDP(hull,.04*cv2.arcLength(hull,True),True).reshape(-1,2)
                if len(tri)!=3 or not .39*d*e<cv2.contourArea(hull)<.64*d*e:
                    continue
                points = tri+(tri-tri.mean(0))*.085
            elif shape=='circle':
                if len(hull)<6 or not .69<cv2.contourArea(hull)/(d*e)<.86:
                    continue
                center,axes,angle = cv2.fitEllipse(hull)
                if min(axes)<.78*max(axes):
                    continue
                theta = np.arange(128)*np.pi/64
                rotation = cv2.getRotationMatrix2D((0,0),-angle,1)[:,:2]
                points = np.column_stack((np.cos(theta),np.sin(theta))) * (np.array(axes)/2+1.5)
                points = points @ rotation.T + center
            else:
                points = cv2.approxPolyDP(hull,.033*cv2.arcLength(hull,True),True).reshape(-1,2)
                if len(points)!=4 or cv2.contourArea(points)<.73*d*e:
                    continue
                if cv2.contourArea(points)<.975*cv2.contourArea(hull):
                    points = cv2.boxPoints(cv2.minAreaRect(hull))
                points = points[np.argsort(points[:,1])]
                points = np.vstack([pair[np.argsort(pair[:,0])] for pair in np.split(points,2)])
                if np.any(points[1::2,0]-points[::2,0]<.68*w) or np.any(points[2:,1]-points[:2,1]<.68*h):
                    continue
                points = points + np.array([[-1,-1],[1,-1],[-1,1],[1,1]])
            points = points + [left,top]
            low = np.floor(points.min(0)).astype(int)
            high = np.ceil(points.max(0)).astype(int)+1
            target = [*low,*high]
            if min(low)<0 or np.any(high>image.shape[1::-1]) or footprint_guard(box,target,shape):
                continue
            error = np.max(np.abs(np.array(target)-box)/[w,h,w,h])
            if error>.105 or (best is not None and best[0]<=error):
                continue
            best = error,points-low,list(map(int,target)),hull+[left,top]-low
    if best is None:
        return None
    _,points,target,hull = best
    width,height = target[2]-target[0],target[3]-target[1]
    ah,aw = asset.shape[:2]
    if shape in ('diamond','hexagon','octagon'):
        contour=max(cv2.findContours(np.uint8(asset[:,:,3]>127),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],key=cv2.contourArea)
        contour=cv2.convexHull(contour)
        src=cv2.approxPolyDP(contour,.021*cv2.arcLength(contour,True),True).reshape(-1,2)
        if len(src)!=len(points):
            return None
        def angular(vertices):
            delta=vertices-vertices.mean(0)
            return np.float32(vertices[np.argsort(np.arctan2(delta[:,1],delta[:,0]))])
        src=angular(src)
        dst=angular(points)
        dst=min((np.roll(dst,k,axis=0) for k in range(len(dst))),key=lambda z:np.linalg.norm(z/[width,height]-src/[aw,ah]))
        matrix,_=cv2.findHomography(src,dst)
        if matrix is None or np.max(np.linalg.norm(cv2.perspectiveTransform(src[None],matrix)[0]-dst,axis=1))>2:
            return None
        warped=cv2.warpPerspective(asset,matrix,(width,height))
    elif shape=='triangle':
        def ordered(vertices):
            apex = np.argmax(np.abs(vertices[:,1]-vertices[:,1].mean()))
            base = np.delete(vertices,apex,axis=0)
            return np.float32([vertices[apex],*base[np.argsort(base[:,0])]])
        contour = max(cv2.findContours(np.uint8(asset[:,:,3]>127),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],key=cv2.contourArea)
        src = cv2.approxPolyDP(contour,.04*cv2.arcLength(contour,True),True).reshape(-1,2)
        if len(src)!=3 or (ordered(src)[0,1]<ah/2)!=(ordered(points)[0,1]<height/2):
            return None
        warped = cv2.warpAffine(asset,cv2.getAffineTransform(ordered(src),ordered(points)),(width,height))
    elif shape=='circle':
        # The measured ellipse determines the affine deformation without rotating the glyph.
        covariance = np.cov(points.T,bias=True)*2
        values,vectors = np.linalg.eigh(covariance)
        transform = vectors @ np.diag(np.sqrt(values)) @ vectors.T @ np.diag([2/aw,2/ah])
        offset = points.mean(0)-transform@np.array([(aw-1)/2,(ah-1)/2])
        warped = cv2.warpAffine(asset,np.column_stack((transform,offset)),(width,height))
    else:
        src = np.float32([[0,0],[aw-1,0],[0,ah-1],[aw-1,ah-1]])
        matrix = cv2.getPerspectiveTransform(src,np.float32(points))
        warped = cv2.warpPerspective(asset,matrix,(width,height))
    face = np.zeros((height,width),np.uint8)
    cv2.fillConvexPoly(face,hull.astype(np.int32),1)
    inside = face.astype(bool)
    opaque = warped[:,:,3]>=240
    if shape=="triangle":
        # Conform the rounded corners to the projected outline, not the
        # rectangular texture bounds. Keep the metal lip on the camera image.
        inside = inside & (warped[:,:,3]>32)
        if inside.sum()<.32*width*height:
            return None
        warped[~inside]=0
        return (target,warped,inside) if with_mask else (target,warped)
    missing = inside & ~opaque
    if not opaque.any() or not inside.any():
        return None
    if missing.any():
        distance,labels=cv2.distanceTransformWithLabels(np.uint8(~opaque),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        if distance[missing].max()>2.3:
            return None
        palette=np.zeros((int(labels.max())+1,4),np.uint8)
        palette[labels[opaque]]=warped[opaque]
        warped[missing]=palette[labels[missing]]
    # Independently inspect a narrow band OUTSIDE the proposed face. A bright
    # ridge against darker surroundings often belongs to the old reflective rim.
    margin = 6
    x0,y0,x1,y1 = target
    if x0<margin or y0<margin or x1+margin>image.shape[1] or y1+margin>image.shape[0]:
        return None
    crop=image[y0-margin:y1+margin,x0-margin:x1+margin]
    gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY).astype(np.float32)
    cover=np.pad(np.uint8((warped[:,:,3]>190)|inside),margin)
    kernel=np.ones((3,3),np.uint8)
    band=(cv2.dilate(cover,kernel,iterations=2)>0)&(cover==0)
    exterior=np.float32(cv2.dilate(cover,kernel,iterations=2)==0)
    avg=cv2.blur(exterior*gray,(11,11))/np.maximum(.01,cv2.blur(exterior,(11,11)))
    ridge=band & (gray>avg+32) & (gray>75)
    # Only ridges contiguous with the face can belong to the same plate.
    adjacent=(cv2.dilate(cover,kernel)>0)&ridge
    count,ids,stats,_=cv2.connectedComponentsWithStats(np.uint8(ridge))
    extra=np.zeros_like(cover)
    for i in range(1,count):
        region=ids==i
        if stats[i,4]<max(4,.06*min(width,height)) or (region&adjacent).sum()<.35*stats[i,4]:
            continue
        extra[region]=1
    if extra.any():
        border=extra.copy()
        border[margin:-margin,margin:-margin]=0
        if border.any():
            # Include the observed rim, even when it lies just beyond the
            # initial warp canvas. Neighbour protection still checks this mask.
            yy,xx=np.where(border)
            left_pad=max(0,margin-int(xx.min()))
            top_pad=max(0,margin-int(yy.min()))
            right_pad=max(0,int(xx.max())+1-margin-width)
            bottom_pad=max(0,int(yy.max())+1-margin-height)
            target=[x0-left_pad,y0-top_pad,x1+right_pad,y1+bottom_pad]
            if footprint_guard(box,target,shape):
                return None
            padding=((top_pad,bottom_pad),(left_pad,right_pad))
            warped=np.pad(warped,(*padding,(0,0)))
            inside=np.pad(inside,padding)
            opaque=np.pad(opaque,padding)
            add=extra[margin-top_pad:margin+height+bottom_pad,
                      margin-left_pad:margin+width+right_pad].astype(bool)
        else:
            add=extra[margin:-margin,margin:-margin].astype(bool)
        _,ids=cv2.distanceTransformWithLabels(np.uint8(~opaque),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        palette=np.zeros((int(ids.max())+1,4),np.uint8)
        palette[ids[opaque]]=warped[opaque]
        warped[add]=palette[ids[add]]
        inside |= add
    warped[inside,3]=255
    return (target,warped,inside) if with_mask else (target,warped)


def protect_neighbors(changed, placement, source, neighbors):
    """Clip surplus margin only. Never cut through the detected sign face."""
    x,y,r,b = placement
    l,t,u,v = map(round,source)
    protected = np.zeros_like(changed)
    for box in neighbors:
        a,c,d,e = map(round,box)
        protected[max(0,c-y):max(0,e-y),max(0,a-x):max(0,d-x)] = True
    overlap = protected & changed
    if overlap.any():
        if overlap[max(0,t-y):max(0,v-y),max(0,l-x):max(0,u-x)].any():
            return None
        if overlap.sum() > .04*changed.sum():
            return None
    return changed & ~protected
