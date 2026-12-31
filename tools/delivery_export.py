"""Validated per-clip export. Sources are read-only; metadata is never fabricated."""
import argparse,copy,glob,hashlib,json,math,os,re,shutil,tempfile,time
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image
import cv2
import numpy as np


def read_json(path):
 with open(path,encoding='utf-8') as f:return json.load(f)

def save_json(path,data):
 with open(path,'w',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)

def copy_file(src,dst,required=True):
 if not os.path.isfile(src):
  if required:raise ValueError('缺少来源文件：'+src)
  return False
 os.makedirs(os.path.dirname(dst),exist_ok=True);shutil.copy2(src,dst);return True

def frame_et(src_jpg,dst_jpg):
 # .jpg.et is capture metadata, not an Excel workbook. Never regenerate it.
 return copy_file(src_jpg+'.et',dst_jpg+'.et',required=False)

def assert_bbox(box,width,height):
 b=np.asarray(box,float)
 if b.shape!=(4,) or not np.isfinite(b).all() or not (0<=b[0]<b[2]<=width and 0<=b[1]<b[3]<=height):raise ValueError('无效或越界的标注框')
 return b

def _tree_signature(node):
 return [(n.tag,dict(n.attrib),(n.text or '').strip()) for n in node.iter()]

def export_obj_frame(job,ann_path,packet):
 from export_to_label import export_annotation
 ann=read_json(ann_path);stem=ann['frame'];manifest=read_json(os.path.join(job,'trajectory_manifest.json'));source=manifest['source_clip'];camera=ann['telemetry']['camera']
 camera_sim=os.path.join(packet,camera+'_sim');label_sim=os.path.join(packet,'label_lidar_hs_pandar128_topmiddle_sim')
 os.makedirs(camera_sim,exist_ok=True);os.makedirs(label_sim,exist_ok=True)
 with tempfile.TemporaryDirectory(dir=packet,prefix='.frame-') as temp:
  xml,count=export_annotation(ann_path,temp,image_space='original')
  for suffix in ['.xml','_ctrl.txt','_export.json']:copy_file(os.path.join(temp,stem+suffix),os.path.join(label_sim,stem+suffix))
  jpg=os.path.join(camera_sim,stem+'.jpg');copy_file(os.path.join(temp,stem+'.jpg'),jpg)
  with Image.open(jpg) as im:
   im.load()
   with Image.open(os.path.join(source,camera,stem+'.jpg')) as original:
    if im.size != original.size or im.size != (ann.get('width',original.width),ann.get('height',original.height)):
     raise ValueError('OBJ 尺寸与源图或标注不一致')
    width,height=original.size
  for item in ann.get('objects',[]):
   if item.get('source')=='synthetic' and item.get('bbox2d_sim') is not None:
    assert_bbox(item['bbox2d_sim'],width,height)
  has_et=frame_et(os.path.join(source,camera,stem+'.jpg'),jpg)
 # Byte-preserved original data beside _sim directories.
 copy_file(os.path.join(source,camera,stem+'.jpg'),os.path.join(packet,camera,stem+'.jpg'))
 frame_et(os.path.join(source,camera,stem+'.jpg'),os.path.join(packet,camera,stem+'.jpg'))
 src_xml=read_json(os.path.join(label_sim,stem+'_export.json'))['source_xml']
 copy_file(src_xml,os.path.join(packet,'label_lidar_hs_pandar128_topmiddle',stem+'.xml'))
 copy_file(os.path.splitext(src_xml)[0]+'_ctrl.txt',os.path.join(packet,'label_lidar_hs_pandar128_topmiddle',stem+'_ctrl.txt'),False)
 cloud=os.path.join(source,'lidar_hs_pandar128_topmiddle',stem+'.bin')
 copy_file(cloud,os.path.join(packet,'lidar_hs_pandar128_topmiddle',stem+'.bin'))
 copy_file(cloud+'.et',os.path.join(packet,'lidar_hs_pandar128_topmiddle',stem+'.bin.et'),False)
 a=ET.parse(src_xml).find('CaptureInfo');b=ET.parse(os.path.join(label_sim,stem+'.xml')).find('CaptureInfo')
 if _tree_signature(a)!=_tree_signature(b):raise ValueError('CaptureInfo 未与原 XML 一致')
 return {'frame':stem,'synthetic_objects':count,'capture_info_preserved':True,'image_space':'original_distorted','capture_et_preserved':has_et,'lidar_synthetic':False}


_ASSET_INDEX=None
def _asset_meta(country,cls,material=None):
 """Look up (shape,color_type) from asset_index for any country's material."""
 global _ASSET_INDEX
 if _ASSET_INDEX is None:
  with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'asset_index.json'),encoding='utf-8') as f:
   assets=json.load(f)['assets']
  if not assets:raise ValueError('交付素材索引为空')
  _ASSET_INDEX={str(a['path']).replace('\\','/').lower():(str(a.get('shape') or '').lower(),str(a.get('color_type') or '').lower()) for a in assets}
 cands=[]
 if material:
  m=str(material).replace('\\','/'); cands.append(m.lower())
  if country:cands.append((str(country)+'/'+os.path.basename(m)).lower())
 if country:
  cands.append((str(country)+'/'+str(cls)+'.png').lower())
  cands.append((str(country)+'/'+str(cls)+'.jpg').lower())
 for c in cands:
  if c in _ASSET_INDEX:return _ASSET_INDEX[c]
 return None

