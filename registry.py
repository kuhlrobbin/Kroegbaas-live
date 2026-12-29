"""Transactional registry: Supabase PostgreSQL in production, SQLite for local tests.
All access is server-side; never expose database credentials to the browser.
"""
import os, sqlite3, time, secrets, hashlib, re, json, threading
from contextlib import contextmanager, closing
from pathlib import Path
MODE='live' if os.getenv('MOLLIE_API_KEY','').startswith('live_') else 'test'
DB_URL=os.getenv('KB_DATABASE_URL','').strip()
SQLITE_PATH=os.getenv('KB_REGISTRY_PATH','').strip()
PATH='supabase' if DB_URL else SQLITE_PATH  # compatibility flag, never contains credentials
BACKEND='supabase' if DB_URL else ('sqlite' if SQLITE_PATH else 'none')
_LOCK=threading.RLock()
_CONN=None

class RegistryUnavailable(RuntimeError):
    pass

class PgCursor:
    def __init__(self,conn):self.conn=conn
    def execute(self,sql,params=()):
        # All SQL is internal and parameterized; no user-controlled SQL strings.
        return self.conn.execute(sql.replace('?', '%s'),params) if params else self.conn.execute(sql)

@contextmanager
def tx():
    global _CONN
    if not PATH: raise ValueError('Permanente registratie is nog niet aangesloten.')
    if DB_URL:
        import psycopg
        from psycopg.rows import dict_row
        # One reused connection per single Render process. A transaction-level
        # advisory lock makes check+write atomic across concurrent connections.
        # No retry of a possibly committed write on network failure.
        with _LOCK:
            try:
                if _CONN is None or _CONN.closed or _CONN.broken:
                    _CONN=psycopg.connect(DB_URL,autocommit=True,row_factory=dict_row,
                        connect_timeout=5,sslmode='require',prepare_threshold=None)
                with _CONN.transaction():
                    _CONN.execute("SET LOCAL statement_timeout = '8000ms'")
                    _CONN.execute("SET LOCAL lock_timeout = '5000ms'")
                    _CONN.execute('SET LOCAL search_path TO pg_catalog, kroegbaas_private')
                    _CONN.execute('SELECT pg_advisory_xact_lock(196823048, 182)')
                    yield PgCursor(_CONN)
            except psycopg.Error:
                raise RegistryUnavailable('Supabase-register tijdelijk niet beschikbaar.') from None
        return
    with closing(sqlite3.connect(SQLITE_PATH,timeout=10,isolation_level=None)) as c:
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA busy_timeout=10000')
        c.execute('BEGIN IMMEDIATE')
        try: yield c; c.commit()
        except BaseException: c.rollback(); raise

