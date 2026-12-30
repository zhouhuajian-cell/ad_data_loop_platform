import unittest
from gate10 import *
class Regression(unittest.TestCase):
 def test_signals(self):
  for idx,q,p,v in [(5,.29,(2,.13,.6,.55),(.31,.16,.68)),(1,.9,(0,.06,.51,.32),(.0,.16,.02)),(6,.95,(3,.47,.22,.45),(.01,.02,.48))]:
   s=(targets[idx],.51,.22,.7,.2)
   self.assertEqual(recovery('Other',q,p,v,s),targets[idx])
   self.assertEqual(recovery(targets[idx^1],q,p,v,s),targets[idx^1])
   self.assertEqual(recovery('Other',.1,p,v,s),'Other')
   self.assertEqual(recovery('Other',q,p,v,(targets[idx^1],*s[1:])),'Other')
 def test_ambiguous(self):
  s=(targets[5],.56,.34,.76,.07)
  self.assertIsNone(recovery(None,.31,(2,.08,.56,.49),(.0,.12,.70),s))
  self.assertIsNone(recovery(None,.31,(2,.08,.56,.49),(.42,.12,.70),None))
  self.assertIsNone(recovery(None,.31,(2,.08,.56,.1),(.42,.12,.70),s))
 def test_warning(self):
  s=(targets[6],.52,.19,.6,.08)
  self.assertEqual(recovery('Other',.98,(3,.50,.25,.49),(.02,.1,0),s),'Other')
  self.assertEqual(recovery('Other',.98,(3,.50,.25,.49),(.61,.1,.7),s),'Other')
if __name__=='__main__':unittest.main()