def sign_attributes(obj,country=None):
 # Prefer explicit verified schema attributes supplied by the material.
 supplied=obj.get('label_attributes') or obj.get('xml_attributes')
 if supplied and 'xml' in obj:
  raise ValueError('标牌导出不能同时提供两套属性')
 if supplied:
  attrs={str(k):str(v) for k,v in supplied.items()}
  if not attrs.get('shape') or not attrs.get('firstAttribute'):raise ValueError('标牌素材缺少形状/语义属性')
  return attrs
 cls=str(obj.get('class') or '')
 meta=None if 'xml' in obj else _asset_meta(country,cls,obj.get('material'))
 # Curated TH materials have verified circular regulatory silhouettes. Other
 # countries must provide explicit material shape/schema instead of inheriting
 # TH/CN defaults (e.g. US speed-limit signs are rectangular).
 shape=str(obj.get('target_shape') or obj.get('shape') or '').upper()
 aliases={'ROUND':'CIRCLE','RECT':'RECTANGLE','SQUARE':'RECTANGLE'}
 shape=aliases.get(shape,shape)
 if 'xml' in obj:
  # Quota simulation embeds the verified country attributes, not a legacy class string.
  if __package__:
   from .tsr_country import taxonomy, xml_attributes
  else:
   from tsr_country import taxonomy, xml_attributes
  attrs=obj['xml']
  entry=taxonomy().get(cls)
  hit=obj.get('verification') or {}
  if (not entry or cls=='Other' or not isinstance(attrs,dict)
      or not obj.get('tsr_release') or not obj.get('country') or obj['country']!=country
      or hit.get('country')!=country or hit.get('tsr_release')!=obj['tsr_release']
      or hit.get('fine_code')!=cls or hit.get('needs_review') is not False
      or hit.get('simulation_only') or hit.get('decision','front')!='front'):
   raise ValueError('缺少对应国家、版本或类别的复检证据')
  expected=xml_attributes(entry)
  if cls=='max_speed':
   speed=attrs.get('fValue','')
   if not str(speed).isdigit() or not 0<int(speed)<=200:
    raise ValueError('限速数值无效')
   expected['fValue']=str(int(speed))
  if attrs!=expected or shape not in ('CIRCLE','TRIANGLE','RECTANGLE','DIAMOND','OCTAGON','HEXAGON'):
   raise ValueError('仿真标牌与官方 XML 类别或形状不一致')
  if 'TrafficReduceType' in expected:
   expected['trafficReduceSubType']=expected['TrafficReduceType']
  return dict(expected,shape=shape)
 if not shape and country=='TH':shape='CIRCLE'
 if not shape and meta and meta[0]:
  shape={'circle':'CIRCLE','triangle':'TRIANGLE','square':'RECTANGLE','rect':'RECTANGLE','diamond':'DIAMOND','octagon':'OCTAGON'}.get(meta[0],'')
 if shape not in ('CIRCLE','TRIANGLE','RECTANGLE','DIAMOND','OCTAGON'):
  raise ValueError('缺少该国家素材的明确标牌形状/交付属性：'+str(country)+' / '+cls)
 if cls.startswith(('release_','all_restrictions_end')):
  return {'shape':shape,'firstAttribute':'OTHER','semanticClass':cls}
 speed=re.fullmatch(r'(?:speed_limit_(?:zone_)?|max_speed_)(\d+)(?:_v\d+)?',cls)
 if speed:
  value=int(speed.group(1))
  if not 1<=value<=300:raise ValueError('限速值无效')
  return {'shape':shape,'firstAttribute':'LIMIT','fValue':str(value),'LimitType':'SPEED','semanticClass':cls}
 shapes={'mandatory_keep_left','mandatory_keep_right','mandatory_turn_left','mandatory_turn_right','mandatory_go_straight'}
 if re.fullmatch(r'speed_limit_(?:city|expressway|motorway)(?:_v\d+)?',cls):
  return {'shape':shape,'firstAttribute':'LIMIT','LimitType':'SPEED','semanticClass':cls}
 prohibits={'prohibition_no_right','prohibition_no_left','prohibition_no_u_turn','prohibition_no_entry','prohibition_no_trucks','prohibition_no_overtaking'}
 if cls in shapes:return {'shape':shape,'firstAttribute':'INDICATION','semanticClass':cls}
 if cls in prohibits:return {'shape':shape,'firstAttribute':'PROHIBIT','semanticClass':cls}
 # TSR-FAMILY-MAP: 按素材类别族映射语义（芬兰 A=警告/B=让行/C=禁令/D=指令/E,F=指路；
 # 旧编号 1xx=警告、3xx=禁令、4xx=指令）——依据 Väylävirasto 对照表
 # （142=A11 Tietyö、231=B5 让行、331=C17 禁止驶入、d1_*/d10_* 为 D 指令）；
 # 指路/编号牌按真实标注里出现的 OTHER，不猜成限速牌。
 if cls.startswith('warning_'):
  return {'shape':shape,'firstAttribute':'WARNING','semanticClass':cls}
 if cls.startswith('prohibition_'):
  return {'shape':shape,'firstAttribute':'PROHIBIT','semanticClass':cls}
 if cls.startswith('mandatory_'):
  return {'shape':shape,'firstAttribute':'INDICATION','semanticClass':cls}
 m=re.match(r'finland_road_sign_([0-9]+|[a-z])',cls)
 if m:
  k=m.group(1)
  if k[0]=='1' or k=='a':return {'shape':shape,'firstAttribute':'WARNING','semanticClass':cls}
  if k[0]=='3' or k=='c':return {'shape':shape,'firstAttribute':'PROHIBIT','semanticClass':cls}
  if k[0]=='4' or k=='d':return {'shape':shape,'firstAttribute':'INDICATION','semanticClass':cls}
  return {'shape':shape,'firstAttribute':'OTHER','semanticClass':cls}
 if cls.startswith(('ax_road_sign','FI_','FI_road_','FI_ax_','kevyen_','land_road_sign','road_sign')):
  return {'shape':shape,'firstAttribute':'OTHER','semanticClass':cls}
 # GENERIC-COUNTRY-MAP: 其他国家素材按通用形状/颜色约定归类
 # （维也纳公约：红/黄圆=禁令、蓝圆=指令、三角=警告、方/矩形=指路信息、
 #  八角=停车禁令；材质颜色取 asset_index 的 color_type，类别关键词优先。）
 low=cls.lower()
 color=(meta[1] if meta else '').lower()
 kws=[low.replace('_',' '),low]
 def has(*words):
  return any(w in low for w in words)
 if has('speed limit','speed_limit','geschwindigkeit','velocidad','vitesse limite','limite de velocidade','limite di velocita'):
  d=re.search(r'(\d{2,3})',low)
  if d:
   v=int(d.group(1))
   if 1<=v<=300:return {'shape':shape,'firstAttribute':'LIMIT','fValue':str(v),'LimitType':'SPEED','semanticClass':cls}
 if has('yield','give_way','giveway','priority_to','vaihtoehto'):
  return {'shape':shape,'firstAttribute':'OTHER','semanticClass':cls}
 if has('stop'):
  return {'shape':shape,'firstAttribute':'PROHIBIT','semanticClass':cls}
 if has('warning','danger','caution','attention','hazard','gefahr','peligro','aviso','avertissement'):
  return {'shape':shape,'firstAttribute':'WARNING','semanticClass':cls}
 if has('mandatory','compulsory','keep_right','keep_left','turn_left','turn_right','go_straight','roundabout'):
  return {'shape':shape,'firstAttribute':'INDICATION','semanticClass':cls}
 if has('prohibit','forbidden','closed','no_entry','no parking','no_parking','no stopping','no_stopping','no overtaking','no_overtaking'):
  return {'shape':shape,'firstAttribute':'PROHIBIT','semanticClass':cls}
 if has('guide','information','direction','destination','route','signpost','name_'):
  return {'shape':shape,'firstAttribute':'OTHER','semanticClass':cls}
 if shape=='TRIANGLE':
  return {'shape':shape,'firstAttribute':'WARNING','semanticClass':cls}
 if shape=='CIRCLE':
  if 'blue' in color:return {'shape':shape,'firstAttribute':'INDICATION','semanticClass':cls}
  if color or meta:
   return {'shape':shape,'firstAttribute':'PROHIBIT','semanticClass':cls}
  raise ValueError('素材缺少可核实的交付语义，不能默认当成限速牌：'+cls)
 if shape in ('RECTANGLE','DIAMOND'):
  return {'shape':shape,'firstAttribute':'OTHER','semanticClass':cls}
 if shape=='OCTAGON':
  return {'shape':shape,'firstAttribute':'PROHIBIT','semanticClass':cls}
 raise ValueError('素材缺少可核实的交付语义，不能默认当成限速牌：'+cls)

