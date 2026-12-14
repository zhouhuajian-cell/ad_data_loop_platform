"""Shared current TSR renderer for batch jobs and single-frame preview."""
def render_sign(image, bbox, asset_rgba, dst_shape, jpeg_quality=60,
                pad_ratio=1.04, rotate=False, feather_ratio=0.0, coverage_bbox=None):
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
    result, info = run_pipeline6(image, original, asset_rgba, dst_shape,
                                 jpeg_quality=jpeg_quality, pad_ratio=pad_ratio,
                                 feather_ratio=feather_ratio)
    # A partial red contour can shrink the rendered sign enough to expose the
    # original face.  Reject such results rather than produce a mislabeled sign.
    rendered = info.get('bbox')
    if info.get('ok') and rendered and len(rendered) == 4:
        reason = footprint_guard(original, rendered, dst_shape)
    else:
        reason = info.get('reason') if not info.get('ok') else None
    if reason in ('refined_bbox_undercoverage', 'refined_bbox_overgrowth') and dst_shape == 'circle':
                # A fragmented red rim can make the circle refiner lock onto a
                # partial arc or nearby light. Retry using the complete source
                # detection rather than accepting the partial refined box.
        x1, y1, x2, y2 = map(float, original)
        cx, cy = (x1+x2)*.5, (y1+y2)*.5
        hw, hh = (x2-x1)*.52, (y2-y1)*.52
        retry_box = [cx-hw, cy-hh, cx+hw, cy+hh]
        retry, retry_info = run_pipeline6(
            image, retry_box, asset_rgba, dst_shape,
            jpeg_quality=jpeg_quality, pad_ratio=pad_ratio,
            feather_ratio=feather_ratio, refine_circle=False)
        retry_rendered = retry_info.get('bbox')
        if retry_info.get('ok') and retry_rendered:
            retry_reason = footprint_guard(original, retry_rendered, dst_shape)
            if not retry_reason:
                retry_info['geometry_retry'] = 'source_bbox_1.04'
                return retry, retry_info
    if reason:
        return image.copy(), {'ok': False, 'reason': reason,
                              'source_bbox': list(original), 'refined_bbox': list(rendered) if rendered else None}
    return result, info
