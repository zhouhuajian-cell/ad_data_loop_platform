import tempfile,unittest
from pathlib import Path
import numpy as np
from perception_pipeline import fuse_speed_scales
from obj_range_support import support
from visual_acceptance import lane


class Safety(unittest.TestCase):
    def test_real_order(self):
        with tempfile.TemporaryDirectory() as root:
            xml=Path(root)/"a.xml"
            attrs={"objWx":10,"objWy":0,"objWz":0,"objLength":2,"objWidth":2,"objHeight":2,"objRoll":0,"objPitch":0,"objYaw":0}
            xml.write_text('<r><CaptureInfo><Lidar2CamParam><cam_st_x2f_front validFlag="1"/></Lidar2CamParam></CaptureInfo><LabelInfo><Vehicle><Object>'+"".join("<%s>%s</%s>"%(k,v,k) for k,v in attrs.items())+"</Object></Vehicle></LabelInfo></r>")
            xyz=np.array([[9.1,y,z] for y in (-.7,0,.7) for z in (-.7,0,.7)])
            K=np.array([[100.,0,20],[0,100.,20],[0,0,1]])
            R=np.array([[0.,1,0],[0,0,1],[1,0,0]])
            for distance,n,expected in [(8.,9,1),(12.,9,1),(10.,9,0),(8.,4,0)]:
                rd=np.full((41,41),np.nan)
                sd=rd.copy()
                sd[20,21]=distance
                count=support(rd,sd,np.ones_like(rd,bool),xyz[:n],K,R,np.zeros(3),xml)
                self.assertEqual(count,expected)
                if count:self.assertEqual(distance<rd[20,21],distance==8.)
                else:self.assertTrue(np.isnan(rd[20,21]))

    def test_heading(self):
        from tools.render_obj_task import render_geometry
        car=dict(uid="test",yaw=0.,rotation_matrix=np.eye(3).tolist())
        self.assertEqual(render_geometry(car,[]),car)
        result=render_geometry(car,[dict(uid="test",sha256="be7817992c3dbd60447defb55add9dc5e5fad11b24024e9f3dfa0a1c5a69e4d2")])
        np.testing.assert_allclose(result["rotation_matrix"],np.diag([-1,-1,1]))
        self.assertEqual(result["yaw"],180)
        self.assertEqual(car["yaw"],0)

    def test_scales(self):
        a=dict(label="speed_limit",box=[.1,.1,.2,.2],score=.27)
        b=dict(a,score=.7)
        self.assertEqual(fuse_speed_scales([a],[],lambda x,y:1),[])
        self.assertEqual(fuse_speed_scales([a],[b],lambda x,y:1),[a])
        self.assertEqual(fuse_speed_scales([],[b],lambda x,y:1)[0]["scale_support"],"1280")

    def test_lane(self):
        im=np.full((80,80,3),70,np.uint8)
        edit=np.zeros((80,80),np.uint8)
        edit[:,30:35]=1
        self.assertTrue(lane(im,edit)["review"])
        im[:,30:35]=180
        self.assertFalse(lane(im,edit)["review"])
