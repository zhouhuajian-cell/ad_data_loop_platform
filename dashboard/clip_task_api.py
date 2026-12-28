import os, re, json, hashlib, subprocess, time, uuid, sys, random, glob
sys.path.insert(0, "/opt/ue5_synth/tools")
try:
    from tools.task_provenance import load_pool_snapshot, write_provenance
except ImportError:
    from task_provenance import load_pool_snapshot, write_provenance
from urllib.parse import unquote
ROOT='/data/test_data/real_clips'
OUT='/data/render_hybrid'
ALLOWED={'192.168.20.206/done_data_new':'/mnt/done_data_new',
         'sensor_views':'/data/avsynth/state/clip_sensor_views',
         '192.168.20.206/data_platform':'/mnt/Data_Platform',
         '192.168.20.88/done_data':'/mnt/done_data',
         '192.168.20.88/to_label':'/mnt/to_label',
         '192.168.20.88/to_lable_ext':'/mnt/to_label_ext'}   # SHARE-FALLBACK
CAMS=('cam_st_x2f_front','cam_st_x8d_front','cam_ld_x8d_front','cam_hk_x8b_front')
INDEX='/data/assets_global/OBJ_3D/asset_index_obj3d.json'

VERSION_FILE='/opt/ue5_synth/dashboard/release_versions.json'
COUNTRIES_FILE='/usr/share/iso-codes/json/iso_3166-1.json'
def _write_json(path, value):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False)

def versions():
    try:
        with open(VERSION_FILE,encoding='utf8') as f:return json.load(f).get('versions',{})
    except (OSError,ValueError):return {}
def country_code(value):
    code=str(value or '').strip().upper()
    try:
        with open(COUNTRIES_FILE,encoding='utf8') as f: valid={x['alpha_2'] for x in json.load(f)['3166-1']}
    except (OSError,KeyError,ValueError): raise ValueError('国家代码库不可用')
    if code not in valid:raise ValueError('请选择有效的国家或地区代码')
    return code

def resolve(raw):
    raw=str(raw or '').strip().strip('"').replace('\\','/')
    # RESOLVE-DRIVE: 兼容 Windows 盘符路径（V: -> done_data_new，W:/Z: -> Data_Platform）
    _dm = {'v': 'done_data_new', 'w': 'Data_Platform', 'z': 'Data_Platform'}
    if len(raw) > 2 and raw[1] == ':' and raw[0].lower() in _dm:
        _rest = raw[2:].lstrip('/')
        raw = '//192.168.20.206/' + _dm[raw[0].lower()] + ('/' + _rest if _rest else '')
    if raw.startswith('//'):
        parts=raw[2:].split('/')
        if len(parts)<3: raise ValueError('请填写到具体片段目录')
        key=(parts[0]+'/'+parts[1]).lower()
        if key not in ALLOWED:
            # SHARE-FALLBACK: 共享名有对应挂载点就放行
            _cand='/mnt/'+parts[1]
            if os.path.isdir(_cand):
                ALLOWED[key]=_cand
            else:
                raise ValueError('暂不支持该网盘: %s（服务器未挂载）' % parts[1])
        base=ALLOWED[key]; p=os.path.join(base,*parts[2:])
    else:
        p=raw; bases=list(ALLOWED.values());base=next((x for x in bases if p==x or p.startswith(x+'/')),None)
        if not base: raise ValueError('仅支持已挂载的数据网盘路径')
    p=os.path.realpath(p);base=os.path.realpath(base)
    if os.path.commonpath([base,p])!=base or not os.path.isdir(p):raise ValueError('数据路径不存在或不在指定网盘')
    return p

def inspect(raw, module='obj'):
    if str(module).lower() == 'gnd':
        import glob, yaml, numpy as np
        p=resolve(raw); cams=[x for x in CAMS if os.path.isdir(os.path.join(p,x))]
        if len(cams)!=1: raise ValueError('需要且只能识别一个前向相机目录，当前：'+','.join(cams))
        frames=sorted(glob.glob(os.path.join(p,cams[0],'*.jpg'))+glob.glob(os.path.join(p,cams[0],'*.png')))
        if not frames: raise ValueError('相机目录没有图像')
        roots=glob.glob(os.path.join(p,'parameter_yaml','*','intrinsic','camera-1.yaml'))
        if not roots:
            from clip_sensor_manifest import manifest
            native=[os.path.realpath(x) for x in frames]
            root=os.path.dirname(os.path.dirname(native[0]))
            info=manifest(dict(sensor_root=root,frame_paths=native,
                               frame_timestamps=[float(os.path.splitext(os.path.basename(x))[0]) for x in native]))
            return {'ok':True,'path':p,'camera':cams[0],'frames':len(info['frames']),'first':os.path.splitext(os.path.basename(frames[0]))[0], 'calibration':'XML','max_time_offset_ms':0.0,'module':'gnd'}
        if len(roots)!=1: raise ValueError('缺少或存在多个相机标定，请检查 parameter_yaml')
        calroot=os.path.dirname(os.path.dirname(roots[0])); exts=glob.glob(os.path.join(calroot,'extrinsic','camera-1_to_body-*.yaml'))
        if len(exts)!=1: raise ValueError('缺少或存在多个相机外参')
        with open(roots[0],encoding='utf8') as f: K=np.asarray(yaml.safe_load(f)['intrinsic'],float)
        with open(exts[0],encoding='utf8') as f: T=np.asarray(yaml.safe_load(f)['transformation'],float)
        if K.shape!=(3,3) or T.shape!=(4,4) or not np.isfinite(K).all() or not np.isfinite(T).all(): raise ValueError('标定矩阵无效')
        from bisect import bisect_left
        clouds=sorted(glob.glob(os.path.join(p,'lidar_hs_pandar128_topmiddle','*.las')))
        if not clouds:clouds=sorted(glob.glob(os.path.join(p,'lidar_hs_pandar128_topmiddle','*.bin')))
        if len(clouds)<2: raise ValueError('GND 验证需要逐帧 LAS 或 BIN 点云')
        ct=sorted(float(os.path.splitext(os.path.basename(x))[0]) for x in clouds)
        offsets=[]; used=set()
        for im in frames:
            t=float(os.path.splitext(os.path.basename(im))[0]); k=bisect_left(ct,t)
            choices=[j for j in (k-1,k) if 0<=j<len(ct)]; j=min(choices,key=lambda j:abs(ct[j]-t))
            if j in used: raise ValueError('图像与点云不能唯一匹配')
            used.add(j); offsets.append(abs(ct[j]-t))
        if max(offsets)>.05: raise ValueError('图像与点云的时间差超过 50 毫秒')
        return {'ok':True,'path':p,'camera':cams[0],'frames':len(frames),'first':os.path.splitext(os.path.basename(frames[0]))[0], 'calibration':os.path.basename(exts[0]),'max_time_offset_ms':round(max(offsets)*1000,2),'module':'gnd'}
    from label_gate import list_clip_frames,load_frame_labels
    p=resolve(raw);cams=[x for x in CAMS if os.path.isdir(os.path.join(p,x))]
    # TSR-NESTED-WALK: TSR 只需要图片，允许「根目录无图、图片在子目录」的形态
    if str(module).lower()=='tsr':
        import glob as _g
        _exts=('*.jpg','*.jpeg','*.png','*.JPG','*.PNG')
        direct=[]
        if len(cams)==1:
            _d=os.path.join(p,cams[0])
            for e in _exts: direct+=_g.glob(os.path.join(_d,e))
        else:
            for e in _exts: direct+=_g.glob(os.path.join(p,e))
        if not direct:
            # 递归扫描子目录（如 3/ 4/ 这类序号目录）
            nested=[]
            for _root,_dirs,_files in os.walk(p):
                for _f in _files:
                    if _f.lower().endswith(('.jpg','.jpeg','.png')):
                        nested.append(os.path.join(_root,_f))
                if len(nested)>=100000: break
            if not nested:
                raise ValueError('该目录及其子目录下没有图片（支持 .jpg/.jpeg/.png）')
            subdirs=sorted(set(os.path.dirname(x) for x in nested))
            return {'ok':True,'path':p,'camera':(os.path.relpath(subdirs[0],p) if len(subdirs)==1 else ''),
                    'frames':len(nested),'first':os.path.splitext(os.path.basename(sorted(nested)[0]))[0],
                    'nested':True,'subdirs':len(subdirs),'module':'tsr'}
    if len(cams)!=1:raise ValueError('需要且只能识别一个前向相机目录，当前：'+','.join(cams))
    frames=list_clip_frames(p);paired=[(im,x) for im,x in frames if x]
    if not frames or len(paired)!=len(frames):raise ValueError('图像与标注 XML 未完整匹配：%d/%d'%(len(paired),len(frames)))
    first=load_frame_labels(p,cam_name=cams[0],xml_path=paired[0][1])
    if not first or not first.get('camera'):raise ValueError('无法读取相机标定')
    return {'ok':True,'path':p,'camera':cams[0],'frames':len(frames),'first':os.path.basename(frames[0][0])[:-4]}

