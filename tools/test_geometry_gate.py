"""Acceptance tests: true round signs strike, blue square boards do not."""
import glob,json,os,sys
sys.path.insert(0,'/data/avsynth/experiments/tsr_crossshape_test')
import cv2
from slots_prep_vlm import geometry_shape_gate

TASK='/data/render/tsr_v3_10/walk_FI_20261216_20x50_PRELABEL/annotations'
def find_task(image_name,bbox):
    for ap in glob.glob(TASK+'/*.json'):
        a=json.load(open(ap,encoding='utf-8'))
        if os.path.basename(a.get('source_path',''))!=image_name: continue
        for o in a.get('objects') or []:
            sb=o.get('source_bbox') or o.get('bbox')
            if sb and all(abs(sb[i]-bbox[i])<2 for i in range(4)):
                return a['source_path'],o
    raise AssertionError((image_name,bbox))

# true circles mislabelled as square/rect
TRUE=[('1785287535.208.jpg',[321,306,399,382]),
      ('1785350742.913.jpg',[1665.3,454.2,1707.8,496.7]),
      ('1785354290.108.jpg',[1823,444,1883.7,506.2])]
for img_name,bbox in TRUE:
    src,o=find_task(img_name,bbox)
    img=cv2.imread(src); assert img is not None
    g=geometry_shape_gate(img,bbox); print(' true circle',img_name,o.get('source_shape'),'->',g)
    assert g=='circle',(img_name,g)

# V2579 correctly labelled blue round sign
a=json.load(open('slots_simfi/annotations/V2579__1788531985.855.json',encoding='utf-8'))
img=cv2.imread(a['image']); g=geometry_shape_gate(img,a['objects'][0]['bbox'])
print(' V2579 blue circle ->',g); assert g=='circle'
# blue square boards that MUST NOT be gated as circle
for o in a['objects'][1:]:
    g=geometry_shape_gate(img,o['bbox']); print(' yellow chevron ->',g); assert g!='circle'
SQUARES=[('1785577171.188.jpg',[1677.4,459.9,1713.8,497.1]),
         ('1785287177.108.jpg',[2241.6,135.6,2338.7,223.5]),
         ('1785350941.918.jpg',[1715.3,365.9,1776.0,444.8])]
for img_name,bbox in SQUARES:
    src,o=find_task(img_name,bbox); im=cv2.imread(src)
    g=geometry_shape_gate(im,bbox); print(' blue board',img_name,'->',g)
    assert g!='circle',(img_name,g)
print('ALL GEOMETRY GATE TESTS PASSED')
