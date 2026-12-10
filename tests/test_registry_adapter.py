"""Offline regression for SQL parameter conversion, private schema and startup failure.
Not a substitute for test_supabase.py on PostgreSQL."""
import sys, os, re, types
from pathlib import Path
from contextlib import contextmanager
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['KB_DATABASE_URL']='postgresql://test:secret@localhost:5432/postgres'
import registry as r
class DriverError(Exception):pass
class Conn:
    closed=False;broken=False
    def __init__(self):self.commands=[];self.commits=0;self.rollbacks=0
    def execute(self,sql,params=()):self.commands.append((sql,params));return self
    @contextmanager
    def transaction(self):
        try:yield;self.commits+=1
        except BaseException:self.rollbacks+=1;raise
c=Conn();connects=[]
def connect(url,**opts):connects.append(opts);return c
sys.modules['psycopg']=types.SimpleNamespace(connect=connect,Error=DriverError)
sys.modules['psycopg.rows']=types.SimpleNamespace(dict_row=object())
r.init();assert r.BACKEND=='supabase' and r.PATH=='supabase' and c.commits==1
assert connects[0]['sslmode']=='require' and connects[0]['prepare_threshold'] is None
assert any('pg_advisory_xact_lock' in x[0] for x in c.commands)
for table in ['devices','gifts','audit','customers','rooms','receipts','orders']:
    assert any('CREATE TABLE IF NOT EXISTS kroegbaas_private.'+table in x[0] for x in c.commands)
    assert any('ALTER TABLE kroegbaas_private.'+table+' ENABLE ROW LEVEL SECURITY'==x[0] for x in c.commands)
    assert any('REVOKE ALL ON TABLE kroegbaas_private.'+table+' FROM PUBLIC, anon, authenticated, service_role'==x[0] for x in c.commands)
assert not any(x[0].strip().upper() in ('BEGIN','COMMIT') for x in c.commands)
r.order('owner','ref');assert any(x[0]=='INSERT INTO orders VALUES(%s,%s,%s,%s) ON CONFLICT(mode,ref) DO NOTHING' and x[1][1:3]==('owner','ref') for x in c.commands)
try:
    with r.tx():raise ValueError('rollback')
except ValueError:pass
assert c.rollbacks==1 and len(connects)==1
c.broken=True
sys.modules['psycopg'].connect=lambda *a,**k:(_ for _ in ()).throw(DriverError('secret'))
try:r.init();raise AssertionError('must fail closed')
except RuntimeError as e:assert 'secret' not in str(e) and 'initialisatie' in str(e)
print('PASS: PostgreSQL adapter, private schema DDL, RLS/grants, parameters, reused connection, lock, rollback, sanitized failed startup (mock driver)')
