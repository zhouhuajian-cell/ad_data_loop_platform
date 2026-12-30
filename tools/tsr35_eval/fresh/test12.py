from gate12 import *
import unittest
class Additional(unittest.TestCase):
 def test_no_reverse(self):
  tile=np.full((48,48,3),(180,60,30),dtype='uint8')
  for k in (targets[5],targets[7],targets[1]):
   self.assertEqual(german_bike(k,k,tile,1.,(3,.9,.1,.8),1.),k)
 def test_shared(self):
  a=np.full((48,48,3),(180,60,30),dtype='uint8')
  a[:,23:26]=255
  self.assertEqual(german_bike('Other',targets[6],a,.45,(3,.6,.1,.4),1.),'Other')
 def test_unrelated_plate(self):
  rows={'s':[[[0,0,20,20],.88,None,'Warning_Child','original']]}
  v=(targets[1],.7,.6,.66,.25)
  repair(rows,[('s',0,[0,0,32,32])],[v],[v])
  self.assertEqual(rows['s'][0][3],'Warning_Child')
if __name__=='__main__':unittest.main()
