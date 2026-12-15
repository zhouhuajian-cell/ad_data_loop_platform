"""Shared current TSR renderer for batch jobs and single-frame preview."""
def render_sign(image, bbox, asset_rgba, dst_shape, jpeg_quality=60,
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
                info['attempts']=attempts
                return result,info
        attempts.append(reason)
        if reason not in retryable:
            break
    return image.copy(),dict(ok=False,reason=attempts[0],attempts=attempts)