def assets():
    from obj_asset_motion import asset_motion_group
    from obj_asset_defaults import load_defaults
    from obj_wheel_profiles import asset_profile, load_profiles
    data=json.load(open(INDEX,encoding='utf-8'));out=[]
    from obj_surface_lights import profiles
    lamp_profiles=profiles()
    wheel_profiles=load_profiles()
    default_priorities={uid:index for index,uid in enumerate(load_defaults().values())}
    for a in data.get('assets',[]):
        if not a.get('uid') or not a.get('true_class'):continue
        if not os.path.isfile(a.get('path','')):continue
        profile=lamp_profiles.get(a['uid'])
        if profile and profile.get('model_sha256')!=a.get('model_sha256'):profile=None
        wheel_profile=asset_profile(a,wheel_profiles)
        out.append({'uid':a['uid'],'class':a['true_class'],'motion_group':asset_motion_group(a['true_class']),
                    'lwh':a.get('lwh'),'model_revision':a.get('model_sha256'),'lamp_profile':profile,
                    'display_name':a.get('display_name'),'source':a.get('source'),'license':a.get('license'),
                    'fixed_pose':bool(a.get('fixed_pose')),'wheel_count':len(wheel_profile['radii_m']) if wheel_profile else 0,
                    'pose_cycle':bool(wheel_profile and wheel_profile.get('pose_cycle')),
                    'default_priority':default_priorities.get(a['uid'])})
    return out

def normalize_placements(placements,available=None):
    import copy,math
    from manual_route import validate_route
    from obj_asset_motion import asset_motion_group, stationary_placement
    placements=copy.deepcopy(placements)
    if not isinstance(placements,list) or not 1<=len(placements)<=6:raise ValueError('请摆放 1 至 6 个目标')
    available=available if available is not None else {a['uid']:a for a in assets()}
    for i,item in enumerate(placements):
        if not isinstance(item,dict) or item.get('uid') not in available:raise ValueError('摆放素材无效或已删除')
        asset = available[item['uid']]
        if asset_motion_group(asset.get('class'), asset.get('fixed_pose')) == 'static':
            item = placements[i] = stationary_placement(item)
        item['speed_mode']=str(item.get('speed_mode') or 'relative')
        item['route_reference']=item.get('route_reference') or ('world' if item.get('route') or abs(float(item.get('yaw',0.)))>1. else 'road')
        if item['route_reference'] not in ('road','world'):raise ValueError('路线参考系无效')
        if item['speed_mode'] not in ('relative','absolute'):raise ValueError('速度模式无效')
        for key,lo,hi in [('x',2.,200.),('y',-25.,25.),('yaw',-360.,360.),('speed',-15.,55.)]:
            value=float(item.get(key,0.))
            if not math.isfinite(value) or not lo<=value<=hi:raise ValueError('摆放参数超出范围：'+key)
            item[key]=value
        if item['speed_mode']=='absolute' and item['speed']<0:raise ValueError('世界速度不能小于0')
        validate_route(item)
    return placements


