"""V5.6 experiment. Ground-ray proposal ranges never populate calibrated fields."""
import math

VERSION="mono-ground-0.1"


def ground_proposal(box,size,calibration,ground_z=0.):
    import numpy as np
    import cv2
    if not calibration:
        return None
    left,top,right,bottom=box
    w,h=size
    if not (0<=left<right<=1 and 0<=top<bottom<.98 and w>0 and h>0):
        return None
    k=np.asarray(calibration["K"],float).reshape(3,3)
    if not np.isfinite(k).all() or min(k[0,0],k[1,1])<=0:
        return None
    rot=cv2.Rodrigues(np.asarray(calibration["rvec"],float))[0].T
    center=-rot@np.asarray(calibration["tvec"],float).reshape(3)
    height=center[2]-ground_z
    if not .4<height<4:
        return None
    uv=np.array([[[w*(left+right)*.5,h*bottom]]],float)
    x,y=cv2.undistortPoints(uv,k,np.asarray(calibration["distortion"],float)).ravel()
    ray=rot@np.array([x,y,1.])
    if not ray[2]<-.02:
        return None
    pos=center-height/ray[2]*ray
    if not np.isfinite(pos).all() or not 0<pos[0]<=100:
        return None
    return dict(range_source="mono_approx",approx_forward_m=float(pos[0]),
                approx_lateral_m=float(pos[1]),review_only=True,version=VERSION)


def error_summary(pairs):
    errors=sorted(abs(x-y)/y for x,y in pairs if y>0 and math.isfinite(x) and math.isfinite(y))
    if not errors:
        return dict(samples=0)
    import statistics
    return dict(samples=len(errors),median_relative_error=statistics.median(errors),
                p90_relative_error=errors[math.ceil(.9*len(errors))-1],
                within_20_percent=sum(v<=.2 for v in errors)/len(errors))

