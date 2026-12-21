"""Conservative geometry candidates from saved visual evidence and source metadata."""
def additions(confirmed,context):
    obs=context.get('geometry',{}).get('observations',[])
    meta=context.get('lidar_events',{}).get('metadata_raw',{})
    result={}
    if not confirmed.get('junction') and meta.get('Area')=='city_cross':
        frames=[o['frame'] for o in obs if o.get('signal',0)>=75 and o.get('road',0)>=.08]
        cross=[o['frame'] for o in obs if o.get('crosswalk',0)>=150]
        if len(frames)>=4 and len(cross)>=2 and '红绿灯' in confirmed.get('traffic_sign',[]):
            result['junction']=dict(label='路口',frames=sorted(set(frames+cross)),method='原始路口标注、红绿灯和连续道路分割')
    if not confirmed.get('road_shape'):
        pairs=[o for o in obs if o.get('lane_pair')]
        curved=[o for o in pairs if abs(o['lane_pair']['left'])>=20 and abs(o['lane_pair']['right'])>=20 and o['lane_pair']['left']*o['lane_pair']['right']>0]
        straight=[o for o in pairs if abs(o['lane_pair']['left'])<20 and abs(o['lane_pair']['right'])<20 and o.get('straight')]
        if not curved and len(straight)>=3 and '弯道' not in context.get('candidate',{}).get('road_shape',[]):
            result['road_shape']=dict(label='直路',frames=[o['frame'] for o in straight],method='连续两侧车道边界低曲率')
    return result
