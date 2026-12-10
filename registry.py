"""Durable, transactional registry on a single persistent volume. No DB server."""
import os, sqlite3, time, secrets, hashlib, re, json
from contextlib import contextmanager
from pathlib import Path
MODE='live' if os.getenv('MOLLIE_API_KEY','').startswith('live_') else 'test'
PATH=os.getenv('KB_REGISTRY_PATH','')
@contextmanager
def tx():
    if not PATH: raise ValueError('Permanente registratie is nog niet aangesloten.')
    with sqlite3.connect(PATH,timeout=10,isolation_level=None) as c:
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA busy_timeout=10000')
        c.execute('BEGIN IMMEDIATE')
        try: yield c; c.commit()
        except BaseException: c.rollback(); raise

def init():
    if not PATH:return
    if not Path(PATH).parent.is_dir():raise RuntimeError('Registermap ontbreekt; configureer de permanente schijf.')
    with tx() as c:
        c.execute('CREATE TABLE IF NOT EXISTS devices (mode TEXT, owner TEXT, device TEXT, nonce TEXT, created REAL, seen REAL, PRIMARY KEY(mode,owner,device))')
        c.execute('CREATE TABLE IF NOT EXISTS gifts (mode TEXT, hash TEXT, hint TEXT, owner TEXT, email TEXT, pack TEXT, created REAL, expires REAL, redeemed REAL, revoked REAL, PRIMARY KEY(mode,hash))')
        c.execute('CREATE TABLE IF NOT EXISTS audit (mode TEXT, event TEXT, target TEXT, stamp REAL)')
        c.execute('CREATE TABLE IF NOT EXISTS customers (mode TEXT, owner TEXT, email TEXT, seen REAL, PRIMARY KEY(mode,owner))')
        c.execute('CREATE TABLE IF NOT EXISTS rooms (mode TEXT, code TEXT, snapshot TEXT, stamp REAL, PRIMARY KEY(mode,code))')
        c.execute('CREATE TABLE IF NOT EXISTS receipts (mode TEXT, ref TEXT, sent REAL, PRIMARY KEY(mode,ref))')
        c.execute('CREATE TABLE IF NOT EXISTS orders (mode TEXT, owner TEXT, ref TEXT, stamp REAL, PRIMARY KEY(mode,ref))')
        c.execute('CREATE INDEX IF NOT EXISTS order_owner ON orders(mode,owner)')
        c.execute('CREATE INDEX IF NOT EXISTS gifts_owner ON gifts(mode,owner)')

def valid_device(d):
    if not isinstance(d,str) or not re.fullmatch(r'[A-Za-z0-9_-]{32,100}',d):raise ValueError('Apparaat niet herkenbaar. Gebruik een normale browser met lokale opslag.')
    return d

def register(owner,email,device,nonce):
    valid_device(device); now=time.time()
    with tx() as c:
        old=c.execute('SELECT 1 FROM devices WHERE mode=? AND owner=? AND device=?',(MODE,owner,device)).fetchone()
        if not old and c.execute('SELECT count(*) FROM devices WHERE mode=? AND owner=?',(MODE,owner)).fetchone()[0]>=2:raise ValueError('Apparaatlimiet bereikt: maximaal twee apparaten. Neem contact op met info@de-tapkar.nl.')
        c.execute('INSERT INTO devices VALUES(?,?,?,?,?,?) ON CONFLICT(mode,owner,device) DO UPDATE SET nonce=excluded.nonce,seen=excluded.seen',(MODE,owner,device,nonce,now,now))
        c.execute('INSERT INTO customers VALUES(?,?,?,?) ON CONFLICT(mode,owner) DO UPDATE SET seen=excluded.seen',(MODE,owner,email,now))

def valid(owner,device,nonce):
    with tx() as c:
        r=c.execute('SELECT nonce FROM devices WHERE mode=? AND owner=? AND device=?',(MODE,owner,device)).fetchone()
        return bool(r and secrets.compare_digest(r['nonce'],nonce))

def logout(owner,device,nonce):
    with tx() as c:c.execute('UPDATE devices SET nonce=? WHERE mode=? AND owner=? AND device=? AND nonce=?',('',MODE,owner,device,nonce))

def devices(owner):
    with tx() as c:return [dict(r) for r in c.execute('SELECT device,created,seen FROM devices WHERE mode=? AND owner=? ORDER BY created',(MODE,owner))]

def reset(owner,device):
    with tx() as c:
        if not c.execute('DELETE FROM devices WHERE mode=? AND owner=? AND device=?',(MODE,owner,device)).rowcount:raise ValueError('Apparaat niet gevonden.')
        c.execute('INSERT INTO audit VALUES(?,?,?,?)',(MODE,'device-reset',owner,time.time()))