def export_tsr_frame(job,ann_path,out,camera=False):
 ann=read_json(ann_path);image=ann.get('image');source=ann.get('source_path')
 if not image or os.path.basename(image)!=image or not source:raise ValueError('TSR 缺少同帧来源/输出图像')
 sim=os.path.join(job,image);img=cv2.imread(sim)
 if img is None:raise ValueError('TSR 仿真图不存在')
 with Image.open(sim) as decoded:decoded.load()
 h,w=img.shape[:2]
 if not ann.get('objects'):raise ValueError('TSR 缺少目标')
 for target in ann['objects']:assert_bbox(target.get('bbox'),w,h)
 if (w,h)!=(ann.get('width'),ann.get('height')):raise ValueError('TSR 图像/标注尺寸不一致')
 task_path=os.path.join(job,'task.json');country=read_json(task_path).get('country') if os.path.isfile(task_path) else ann.get('country')
 stem=os.path.splitext(os.path.basename(source))[0];original_xml=ann.get('source_xml') or os.path.splitext(source)[0]+'.xml'
 if ann.get('tsr_prelabel') is not None or ann.get('fi_prelabel') is not None or (os.path.isfile(task_path) and read_json(task_path).get('fi_prelabel_schema')==1):
  # This snapshot has already been merged. Never re-match against a moved or changed source XML.
  info=ann.get('tsr_prelabel') or ann['fi_prelabel']
  label=Path(job)/'prelabels'/(stem+'.xml')
  if hashlib.sha256(label.read_bytes()).hexdigest()!=info['sha256'] or hashlib.sha256(Path(sim).read_bytes()).hexdigest()!=info['image_sha256']:
   raise ValueError('TSR 图像或预标注已变更')
  state=info['status']
  if state not in ('source_matched','partial_source','synthetic_only'):raise ValueError('未知标注状态')
  record=dict(frame=stem,objects=len(ann['objects']),label_status=state,labels_complete=False,training_eligible=False)
  copy_file(str(label),os.path.join(out,stem+'.xml'))
  copy_file(sim,os.path.join(out,stem+'.jpg'))
  frame_et(source,os.path.join(out,stem+'.jpg'))
  save_json(os.path.join(out,stem+'_export.json'),dict(record,source_image=source,source_xml=original_xml if state!='synthetic_only' else None,existing_detector_proposals=ann.get('existing_objects',[]),prelabel=info))
  return record
 from tsr_xml_review import export_annotation
 os.makedirs(out,exist_ok=True)
 if not ann.get("objects"):raise ValueError("Empty TSR annotation")
 if camera:
  # Detector proposals cannot become ground truth in a formal package.
  ann=dict(ann,existing_objects=[],detections_after=[])
 row=export_annotation(ann,Path(out),country=country)
 if camera:
  if row['status']!='source_matched' or row['real_backfilled'] or row['matched']!=len(ann['objects']):
   raise ValueError('incomplete original sign merge')
  path=Path(out)/row['xml']
  tree=ET.parse(path)
  nodes=tree.findall('LabelInfo/TrafficSign/Object')[-row['matched']:]
  for node,obj in zip(nodes,ann['objects']):
   if node.get('fValue')!=obj['class'].split('_')[-1] or node.get('LimitType')!='SPEED':
    raise ValueError('incorrect merged speed')
   node.set('type','MAXSPEED')
   node.set('verification','camera_geometry_and_asset_v1')
  tree.write(path,encoding='utf-8',xml_declaration=True)
 complete=row["status"]=="source_matched"
 copy_file(sim,os.path.join(out,stem+'.jpg'));frame_et(source,os.path.join(out,stem+'.jpg'))
 record=dict(frame=stem,objects=row["targets"],label_status=row["status"],labels_complete=complete,
             training_eligible=(camera or bool(ann.get('training_eligible',False))) and complete)
 save_json(os.path.join(out,stem+'_export.json'),dict(record,source_image=source,source_xml=row['source_xml'],
           existing_detector_proposals=row['real_candidates'],target_classes=[o.get('class') for o in ann['objects']]))
 return record


