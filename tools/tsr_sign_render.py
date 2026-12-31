"""Shared current TSR renderer for batch jobs and single-frame preview."""
def _base_render(image, bbox, asset_rgba, dst_shape, jpeg_quality=60,
                pad_ratio=1.04, rotate=False, feather_ratio=0.0, coverage_bbox=None, neighbors=()):
    from pipeline6 import run_pipeline6
    if rotate and dst_shape not in ('rect','square','circle','triangle'):
        try:
            from sign_rotate import estimate_angle, rotate_asset
            angle, _ = estimate_angle(image, bbox)
            if abs(angle) >= 1.0:
                asset_rgba = rotate_asset(asset_rgba, angle)
        except Exception:
            pass  # Same rotation fallback as batch_walk.
    from tsr_shape_guard import (source_triangle_orientation,
                                 asset_triangle_orientation, footprint_guard, is_single_sign)
    if dst_shape not in ('circle', 'triangle', 'square', 'rect', 'diamond', 'hexagon', 'octagon'):
        return image.copy(), {'ok': False, 'reason': 'unknown_sign_shape'}
    if asset_rgba is not None and not is_single_sign(asset_rgba):
        return image.copy(), {'ok': False, 'reason': 'invalid_or_multiple_signs'}
    original = bbox if coverage_bbox is None else coverage_bbox
    if dst_shape == 'triangle' and asset_rgba is not None:
        source_direction = source_triangle_orientation(image, original)
        target_direction = asset_triangle_orientation(asset_rgba)
        if not source_direction or not target_direction:
            return image.copy(), {'ok': False, 'reason': 'triangle_orientation_unverified'}
        if source_direction != target_direction:
            return image.copy(), {'ok': False, 'reason': 'triangle_orientation_mismatch'}
    if asset_rgba is not None and asset_rgba.ndim == 3 and asset_rgba.shape[2] == 4:
        import numpy as np
        yy, xx = np.where(asset_rgba[:, :, 3] > 2)
        if len(xx):
            asset_rgba = asset_rgba[yy.min():yy.max()+1, xx.min():xx.max()+1].copy()
        from pipeline6 import _guess_asset_shape
        from tsr_engine import FAMILY, VERSION, fit, normalize_asset, composite, recover_panel
        if _guess_asset_shape(asset_rgba) != dst_shape:
            return image.copy(), dict(ok=False,reason='asset_shape_mismatch')
        if dst_shape in FAMILY and (dst_shape!='triangle' or target_direction=='up'):
            original=recover_panel(image,dict(shape=dst_shape,bbox=original,**{'class':''}))["bbox"]
            import os
            if os.environ.get("TSR_ENGINE_LEGACY", "") != "1":
                import tsr_sim_v2
                v2_res, reason = tsr_sim_v2.clean_2d_render(image, list(map(round, original)), FAMILY[dst_shape], asset_rgba)
                def reject(why):
                    return image.copy(),dict(ok=False,reason=why,renderer=tsr_sim_v2.VERSION)
                if v2_res is None:
                    return reject(reason)
                out_v2, box_v2, mask_v2, giou, miou = v2_res
                guard=footprint_guard(original,box_v2,dst_shape)
                if guard:
                    return reject(guard)
                for l,t,r,b in neighbors:
                    if np.any(mask_v2[max(0,int(t)):int(b),max(0,int(l)):int(r)]):
                        return reject("neighbor_overlap")
                return out_v2,dict(ok=True,bbox=box_v2,blend_bbox=box_v2,geometry_iou=giou,
                                  fit_mode="tsr_sim_v2",mask_iou=miou,renderer="TSR "+tsr_sim_v2.VERSION)
            norm=normalize_asset(asset_rgba)
            for refine in (False,True):
                plan=fit(image,list(map(round,original)),FAMILY[dst_shape],norm,refine)
                if not plan or footprint_guard(original,plan[4],dst_shape):
                    continue
                result=image.copy()
                if not composite(result,plan,neighbors):
                    continue
                x,y,patch,mask,box,iou,points=plan
                h,w=mask.shape
                return result,dict(ok=True,bbox=box,blend_bbox=[x,y,x+w,y+h],
                    fit_mode='refined' if refine else 'contour',mask_iou=iou,
                    projected_points=points,renderer='TSR '+VERSION)
    retryable = {'refined_bbox_undercoverage','refined_bbox_overgrowth',
                 'residual_bright_rim','face_geometry_unverified','neighbor_overlap'}
    attempts=[]
    modes=('prior','normal','outer') if dst_shape=='circle' else ('normal','outer','prior')
    for mode in modes:
        result, info = run_pipeline6(image, original, asset_rgba, dst_shape,
            jpeg_quality=jpeg_quality,pad_ratio=pad_ratio,feather_ratio=feather_ratio,
            fit_mode=mode,neighbors=neighbors)
        rendered=info.get('bbox')
        reason=info.get('reason')
        if info.get('ok') and rendered:
            reason=footprint_guard(original,rendered,dst_shape)
            if not reason:
                from tsr_engine import VERSION
                info.update(attempts=attempts,renderer='TSR '+VERSION)
                return result,info
        attempts.append(reason)
        if reason not in retryable:
            break
    return image.copy(),dict(ok=False,reason=attempts[0],attempts=attempts)

def render_sign(image, bbox, asset_rgba, dst_shape, jpeg_quality=60,
                pad_ratio=1.04, rotate=False, feather_ratio=0.0, coverage_bbox=None, neighbors=()):
    """The existing renderer owns geometry and safety. V3.5 owns the surface."""
    import os, logging
    candidate,info=_base_render(image,bbox,asset_rgba,dst_shape,jpeg_quality,pad_ratio,
                                rotate,feather_ratio,coverage_bbox,neighbors)
    if (not info.get("ok") or os.getenv("TSR_ENGINE_LEGACY")=="1"
            or os.getenv("TSR_SURFACE","v35")=="legacy"):
        return candidate,info
    try:
        from tsr35_surface import apply_surface
        return apply_surface(image,candidate,info,bbox if coverage_bbox is None else coverage_bbox,
                             asset_rgba,dst_shape,neighbors)
    except Exception:
        logging.exception("TSR surface unavailable, keeping approved base render")
        return candidate,dict(info,surface_fallback="exception")
