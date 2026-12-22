import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import perception_prompt as pp
import perception_trt as trt
from perception_server import Engine


class PromptTests(unittest.TestCase):
    def test_region(self):
        self.assertEqual(pp.source_box([.1,.2,.4,.5],(200,100)),[20,20,100,70])
        for region in ([.5,.5,1,1], [0,0,.01,.1], [float("nan"),0,.4,.5], [True,0,.4,.5]):
            with self.assertRaises(ValueError):
                pp.source_box(region,(200,100))
        with self.assertRaises(ValueError):
            pp.check_box([0,0,40,float("inf")],(40,40))

    def test_mask_support(self):
        mask = np.zeros((100,100), bool)
        mask[20:40,10:50] = True
        box = [10,20,50,40]
        self.assertEqual(pp.mask_geometry(mask,box,.9)["box"],box)
        self.assertIsNone(pp.mask_geometry(mask,box,.4))
        self.assertIsNone(pp.mask_geometry(mask,[25,25,90,90],.95))

    @patch.dict(os.environ,PERCEPTION_LAB_MODELS="")
    def test_closed(self):
        with self.assertRaises(RuntimeError):
            pp.infer(Engine(),"visual_prompt",{},[])

    @patch.dict(os.environ,PERCEPTION_LAB_MODELS="private")
    def test_contract(self):
        frame = np.zeros((32,32,3),np.uint8)
        for op,imgs in [("segment_prompt",[frame,frame]),("visual_prompt",[frame]),
                        ("visual_prompt",[frame,frame.astype(float)])]:
            with self.assertRaises(ValueError):
                pp.infer(Engine(),op,{},imgs)

    @patch("perception_prompt.request")
    def test_supplement_only_unresolved(self,request):
        im = Image.new("RGB",(64,64))
        m = SimpleNamespace(cfg=dict(confidence=.35,project="one"),visual_prompt=(im,[0,0,50,50]))
        engine = SimpleNamespace(matcher=m,stats=Engine().counts)
        request.return_value = {},[np.array([[0,0,40,40,.3,0]])]
        rows = [[dict(box=[1,1,4,4])],[],[]]
        pp.supplement(engine,[im]*3,rows,[True,True,False])
        self.assertEqual(len(request.call_args[0][1]),2)
        self.assertEqual(rows[1:], [[],[]])
        self.assertEqual(engine.stats["yoloe_frames"],1)

    @patch.dict(os.environ,PERCEPTION_TRT_DIR="private")
    @patch("perception_trt.load_plan",side_effect=ImportError())
    def test_trt_mismatch_or_unavailable(self,load):
        engine = Engine()
        a = np.zeros((90,160,3),np.uint8)
        for weight,imgs,opts in [("other",[a],trt.OPTIONS),(trt.OBJECT_MODEL,[a,a],trt.OPTIONS),
                (trt.OBJECT_MODEL,[a[:80]],trt.OPTIONS),(trt.OBJECT_MODEL,[a],dict(trt.OPTIONS,conf=.5))]:
            self.assertIsNone(trt.predict_if_ready(engine,weight,imgs,opts))
        load.assert_not_called()
        for _ in range(2):
            self.assertIsNone(trt.predict_if_ready(engine,trt.OBJECT_MODEL,[a],trt.OPTIONS))
        load.assert_called_once()
        self.assertEqual(engine.counts["trt_disabled"],1)

class GuardTests(unittest.TestCase):
    @patch("subprocess.check_output")
    def test_gpu_busy(self, run):
        from eval_prompt_holdout import gpu_idle
        run.return_value = "2365\n"
        with self.assertRaises(RuntimeError):
            gpu_idle()
        run.side_effect = ["","8, 150"]
        with self.assertRaises(RuntimeError):
            gpu_idle()
        run.side_effect = ["","1, 100",str(os.getpid()),str(os.getpid())+"\n"+str(os.getpid()+1)]
        gpu_idle()
        gpu_idle(active=True)
        with self.assertRaises(RuntimeError):
            gpu_idle(active=True)

    @patch.dict(os.environ,PERCEPTION_TRT_DIR="private")
    @patch("perception_trt.load_plan")
    def test_plan_output_checked(self, load):
        engine = Engine()
        model = load.return_value
        model.names = {0:"person"}
        boxes = model.predict.return_value.__getitem__.return_value.boxes
        model.predict.return_value.__len__.return_value = 1
        result = boxes.data.float.return_value.cpu.return_value.numpy
        result.return_value = np.empty((0,6))
        image = np.zeros((90,160,3),np.uint8)
        args = engine,trt.OBJECT_MODEL,[image],trt.OPTIONS
        self.assertIsNotNone(trt.predict_if_ready(*args))
        result.return_value = np.array([[1,2,3,4,float("nan"),2]])
        self.assertIsNone(trt.predict_if_ready(*args))
        self.assertEqual(engine.counts["trt_frames"],1)
        self.assertEqual(engine.counts["trt_disabled"],1)