def _gnd_context(job):
 if os.path.isfile(os.path.join(job,'layout.json')) or read_json(os.path.join(job,'config.json')).get('params',{}).get('layout') is not None:
  raise ValueError('参数化标线仅供复核，缺少原场景完整标注和独立验收，禁止正式交付')
 from gnd_clip_world import calibration,build_reference_path
 from gnd_asset_render import load_asset_tex,load_asset_meta
 from gnd_world_style import prepare_texture
 cfg=read_json(os.path.join(job,'config.json'));source=cfg['source'];pp=cfg['params'];manifest=read_json(os.path.join(job,'trajectory_manifest.json'));trajectory=read_json(os.path.join(job,'ego_trajectory.json'));poses=trajectory['poses'];K,D,Tcb=calibration(source)
 path,smax=build_reference_path([np.asarray(p) for p in poses],manifest['ground_z'],trajectory.get('frame_timestamps'));key=pp['mat'];texkey=key.replace('lane_dashed_','lane_solid_') if key in ('lane_dashed_white','lane_dashed_yellow') else key
 tex=load_asset_tex(texkey);meta=load_asset_meta(key)
 if tex is None or meta is None:raise ValueError('原渲染素材已缺失')
 tex=prepare_texture(tex,float(pp.get('wear',.35)),float(pp.get('dirt',.25)),key)
 cams=[c for c in ('cam_st_x2f_front','cam_st_x8d_front','cam_ld_x8d_front','cam_hk_x8b_front') if os.path.isdir(os.path.join(source,c))]
 if len(cams)!=1:raise ValueError('GND 相机来源不唯一')
 return dict(source=source,pp=pp,poses=poses,K=K,D=D,Tcb=Tcb,path=path,smax=smax,tex=tex,meta=meta,camera=cams[0],manifest=manifest)

