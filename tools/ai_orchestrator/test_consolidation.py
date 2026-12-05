import gc, hashlib, hmac, io, json, sqlite3, unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import webhook_simulation as w
import review_simulation as r
import handoff_simulation as h
import signal_fixture as s

SECRET=b'fictional-fixture-only'
DELIVERY='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
RAW=json.dumps({'repository':{'id':w.REPO_ID},'sender':{'id':w.SENDER_ID},'issue':{'number':52},'label':{'name':w.LABEL},'action':'labeled'}).encode()
SIG='sha256='+hmac.new(SECRET,RAW,hashlib.sha256).hexdigest()
TABLES=('sim_jobs','sim_deliveries','sim_handoff','review_sim','review_sim_events','review_sim_completions')
class Fault(sqlite3.Connection):
    fault=None
    def hit(self, name):
        if self.fault==name:
            self.fault=None
            if name=='begin_sql': raise sqlite3.OperationalError('synthetic after BEGIN')
            raise KeyboardInterrupt(name)
    def execute(self,sql,*args):
        if sql=='BEGIN IMMEDIATE': self.hit('before_begin')
        if sql=='COMMIT': self.hit('before_commit')
        result=super().execute(sql,*args)
        if sql=='BEGIN IMMEDIATE':
            self.hit('begin_sql'); self.hit('after_begin')
        if sql=='COMMIT': self.hit('after_commit')
        if sql.startswith('CREATE TABLE'): self.hit('schema')
        return result
    def commit(self):
        self.hit('before_commit'); result=super().commit(); self.hit('after_commit'); return result