def launch_deferred(job):
    if not re.fullmatch(r'objtask_\d{8}_\d{6}_[0-9a-f]{6}',job):raise ValueError('任务ID无效')
    out=os.path.join(OUT,job);mp=os.path.join(out,'task.json');meta=json.load(open(mp))
    if not meta.get('deferred'):raise ValueError('任务已经启动')
    env=dict(os.environ,PYTHONPATH='/opt/ue5_synth/tools',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    try:
        with open(os.path.join(out,'run.log'),'a') as log:
            proc=subprocess.Popen(['/opt/ad_mining/venv/bin/python','-u','/opt/ue5_synth/tools/task_obj_runner.py',os.path.join(out,'config.json')],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    except Exception as exc:
        meta.update(deferred=False,failure='启动渲染失败：'+str(exc))
        tmp=mp+'.tmp';json.dump(meta,open(tmp,'w'),ensure_ascii=False);os.replace(tmp,mp)
        raise
    meta.update(pid=proc.pid,deferred=False,versions=versions())
    tmp=mp+'.tmp';json.dump(meta,open(tmp,'w'),ensure_ascii=False);os.replace(tmp,mp)


def build_obj_setup(body):
    import copy
    from obj_asset_motion import asset_motion_group
    from obj_asset_defaults import automatic_pool, load_defaults, preferred_asset
    body=copy.deepcopy(body)
    available={a['uid']:a for a in assets()}
    defaults=load_defaults()
    placements=body.get('placements')
    if placements is not None:
        placements=normalize_placements(placements,available)
        body['asset_ids']=[i.get('uid') for i in placements]
        body['asset_mode']='manual'
        body['trajectory']='manual_world'
        body['allow_oncoming']=False
    if body.get('asset_mode')=='random':
        count=int(body.get('count') or 1)
        pool=automatic_pool(available,defaults)
        if not 1<=count<=3 or len(pool)<count:raise ValueError('可用新版素材不足，数量须为 1 至 3')
        requested=random.SystemRandom().sample(pool,count)
    else:
        requested=body.get('asset_ids') or ([body.get('asset_id')] if body.get('asset_id') else [])
        if not requested and placements is None:
            cls=str(body.get('asset_class') or body.get('cls') or 'car')
            uid=preferred_asset(cls,available,defaults)
            if not uid:
                uid=next((a['uid'] for a in available.values() if a['class']==cls),None)
            if uid:
                body['asset_id']=uid
                requested=[uid]
    if not isinstance(requested,list) or not 1<=len(requested)<=(6 if placements is not None else 3):raise ValueError('请选择 1 至 3 个 OBJ 素材')
    selected=[]
    for uid in requested:
        asset=available.get(str(uid or ''))
        if not asset:raise ValueError('存在无效的 OBJ 3D 素材')
        selected.append(asset)
    asset=selected[0];uid=asset['uid']
    opacity_strength = float(body.get('opacity_strength', 1.5))
    if not 0.0 <= opacity_strength <= 2.0:raise ValueError('目标不透明度强度须在 0 到 2 之间')
    # API-RIGHT-MODE: straight / turn(左转) / right(右转)
    mode=body.get('trajectory','random')
    if mode=='manual_world' and placements is None:raise ValueError('人工摆放参数缺失')
    if mode not in ('random','follow_road','straight','turn','right','cross_lr','cross_rl','manual_world'):raise ValueError('轨迹类型无效')
    if len(selected)>1 and mode not in ('random','follow_road','manual_world'):raise ValueError('多素材请选择随机轨迹或沿自车轨迹')
    motions=random.SystemRandom().sample(['straight','turn','right'],len(selected)) if mode=='random' else [mode if mode in ('turn','right','cross_lr','cross_rl') else 'straight']*len(selected)
    allow_oncoming=bool(body.get('allow_oncoming',False))
    if allow_oncoming and mode!='random':raise ValueError('对向行驶请使用随机轨迹模式')
    specs=[{'uid':a['uid'],'class':a['class'],'motion':m,'direction':random.SystemRandom().choice(['same','oncoming']) if allow_oncoming else 'same'} for a,m in zip(selected,motions)]
    for spec in specs:
        if asset_motion_group(spec['class'], available[spec['uid']].get('fixed_pose')) == 'static':
            spec.update(motion='static', direction='same')
    if placements is not None:
        for spec,placement in zip(specs,placements):
            spec['placement']={k:placement[k] for k in ('x','y','yaw','speed','speed_mode')}
            spec['placement']['route_reference']=placement['route_reference']
            if placement.get('route'):spec['placement']['route']=placement['route']
    if placements is not None:body['placements']=placements
    return dict(body=body,placements=placements,selected=selected,asset=asset,uid=uid,opacity_strength=opacity_strength,mode=mode,specs=specs)


def sensor_companions(root, module):
    """Freeze exactly the calibration, labels and LiDAR inputs alongside image hashes."""
    paths = []
    for name in os.listdir(root):
        directory = os.path.join(root, name)
        if not os.path.isdir(directory):
            continue
        if name=="seg_lane" and module=="gnd":
            paths.extend(glob.glob(directory+"/*.png"))
        elif name == "parameter_yaml":
            paths.extend(p for p in glob.glob(directory+"/**/*", recursive=True)
                         if os.path.isfile(p) and p.lower().endswith((".yaml",".yml")))
        elif name.startswith("label_lidar") and not name.endswith("_align"):
            paths.extend(glob.glob(directory+"/*.xml"))
        elif name == "lidar_hs_pandar128_topmiddle":
            paths.extend(glob.glob(directory+'/*.bin'))
            if module=='gnd':paths.extend(glob.glob(directory+'/*.las'))
        elif "rtk" in name.lower() or "imu" in name.lower():
            paths.extend(p for p in glob.glob(directory+"/**/*",recursive=True) if os.path.isfile(p))
    return paths


def resolve_indexed_sensor_clip(uid, module):
    """Resolve only complete original sensor sequences; never widen a selected interval."""
    import clip_flow
    with clip_flow.db() as c:
        row = c.execute("SELECT status,project FROM clips WHERE id=? AND active=1", (uid,)).fetchone()
        if not row or not clip_flow.simulation_eligible(c,uid):
            raise ValueError("请选择已完成证据判定且未驳回的片段")
        lineage=clip_flow.evidence_lineage(c,uid)
        if not lineage:
            raise ValueError("Clip 尚未完成逐帧证据核验")
        item = clip_flow.source(c, uid)
        clip_flow.validate_source_revision(item)
        clip_flow.validate_evidence_source(c,uid,item.get("frame_paths") or [])
    frames = item.get("frame_paths") or []
    if not frames:
        raise ValueError("片段缺少原始帧")
    cameras = {os.path.dirname(os.path.realpath(p)) for p in frames}
    if len(cameras) != 1:
        raise ValueError("片段涉及多个相机目录")
    camera = cameras.pop()
    if os.path.basename(camera) not in CAMS:
        raise ValueError("此片段是普通抽帧，缺少原始多传感器目录")
    root = os.path.dirname(camera)
    complete = {os.path.realpath(os.path.join(camera, p)) for p in os.listdir(camera)
                if p.lower().endswith((".jpg", ".png"))}
    if complete != {os.path.realpath(p) for p in frames}:
        from clip_sensor_stage import create
        selected=create(uid,item)
    else:
        selected=root
    info = inspect(selected, module)
    return dict(info, original_path=root, clip_uid=uid, project=row["project"], source_video=item.get("video_id"), **lineage)


def start(body, defer=False):
    body=dict(body);body['country']=country_code(body.get('country'))
    module = str(body.get("module") or "obj").lower()
    indexed = body.get("clip_uid")
    source = resolve_indexed_sensor_clip(indexed, module) if indexed else inspect(body.get("path"), module)
    if indexed and resolve(body.get("path")) not in (source["original_path"],source["path"]):
        raise ValueError("所选片段与工作台路径不匹配")
    if indexed:
        body["clip_lineage"] = {k: source[k] for k in ("clip_uid", "project", "source_video", "evidence_policy", "evidence_source_hash", "evidence_revision", "verified_tags", "weak_tags", "accepted_tags", "no_label", "perception_release", "dimension_states")}
    # START-GND-BRANCH: GND 走独立分支
    if str(body.get('module') or 'obj').lower()=='gnd':
        return _start_gnd(body,source)
    if (body.get('preview_first_frame') is True and not body.get('placements')
            and (body.get('asset_mode') == 'random' or body.get('trajectory', 'random') == 'random')):
        raise ValueError('正式效果预览需要确定的素材与轨迹，请摆放目标或关闭随机选项')
    setup=build_obj_setup(body);body=setup['body'];placements=setup['placements'];selected=setup['selected'];asset=setup['asset'];uid=setup['uid'];opacity_strength=setup['opacity_strength'];mode=setup['mode'];specs=setup['specs']
    require_lidar=bool(body.get('require_lidar_motion',placements is not None))
    if require_lidar:
        from label_gate import list_clip_frames
        missing=[os.path.splitext(os.path.basename(im))[0] for im,x in list_clip_frames(source['path']) if not os.path.isfile(os.path.join(source['path'],'lidar_hs_pandar128_topmiddle',os.path.splitext(os.path.basename(im))[0]+'.bin'))]
        if missing:raise ValueError('该clip缺少逐帧雷达点云：'+','.join(missing[:3]))
    source_path=source['path'];clip=os.path.basename(source_path)
    parent=os.path.dirname(source_path);batch='task_'+hashlib.sha256(parent.encode()).hexdigest()[:16]
    os.makedirs(ROOT,exist_ok=True);dest=os.path.join(ROOT,batch)
    if os.path.lexists(dest):
        if not os.path.islink(dest) or os.path.realpath(dest)!=parent:raise ValueError('数据批次冲突')
    else:os.symlink(parent,dest,target_is_directory=True)
    job='objtask_'+time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]
    out=os.path.join(OUT,job);os.makedirs(out)
    cfg={'batch':batch,'clip':clip,'out':out,'params':{'cls':asset['class'],'asset_id':uid,'asset_specs':specs, 'count':len(selected),'dist_min':12,'dist_max':30,'lat':3.5,'lateral_candidates':([0.0,-3.5,3.5] if mode in ('random','follow_road') else [0.0]),'contact_sink_m':0,'occlusion':True,'opacity_strength':opacity_strength,'require_lidar_motion':require_lidar,'world_speed_mps':8.0,'relative_speed_mps':1.0,'trajectory_mode':mode,'lights':{'enabled':True,'target':'driving','brightness':1.0,'mode':'steady'}}}
    preview = body.get('preview_first_frame') is True
    if preview:
        cfg['params']['preview_first_frame'] = True
    frames = 1 if preview else source['frames']
    config=os.path.join(out,'config.json');_write_json(config,cfg)
    meta={'job':job,'source':str(body['path']),'country':str(body.get('country') or ''),'trajectory':mode,'asset_ids':[a['uid'] for a in selected],'asset_specs':specs,'frames':frames,'created':time.time(),'versions':versions(),'module':'obj','batch':batch,'clip':clip}
    camera_dir = os.path.join(source_path, source['camera'])
    source_images = sorted(glob.glob(os.path.join(camera_dir, '*.jpg')) + glob.glob(os.path.join(camera_dir, '*.png')))
    if not source_images: raise ValueError('片段没有可校验的源图片')
    write_provenance(out, job, 'obj', source_path, cfg, meta['versions'],
                     assets=[{'uid': a['uid'], 'model_sha256': a.get('model_revision')} for a in selected], source_paths=source_images, source_directory=camera_dir, companion_paths=sensor_companions(source_path,'obj'))
    if body.get('clip_lineage'): meta['clip_lineage'] = body['clip_lineage']
    if body.get('sensor_pool_id'): meta['sensor_pool_id'] = body['sensor_pool_id']
    _write_json(os.path.join(out,'task.json'),meta)
    if preview:
        meta['preview_first_frame'] = True
    meta.update(pid=0,deferred=True,batch_parent=body.get('batch_parent'),scene_template_hash=body.get('scene_template_hash'))
    _write_json(os.path.join(out,'task.json'),meta)
    if not defer:launch_deferred(job)
    return {'ok':True,'job':job,'frames':frames,'first':source['first'],'out':out,'batch':batch,'clip':clip,'module':('gnd' if str(body.get('module') or '').lower()=='gnd' else 'obj')}

def mining_reference(ref):
    if not isinstance(ref,dict) or not re.fullmatch('[0-9a-f]{32}',str(ref.get('job',''))) or not re.fullmatch('[0-9a-f]{64}',str(ref.get('frame',''))):
        raise ValueError('标线参考任务或帧编号无效')
    return dict(job=ref['job'],frame=ref['frame'],usage='preset_only')

def _start_gnd(body,source):
    """GND 片段任务：标线材质 + 车道数 + 渲染模式"""
    mat=str(body.get('mat') or '')
    mode=str(body.get('marking_mode') or 'replace')
    if mode not in ('add','replace'):raise ValueError('标线处理方式无效')
    if int(body.get('lanes') or 3) not in range(1,6):raise ValueError('车道数应为 1 至 5')
    if not re.fullmatch(r'[A-Za-z0-9_-]+',mat) or not os.path.isfile(os.path.join('/data/gnd_assets',mat,'tex.png')):raise ValueError('请选择有效的 GND 标线素材')
    if mat not in ('lane_solid_white','lane_solid_yellow','lane_dashed_white','lane_dashed_yellow'):raise ValueError('当前验证预览仅支持白色/黄色实线和虚线素材')
    layout=None
    if body.get('layout') is not None:
        try:
            from tools.gnd_layout import validate
        except ImportError:
            from gnd_layout import validate
        layout=validate(body['layout'])
        reference=mining_reference(body['mining_reference']) if body.get('mining_reference') else None
    source_path=source['path'];clip=os.path.basename(source_path)
    parent=os.path.dirname(source_path)
    batch='gndtask_'+hashlib.sha256(parent.encode()).hexdigest()[:16]
    os.makedirs(ROOT,exist_ok=True);dest=os.path.join(ROOT,batch)
    if os.path.lexists(dest):
        if not os.path.islink(dest) or os.path.realpath(dest)!=parent:raise ValueError('数据批次冲突')
    else:os.symlink(parent,dest,target_is_directory=True)
    job='gndtask_'+time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]
    out=os.path.join(OUT,job);os.makedirs(out)
    cfg={'source':source_path,'batch':batch,'clip':clip,'out':out,'params':{
        'mat':mat,
        'marking_mode':mode,
        'lanes':int(body.get('lanes') or 3),
        'render_mode':str(body.get('render_mode') or 'inherit'),
        'dash':int(body.get('dash') or 0),
        'stop':int(body.get('stop') or 0),
        'module':'gnd'}}
    if layout:
        cfg['params']['layout']=layout
        cfg['validation_only']=True
        if reference:cfg['mining_reference']=reference
    config=os.path.join(out,'config.json');_write_json(config,cfg)
    meta={'job':job,'module':'gnd','source':str(body['path']),
          'country':str(body.get('country') or ''),'mat':mat,'marking_mode':mode,
          'lanes':cfg['params']['lanes'],'frames':source['frames'],
          'created':time.time(),'versions':versions()}
    if layout:
        meta.update(layout=layout,validation_only=True,training_eligible=False)
    with open(os.path.join('/data/gnd_assets', mat, 'tex.png'), 'rb') as asset_file:
        texture_sha256 = hashlib.sha256(asset_file.read()).hexdigest()
    camera_dir = os.path.join(source_path, source['camera'])
    source_images = sorted(glob.glob(os.path.join(camera_dir, '*.jpg')) + glob.glob(os.path.join(camera_dir, '*.png')))
    if not source_images: raise ValueError('片段没有可校验的源图片')
    write_provenance(out, job, 'gnd', source_path, cfg, meta['versions'],
                     assets=[{'material': mat, 'texture_sha256': texture_sha256}], source_paths=source_images, source_directory=camera_dir, companion_paths=sensor_companions(source_path,'gnd'))
    if body.get('clip_lineage'): meta['clip_lineage'] = body['clip_lineage']
    if body.get('sensor_pool_id'):
        meta.update(sensor_pool_id=body['sensor_pool_id'],batch_parent=body.get('batch_parent'),scene_template_hash=body.get('scene_template_hash'))
    _write_json(os.path.join(out,'task.json'),meta)
    env=dict(os.environ,PYTHONPATH='/opt/ue5_synth/tools',
             HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    log=open(os.path.join(out,'run.log'),'w')
    proc=subprocess.Popen(['/opt/ad_mining/venv/bin/python','-u',
                           '/opt/ue5_synth/tools/gnd_task_runner.py',config],
                          env=env,stdout=log,stderr=subprocess.STDOUT,
                          start_new_session=True)
    log.close()
    meta['pid']=proc.pid
    _write_json(os.path.join(out,'task.json'),meta)
    return {'ok':True,'job':job,'frames':source['frames'],'out':out,'batch':batch,'clip':clip,'module':('gnd' if str(body.get('module') or '').lower()=='gnd' else 'obj')}

try:
    from tools import tsr_stop
except ImportError:
    import tsr_stop

TSR_BASE = '/data/render/tsr_v3_10'
TSR_CMD = ['/opt/ad_mining/venv/bin/python', '-u', '/opt/ue5_synth/tools/tsr_queued_runner.py']


def _runner_args(pid):
    with open('/proc/%d/cmdline' % pid, 'rb') as f:
        return [os.fsdecode(arg) for arg in f.read().rstrip(b'\0').split(b'\0')]


def _walk_control(job, stop=False):
    if not re.fullmatch(r'[A-Z]{2}_[0-9]{8}_[0-9]{6}_[0-9a-f]{6}', job):
        return None
    out = os.path.join(TSR_BASE, 'walk_' + job)
    config = os.path.join(out, 'config.json')
    progress = out + '_progress.json'
    try:
        if os.path.realpath(out) != os.path.abspath(out):
            return None
        with open(os.path.join(out, 'task.json'), encoding='utf8') as f:
            meta = json.load(f)
        with open(config, encoding='utf8') as f:
            cfg = json.load(f)
        if (meta.get('job') != job or meta.get('module') != 'tsr'
                or cfg.get('out') != out or cfg.get('progress') != progress):
            return None
        cooperative = meta.get('cooperative_stop') is True
        requested = cooperative and tsr_stop.decision(out) == 'stop'
        if stop and requested:
            return 'stopping'  # Idempotent receipt, not a runner acknowledgement.
        pid = meta.get('pid')
        try:
            owned = type(pid) is int and pid > 1 and _runner_args(pid) == TSR_CMD + [config]
        except OSError:
            owned = False
        if not owned:
            return 'unconfirmed' if requested else ('inactive' if cooperative else None)
        if not stop:
            if not cooperative:
                return 'legacy'
            return 'stopping' if requested else 'running'
        with open(progress, encoding='utf8') as f:
            phase = json.load(f).get('phase')
        if not cooperative or phase not in ('queued', 'scan', 'running'):
            return None
        if tsr_stop.claim(out, 'stop') or tsr_stop.decision(out) == 'stop':
            return 'stopping'
    except (OSError, ValueError, AttributeError, TypeError):
        return None


def stop_tsr(job):
    return _walk_control(job, stop=True) == 'stopping'


def walk_status(job, data, progress=None):
    # Only the queued runner uses the root progress file. Nested render_selected
    # and shared exports own their own liveness, even if a tag happens to match.
    if data.get('phase') in ('done', 'failed', 'stopped'):
        data['alive'] = False
        return
    canonical = os.path.join(TSR_BASE, 'walk_' + job + '_progress.json')
    state = _walk_control(job) if progress in (None, canonical) else None
    if state in (None, 'legacy'):
        data.setdefault('alive', state == 'legacy')
        return
    data['alive'] = state in ('running', 'stopping')
    if state in ('stopping', 'unconfirmed'):
        data['phase'] = 'stopping'


def start_tsr(body, source_path):
    """TSR preview output is always local; input paths are read-only."""
    country=country_code(body.get('country'))
    pool_id = str(body.get('pool_id') or '').strip()
    pool_bytes, pool = load_pool_snapshot(pool_id, 'TSR', country) if pool_id else (None, None)
    if pool is None and (not source_path or not os.path.isdir(source_path)):raise ValueError('数据路径不存在')
    library='/data/tsr_library_v2'
    pin=str(body.get('pin_material') or '')
    if pin and pin==os.path.basename(pin) and not os.path.isfile(os.path.join(library,country,pin)):
        from tsr_shape_guard import VERIFIED_SPEED
        from task_provenance import hash_file
        fallback=os.path.join('/data/tsr_library',country,pin)
        if os.path.isfile(fallback) and (country,hash_file(fallback)['sha256']) in VERIFIED_SPEED:
            library='/data/tsr_library'
    quotas=body.get('quotas',{})
    if isinstance(quotas,dict) and isinstance(quotas.get('classes'),list):
        if quotas.get('country')!=country:raise ValueError('配额文件国家与任务不一致')
        entries=quotas['classes']
        if not entries or any(not isinstance(c,dict) or not isinstance(c.get('class'),str) for c in entries):
            raise ValueError('配额文件类别无效')
        quotas={c['class']:c.get('quota') for c in entries}
        if len(quotas)!=len(entries):raise ValueError('配额文件中有重复类别')
    if not isinstance(quotas,dict) or any(not k.strip() or type(v)!=int or v<1 for k,v in quotas.items()):
        raise ValueError('配额请填写类别名和正整数')
    if quotas and (body.get('pin_class') or body.get('pin_material') or int(body.get('limit') or 0)):
        raise ValueError('使用配额时请清空数量和指定标牌')
    if not os.path.isdir(os.path.join(library,country)):raise ValueError('该国家暂无 TSR 标牌素材：'+country)
    export=str(body.get('export_dir') or '').strip()
    if export and not os.path.realpath(export).startswith('/data/render/'):
        raise ValueError('输出仅支持服务器本地 /data/render，网盘数据保持只读')
    conf=float(body.get('conf') or .15);min_sign=int(body.get('min_sign') or 12)
    if not .05 <= conf <= .95 or not 8 <= min_sign <= 500:
        raise ValueError('置信度需在 0.05 至 0.95，最小尺寸需在 12 至 500 像素')
    cameras=[os.path.join(source_path,c) for c in CAMS if os.path.isdir(os.path.join(source_path,c))] if pool is None else []
    if len(cameras)>1:raise ValueError('片段存在多个前向相机目录，请明确输入相机目录')
    images=cameras[0] if cameras else (source_path if pool is None else os.path.dirname(pool['frames'][0]['path']))
    base=TSR_BASE;os.makedirs(base,exist_ok=True)
    job=country+'_'+time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]
    out=os.path.join(base,'walk_'+job);os.makedirs(out)
    progress=os.path.join(base,'walk_'+job+'_progress.json')
    # TSR-PRESET-TOTAL: 提交时就把已知帧数写进 progress，避免前端显示 0
    _pf=0
    source_images=[]
    try:
        _exts=('.jpg','.jpeg','.png')
        if pool is not None:
            _pf = len(pool['frames'])
        else:
            for _r,_d,_fs in os.walk(images):
                for _f in _fs:
                    if _f.lower().endswith(_exts):
                        source_images.append(os.path.join(_r,_f))
                        if len(source_images)>=200000: break
                if len(source_images)>=200000: break
            _pf=len(source_images)
    except OSError: pass
    cfg={'quotas':quotas,'images':images,'source':source_path,'country':country,'signs_dir':library,'out':out,'progress':progress,
         'pool_id':pool_id,
         'frames':_pf,'limit':int(body.get('limit') or 0),'min_sign':min_sign,   # LIMIT-UNLIMITED: 0=按扫描结果全部渲染
         'conf':conf,'pin_class':str(body.get('pin_class') or ''),
         'pin_material':str(body.get('pin_material') or '')}
    cfg['image_manifest'] = os.path.join(out, 'source_pool.json' if pool_bytes is not None else 'source_files.json')
    if pool is None and not source_images:
        raise ValueError('数据目录没有可校验的图片')
    # Provenance hashing is synchronous; for very large clips (thousands of
    # network-disk frames) defer/skip full hashing so task creation returns
    # immediately and the renderer can start. Small clips keep full integrity.
    prov_paths = source_images if len(source_images) <= 200 else None
    if prov_paths is None:
        # batch_walk needs an image manifest even when full integrity hashing
        # is skipped for large clips; keep provenance separate from this list.
        fast_manifest = os.path.join(out, 'source_images.json')
        json.dump({'schema': 1, 'files': [{'path': p} for p in source_images]},
                  open(fast_manifest, 'w', encoding='utf-8'), ensure_ascii=False)
        cfg['image_manifest'] = fast_manifest
    from task_provenance import hash_file
    assets=[]
    material=cfg['pin_material']
    if material and os.path.basename(material)==material:
        candidate=os.path.join(library,country,material)
        if os.path.isfile(candidate):
            assets.append(hash_file(candidate))
    inputs=[f['path'] for f in pool['frames']] if pool else (prov_paths or [])
    labels=[os.path.splitext(path)[0]+'.xml' for path in inputs if '/.ad-ref-v1/' not in path]
    provenance = write_provenance(out, job, 'tsr', source_path, cfg, versions(), pool_id, pool_bytes,
                                  source_paths=prov_paths,assets=assets,
                                  companion_paths=[path for path in labels if os.path.isfile(path)])
    config=os.path.join(out,'config.json');_write_json(config,cfg)
    json.dump({'phase':'queued','done':0,'total':_pf,'ok':0},open(progress,'w'))
    meta={'job':job,'cooperative_stop':True,'module':'tsr','country':country,'source':source_path,'created':time.time(),
          'frames':0,'quotas':quotas,'renderer':'tsr_engine','signs_dir':library,'versions':versions()}
    if pool_bytes is not None:
        meta.update(source_pool_id=pool_id, source_pool_sha256=provenance['source_pool_sha256'])
    mp=os.path.join(out,'task.json');_write_json(mp,meta)
    log=open(os.path.join(out,'run.log'),'w')
    try:
        proc=subprocess.Popen(TSR_CMD + [config],
            stdout=log,stderr=subprocess.STDOUT,start_new_session=True,
            env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1'))
    finally:log.close()
    meta['pid']=proc.pid;_write_json(mp,meta)
    return {'ok':True,'job':job,'out':out,'progress':progress,'renderer':meta['renderer']}

def _last_error(out):
    try:
        with open(os.path.join(out,'run.log'),encoding='utf8',errors='replace') as f:
            lines=f.read().splitlines()
        if not lines:return '执行日志为空，无法确定失败原因'
        for line in reversed(lines):
            text=line.strip()
            if re.match(r'^(?:[\w.]+(?:Error|Exception)|Exception):',text):
                if 'unable to determine local ground height' in text:return '点云地面拟合失败：无法确定局部地面高度（'+text+'）'
                if 'synthetic targets overlap excessively in image space' in text:return '虚拟目标画面重叠过大，已拦截（'+text+'）'
                if '没有通过质检的合成图' in text:return text
                return text[-700:]
        return '\n'.join(lines[-5:])[-700:]
    except OSError: return '渲染进程已退出，请检查服务日志'

def status(job):
    if not re.fullmatch(r'(obj|gnd)task_\d{8}_\d{6}_[0-9a-f]{6}',str(job or '')):raise ValueError('任务 ID 无效')
    out=os.path.join(OUT,job);meta=json.load(open(os.path.join(out,'task.json')))
    if meta.get('failure') or meta.get('deferred'):
        error=meta.get('failure');queued=bool(meta.get('deferred'))
        if queued and meta.get('batch_worker_pid'):
            try:
                with open('/proc/%d/stat'%meta['batch_worker_pid']) as f:queued=f.read().split(') ',1)[1][:1]!='Z'
            except OSError:queued=False
            if not queued:error='批量调度进程已中断，任务尚未开始'
        return {'ok':True,'job':job,'state':'running' if queued else 'failed','queued':queued,'error':error,'frames':meta.get('frames',0),'done':0,'out':out,'batch':meta.get('batch',''),'clip':meta.get('clip',''),'module':'obj'}
    try:
        cfg=json.load(open(os.path.join(out,'config.json'),encoding='utf-8'))
    except Exception:
        cfg={}
    ad=os.path.join(out,'annotations');n=len([x for x in os.listdir(ad) if x.endswith('.json')]) if os.path.isdir(ad) else 0
    mf=os.path.join(out,'trajectory_manifest.json');done=os.path.isfile(mf)
    manifest=json.load(open(mf)) if done else None
    running=os.path.exists('/proc/%d'%meta['pid'])
    if running:
        try:
            with open('/proc/%d/stat'%meta['pid']) as f: running=f.read().split(') ',1)[1][:1]!='Z'
        except OSError: running=False
    empty_render=bool(done and meta.get('module','obj')=='obj' and manifest.get('frames_rendered')==0)
    state='failed' if empty_render else ('done' if done else 'running' if running else 'failed')
    error='本片段没有生成任何仿真目标，请检查轨迹与落点' if empty_render else (None if done or running else _last_error(out))
    return {'ok':True,'job':job,'state':state,'error':error,'frames':meta['frames'],'done':n,'synthetic':manifest.get('frames_rendered') if manifest else None,'out':out,'batch':cfg.get('batch') or meta.get('batch') or '', 'clip':cfg.get('clip') or meta.get('clip') or '', 'module':meta.get('module','obj')}




def _elapsed_s(job_dir, created):
    """ELAPSED-ADD: 任务耗时（秒）= 最近产出时间 - 创建时间。"""
    try:
        if not created:
            return None
        newest = 0.0
        for name in ('summary.json', 'trajectory_manifest.json', 'task.json'):
            p = os.path.join(job_dir, name)
            if os.path.isfile(p):
                newest = max(newest, os.path.getmtime(p))
        try:
            newest = max(newest, os.path.getmtime(job_dir))
        except OSError:
            pass
        if newest <= 0:
            return None
        return round(max(0.0, newest - float(created)), 1)
    except Exception:
        return None


def list_gnd_tasks(module='gnd'):
    """最近的 GND 片段任务，供不同浏览器查看服务器已有结果。"""
    result=[]
    if not os.path.isdir(OUT): return result
    if module == 'tsr': return list_tsr_tasks()
    if module not in ('gnd','obj'): raise ValueError('无效模块')
    names=sorted((x for x in os.listdir(OUT) if re.fullmatch(module+r'task_\d{8}_\d{6}_[0-9a-f]{6}',x)),reverse=True)
    if module != 'gnd': names=names[:100]
    for job in names:
        try:
            with open(os.path.join(OUT,job,'task.json'),encoding='utf8') as f: meta=json.load(f)
            v=status(job)
            specs = meta.get('asset_specs') or []
            classes = [s.get('class') for s in specs if isinstance(s, dict) and s.get('class')]
            result.append({'job':job,'state':v['state'],'frames':v['frames'],'done':v['done'],
                'created':meta.get('created'),'elapsed':_elapsed_s(os.path.join(OUT,job),meta.get('created')),
                'country':meta.get('country',''),
                'mode':meta.get('marking_mode','add'),
                'mat':meta.get('mat',''),
                'lanes':meta.get('lanes'),
                'trajectory':meta.get('trajectory',''),
                'asset_classes':classes,
                'source':meta.get('source',''), 'batch':v['batch'], 'clip':v['clip'], 'module':module,'versions':meta.get('versions'),'error':v.get('error')})
        except (OSError,ValueError,KeyError,TypeError):
            continue
    return result

def list_tsr_tasks():
    import glob
    base=TSR_BASE; result=[]
    for mp in glob.glob(os.path.join(base,'walk_*','task.json')):
        try:
            job_dir = os.path.dirname(mp)
            with open(mp,encoding='utf8') as f: meta=json.load(f)
            job=meta['job']; prog=os.path.join(base,'walk_'+job+'_progress.json')
            has_prog = os.path.isfile(prog)
            try:
                with open(prog,encoding='utf8') as f: v=json.load(f)
            except (OSError,ValueError): v={}
            sm = {}
            sf = os.path.join(job_dir, 'summary.json')
            if os.path.isfile(sf):
                try:
                    with open(sf, encoding='utf8') as f: sm = json.load(f)
                except (OSError, ValueError): sm = {}
            ann_dir = os.path.join(job_dir, 'annotations')
            ann_count = 0
            if os.path.isdir(ann_dir):
                try:
                    ann_count = sum(1 for x in os.listdir(ann_dir) if x.endswith('.json'))
                except OSError:
                    ann_count = 0
            walk_status(job, v)
            if not has_prog and v.get('phase') != 'stopping' and (sm.get('complete') or ann_count > 0):
                frames_val = int(sm.get('frames') or meta.get('frames') or ann_count)
                state = 'done'
                done_val = frames_val
                out_cnt = int(sm.get('targets') or ann_count)
                error = None
            else:
                phase = v.get('phase', 'queued')
                alive = v['alive']
                ok_val = int(v.get('ok') or ann_count or 0)
                empty=phase=='done' and ok_val==0
                state='failed' if phase=='failed' or empty else ('done' if (phase=='done' or (not alive and ann_count > 0)) else ('running' if alive else 'failed'))
                error=None
                if phase in ('stopping', 'stopped'):
                    state = phase
                    error = '用户已停止' if phase == 'stopped' else None
                elif state=='failed':
                    if empty:error='扫描完成但没有生成合成图：无标牌 %s，过小或不匹配 %s，渲染失败 %s'%(v.get('skip_no_sign',0),v.get('skip_small',0),v.get('fail',0))
                    else:error=v.get('error') or _last_error(job_dir)
                frames_val = v.get('total') or sm.get('frames') or meta.get('frames',0) or ann_count
                done_val = v.get('done',0) or (frames_val if state == 'done' else 0)
                out_cnt = ok_val
            result.append({'job':job,'state':state,'frames':frames_val,
              'done':done_val,'created':meta.get('created') or sm.get('created') or os.path.getmtime(job_dir),
              'country':meta.get('country') or sm.get('country') or '',
              'source':meta.get('source') or sm.get('source_root') or sm.get('source') or '',
              'module':'tsr','mode':meta.get('renderer') or sm.get('renderer') or 'pipeline6_preview',
              'dataset':sm.get('dataset') or meta.get('dataset') or '',
              'pin_class':sm.get('pin_class') or meta.get('pin_class') or '',
              'auto_qc_rate':sm.get('auto_qc_rate'),
              'quota_gap':sm.get('quota_gap'),
              'targets_actual':sm.get('targets'),
              'training_eligible':sm.get('training_eligible'),
              'parent_job':sm.get('parent_job_id') or meta.get('parent_job_id') or '',
              'quotas':meta.get('quotas',{}),'missing':v.get('missing',{}),
              'output_count':out_cnt,'versions':meta.get('versions') or ({'tsr': sm.get('version')} if sm.get('version') else None),
              'error':error})
        except (OSError,ValueError,KeyError,TypeError): continue
    # PROGRESS-ONLY-FALLBACK: 有进度文件但缺 task.json 的 TSR 任务也要列出
    try:
        seen = set(item.get('job') for item in result)
        for pp in glob.glob(os.path.join(base, 'walk_*_progress.json')):
            job = os.path.basename(pp)[:-len('_progress.json')]
            if job.startswith('walk_'):
                job = job[5:]
            if job in seen:
                continue
            wd = os.path.join(base, 'walk_' + job)
            if not os.path.isdir(wd):
                continue
            try:
                with open(pp, encoding='utf8') as f:
                    v = json.load(f)
            except (OSError, ValueError):
                v = {}
            phase = v.get('phase', 'queued')
            empty = phase == 'done' and int(v.get('ok') or 0) == 0
            state = 'failed' if phase == 'failed' or empty else ('done' if phase == 'done' else 'running')
            if phase in ('stopping', 'stopped'):
                state = phase
            try:
                created = os.path.getmtime(pp)
            except OSError:
                created = None
            result.append({'job': job, 'state': state,
              'frames': v.get('total') or 0, 'done': v.get('done', 0),
              'created': created, 'country': (job.split('_')[0] if '_' in job else ''),
              'source': '', 'module': 'tsr', 'mode': 'pipeline6_preview',
              'output_count': v.get('ok', 0), 'versions': None,
              'error': (v.get('error') if state == 'failed' else None)})
        result.sort(key=lambda item: float(item.get('created') or 0), reverse=True)
    except Exception:
        pass
    return result[:100]

def frame(job,index):
    status(job)
    import cv2
    out=os.path.join(OUT,job);ad=os.path.join(out,'annotations')
    names=sorted(x for x in os.listdir(ad) if x.endswith('.json')) if os.path.isdir(ad) else []
    if index < 0 or index >= len(names):raise ValueError('帧不存在')
    data=json.load(open(os.path.join(ad,names[index])));stem=data['frame']
    img=cv2.imread(os.path.join(out,stem+('_gnd.jpg' if status(job).get('module')=='gnd' else '_obj.jpg')))
    if img is None:raise ValueError('图片尚未生成')
    h,w=img.shape[:2];fac=min(1.0,1920.0/w)
    if fac<1:img=cv2.resize(img,(round(w*fac),round(h*fac)),interpolation=cv2.INTER_AREA)
    for obj in data.get('objects',[]):
        source=obj.get('source');col=(30,170,255) if source=='synthetic' else (70,220,70)
        corners=obj.get('corners') or [];bbox=obj.get('bbox2d_sim') or obj.get('bbox2d')
        if len(corners)==8:
            pts=[(round(x*fac),round(y*fac)) for x,y in corners]
            for i,j in ((0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7)):
                cv2.line(img,pts[i],pts[j],col,2,cv2.LINE_AA)
        elif bbox and len(bbox)==4:
            x1,y1,x2,y2=[round(v*fac) for v in bbox];cv2.rectangle(img,(x1,y1),(x2,y2),col,2)
    ok,buf=cv2.imencode('.jpg',img,[cv2.IMWRITE_JPEG_QUALITY,88])
    if not ok:raise ValueError('图片编码失败')
    return buf.tobytes()