def init():
    if not PATH:return
    if DB_URL:
        try:
            with tx() as c:
                # BEGIN and COMMIT are managed by psycopg. The same SQL can be
                # executed manually in the dashboard if desired.
                sql=(Path(__file__).parent/'SUPABASE.sql').read_text()
                for stmt in sql.split(';'):
                    stmt=stmt.strip()
                    if stmt.startswith('--'):
                        stmt='\n'.join(line for line in stmt.splitlines() if not line.startswith('--')).strip()
                    if stmt and stmt.upper() not in ('BEGIN','COMMIT'):c.execute(stmt)
        except Exception:
            raise RuntimeError('Supabase initialisatie mislukt. Controleer KB_DATABASE_URL, wachtwoord, session pooler en databasebereikbaarheid in Render.') from None
        return
    if not Path(SQLITE_PATH).parent.is_dir():raise RuntimeError('Registermap ontbreekt; configureer de permanente schijf.')
    with tx() as c:
        c.execute('CREATE TABLE IF NOT EXISTS play_purchases (mode TEXT NOT NULL, hash TEXT NOT NULL, owner TEXT NOT NULL, sku TEXT NOT NULL, token TEXT NOT NULL, stamp DOUBLE PRECISION NOT NULL, PRIMARY KEY(mode,hash))')
        c.execute('CREATE INDEX IF NOT EXISTS play_purchases_owner ON play_purchases(mode,owner)')
        c.execute('CREATE TABLE IF NOT EXISTS devices (mode TEXT, owner TEXT, device TEXT, nonce TEXT, created REAL, seen REAL, PRIMARY KEY(mode,owner,device))')
        c.execute('CREATE TABLE IF NOT EXISTS social_identities (mode TEXT NOT NULL, provider TEXT NOT NULL, identity TEXT NOT NULL, email TEXT NOT NULL, created DOUBLE PRECISION NOT NULL, PRIMARY KEY(mode,provider,identity))')
        c.execute('CREATE TABLE IF NOT EXISTS gifts (mode TEXT, hash TEXT, hint TEXT, owner TEXT, email TEXT, pack TEXT, created REAL, expires REAL, redeemed REAL, revoked REAL, PRIMARY KEY(mode,hash))')
        c.execute('CREATE TABLE IF NOT EXISTS audit (mode TEXT, event TEXT, target TEXT, stamp REAL)')
        c.execute('CREATE TABLE IF NOT EXISTS customers (mode TEXT, owner TEXT, email TEXT, seen REAL, PRIMARY KEY(mode,owner))')
        c.execute('CREATE TABLE IF NOT EXISTS admin_grants (mode TEXT NOT NULL, owner TEXT NOT NULL, packs TEXT NOT NULL, updated REAL NOT NULL, PRIMARY KEY(mode,owner))')
        c.execute('CREATE TABLE IF NOT EXISTS rooms (mode TEXT, code TEXT, snapshot TEXT, stamp REAL, PRIMARY KEY(mode,code))')
        c.execute('CREATE TABLE IF NOT EXISTS receipts (mode TEXT, ref TEXT, sent REAL, PRIMARY KEY(mode,ref))')
        c.execute('CREATE TABLE IF NOT EXISTS orders (mode TEXT, owner TEXT, ref TEXT, stamp REAL, PRIMARY KEY(mode,ref))')
        c.execute('CREATE TABLE IF NOT EXISTS activation_links (mode TEXT NOT NULL, hash TEXT NOT NULL, owner TEXT NOT NULL, ref TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL, used REAL, PRIMARY KEY(mode,hash), UNIQUE(mode,ref))')
        c.execute('CREATE TABLE IF NOT EXISTS daily_metrics (mode TEXT, day TEXT, event TEXT, total BIGINT NOT NULL, PRIMARY KEY(mode,day,event))')
        c.execute('CREATE INDEX IF NOT EXISTS order_owner ON orders(mode,owner)')
        c.execute('CREATE INDEX IF NOT EXISTS gifts_owner ON gifts(mode,owner)')
        c.execute('CREATE TABLE IF NOT EXISTS solo_runs (mode TEXT NOT NULL, owner TEXT NOT NULL, id TEXT NOT NULL, nick TEXT NOT NULL, genre TEXT NOT NULL, kind TEXT NOT NULL, level TEXT NOT NULL, n INTEGER NOT NULL, ranked INTEGER NOT NULL, timed INTEGER NOT NULL, day TEXT NOT NULL, finished INTEGER NOT NULL, score INTEGER NOT NULL, updated REAL NOT NULL, snapshot TEXT NOT NULL, PRIMARY KEY(mode,owner,id))')
        c.execute('CREATE UNIQUE INDEX IF NOT EXISTS solo_daily_once ON solo_runs(mode,owner,genre,day) WHERE ranked=1')
        c.execute('CREATE INDEX IF NOT EXISTS solo_board ON solo_runs(mode,genre,ranked,finished,day,score)')
        c.execute('CREATE TABLE IF NOT EXISTS solo_speed (mode TEXT NOT NULL, owner TEXT NOT NULL, id TEXT NOT NULL, duration_ms BIGINT NOT NULL, PRIMARY KEY(mode,owner,id))')
        c.execute('CREATE TABLE IF NOT EXISTS solo_speed_v2 (mode TEXT NOT NULL, owner TEXT NOT NULL, id TEXT NOT NULL, duration_ms BIGINT NOT NULL, PRIMARY KEY(mode,owner,id))')
        c.execute('CREATE TABLE IF NOT EXISTS solo_seen (mode TEXT NOT NULL, owner TEXT NOT NULL, track INTEGER NOT NULL, last_seen DOUBLE PRECISION NOT NULL, PRIMARY KEY(mode,owner,track))')
        c.execute('CREATE TABLE IF NOT EXISTS hit_seasons (mode TEXT NOT NULL, season INTEGER NOT NULL, status TEXT NOT NULL, price INTEGER NOT NULL, payload TEXT NOT NULL, updated DOUBLE PRECISION NOT NULL, PRIMARY KEY(mode,season))')
        c.execute('CREATE TABLE IF NOT EXISTS game_results (mode TEXT NOT NULL, owner TEXT NOT NULL, id TEXT NOT NULL, finished DOUBLE PRECISION NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(mode,owner,id))')
        c.execute('CREATE INDEX IF NOT EXISTS game_results_owner ON game_results(mode,owner,finished)')

