import hashlib,hmac,json,tempfile,unittest
from pathlib import Path
from pipeline import *

class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"pilot.db"
        self.db=open_store(self.path); self.addCleanup(self.db.close)
        self.raw=json.dumps({"action":"labeled","repository":{"full_name":"SchmitzMichael2018/myhomebro"},"sender":{"login":"SchmitzMichael2018"},"issue":{"number":52},"label":{"name":"ai-ready"}}).encode()
        self.sig="sha256="+hmac.new(b"fixture",self.raw,hashlib.sha256).hexdigest()
    def receive(self,db=None,enabled=True,base="a"*40):
        return receive(db or self.db,self.raw,self.sig,b"fixture",base,DIGEST,enabled)
    def test_restart_and_replay(self):
        self.assertEqual(self.receive(),"queued")
        other=open_store(self.path); self.addCleanup(other.close)
        self.assertEqual(self.receive(other),"queued")
        first=process(other); self.assertEqual(first[0],"review")
        self.assertEqual(process(self.db),first)
        self.assertEqual(self.receive(),"review")
    def test_cancel(self):
        self.receive(); self.assertEqual(cancel(self.db),("cancelled",None))
        self.assertEqual(process(self.db),("cancelled",None))
    def test_disabled(self):
        with self.assertRaises(ValueError): self.receive(enabled=False)
        self.assertIsNone(status(self.db))
    def test_scope_change(self):
        self.receive()
        with self.assertRaises(ValueError): self.receive(base="b"*40)
        self.assertEqual(status(self.db),("queued",None))
