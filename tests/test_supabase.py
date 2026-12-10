"""Opt-in actual PostgreSQL test. Use a separate Supabase TEST project only.
Set KB_TEST_SUPABASE_URL privately, never in source control. Creates test records
with unique identifiers and deletes them after the run. No Mollie/Resend calls.
"""
import os, sys, secrets, concurrent.futures
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
url=os.getenv('KB_TEST_SUPABASE_URL','')
if not url:
    print('SKIP: KB_TEST_SUPABASE_URL not configured (separate test project required).');sys.exit(0)
os.environ['KB_DATABASE_URL']=url
os.environ['MOLLIE_API_KEY']='test_registry_only'
import registry as r
r.init()
owner='test-'+secrets.token_hex(16);email=owner+'@example.test';devs=[secrets.token_urlsafe(36) for _ in range(3)]
code=None;ref='test-'+secrets.token_hex(16)
def attempt_register(d):
    try:r.register(owner,email,d,'nonce');return True
    except ValueError:return False
def attempt_redeem(code):
    try:return r.redeem(code,owner)
    except ValueError:return None
try:
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        assert sum(pool.map(attempt_register,devs))==2
    devices=r.devices(owner);assert len(devices)==2
    d=devices[0]['device'];r.logout(owner,d,'nonce');assert not r.valid(owner,d,'nonce');assert len(r.devices(owner))==2
    code=r.issue(owner,email,'Basis')
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(str(x) for x in pool.map(attempt_redeem,[code,code]))==['Basis','None']
    r.order(owner,ref);r.order(owner,ref);assert r.order_ids(owner)==[ref]
    r.mark_receipt(ref);assert r.receipt_sent(ref)
    # Reconnect to prove records are not held only in the Python process.
    with r._LOCK:r._CONN.close();r._CONN=None
    r.init();assert len(r.devices(owner))==2 and len(r.grants(owner))==1 and r.receipt_sent(ref)
    print('PASS: Supabase schema, two-device limit, no slot on logout, one-use gift, order/receipt idempotency, reconnect persistence')
finally:
    with r.tx() as c:
        for table in ('devices','gifts','customers','orders'):
            c.execute('DELETE FROM '+table+' WHERE mode=? AND owner=?',(r.MODE,owner))
        c.execute('DELETE FROM receipts WHERE mode=? AND ref=?',(r.MODE,ref))