def codehash(code):return hashlib.sha256(code.strip().upper().encode()).hexdigest()
def issue(owner,email,pack,days=0):
    if pack not in ('Basis','Ultimate','Grote Kroegquiz'):raise ValueError('Onbekend cadeaupakket.')
    if type(days) is not int or not 0<=days<=3650:raise ValueError('Ongeldige geldigheidsduur.')
    raw=secrets.token_hex(16).upper();code='KB-'+'-'.join(raw[i:i+8] for i in range(0,32,8));now=time.time()
    with tx() as c:c.execute('INSERT INTO gifts VALUES(?,?,?,?,?,?,?,?,?,?)',(MODE,codehash(code),code[-8:],owner,email,pack,now,now+days*86400 if days else None,None,None))
    return code

def lookup(code,owner):
    with tx() as c:
        r=c.execute('SELECT * FROM gifts WHERE mode=? AND hash=? AND owner=?',(MODE,codehash(code),owner)).fetchone()
        if not r:raise ValueError('Ongeldige cadeaucode of ander e-mailadres.')
        return dict(r)

def redeem(code,owner):
    now=time.time()
    with tx() as c:
        r=c.execute('SELECT * FROM gifts WHERE mode=? AND hash=? AND owner=?',(MODE,codehash(code),owner)).fetchone()
        if not r:raise ValueError('Ongeldige cadeaucode of ander e-mailadres.')
        if r['redeemed'] is not None:raise ValueError('Deze cadeaucode is al gebruikt.')
        if r['revoked'] or (r['expires'] and r['expires']<=now):raise ValueError('Deze cadeaucode is ingetrokken of verlopen.')
        c.execute('UPDATE gifts SET redeemed=? WHERE mode=? AND hash=?',(now,MODE,r['hash']))
        return r['pack']

def grants(owner):
    with tx() as c:return [dict(r) for r in c.execute('SELECT pack,redeemed FROM gifts WHERE mode=? AND owner=? AND redeemed IS NOT NULL ORDER BY redeemed',(MODE,owner))]

def revoke_gift(h):
    with tx() as c:
        if not c.execute('UPDATE gifts SET revoked=? WHERE mode=? AND hash=? AND redeemed IS NULL AND revoked IS NULL',(time.time(),MODE,h)).rowcount:raise ValueError('Code niet gevonden of al gebruikt/ingetrokken.')

def overview():
    with tx() as c:return {'gifts':[dict(r) for r in c.execute('SELECT hash,hint,email,pack,created,expires,redeemed,revoked FROM gifts WHERE mode=? ORDER BY created DESC LIMIT 1000',(MODE,))], 'customers':[dict(r) for r in c.execute('SELECT owner,email,seen FROM customers WHERE mode=? ORDER BY seen DESC LIMIT 1000',(MODE,))], 'audit':[dict(r) for r in c.execute('SELECT event,target,stamp FROM audit WHERE mode=? ORDER BY stamp DESC LIMIT 100',(MODE,))]}


def order(owner,ref):
    with tx() as c:c.execute('INSERT OR IGNORE INTO orders VALUES(?,?,?,?)',(MODE,owner,ref,time.time()))

def order_ids(owner):
    with tx() as c:return [r['ref'] for r in c.execute('SELECT ref FROM orders WHERE mode=? AND owner=? ORDER BY stamp,ref',(MODE,owner))]


def save_room(code,state):
    with tx() as c:c.execute('INSERT INTO rooms VALUES(?,?,?,?) ON CONFLICT(mode,code) DO UPDATE SET snapshot=excluded.snapshot,stamp=excluded.stamp',(MODE,code,json.dumps(state,ensure_ascii=False,separators=(',',':')),time.time()))

def delete_room(code):
    with tx() as c:c.execute('DELETE FROM rooms WHERE mode=? AND code=?',(MODE,code))

def load_rooms():
    with tx() as c:
        c.execute('DELETE FROM rooms WHERE stamp<?',(time.time()-900,))
        return [json.loads(r['snapshot']) for r in c.execute('SELECT snapshot FROM rooms WHERE mode=?',(MODE,))]

def receipt_sent(ref):
    with tx() as c:return bool(c.execute('SELECT 1 FROM receipts WHERE mode=? AND ref=?',(MODE,ref)).fetchone())

def mark_receipt(ref):
    with tx() as c:c.execute('INSERT OR IGNORE INTO receipts VALUES(?,?,?)',(MODE,ref,time.time()))
