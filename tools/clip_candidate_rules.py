"""Experimental, evidence-linked rules; output is a candidate, never a verified label."""
POLICY = 'clip-context-shadow-v1'
STATIC_POLICY = 'clip-static-temporal-shadow-v1'


def static_candidates(marker):
    """Separate temporal support from single-frame observations without relabeling."""
    result=[]
    for obs in marker.get('observations') or []:
        boxes=[x for x in obs.get('boxes',[]) if len(x.get('box_norm') or [])==4]
        boxes.sort(key=lambda x:x['frame_index'])
        pair=None
        for i,a in enumerate(boxes):
            for b in boxes[i+1:]:
                gap=b['frame_index']-a['frame_index']
                if gap<=0:continue
                x1,y1,x2,y2=a['box_norm']; u1,v1,u2,v2=b['box_norm']
                ix=max(0,min(x2,u2)-max(x1,u1)); iy=max(0,min(y2,v2)-max(y1,v1))
                union=max(0,x2-x1)*max(0,y2-y1)+max(0,u2-u1)*max(0,v2-v1)-ix*iy
                if union and ix*iy/union>=.2:
                    pair=[a['frame_index'],b['frame_index']];break
            if pair:break
        result.append(dict(label=obs['label'], temporal_support=bool(pair), frames=pair or [],
                           state='candidate' if pair else 'single_frame',policy=STATIC_POLICY))
    return result


def candidates(confirmed, context):
    """Suggest partly cloudy only with repeated visible blue sky and clouds.

    The rule must remain a shadow proposal until evaluated against independently
    annotated video clips, including rain, haze, night and obstructed skies.
    """
    geometry=context.get('geometry') or {}
    observations=geometry.get('observations') or []
    if confirmed.get('time') != ['白天'] or len(observations)<5:
        return {}
    weather=(context.get('candidate') or {}).get('weather') or []
    if set(weather + list(confirmed.get('weather') or [])) & {'雨天','雪天','雾天'}:
        return {}
    indices=[]
    for o in observations:
        if (o.get('sky') or 0) >= .08 and (o.get('sky_blue') or 0) >= .08 and (o.get('gray_sky') or 0) >= .25:
            indices.append(o['frame'])
    if len(set(indices)) < 4:
        return {}
    return {'weather': [{'label':'晴间多云', 'frames':indices, 'policy':POLICY,
                         'reason':'多帧可见蓝天及云层；仅供评估'}]}
