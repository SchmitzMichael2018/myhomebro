import tempfile, unittest
from pathlib import Path
from controller import *

class Pilot(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'jobs.db'; self.db=connect(self.path); self.addCleanup(self.db.close)
    def claim(self): return claim(self.db,'fixture-owner','a'*40,DIGEST)
    def test_replay_and_reopen(self):
        self.assertEqual(self.claim(),'claimed'); first=finish(self.db,[PATH]); self.assertEqual(first[0],'review')
        other=connect(self.path); self.addCleanup(other.close)
        self.assertEqual(claim(other,'fixture-owner','a'*40,DIGEST),'review'); self.assertEqual(finish(other,[PATH]),first)
    def test_actor(self):
        with self.assertRaises(ValueError): claim(self.db,'stranger','a'*40,DIGEST)
    def test_digest(self):
        with self.assertRaises(ValueError): claim(self.db,'fixture-owner','a'*40,'bad')
    def test_changed_base(self):
        self.claim()
        with self.assertRaises(ValueError): claim(self.db,'fixture-owner','b'*40,DIGEST)
    def test_allowlist(self):
        self.claim()
        with self.assertRaises(ValueError): finish(self.db,[PATH,'app.py'])
    def test_cancel(self):
        self.claim(); cancel(self.db); self.assertEqual(finish(self.db,[PATH]),('cancelled',None)); self.assertEqual(self.claim(),'cancelled')

if __name__=='__main__': unittest.main()