def admit(db): return w.receive(db,RAW,SIG,'issues',DELIVERY,SECRET,True)
def request(path, raw=RAW, signature=SIG, event='issues', delivery=DELIVERY):
    env={'PATH_INFO':'/simulation/github','REQUEST_METHOD':'POST','CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(raw)),'wsgi.input':io.BytesIO(raw),'HTTP_X_HUB_SIGNATURE_256':signature,'HTTP_X_GITHUB_EVENT':event,'HTTP_X_GITHUB_DELIVERY':delivery}
    status=[]; body=w.application(path,SECRET,True)(env,lambda x,y:status.append(x))
    return int(status[0].split()[0]),json.loads(b''.join(body))['code']
def snapshot(db):return tuple(db.execute('SELECT * FROM '+table).fetchall() for table in TABLES)
class Combined(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory(); self.addCleanup(temp.cleanup); self.root=Path(temp.name)
    def fresh(self, name):
        path=self.root/name
        h.open_store(path).close()
        return path
    def fault_db(self,path):
        return sqlite3.connect(path,isolation_level=None,autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL,factory=Fault)
    def run_fault(self,path,operation,mode,*,receiver=False):
        with closing(h.open_store(path)) as db: before=snapshot(db)
        with closing(self.fault_db(path)) as db:
            db.fault=mode
            if mode=='begin_sql' and receiver: self.assertEqual(operation(db),(503,'retry'))
            else:
                with self.assertRaises(sqlite3.OperationalError if mode=='begin_sql' else KeyboardInterrupt): operation(db)
            self.assertFalse(db.in_transaction)
        with closing(h.open_store(path)) as db:
            if mode!='after_commit': self.assertEqual(snapshot(db),before)
            else: self.assertNotEqual(snapshot(db),before)
            result=operation(db)
            self.assertFalse(db.in_transaction)
            after=snapshot(db)
            if mode=='after_commit': self.assertNotEqual(after,before)
            return result,after
    def test_lifecycle_all_faults_in_one_candidate(self):
        # Each mode uses a fresh database, then flows through all stages with explicit retry/replay.
        for mode in ('before_begin','after_begin','begin_sql','before_commit','after_commit'):
            with self.subTest(mode=mode):
                path=self.fresh(mode)
                result,_=self.run_fault(path,admit,mode,receiver=True)
                self.assertEqual(result,(200,'duplicate' if mode=='after_commit' else 'queued'))
                with closing(h.open_store(path)) as db:
                    self.assertEqual(admit(db),(200,'duplicate')); w.process(db)
                result,_=self.run_fault(path,h.handoff,mode)
                self.assertEqual(result.created,mode!='after_commit')
                old=h.INITIAL_REVISION; new='2'*40
                result,_=self.run_fault(path,lambda db:r.review(db,'fix1',old,'correct'),mode)
                self.assertEqual(result.replay,mode=='after_commit')
                result,_=self.run_fault(path,lambda db:r.corrected(db,'fix1',old,new),mode)
                self.assertEqual(result.replay,mode=='after_commit')
                result,_=self.run_fault(path,lambda db:r.review(db,'pass1',new,'pass'),mode)
                self.assertEqual(result.replay,mode=='after_commit')
                with closing(h.open_store(path)) as db:
                    self.assertFalse(h.handoff(db).created)
                    self.assertEqual(r.status(db),('review_complete',new,1))
                    self.assertEqual(tuple(map(len,snapshot(db))),(1,1,1,1,2,1))
                    self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(),('ok',))
    def test_caller_owned_transaction_preserved(self):
        path=self.fresh('caller')
        with closing(h.open_store(path)) as db:
            db.execute('CREATE TABLE sentinel(v)'); db.execute('BEGIN'); db.execute('INSERT INTO sentinel VALUES(1)')
            self.assertEqual(admit(db),(503,'transaction_context'))
            for op in (h.handoff,lambda db:r.start(db,h.INITIAL_REVISION),lambda db:r.review(db,'x',h.INITIAL_REVISION,'pass'),lambda db:r.corrected(db,'x',h.INITIAL_REVISION,'2'*40),r.cancel):
                with self.assertRaises(ValueError): op(db)
                self.assertTrue(db.in_transaction)
                self.assertEqual(db.execute('SELECT * FROM sentinel').fetchall(),[(1,)])
            db.rollback(); self.assertEqual(db.execute('SELECT * FROM sentinel').fetchall(),[])
    def test_preauth_never_opens_store(self):
        path=self.root/'no-db'
        with patch.object(w,'open_store',side_effect=AssertionError('storage touched')):
            self.assertEqual(request(path,signature='bad'),(401,'signature'))
            raw=b'{'; sig='sha256='+hmac.new(SECRET,raw,hashlib.sha256).hexdigest()
            self.assertEqual(request(path,raw,sig),(400,'payload'))
        self.assertFalse(path.exists())
        self.assertEqual(request(path),(200,'queued'))
        self.assertEqual(request(path,delivery=DELIVERY.upper()),(200,'duplicate'))
        with closing(w.open_store(path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM sim_deliveries').fetchone(),(1,))
    def test_schema_failure_all_stores(self):
        # Use real local connections; verify close on failure, then clean reopen.
        for label, opener, setup in [('receiver',w.open_store,None),('review',r.open_store,None),('bridge',h.open_store,r.open_store)]:
            with self.subTest(label=label):
                path=self.root/label
                if setup: setup(path).close()
                db=self.fault_db(path); db.fault='schema'
                if label=='bridge':
                    with patch.object(r,'open_store') as review_open,patch.object(w,'open_store',return_value=db):
                        with self.assertRaises(KeyboardInterrupt):opener(path)
                else:
                    with patch.object(sqlite3,'connect',return_value=db):
                        with self.assertRaises(KeyboardInterrupt):opener(path)
                with self.assertRaises(sqlite3.ProgrammingError):db.execute('SELECT 1')
                opener(path).close()
    def test_signal_recovery(self):
        body='synthetic'; grant=s.Grant('a'*32,1,hashlib.sha256(body.encode()).hexdigest(),10,10,20,'b'*40); signal=s.Signal(s.REPO_ID,s.ISSUE_NUMBER,1,body,10,10)
        for mode in ('before_begin','after_begin','begin_sql','before_commit','after_commit'):
            with self.subTest(mode=mode):
                path=self.root/('sig-'+mode); s.open_store(path).close()
                with closing(self.fault_db(path)) as db:
                    db.fault=mode
                    with self.assertRaises(sqlite3.OperationalError if mode=='begin_sql' else KeyboardInterrupt):s.claim(db,grant,signal,11,enabled=True)
                    self.assertFalse(db.in_transaction)
                with closing(s.open_store(path)) as db:
                    self.assertEqual(s.claim(db,grant,signal,11,enabled=True),mode!='after_commit')
                    self.assertFalse(s.claim(db,grant,signal,11,enabled=True))
                    self.assertEqual(db.execute('SELECT count(*) FROM fixture_signal_claims').fetchone(),(1,))
    def test_real_commit_busy_at_each_stage(self):
        path=self.fresh('busy')
        old=h.INITIAL_REVISION; new='2'*40
        for label,op in [('admission',admit),('handoff',h.handoff),('verdict',lambda db:r.review(db,'fix1',old,'correct')),('completion',lambda db:r.corrected(db,'fix1',old,new)),('pass',lambda db:r.review(db,'pass1',new,'pass'))]:
            with self.subTest(stage=label):
                with closing(h.open_store(path)) as reader,closing(h.open_store(path)) as writer:
                    self.assertEqual(writer.execute('PRAGMA journal_mode').fetchone(),('delete',)); writer.execute('PRAGMA busy_timeout=0')
                    before=snapshot(writer); reader.execute('BEGIN'); self.assertEqual(snapshot(reader),before)
                    trace=[]; writer.set_trace_callback(trace.append)
                    if label=='admission':self.assertEqual(op(writer),(503,'retry'))
                    else:
                        with self.assertRaises(sqlite3.OperationalError) as err:op(writer)
                        self.assertEqual(err.exception.sqlite_errorcode,sqlite3.SQLITE_BUSY)
                    self.assertIn('COMMIT',trace); self.assertIn('ROLLBACK',trace);self.assertFalse(writer.in_transaction)
                    self.assertEqual(snapshot(writer),before);reader.rollback()
                with closing(h.open_store(path)) as db:
                    op(db)
                    if label=='admission':w.process(db)
        with closing(h.open_store(path)) as db:
            self.assertEqual(tuple(map(len,snapshot(db))),(1,1,1,1,2,1)); self.assertEqual(r.status(db),('review_complete',new,1))

if __name__=='__main__':unittest.main(verbosity=2)
