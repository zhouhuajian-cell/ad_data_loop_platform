"""Fit detector-to-annotation geometry with no test annotations at inference."""
import math
import numpy as np

def features(b):
    x,y,u,v=b
    w,h=u-x,v-y
    scale=math.log(max(4,min(w,h))/40)
    aspect=math.log(w/h)
    return [1.,scale,abs(scale),aspect,abs(aspect),min(1.,15/w),min(1.,15/h),
            max(0.,scale-.7),max(0.,-scale-.6),max(0.,abs(aspect)-.3)]

def residual(b,t):
    x,y,u,v=b;l,h,r,d=t
    return [(l+r-x-u)/(2*(u-x)),(h+d-y-v)/(2*(v-y)),math.log((r-l)/(u-x)),math.log((d-h)/(v-y))]

def fit(pairs):
    X=np.array([features(b) for b,t in pairs])
    y=np.array([residual(b,t) for b,t in pairs])
    W=np.ones(len(X))
    for _ in range(10):
        A=X.T*W
        beta=np.linalg.solve(A@X+np.eye(X.shape[1])*.8,A@y)
        W=1/np.maximum(1,np.linalg.norm(X@beta-y,axis=1)/.055)
    return beta

def adjust(b,beta,width,height):
    x,y,u,v=b;w,h=u-x,v-y
    dx,dy,dw,dh=np.clip(np.array(features(b))@beta,[-.04,-.04,-.12,-.12],[.04,.04,.12,.12])
    cx=(x+u)/2+w*dx;cy=(y+v)/2+h*dy
    rw=w*math.exp(dw)/2;rh=h*math.exp(dh)/2
    return [max(0.,cx-rw),max(0.,cy-rh),min(width,cx+rw),min(height,cy+rh)]

def metrics(a,b):
    x,y,u,v=a;l,t,r,d=b
    if not all(map(math.isfinite,[*a,*b])) or min(u-x,v-y,r-l,d-t)<=0:
        raise ValueError('invalid geometry')
    inter=max(0,min(u,r)-max(x,l))*max(0,min(v,d)-max(y,t))
    return [inter/((u-x)*(v-y)+(r-l)*(d-t)-inter),
            abs((u-x)/(r-l)-1)*100,abs((v-y)/(d-t)-1)*100,
            math.hypot(x+u-l-r,y+v-t-d)/2,
            max(abs(z-k) for z,k in zip(a,b))]
