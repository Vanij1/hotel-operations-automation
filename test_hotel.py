import unittest
from hotel import minute,choose,Hotel
class Tests(unittest.TestCase):
 def test_time(self):
  self.assertEqual(minute('12:20pm'),740); self.assertEqual(minute('8:20pm'),1220)
 def test_preferences(self):
  rooms=[dict(room=f*100+i,floor=f,type=t,clean=True,occupied_by=None) for f in range(1,5) for i,t in [(1,'single'),(3,'double'),(5,'family')]]
  self.assertGreaterEqual(choose(dict(room_type='single',comment='floor 3 or higher'),rooms,set())['floor'],3)
  self.assertLessEqual(choose(dict(room_type='family',comment='nothing above the second floor'),rooms,set())['floor'],2)
  self.assertEqual(choose(dict(room_type='single',comment='need a bigger bed'),rooms,set())['type'],'double')
 def test_notice(self):
  h=Hotel.__new__(Hotel); h.notice_until={}; h.notice_repair=set(); h.repairs={}
  h.parse_notice('Rooms 201 and 301 must be empty and clean at 17:18 and stay that way for one hour.')
  self.assertEqual(h.notice_until,{'201':1098,'301':1098})
if __name__=='__main__': unittest.main()
