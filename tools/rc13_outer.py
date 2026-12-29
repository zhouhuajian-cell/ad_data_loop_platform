"""Extract near-square sign backing panels with connected foreground and edge support."""
import json
from concurrent.futures import ThreadPoolExecutor
from rc11_common import isolate,read_panel,R,check,save
from rc11_forward import decode


def outer(im,box):
    import cv2,numpy as np
    x,y,r,b=box
    w,h=r-x,b-y
    if not .72<=w/h<=1.35:return box
    l=max(0,x-w);t=max(0,y-h)
    patch=im[t:b+h,l:r+w]
    hue,s,v=cv2.split(cv2.cvtColor(patch,cv2.COLOR_BGR2HSV))
    gray=cv2.cvtColor(patch,cv2.COLOR_BGR2GRAY)
    candidates=[]
    for typ,mask in [('dark',gray<95),('yellow',(hue>=17)&(hue<=48)&(s>58)&(v>75))]:
        binary=cv2.morphologyEx(mask.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        contours=cv2.findContours(binary,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[-2]
        for cnt in contours:
            a,c,u,z=cv2.boundingRect(cnt)
            if not (1.14*w<=u<=2.2*w and 1.14*h<=z<=2.2*h and .66<u/z<1.38):continue
            if cv2.contourArea(cnt)<.79*u*z:continue
            if min(a,c,gray.shape[1]-a-u,gray.shape[0]-c-z)<1:continue
            if min(x-l-a,y-t-c,a+u+l-r,c+z+t-b)<1:continue
            if abs(a+l+u/2-(r+x)/2)>.15*u or abs(c+t+z/2-(y+b)/2)>.15*z:continue
            strip=max(1,round(min(u,z)*.07))
            rect=binary[c:c+z,a:a+u]
            if min(border.mean() for border in
                   [rect[:strip],rect[-strip:],rect[:,:strip],rect[:,-strip:]])<.45:continue
            if typ=='dark':
                red=((hue<12)|(hue>164))&(s>65)&(v>68)
                if red[c:c+z,a:a+u].mean()<.025:continue
            candidates.append((u*z,[a+l,c+t,a+u+l,c+z+t]))
    return min(candidates)[1] if candidates else box


def one(item):
    sid,path,boxes=item
    if not boxes:return sid,[]
    im=decode((sid,path))
    pairs=[]
    for b in boxes:
        q=outer(im,b)
        if q!=b:pairs.append([b,q])
    return sid,pairs


def main():
    isolate()
    import cv2
    cv2.setNumThreads(1)
    dest=R/'atcz'
    data=json.loads((dest/'boxes.json').read_bytes())
    jobs=[(t['sha'],t['path'],data[t['sha']]) for name in ('native','external','site')
          for t in read_panel(name) if t['country'] in ('AT','CZ')]
    check(len(data)==len(jobs)==4028,'coverage')
    with ThreadPoolExecutor(5) as pool:
        out=dict(pool.map(one,jobs))
    save(dest/'outer.json',{k:v for k,v in out.items() if v})
    print('done',len(out),sum(map(len,out.values())))


if __name__=='__main__':main()
