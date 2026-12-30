from direction9 import *
import unittest
class Direction(unittest.TestCase):
 def test_no_unrelated_relabel(self):
  for label in ('Other','Warning_Child',None,targets[3]):
   self.assertEqual(direction(label,1,(2,.45,.45,.6),(.7,.44,.56)),label)
 def test_visual_conflict(self):
  self.assertEqual(direction(targets[5],.99,(2,.3,.48,.55),(.0,.23,.81)),targets[4])
  self.assertEqual(direction(targets[4],.99,(2,.3,.48,.55),(.60,.33,.72)),targets[5])
  self.assertEqual(direction(targets[5],.99,(2,.3,.48,.55),(.1,.56,.1)),targets[5])
 def test_weak_ambiguous(self):
  for g in range(4):
   self.assertEqual(paired('Other',1,None,(g,.3,.3,.04),(.6,.5,.4)),'Other')
   self.assertEqual(paired('Other',.25,None,(g,.6,.1,.6),(.0,.1,.6)),'Other')
 def test_negative(self):
  self.assertEqual(paired('Other',1,None,(0,.6,.1,.55),(.0,.0,.15)),'Other')
 def test_gray(self):
  self.assertEqual(paired('Other',1,None,(0,.15,.52,.37),(.0,.1,.0)),targets[1])
 def test_near_duplicate(self):
  rows=[[[1,1,41,41],.9,None,targets[4],'zone6'],[[8,12,32,35],.8,None,'Other','original']]
  second_pass(rows,[(1,targets[5])])
  resolve(rows)
  self.assertIsNone(rows[1][3])
if __name__=='__main__':unittest.main()
