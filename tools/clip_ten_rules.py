"""Replayable evidence checks for a complete detection and context pair."""
from clip_candidate_rules import candidates

VERSION = 'ten-v2-review'


def decide(summary, ctx, baseline):
    from clip_evidence import DIMENSIONS
    labels = {k: list(baseline.get(k, [])) for k in DIMENSIONS}
    reasons = {}
    manual = summary.get('manual', {})
    obs = {o['frame']: o for o in ctx.get('geometry', {}).get('observations', [])}

    def add(dim, value, condition, minimum=4):
        frames = [n for n, o in obs.items() if condition(o)]
        if dim not in manual and not labels[dim] and len(frames) >= minimum:
            labels[dim] = [value]
            reasons[dim] = dict(label=value, frames=frames, policy=VERSION)

    def remove(dim, value, why):
        if dim not in manual and value in labels[dim]:
            reasons.setdefault(dim, {}).setdefault('review', {})[value] = why

    if not set(ctx.get('agreed', {}).get('scene', [])) & {'隧道','地下停车场'}:
        add('time', '白天', lambda o: o['sky'] > .12 and (o['sky_value'] or 0)>180 and (o['road_luma'] or 0)>95)
        add('scene', '城市道路', lambda o: o['building']>.23 and o['road']>.06 and o['parking']<.04)
        if '小车' in labels['objects'] and labels['traffic_sign'] and any(o['road_pixels']>8000 for o in obs.values()):
            add('scene','城市道路',lambda o:o['building']>.32 and o['parking']<.03)
        if labels['time']==['白天']:
            runs=ctx.get('runs',[])
            def support(run,key,values):
                rows=run.get('scores',{}).get(key,[])
                return sum(r['label'] in values for r in rows)/len(rows) if len(rows)>=5 else 0
            if len(runs)==2:
                rain=[support(r,'weather',{'雨天'}) for r in runs]
                wet=[support(r,'road_surface',{'湿滑路面','积水'}) for r in runs]
                if min(rain)>=.6 and min(wet)>0 and max(wet)>=.8:
                    add('weather','雨天',lambda o:o['sky']>.1 and o['gray_sky']>.85 and o['road_pixels']>6000)
                    if labels['weather']==['雨天']:
                        add('road_surface','湿滑路面',lambda o:o['road_pixels']>6000)
                if all(support(r,'weather',{'晴天'})>=.875 for r in runs) and not max(wet):
                    add('weather','晴天',lambda o:o['sky']>.035 and o['sky_blue']>.55 and not o['wiper'])
            proposal = candidates(labels, ctx).get('weather')
            if proposal and '晴天' in ctx.get('candidate', {}).get('weather', []):
                add('weather','晴间多云',lambda o:o['frame'] in proposal[0]['frames'] and not o['wiper'])
    if any(o['junction_arms']>.5 for o in obs.values()) and any(o['signal']>=10 for o in obs.values()):
        add('junction','路口',lambda o:o['crosswalk']>=150,2)
    if not labels['junction'] and '弯道' not in ctx.get('candidate',{}).get('road_shape',[]):
        add('road_shape','直路',lambda o:o['straight'] and o['road_pixels']>6000,5)
    if 'static_obstacles' not in manual:
        for field,label in [('guardrail_fraction','护栏'),('barrier_fraction','隔离设施')]:
            frames=[n for n,o in obs.items() if o.get(field,0)>.01 and o['road_pixels']>6000]
            if len(frames)>=2 and label not in labels['static_obstacles']:
                labels['static_obstacles'].append(label)
                reasons.setdefault('static_obstacles',{})[label]=frames
    if any(o['wiper'] for o in obs.values()) and labels['weather']==['雨天']:
        remove('road_surface','干燥路面','雨刷与降雨证据冲突')
    proof = summary.get('proof', {})
    for label in list(labels['events']):
        def crossing(t):
            b=t.get('boxes',[])
            if len(b)<5 or len(set(t.get('frames',[])))<5:
                return False
            x=[(v[0]+v[2])/2 for v in b]
            if len(x)>5 and abs(x[-1]-x[-2])>.65*abs(x[-1]-x[0]) and abs(t['positions'][-2]-t['positions'][0])>.6:
                x=x[:-1]
            delta=x[-1]-x[0]
            return abs(delta)>=.10 and max(abs(a-b) for a,b in zip(x,x[1:]))<=.65*abs(delta) and delta*(t['positions'][-1]-t['positions'][0])>0
        if label.endswith('横穿') and not any(crossing(t) for t in proof.get('events',{}).get(label,[])):
            remove('events',label,'横移不连续或与道路相对位移不一致')
    for item in ctx.get('static_obstacle_observations',{}).get('observations',[]):
        frames={b['frame_index'] for b in item.get('boxes',[]) if b['score']>=.15}
        if len(frames)<2 and item['score']<.45:
            remove('static_obstacles',item['label'],'低分单帧')
    return labels,reasons
