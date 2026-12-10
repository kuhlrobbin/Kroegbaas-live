"""Transactional email and ephemeral authentication. No local persistent storage."""
import os, re, secrets, hmac, hashlib, time, asyncio
from collections import defaultdict
from aiohttp import ClientSession, ClientTimeout
KEY=os.getenv('RESEND_API_KEY','')
FROM=os.getenv('KB_MAIL_FROM','')
SUPPORT=os.getenv('KB_SUPPORT_EMAIL','info@de-tapkar.nl')
SECRET=os.getenv('KB_LICENSE_SECRET','')
READY=bool(KEY and FROM and len(SECRET)>=32)
CHALLENGES={}; SESSIONS={}; BY_OWNER={}; RATE={}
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
    CHALLENGES.pop(cid,None);old=BY_OWNER.get(c['owner']);SESSIONS.pop(old,None)
    t=secrets.token_urlsafe(32);SESSIONS[t]=dict(email=c['email'],owner=c['owner'],until=time.monotonic()+30*86400);BY_OWNER[c['owner']]=t
    return t

def session(token):
    sweep();s=SESSIONS.get(token) if isinstance(token,str) else None
    if not s:raise ValueError('Verifieer eerst je e-mailadres. Na een serverherstart moet je opnieuw inloggen.')
    return s
