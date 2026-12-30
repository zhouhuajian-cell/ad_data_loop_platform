import unittest
from unittest.mock import patch
from guard5 import track
import numpy as np
from paired5 import paired

class Regression(unittest.TestCase):
 def test_motion(self):
  a=dict(clip='x',time=10,box=[160,80,180,100],width=220,scores=[.95,.94,.82])
  b=dict(a,time=10.5,box=[185,70,212,98],scores=[.17,.22,.19])
  self.assertEqual(track([a,b]),[(0,1)])
  for z in [dict(b,clip='y'),dict(b,time=12),dict(b,box=[90,80,115,105])]:
   self.assertEqual(track([a,z]),[])
 def test_edges(self):
  src=np.zeros((120,120,3),np.uint8)+50
  src[39:81,39:81]=130
  original={'reason':'Gate2_edge_jump_80'}
  def check(img,final=True):
   with patch('paired5.qc_check',side_effect=[(False,original),(False,original),(final,{'reason':'Gate3'})]):
    return paired(src,img,[30,30,90,90],'circle')
  self.assertEqual(check(src),'paired')
  self.assertEqual(check(src,False),'Gate3')
  extra=src.copy();extra[39:81,39:81]=170
  self.assertEqual(check(extra),'contrast_shift')
  ring=src.copy();ring[27:30,30:90]=100
  self.assertEqual(check(ring),'halo')
  with patch('paired5.qc_check',side_effect=[(False,original),(True,{'reason':'OK'})]):
   self.assertEqual(paired(src,extra,[30,30,90,90],'circle'),'new_edge')
  with patch('paired5.qc_check',return_value=(False,{'reason':'Gate1'})):
   self.assertEqual(paired(src,extra,[30,30,90,90],'circle'),'Gate1')
if __name__=='__main__':unittest.main()