def export_gnd_frame(job,ann_path,out,ctx):
 from gnd_clip_world import paint
 from scipy.ndimage import distance_transform_edt
 import yaml
 ann=read_json(ann_path);s=ann.get('frame');i=ann.get('index')
 if not isinstance(i,int) or not 0<=i<len(ctx['poses']):raise ValueError('GND 缺少帧位姿索引')
 if ann.get('params')!=ctx['pp']:raise ValueError('GND 任务参数与逐帧渲染参数不一致')
 source=ctx['source'];rawpath=os.path.join(source,ctx['camera'],s+'.jpg');raw=cv2.imread(rawpath);sim=cv2.imread(os.path.join(job,s+'_gnd.jpg'));mask=cv2.imread(os.path.join(job,'synthetic_masks',s+'.png'),0)
 if raw is None or sim is None or mask is None or raw.shape!=sim.shape or mask.shape!=raw.shape[:2]:raise ValueError('GND 原图/仿真图/可见掩码缺失或尺寸不一致')
 semantic_path=ann.get('semantic_mask')
 if semantic_path:
  if os.path.isabs(semantic_path) or '..' in Path(semantic_path).parts:raise ValueError('invalid semantic mask path')
  labels=cv2.imread(os.path.join(job,semantic_path),0)
  if labels is None or labels.shape!=mask.shape or not np.isin(labels,[0,1,2]).all():raise ValueError('invalid semantic class mask')
 else:
  _,_,labels=paint(np.zeros_like(sim),ctx['K'],ctx['Tcb'],np.asarray(ctx['poses'][i]),ctx['tex'],ctx['meta'],ctx['pp'],ctx['path'],ctx['smax'],return_semantics=True)
 visible=mask>0
 if ann.get("synthetic_pixels",int(visible.sum())) != int(visible.sum()):
  raise ValueError("GND 可见像素数与标注不符")
 if semantic_path and not np.array_equal(visible,labels>0):
  raise ValueError("GND 可见掩码与语义掩码不一致")
 if visible.any() and not semantic_path:
  if not labels.any():raise ValueError('GND 渲染标签重建失败')
  dist,indices=distance_transform_edt(labels==0,return_indices=True)
  if np.any(visible & (dist>4.)):raise ValueError('GND 标签投影与原可见掩码不匹配，素材或管线可能已变化')
  labels[visible]=labels[tuple(a[visible] for a in indices)]
 labels[~visible]=0
 # The renderer contains solid boundaries AND dashed centre lines. Binary
 # synthetic_masks is not seg_lane; per-placement classes are replayed above.
 palette=np.array([[0,0,0],[0,255,0],[232,35,244]],np.uint8)  # BGR
 seg=palette[labels];K,D=ctx['K'],ctx['D'];h,w=raw.shape[:2]
 if len(D) and np.any(D):
  yy,xx=np.indices((h,w),dtype=np.float32);coords=np.stack((xx,yy),-1).reshape(-1,1,2);uv=cv2.undistortPoints(coords,K,D,P=K).reshape(h,w,2)
  sim=cv2.remap(sim,uv[:,:,0],uv[:,:,1],cv2.INTER_LINEAR);seg=cv2.remap(seg,uv[:,:,0],uv[:,:,1],cv2.INTER_NEAREST)
  valid=(uv[:,:,0]>=0)&(uv[:,:,0]<=w-1)&(uv[:,:,1]>=0)&(uv[:,:,1]<=h-1);sim[~valid]=raw[~valid];seg[~valid]=0
 # Only merge same-camera, same-timestamp labels bound to this task.
 complete=False
 gt=Path(source)/'seg_lane'/(s+'.png')
 snapshot=Path(job)/'source_files.json'
 if gt.is_file() and snapshot.is_file():
  if 'companions' not in ctx:
   ctx['companions']={e['path'] for e in read_json(snapshot).get('companions',[])}
  if str(gt) in ctx['companions']:
   from gnd_lane_delivery import merge
   erase=np.zeros_like(mask)
   if ann.get('erased_pixels'):
    erase=cv2.imread(os.path.join(job,'erase_masks',s+'.png'),0)
    if erase is None or erase.shape!=mask.shape or np.count_nonzero(erase)!=ann['erased_pixels']:
     raise ValueError('erase mask mismatch')
   paint=labels
   if len(D) and np.any(D):
    paint=cv2.remap(labels,uv[:,:,0],uv[:,:,1],cv2.INTER_NEAREST)
    erase=cv2.remap(erase,uv[:,:,0],uv[:,:,1],cv2.INTER_NEAREST)
    paint[~valid]=0
    erase[~valid]=0
   seg=merge(cv2.imread(str(gt)),paint,erase)
   complete=True
 packet=os.path.join(out,s)
 for d in ('img_ori','img_rec','seg_lane'):os.makedirs(os.path.join(packet,d),exist_ok=True)
 copy_file(rawpath,os.path.join(packet,'img_ori',s+'.jpg'));frame_et(rawpath,os.path.join(packet,'img_ori',s+'.jpg'))
 if not cv2.imwrite(os.path.join(packet,'img_rec',s+'.jpg'),sim,[cv2.IMWRITE_JPEG_QUALITY,98]):raise IOError('GND image write failed')
 frame_et(rawpath,os.path.join(packet,'img_rec',s+'.jpg'))
 if not cv2.imwrite(os.path.join(packet,'seg_lane',s+'.png'),seg):raise IOError('GND seg write failed')
 yaml_source=os.path.join(source,'parameter_yaml')
 if os.path.isdir(yaml_source):
  shutil.copytree(yaml_source,os.path.join(packet,'parameter_yaml'))
 else:
  xmls=glob.glob(os.path.join(source,'label_lidar*',s+'.xml'))
  if len(xmls)!=1:raise ValueError('GND 原始标定缺失或不唯一')
  copy_file(xmls[0],os.path.join(packet,'calibration.xml'))
 meta={'frame':s,'source_image':rawpath,'image_space':'original_distorted','calibration_preserved':True,'mask_source':'same-placement world projection, intersected with original visible mask','palette_rgb':{'background':[0,0,0],'edge':[0,255,0],'dash_or_marking':[244,35,232]},'labels_complete':complete,'training_eligible':False,'training_blockers':['world_projection_review'] if complete else ['original_ground_truth_not_merged'],'original_pose_info':ctx['manifest'].get('pose_info')}
 save_json(os.path.join(packet,'export_metadata.json'),meta)
 return {'frame':s,'labels_complete':complete,'training_eligible':False,'synthetic_pixels':int(visible.sum())}


