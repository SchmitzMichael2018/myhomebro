import unittest, sqlite3, json, hmac, hashlib
from event_gate import admit

class Gate(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:'); self.addCleanup(self.db.close)
        self.event={'action':'labeled','repository':{'full_name':'SchmitzMichael2018/myhomebro'},'sender':{'login':'SchmitzMichael2018'},'issue':{'number':52},'label':{'name':'ai-ready'}}
    def run_gate(self, enabled=True, bad=False, base='a'*40):
        raw=json.dumps(self.event).encode(); sig='sha256='+hmac.new(b'fixture',raw,hashlib.sha256).hexdigest()
        return admit(self.db,raw,'bad' if bad else sig,b'fixture',base,'b'*64,enabled)
    def test_duplicate(self):
        self.assertEqual(self.run_gate(),'simulated-admission'); self.assertEqual(self.run_gate(),'duplicate')
    def test_disabled(self):
        with self.assertRaises(ValueError): self.run_gate(False)
    def test_signature(self):
        with self.assertRaises(ValueError): self.run_gate(bad=True)
    def test_actor(self):
        self.event['sender']['login']='stranger'
        with self.assertRaises(ValueError): self.run_gate()
    def test_scope(self):
        self.run_gate()
        with self.assertRaises(ValueError): self.run_gate(base='c'*40)
    def test_issue(self):
        self.event['issue']['number']=53
        with self.assertRaises(ValueError): self.run_gate()
