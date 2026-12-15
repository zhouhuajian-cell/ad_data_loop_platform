import unittest
import os
import tempfile
import cv2
import numpy as np
from tsr_shape_guard import (triangle_orientation, source_triangle_orientation,
                             asset_triangle_orientation, footprint_guard, asset_geometry)
from pipeline6 import _guess_asset_shape, shape_ok, run_pipeline6

class ShapeGuardTests(unittest.TestCase):
    def test_sloping_plate_and_blank_background(self):
        from tsr_shape_guard import fit_face
        image=np.zeros((180,180,3),np.uint8)
        asset=np.full((120,100,4),255,np.uint8)
        box=[35,29,137,151]
        self.assertIsNone(fit_face(image,box,asset,'rect'))
        cv2.fillConvexPoly(image,np.array([[30,35],[130,25],[142,145],[42,155]]),(255,70,20))
        target,warped=fit_face(image,box,asset,'rect')
        x,y,r,b=target
        mask=warped[:,:,3]>127
        self.assertGreater(mask[:,15].argmax(),mask[:,-15].argmax()+3)
        self.assertGreater(mask[image[y:b,x:r,0]>0].mean(),.97)

    def test_inner_triangle_is_not_the_sign_outline(self):
        from tsr_shape_guard import fit_face
        bg=np.zeros((140,140,3),np.uint8)
        cv2.rectangle(bg,(20,20),(120,120),(180,50,10),-1)
        corners=np.array([[70,25],[24,115],[116,115]])
        cv2.fillConvexPoly(bg,corners,(240,240,240))
        asset=np.zeros((140,140,4),np.uint8)
        cv2.fillConvexPoly(asset,corners,(0,0,240,255))
        self.assertIsNone(fit_face(bg,[20,20,120,120],asset,'triangle'))

    def test_backdrop_is_unchanged_outside_circle(self):
        from tsr_sign_render import render_sign
        image=np.full((160,160,3),(25,32,60),np.uint8)
        cv2.circle(image,(80,80),50,(180,50,15),-1)
        asset=np.zeros((120,120,4),np.uint8)
        cv2.circle(asset,(60,60),57,(20,20,200,255),-1)
        out,info=render_sign(image,[30,30,131,131],asset,'circle')
        self.assertTrue(info['ok'],info)
        y,x=np.indices(image.shape[:2])
        outside=(x-80)**2+(y-80)**2>56**2
        np.testing.assert_array_equal(out[outside],image[outside])

    def test_neighbor_clipping_only_outside_original(self):
        from tsr_shape_guard import protect_neighbors
        changed=np.ones((50,50),bool)
        rendered=[0,0,50,50]
        source=[1,1,49,49]
        safe=protect_neighbors(changed,rendered,source,[[0,49,50,70]])
        self.assertFalse(safe[49].any())
        self.assertTrue(safe[1:49,1:49].all())
        self.assertIsNone(protect_neighbors(changed,rendered,source,[[0,48,50,70]]))

    def test_polygon_faces_have_opaque_coverage(self):
        from tsr_shape_guard import fit_face
        for n,shape in [(4,'diamond'),(6,'hexagon'),(8,'octagon')]:
            angles=np.arange(n)*np.pi*2/n
            asset=np.zeros((121,121,4),np.uint8)
            vertices=np.int32(60+60*np.column_stack((np.cos(angles),np.sin(angles))))
            cv2.fillConvexPoly(asset,vertices,(20,20,210,255))
            bg=np.pad(asset[:,:,:3],((20,20),(20,20),(0,0)))
            x,y,w,h=cv2.boundingRect(asset[:,:,3])
            result=fit_face(bg,[20+x,20+y,20+x+w,20+y+h],asset,shape,with_mask=True)
            self.assertIsNotNone(result,shape)
            box,warped,inside=result
            self.assertTrue((warped[inside,3]==255).all())
            left,top,right,bottom=box
            self.assertTrue((warped[bg[top:bottom,left:right,2]>150,3]==255).all())

    def test_adjacent_sign_is_not_repainted(self):
        from tsr_sign_render import render_sign
        image=np.full((200,160,3),30,np.uint8)
        cv2.circle(image,(80,60),45,(185,64,34),-1)
        cv2.rectangle(image,(38,106),(122,180),(30,40,180),-1)
        asset=np.zeros((101,101,4),np.uint8)
        cv2.circle(asset,(50,50),49,(20,25,180,255),-1)
        out,info=render_sign(image,[35,15,126,106],asset,'circle',
                             neighbors=[[38,106,123,181]])
        self.assertTrue(info['ok'],info)
        np.testing.assert_array_equal(out[106:],image[106:])
        self.assertGreater(int(out[60,80,2]),int(image[60,80,2]))

    def test_gray_back_does_not_gain_warning_symbol(self):
        from tsr_shape_guard import segment_face
        image=np.full((140,140,3),50,np.uint8)
        mask=np.zeros((100,100),np.uint8)
        cv2.fillConvexPoly(mask,np.array([[50,0],[0,99],[99,99]]),1)
        image[20:120,20:120][mask>0]=120
        texture=np.full((100,100,4),255,np.uint8)
        self.assertIsNone(segment_face(image,[20,20,120,120],'triangle',mask,texture))

    def test_asset_outlines_are_distinct(self):
        shapes = {
            'triangle': [(50,5),(5,95),(95,95)],
            'square': [(10,10),(90,10),(90,90),(10,90)],
            'rect': [(25,5),(75,5),(75,95),(25,95)],
            'diamond': [(50,5),(95,50),(50,95),(5,50)],
        }
        for expected, vertices in shapes.items():
            asset=np.zeros((100,100,4),np.uint8)
            cv2.fillPoly(asset,[np.array(vertices)],(255,255,255,255))
            self.assertEqual(_guess_asset_shape(asset), expected)
        asset=np.zeros((100,100,4),np.uint8)
        cv2.circle(asset,(50,50),45,(255,255,255,255),-1)
        self.assertEqual(_guess_asset_shape(asset),'circle')
        self.assertFalse(shape_ok('rect','square')[0])
        self.assertFalse(shape_ok('','circle')[0])

    def test_triangle_orientation_uses_silhouette(self):
        up=np.zeros((100,100),np.uint8);down=up.copy()
        cv2.fillConvexPoly(up,np.array([[50,5],[5,95],[95,95]]),255)
        cv2.fillConvexPoly(down,np.array([[5,5],[95,5],[50,95]]),255)
        self.assertEqual(triangle_orientation(up),'up')
        self.assertEqual(triangle_orientation(down),'down')
        asset=np.zeros((100,100,4),np.uint8);asset[:,:,3]=up
        self.assertEqual(asset_triangle_orientation(asset),'up')
        image=np.zeros((100,100,3),np.uint8)
        cv2.polylines(image,[np.array([[5,5],[95,5],[50,95]])],True,(0,0,255),5)
        self.assertEqual(source_triangle_orientation(image,[0,0,100,100]),'down')

    def test_refinement_must_cover_and_stay_close(self):
        self.assertIsNone(footprint_guard([10,10,110,110],[9,9,111,111],'circle'))
        self.assertEqual(footprint_guard([10,10,110,110],[16,10,116,110],'circle'),'refined_bbox_undercoverage')
        self.assertEqual(footprint_guard([10,10,110,110],[0,0,140,140],'circle'),'refined_bbox_overgrowth')
        self.assertEqual(footprint_guard([10,10,84,110],[10,10,84,110],'circle'),'source_circle_aspect_ambiguous')
        self.assertIsNone(footprint_guard([10,10,84,110],[10,10,84,110],'rect'))

    def test_rejects_asset_with_second_plate(self):
        image=np.zeros((100,100,4),np.uint8)
        cv2.fillPoly(image,[np.array([[50,5],[10,60],[90,60]])],(255,255,255,255))
        cv2.rectangle(image,(25,75),(75,90),(255,255,255,255),-1)
        with tempfile.TemporaryDirectory() as tmp:
            path=os.path.join(tmp,'two_signs.png')
            self.assertTrue(cv2.imwrite(path,image))
            self.assertEqual(asset_geometry(path),('',None))

    def test_direct_renderer_rejects_inverted_triangle(self):
        image=np.zeros((100,100,3),np.uint8)
        cv2.polylines(image,[np.array([[5,5],[95,5],[50,95]])],True,(0,0,255),5)
        asset=np.zeros((100,100,4),np.uint8)
        cv2.fillPoly(asset,[np.array([[50,5],[5,95],[95,95]])],(255,255,255,255))
        result,info=run_pipeline6(image,[0,0,100,100],asset,'triangle')
        self.assertFalse(info['ok'])
        self.assertEqual(info['reason'],'triangle_orientation_mismatch')
        np.testing.assert_array_equal(image,result)

if __name__ == '__main__': unittest.main()