def export_job(module,job_dir,out_root,limit=0,mode="preview",camera=False):
 if module not in ('obj','tsr','gnd'):raise ValueError('unknown module')
 job_dir=os.path.realpath(job_dir);job=os.path.basename(job_dir)
 from task_provenance import verify_source_files
 verify_source_files(job_dir)
 from perception_engine import verify_task_evidence
 perception_record=verify_task_evidence(job_dir)
 task_file=os.path.join(job_dir,'task.json')
 if os.path.isfile(task_file) and read_json(task_file).get('failure'):
  raise ValueError('任务执行失败，无法导出')
 if mode not in ("preview","formal"):raise ValueError("未知交付模式")
 if camera:
  if mode!='formal' or limit or not perception_record:raise ValueError('full camera task and evidence required')
 elif mode=="formal":
  if module!="tsr" or limit:raise ValueError("当前模块或抽样任务尚不具备正式交付资格")
  summary=read_json(os.path.join(job_dir,"summary.json"))
  rate=float(summary.get("auto_qc_rate") or 0)
  if not .9<=rate<=1:raise ValueError("自动质检率无效或不足")
  if summary.get("training_eligible") is not True or int(summary.get("quota_gap") or 0):
   raise ValueError("正式交付要求训练资格、质量门槛及配额均已满足")
  formal_files=sorted(glob.glob(os.path.join(job_dir,"annotations","*.json")))
  if not formal_files:raise ValueError("正式交付无标注")
  if int(summary.get('frames',summary.get('ok',0)))!=len(formal_files):raise ValueError('正式交付帧数与任务汇总不一致')
  for file in formal_files:
   row=read_json(file)
   if row.get("training_eligible") is not True or row.get("quality",{}).get("passed") is not True or row.get("tsr_prelabel") is not None or row.get("fi_prelabel") is not None:
    raise ValueError("正式交付存在未获训练资格的帧: "+os.path.basename(file))
 # NODELETE-PUBLISH: 用户给路径可能已带模块名（.../zhj_datasim/TSR），不再重复拼 TSR/TSR
 _abs=os.path.abspath(out_root)
 base=_abs if os.path.basename(_abs).upper()==module.upper() else os.path.join(_abs,module.upper())
 os.makedirs(base,exist_ok=True)
 # NODELETE-PUBLISH: 探测共享盘是否允许 rename/delete（CIFS 只写共享会拒绝）
 _nodelete=False
 try:
  _p=os.path.join(base,'.probe_'+str(os.getpid()));open(_p,'wb').write(b'x')
  try:os.replace(_p,_p+'_r')
  except OSError:_nodelete=True
  try:os.remove(_p+('' if _nodelete else '_r'))
  except OSError:pass
 except OSError:_nodelete=True
 files=sorted(glob.glob(os.path.join(job_dir,'annotations','*.json')))
 rendered_manifest=os.path.join(job_dir,'trajectory_manifest.json')
 if module in ('obj','gnd') and os.path.isfile(rendered_manifest):
  declared=read_json(rendered_manifest);expected=declared.get('frames_requested',declared.get('frames_total'))
  if expected is not None and int(expected)!=len(files):raise ValueError('逐帧标注数量与任务总帧数不一致')
 if module=="tsr":
  config=Path(job_dir)/"config.json"
  if config.is_file() and read_json(config).get("quotas"):
   from validate_tsr_dataset import validate
   manifest=Path(job_dir)/"dataset.json"
   if not manifest.is_file() or not validate(job_dir,manifest)["structural_pass"]:
    raise ValueError("TSR 配额未满足或结构检查失败")
 if camera:
  from camera_acceptance import audit,SCOPES
  audit(job_dir,module,files)
 if limit:files=files[:limit]
 if not files:raise ValueError('无逐帧标注，不能导出空包')
 stage=tempfile.mkdtemp(prefix='.'+job+'-',dir=base);records=[];errors=[];ctx=None
 _final_target=None
 if _nodelete:
  # NODELETE-PUBLISH: 不能 rename/delete 时直接写到最终目录（新目录避免覆盖冲突）
  _final_target=os.path.join(base,job)
  if os.path.exists(_final_target):_final_target+='_'+time.strftime('%Y%m%d_%H%M%S')+'_'+str(time.time_ns()%1000000)
  try:shutil.rmtree(stage)
  except OSError:pass
  os.makedirs(_final_target,exist_ok=True);stage=_final_target
 try:
  if module=='obj':
   m=read_json(os.path.join(job_dir,'trajectory_manifest.json'));source=m['source_clip'];packet=os.path.join(stage,os.path.basename(source));os.makedirs(packet)
   if os.path.commonpath([os.path.realpath(source),os.path.realpath(base)])==os.path.realpath(source):raise ValueError('交付输出不能位于网盘源片段内部')
   for name in ('unitTaskFilesIdx.json',):copy_file(os.path.join(source,name),os.path.join(packet,name),False)
  elif module=='gnd' and not camera:ctx=_gnd_context(job_dir)
  seen=set()
  for ap in files:
   try:
    if module=='obj':r=export_obj_frame(job_dir,ap,packet)
    elif module=='tsr':r=export_tsr_frame(job_dir,ap,stage,camera)
    elif camera:
     from gnd_lane_delivery import export_frame
     r=export_frame(job_dir,read_json(ap),stage,read_json(Path(job_dir)/'config.json'))
    else:r=export_gnd_frame(job_dir,ap,stage,ctx)
    ann=read_json(ap)
    flags=[]
    if module=='obj':
     tracks=set()
     for item in ann.get('objects',[]):
      if item.get('source')!='synthetic':continue
      tid=item.get('track_id')
      if tid and tid in tracks:raise ValueError('OBJ 重复轨迹 ID')
      if tid:tracks.add(tid)
      if item.get('footprint_warning'):flags.append('footprint_warning')
     occ=ann.get('occlusion') or {}
     if occ.get('occlusion_verified') is not True:flags.append('occlusion_unverified')
     if occ.get('perception_unresolved_pixels',0):flags.append('unresolved_overlap')
    elif module=='gnd':
     if not r['synthetic_pixels']:flags.append('empty_marking')
    elif (ann.get('quality') or {}).get('passed') is not True:flags.append('visual_qc_unconfirmed')
    if camera:
     r['scope']=SCOPES[module]
     if module=='obj':
      if r['synthetic_objects']!=1 or not r['capture_info_preserved']:raise ValueError('OBJ XML merge failed')
      detail=Path(packet)/'label_lidar_hs_pandar128_topmiddle_sim'/(r['frame']+'_export.json')
      frame_info=read_json(detail)
      frame_info.update(training_scope=SCOPES[module],training_eligible=True,sensor_fusion_eligible=False)
      save_json(detail,frame_info)
      r.update(labels_complete=True,training_eligible=True)
     if flags:raise ValueError(str(flags))
    if module=='gnd' and r.get('labels_complete') and not camera:flags.append('world_projection_review')
    if r.get('labels_complete') is not True:flags.append('labels_incomplete')
    r['review_reasons']=sorted(set(flags))
    if r['frame'] in seen:raise ValueError('重复时间戳输出，拒绝覆盖同名帧')
    seen.add(r['frame']);records.append(r)
   except Exception as exc:errors.append({'frame':os.path.basename(ap),'error':str(exc)})
  eligible=mode=='formal' and len(records)==len(files) and not errors and all(x.get('training_eligible') is True and x.get('labels_complete') is True for x in records)
  if mode=='formal' and not eligible:raise ValueError('正式交付的逐帧标注校验未通过')
  report={'schema':2,'mode':mode,'module':module,'job':job,'complete':len(records)==len(files) and not bool(limit),'subset_export':bool(limit),'frames_expected':len(files),'frames_exported':len(records),'errors':errors,'frames':records,'training_eligible':eligible,'note':'Dataset export correctness does not replace annotation/appearance review. Original LiDAR contains no synthetic returns.'}
  summary_path=os.path.join(job_dir,'summary.json')
  if os.path.isfile(summary_path):
   summary=read_json(summary_path)
   report['provenance']={k:summary[k] for k in ('source_pool_id','source_pool_sha256','parent_job_id','dataset','source_root','country','version') if k in summary}
  provenance_path=os.path.join(job_dir,'provenance.json')
  if os.path.isfile(provenance_path):
   report['provenance']=read_json(provenance_path)
  else:
   from task_provenance import reconstruct_provenance
   report['provenance']=reconstruct_provenance(job_dir,job)
  source_manifest_path=os.path.join(job_dir,'source_files.json')
  if os.path.isfile(source_manifest_path):
   report['source_files']=read_json(source_manifest_path)
  if perception_record:
   shutil.copyfile(os.path.join(job_dir,'perception_evidence.json'),os.path.join(stage,'perception_evidence.json'))
   report['production_perception']=perception_record
  if os.path.isfile(task_file):
   lineage=read_json(task_file).get('clip_lineage')
   if lineage:report['clip_lineage']=lineage
  pool_path=os.path.join(job_dir,'source_pool.json')
  if os.path.isfile(pool_path):
   try:
    pool=read_json(pool_path); clip_map={}
    indexed=any(fr.get('clip_uid') for fr in pool.get('frames') or [])
    by_path={os.path.realpath(fr['path']):fr for fr in pool.get('frames') or [] if fr.get('path')}
    by_stem={}
    if len(by_path)!=len(pool.get('frames') or []):raise ValueError('来源池帧路径缺失或重复')
    for ap in files:
     ann=read_json(ap)
     src=ann.get('source_path')
     if src:
      fr=by_path.get(os.path.realpath(src))
      if fr:
       stem=os.path.splitext(os.path.basename(src))[0]
       if stem in by_stem:raise ValueError('来源帧名重复')
       by_stem[stem]=fr
    for rec in records:
     fr=by_stem.get(str(rec.get('frame')))
     if fr and (not indexed or fr.get('clip_uid')):
      rec['source_lineage']={k:fr.get(k) for k in ('path','clip_uid','clip_id','source_video','source_revision','clip_frame','frame_timestamp','clip_start','evidence_policy','evidence_source_hash','evidence_revision','verified_tags','quality_version','dimension_states')}
      if indexed:
       uid=fr['clip_uid']
       c=clip_map.setdefault(uid,{k:fr.get(k) for k in ('clip_uid','clip_id','source_video','clip_start','evidence_revision','quality_version','dimension_states','verified_tags')})
       if c['evidence_revision']!=fr.get('evidence_revision'):raise ValueError('同一 Clip 出现多个证据版本')
       c['frame_count']=c.get('frame_count',0)+1
     elif indexed:raise ValueError('交付帧无法匹配来源 Clip')
    report['clips']=list(clip_map.values())
    report['clip_lineage']={'source_pool_id':pool.get('pool_id'),'project':pool.get('project'),'zero_copy':bool(pool.get('zero_copy')),'frame_count':len(pool.get('frames') or [])}
   except (ValueError,KeyError,TypeError,OSError) as exc:
    raise ValueError('来源池血缘校验失败: '+str(exc)[:160]) from exc
  if errors:
   fail=os.path.join(base,job+'_export_errors_'+str(time.time_ns())+'.json');save_json(fail,report)
   try:shutil.rmtree(stage)
   except OSError:pass
   return {'ok':False,'module':module,'job':job,'count':len(records),'total':len(files),'error':'导出校验失败，未发布不完整数据包','failure_report':fail,'failures':errors[:10]}
  if module=='obj':
   # Preserve the original optional context without modifying source content.
   video=os.path.join(source,'sensor_video_result')
   if os.path.isdir(video):shutil.copytree(video,os.path.join(packet,'sensor_video_result'))
  from collections import Counter
  counts=Counter(flag for row in records for flag in row['review_reasons'])
  report['quality']={'schema':1,'structural_pass':True,'review_frames':sum(bool(row['review_reasons']) for row in records),
                     'reasons':dict(counts),'training_eligible':eligible,'mode':mode,'module':module,
                     'frames':len(records),'scope':'exported_frames_only','job':job}
  if camera:
   verify_source_files(job_dir)
   from delivery_readback import verify
   audit=verify(Path(stage),Path(job_dir),report)
   save_json(os.path.join(stage,'pixel_audit.json'),audit)
   report['quality']['pixel_readback']=audit['policy']
   report['training_scope']=SCOPES[module]
   report['quality'].update(training_scope=SCOPES[module],sensor_fusion_eligible=False)
  save_json(os.path.join(stage,'quality_report.json'),report['quality'])
  from task_provenance import hash_file
  files_index=[]
  for payload in sorted(Path(stage).rglob('*')):
   if payload.is_file() and payload.name!='export_manifest.json':
    evidence=hash_file(str(payload))
    files_index.append({'path':payload.relative_to(stage).as_posix(),'size':evidence['size'],'sha256':evidence['sha256']})
  report['payload_files']=files_index
  save_json(os.path.join(stage,'export_manifest.json'),report)
  if _final_target is not None:
   target=_final_target
  else:
   target=os.path.join(base,job)
   if os.path.exists(target):target+='_'+time.strftime('%Y%m%d_%H%M%S')+'_'+str(time.time_ns()%1000000)
   os.replace(stage,target)
  return {'ok':True,'module':module,'job':job,'count':len(records),'total':len(files),'training_scope':report.get('training_scope'),'quality':report['quality'],'out':target,'manifest':os.path.join(target,'export_manifest.json'),'training_eligible':eligible,'warning':'导出结构/来源已校验；训练资格与原始标注完整性请查看 export_manifest.json'}
 except BaseException:
  if os.path.isdir(stage):
   try:shutil.rmtree(stage)
   except OSError:pass
  raise


def main():
 p=argparse.ArgumentParser();p.add_argument('--module',required=True,choices=['obj','tsr','gnd']);p.add_argument('--job-dir',required=True);p.add_argument('--out',required=True);p.add_argument('--limit',type=int,default=0);p.add_argument('--mode',choices=['preview','formal'],default='preview');p.add_argument('--camera-only',action='store_true');a=p.parse_args()
 try:r=export_job(a.module,a.job_dir,a.out,a.limit,a.mode,a.camera_only)
 except Exception as e:r={'ok':False,'error':str(e),'module':a.module}
 print(json.dumps(r,ensure_ascii=False));return 0 if r.get('ok') else 1

if __name__=='__main__':raise SystemExit(main())