def save_game_results(rows):
    if not PATH or not rows:return
    with tx() as c:
        for owner,rid,finished,payload in rows:
            c.execute('INSERT INTO game_results(mode,owner,id,finished,payload) VALUES(?,?,?,?,?) ON CONFLICT(mode,owner,id) DO UPDATE SET finished=excluded.finished,payload=excluded.payload',
                      (MODE,owner,rid,finished,json.dumps(payload,ensure_ascii=False,separators=(',',':'))))

def game_results(owner,offset=0):
    with tx() as c:
        rows=c.execute('SELECT payload FROM game_results WHERE mode=? AND owner=? ORDER BY finished DESC,id DESC LIMIT 51 OFFSET ?',(MODE,owner,offset)).fetchall()
        return [json.loads(x['payload']) for x in rows[:50]],len(rows)>50


def valid_device(d):
    if not isinstance(d,str) or not re.fullmatch(r'[A-Za-z0-9_-]{32,100}',d):raise ValueError('Apparaat niet herkenbaar. Gebruik een normale browser met lokale opslag.')
    return d

def _register_device(c,owner,email,device,nonce,now):
    # Individual session revocation stays device-specific; accounts have no device quota.
    c.execute('INSERT INTO devices VALUES(?,?,?,?,?,?) ON CONFLICT(mode,owner,device) DO UPDATE SET nonce=excluded.nonce,seen=excluded.seen',(MODE,owner,device,nonce,now,now))
    c.execute('INSERT INTO customers VALUES(?,?,?,?) ON CONFLICT(mode,owner) DO UPDATE SET seen=excluded.seen',(MODE,owner,email,now))

def register(owner,email,device,nonce):
    valid_device(device); now=time.time()
    with tx() as c:_register_device(c,owner,email,device,nonce,now)

ACTIVATION_ERROR='Deze activatielink is ongeldig, verlopen of al gebruikt. Log in met je e-mailadres en een nieuwe code.'
def issue_activation(owner,ref,token_hash):
    # Repeated webhook/receipt attempts reuse exactly the same token and expiry.
    now=time.time()
    with tx() as c:
        c.execute('INSERT INTO activation_links(mode,hash,owner,ref,created,expires,used) VALUES(?,?,?,?,?,?,?) ON CONFLICT(mode,ref) DO NOTHING',(MODE,token_hash,owner,ref,now,now+86400,None))
        r=c.execute('SELECT hash,owner FROM activation_links WHERE mode=? AND ref=?',(MODE,ref)).fetchone()
        if not r or r['owner']!=owner or not secrets.compare_digest(r['hash'],token_hash):raise ValueError('Activatielink niet beschikbaar. Log in met je e-mailadres.')

def activation_available(ref):
    with tx() as c:
        row=c.execute('SELECT expires,used FROM activation_links WHERE mode=? AND ref=?',(MODE,ref)).fetchone()
        return bool(row and row['used'] is None and row['expires']>time.time())

