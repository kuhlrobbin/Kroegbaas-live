"""Transactional email and ephemeral authentication. No local persistent storage."""
import os, re, secrets, hmac, hashlib, time, asyncio, base64, json
from collections import defaultdict
from aiohttp import ClientSession, ClientTimeout
KEY=os.getenv('RESEND_API_KEY','')
FROM=os.getenv('KB_MAIL_FROM','')
SUPPORT=os.getenv('KB_SUPPORT_EMAIL','info@de-tapkar.nl')
SECRET=os.getenv('KB_LICENSE_SECRET','')
READY=bool(KEY and FROM and len(SECRET)>=32)
CHALLENGES={}; SESSIONS={}; BY_OWNER={}; RATE={}; REVOKED={}
SESSION_DAYS=90
SESSION_ERROR="Verifieer eerst je e-mailadres. Je inlogsessie is verlopen of vervangen."
ACTIVE_CHECK=lambda owner:False

def email(value):
    value=str(value or '').strip().lower()
    if len(value)>254 or not re.fullmatch(r'[^\s@\x00-\x1f]+@[^\s@\x00-\x1f]+\.[^\s@\x00-\x1f]+',value):raise ValueError('Vul een geldig e-mailadres in.')
    return value

def owner(address):
    if len(SECRET)<32:raise ValueError('Licentiebeveiliging nog niet ingesteld.')
    return 'e_'+hmac.new(SECRET.encode(),email(address).encode(),hashlib.sha256).hexdigest()[:40]

def sweep():
    now=time.monotonic()
    for k,v in list(CHALLENGES.items()):
        if v['until']<=now:CHALLENGES.pop(k,None)
    for k,v in list(SESSIONS.items()):
        if v['until']<=now:
            SESSIONS.pop(k,None)
            if BY_OWNER.get(v['owner'])==k:BY_OWNER.pop(v['owner'],None)
    for k,v in list(REVOKED.items()):
        if v<=time.time():REVOKED.pop(k,None)
    for k,v in list(RATE.items()):
        if now-v[-1]>3600:RATE.pop(k,None)

def limit(key,n,period):
    sweep();now=time.monotonic();times=[x for x in RATE.get(key,[]) if now-x<period]
    if len(times)>=n or len(RATE)>=10000 and key not in RATE:raise ValueError('Te veel pogingen. Probeer later opnieuw.')
    RATE[key]=times+[now]

async def send(to,subject,text,key=None):
    if not READY:raise ValueError('E-maildienst nog niet ingesteld. Neem contact op met De Tapkar.')
    headers={'Authorization':'Bearer '+KEY}
    if key:headers['Idempotency-Key']=key
    try:
        async with ClientSession(timeout=ClientTimeout(total=15)) as c:
            async with c.post('https://api.resend.com/emails',headers=headers,json={'from':FROM,'to':[email(to)],'subject':subject,'text':text,'reply_to':email(SUPPORT)}) as r:
                if r.status not in (200,201):raise ValueError('E-mail kon niet worden verzonden. Probeer opnieuw of mail De Tapkar.')
    except (OSError,asyncio.TimeoutError):raise ValueError('E-maildienst tijdelijk niet bereikbaar.')

async def start(address,ip):
    if not READY:raise ValueError('E-mailverificatie nog niet ingesteld.')
    address=email(address);ident=owner(address);limit('ip:'+ip,8,900);limit('mail:'+ident,3,900)
    if len(CHALLENGES)>=1000:raise ValueError('Te veel aanvragen. Probeer later opnieuw.')
    cid=secrets.token_urlsafe(24);code=f'{secrets.randbelow(1000000):06d}'
    await send(address,'Kroegbaas – jouw inlogcode',f'Je code is {code}. Deze is 5 minuten geldig. Deel de code nooit. Niet aangevraagd? Negeer deze mail.')
    CHALLENGES[cid]=dict(email=address,owner=ident,code=code,tries=0,until=time.monotonic()+300)
    return cid

def confirm(cid,code,ip):
    limit('confirm:'+ip,30,900);c=CHALLENGES.get(cid)
    if not c:raise ValueError('Code verlopen. Vraag een nieuwe aan.')
    c['tries']+=1
    if not hmac.compare_digest(str(code),c['code']):
        if c['tries']>=5:CHALLENGES.pop(cid,None)
        raise ValueError('Onjuiste code.')
    if ACTIVE_CHECK(c['owner']):raise ValueError('Er loopt al een spel met deze licentie. Sluit dat eerst af.')
    CHALLENGES.pop(cid,None);old=BY_OWNER.get(c['owner'])
    if old:revoke(old)
    exp=int(time.time())+SESSION_DAYS*86400
    data=dict(email=c['email'],exp=exp,nonce=secrets.token_urlsafe(24))
    body=base64.urlsafe_b64encode(json.dumps(data,separators=(',',':')).encode()).decode().rstrip('=')
    sig=hmac.new(SECRET.encode(),('kb-session-v1.'+body).encode(),hashlib.sha256).hexdigest()
    t='kb-session-v1.'+body+'.'+sig
    register(t,data)
    return t

def register(token,data):
    ident=owner(data['email']);s=dict(email=data['email'],owner=ident,until=time.monotonic()+max(0,data['exp']-time.time()),exp=data['exp'])
    SESSIONS[token]=s;BY_OWNER[ident]=token
    return s

def revoke(token):
    s=SESSIONS.pop(token,None)
    if s:
        REVOKED[hashlib.sha256(token.encode()).hexdigest()]=s.get('exp',time.time()+SESSION_DAYS*86400)
        if BY_OWNER.get(s['owner'])==token:BY_OWNER.pop(s['owner'],None)

def session(token):
    sweep()
    if not isinstance(token,str) or len(token)>2048 or len(SECRET)<32:raise ValueError(SESSION_ERROR)
    if hashlib.sha256(token.encode()).hexdigest() in REVOKED:raise ValueError(SESSION_ERROR)
    s=SESSIONS.get(token)
    if s:return s
    # Signed, expiring browser credential survives a server restart. Device revocation
    # is intentionally process-local: without durable state it cannot survive a restart.
    try:
        version,body,sig=token.split('.')
        if version!='kb-session-v1':raise ValueError()
        expected=hmac.new(SECRET.encode(),(version+'.'+body).encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig,expected):raise ValueError()
        data=json.loads(base64.urlsafe_b64decode(body+'='*(-len(body)%4)))
        if type(data['exp']) is not int or data['exp']<=time.time() or data['exp']>time.time()+SESSION_DAYS*86400+60:raise ValueError()
        ident=owner(data['email'])
        if BY_OWNER.get(ident) not in (None,token):raise ValueError()
        return register(token,data)
    except (ValueError,TypeError,KeyError,UnicodeError,AttributeError):raise ValueError(SESSION_ERROR) from None