def lookup_activation(token_hash,allow_used=False):
    with tx() as c:
        row=c.execute('SELECT owner,ref,expires,used FROM activation_links WHERE mode=? AND hash=?',(MODE,token_hash)).fetchone()
        if not row or (row['used'] is not None and not allow_used) or row['expires']<=time.time():raise ValueError(ACTIVATION_ERROR)
        return dict(row)

def claim_activation(token_hash,owner,ref,email,device,nonce):
    valid_device(device)
    with tx() as c:
        now=time.time()
        row=c.execute('SELECT owner,ref,expires,used FROM activation_links WHERE mode=? AND hash=?',(MODE,token_hash)).fetchone()
        if not row or row['owner']!=owner or row['ref']!=ref or row['used'] is not None or row['expires']<=now:raise ValueError(ACTIVATION_ERROR)
        # One transaction: a failed registration does not burn the link.
        _register_device(c,owner,email,device,nonce,now)
        if c.execute('UPDATE activation_links SET used=? WHERE mode=? AND hash=? AND used IS NULL',(now,MODE,token_hash)).rowcount!=1:raise ValueError(ACTIVATION_ERROR)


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
    if pack not in ('Basis','Ultimate','Grote Kroegquiz','Kraak de Hit','All-in'):raise ValueError('Onbekend cadeaupakket.')
    if type(days) is not int or not 0<=days<=3650:raise ValueError('Ongeldige geldigheidsduur.')
    raw=secrets.token_hex(16).upper();code='KB-'+'-'.join(raw[i:i+8] for i in range(0,32,8));now=time.time()
    with tx() as c:
        if c.execute('SELECT 1 FROM gifts WHERE mode=? AND owner=? AND pack=? AND redeemed IS NULL AND revoked IS NULL AND (expires IS NULL OR expires>?)',(MODE,owner,pack,now)).fetchone():raise ValueError('Er bestaat al een actieve cadeaucode voor dit pakket en e-mailadres. Trek die eerst in of mail de oorspronkelijke code opnieuw.')
        c.execute('INSERT INTO gifts VALUES(?,?,?,?,?,?,?,?,?,?)',(MODE,codehash(code),code[-8:],owner,email,pack,now,now+days*86400 if days else None,None,None))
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

def gift_for_activation(code):
    # Only the shop endpoint with a verified email-only link calls this.
    with tx() as c:
        row=c.execute('SELECT * FROM gifts WHERE mode=? AND hash=?',(MODE,codehash(code))).fetchone()
        if not row or row['revoked'] or (row['expires'] and row['expires']<=time.time()):raise ValueError('Cadeaulink ongeldig, ingetrokken of verlopen.')
        return dict(row)

def claim_gift_activation(code,owner,email,device,nonce):
    valid_device(device);now=time.time()
    with tx() as c:
        row=c.execute('SELECT * FROM gifts WHERE mode=? AND hash=? AND owner=? AND email=?',(MODE,codehash(code),owner,email)).fetchone()
        if not row or row['redeemed'] is not None or row['revoked'] or (row['expires'] and row['expires']<=now):raise ValueError('Cadeaulink ongeldig, verlopen of al gebruikt. Log in met je e-mailadres.')
        _register_device(c,owner,email,device,nonce,now)
        if c.execute('UPDATE gifts SET redeemed=? WHERE mode=? AND hash=? AND redeemed IS NULL',(now,MODE,row['hash'])).rowcount!=1:raise ValueError('Cadeaucode is al gebruikt.')

def grants(owner):
    with tx() as c:return [dict(r) for r in c.execute('SELECT pack,redeemed FROM gifts WHERE mode=? AND owner=? AND redeemed IS NOT NULL ORDER BY redeemed',(MODE,owner))]

def revoke_gift(h):
    with tx() as c:
        if not c.execute('UPDATE gifts SET revoked=? WHERE mode=? AND hash=? AND redeemed IS NULL AND revoked IS NULL',(time.time(),MODE,h)).rowcount:raise ValueError('Code niet gevonden of al gebruikt/ingetrokken.')

def registered(owner):
    with tx() as c:return bool(c.execute('SELECT 1 FROM customers WHERE mode=? AND owner=?',(MODE,owner)).fetchone())

def manual_grants(owner):
    with tx() as c:
        row=c.execute('SELECT packs FROM admin_grants WHERE mode=? AND owner=?',(MODE,owner)).fetchone()
        return json.loads(row['packs']) if row else []

def set_manual_grants(owner,packs,expected):
    # The caller validates the allowlist. One atomic record per account and mode.
    packs=sorted(set(packs));expected=sorted(set(expected))
    with tx() as c:
        if not c.execute('SELECT 1 FROM customers WHERE mode=? AND owner=?',(MODE,owner)).fetchone():raise ValueError('Dit e-mailadres is nog niet geregistreerd.')
        row=c.execute('SELECT packs FROM admin_grants WHERE mode=? AND owner=?',(MODE,owner)).fetchone()
        old=json.loads(row['packs']) if row else []
        if old!=expected:raise ValueError('Pakket is ondertussen gewijzigd. Open de klant opnieuw.')
        if old==packs:return False
        now=time.time()
        c.execute('INSERT INTO admin_grants VALUES(?,?,?,?) ON CONFLICT(mode,owner) DO UPDATE SET packs=excluded.packs,updated=excluded.updated',(MODE,owner,json.dumps(packs,ensure_ascii=False),now))
        change='Pakketten: '+(', '.join(old) or 'geen')+' → '+(', '.join(packs) or 'geen')
        c.execute('INSERT INTO audit VALUES(?,?,?,?)',(MODE,change,owner,now))
        return True

def overview():
    with tx() as c:return {'gifts':[dict(r) for r in c.execute('SELECT hash,hint,email,pack,created,expires,redeemed,revoked FROM gifts WHERE mode=? ORDER BY created DESC LIMIT 1000',(MODE,))], 'customers':[dict(r) for r in c.execute('SELECT c.owner,c.email,c.seen,(SELECT count(*) FROM devices d WHERE d.mode=c.mode AND d.owner=c.owner) AS device_count FROM customers c WHERE c.mode=? ORDER BY c.seen DESC',(MODE,))], 'audit':[dict(r) for r in c.execute('SELECT event,target,stamp FROM audit WHERE mode=? AND event<>? ORDER BY stamp DESC LIMIT 100',(MODE,'track-report'))]}


def record_track_report(track,source):
    if not PATH:raise RegistryUnavailable('Meldingenopslag ontbreekt.')
    if source not in ('spotify','youtube'):raise ValueError('Onbekende muziekbron.')
    data=json.dumps({'id':track['id'],'artist':track['artist'],'title':track['title'],'source':source,'spotify_url':track.get('spotify_url','')},ensure_ascii=False,separators=(',',':'),sort_keys=True)
    try:
        with tx() as c:c.execute('INSERT INTO audit (mode,event,target,stamp) VALUES(?,?,?,?)',(MODE,'track-report',data,time.time()))
    except Exception as exc:raise RegistryUnavailable('Melding opslaan niet mogelijk.') from exc

def track_reports():
    with tx() as c:
        rows=c.execute('SELECT target,COUNT(*) AS count,MAX(stamp) AS last_seen FROM audit WHERE mode=? AND event=? GROUP BY target ORDER BY last_seen DESC LIMIT 200',(MODE,'track-report')).fetchall()
    result=[]
    for row in rows:
        try:
            t=json.loads(row['target'])
            if not isinstance(t,dict) or not isinstance(t.get('id'),int) or t.get('source') not in ('spotify','youtube'):continue
            result.append({**t,'count':int(row['count']),'last_seen':row['last_seen']})
        except (ValueError,TypeError,KeyError):continue
    return result


def order(owner,ref):
    with tx() as c:c.execute('INSERT INTO orders VALUES(?,?,?,?) ON CONFLICT(mode,ref) DO NOTHING',(MODE,owner,ref,time.time()))

def order_ids(owner):
    with tx() as c:return [r['ref'] for r in c.execute('SELECT ref FROM orders WHERE mode=? AND owner=? ORDER BY stamp,ref',(MODE,owner))]


def save_room(code,state):
    with tx() as c:c.execute('INSERT INTO rooms VALUES(?,?,?,?) ON CONFLICT(mode,code) DO UPDATE SET snapshot=excluded.snapshot,stamp=excluded.stamp',(MODE,code,json.dumps(state,ensure_ascii=False,separators=(',',':')),time.time()))

def delete_room(code):
    with tx() as c:c.execute('DELETE FROM rooms WHERE mode=? AND code=?',(MODE,code))

def load_rooms():
    with tx() as c:
        c.execute('DELETE FROM rooms WHERE mode=? AND stamp<?',(MODE,time.time()-900))
        return [json.loads(r['snapshot']) for r in c.execute('SELECT snapshot FROM rooms WHERE mode=?',(MODE,))]

def receipt_sent(ref):
    with tx() as c:return bool(c.execute('SELECT 1 FROM receipts WHERE mode=? AND ref=?',(MODE,ref)).fetchone())

def mark_receipt(ref):
    with tx() as c:c.execute('INSERT INTO receipts VALUES(?,?,?) ON CONFLICT(mode,ref) DO NOTHING',(MODE,ref,time.time()))

# Anonymous, aggregate daily operational counters. No email, IP, cookie or player ID.
from collections import Counter
from datetime import datetime, timezone
_METRIC_PENDING=Counter()
_METRIC_LOCK=threading.Lock()
_METRIC_FLUSH_LOCK=threading.Lock()
METRIC_NAMES=frozenset(('pageOpens','trialLobbies','paidLobbies','gamesStarted','gamesFinished','roundsFinished','tracksReplaced','checkoutResponses','serverErrors','rating1','rating2','rating3','rating4','rating5','classicStarted','quizStarted','practiceStarted'))
def metric(name,amount=1):
    if name not in METRIC_NAMES or type(amount) is not int or amount<1:return
    day=datetime.now(timezone.utc).date().isoformat()
    with _METRIC_LOCK:_METRIC_PENDING[day,name]+=amount

def flush_metrics():
    if not PATH:return False
    with _METRIC_FLUSH_LOCK:
        with _METRIC_LOCK:batch=dict(_METRIC_PENDING)
        if not batch:return True
        try:
            with tx() as c:
                for (day,name),n in batch.items():
                    c.execute('INSERT INTO daily_metrics(mode,day,event,total) VALUES(?,?,?,?) ON CONFLICT(mode,day,event) DO UPDATE SET total=daily_metrics.total+excluded.total',(MODE,day,name,n))
        except Exception:return False
        with _METRIC_LOCK:
            for k,n in batch.items():
                _METRIC_PENDING[k]-=n
                if not _METRIC_PENDING[k]:del _METRIC_PENDING[k]
        return True

def metrics_overview():
    from datetime import timedelta
    start=(datetime.now(timezone.utc).date()-timedelta(days=29)).isoformat()
    with tx() as c:
        return [dict(r) for r in c.execute('SELECT day,event,total FROM daily_metrics WHERE mode=? AND day>=? ORDER BY day,event',(MODE,start))]


def social_email(provider,identity):
    with tx() as c:
        row=c.execute('SELECT email FROM social_identities WHERE mode=? AND provider=? AND identity=?',(MODE,provider,identity)).fetchone()
        return row['email'] if row else None

def social_link(provider,identity,email):
    with tx() as c:
        c.execute('INSERT INTO social_identities VALUES(?,?,?,?,?) ON CONFLICT(mode,provider,identity) DO NOTHING',(MODE,provider,identity,email,time.time()))
        row=c.execute('SELECT email FROM social_identities WHERE mode=? AND provider=? AND identity=?',(MODE,provider,identity)).fetchone()
        if not row or row['email']!=email:raise ValueError('Dit sociale account is al aan een ander Kroegbaas-account gekoppeld.')
