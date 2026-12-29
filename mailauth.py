"""Transactional email, temporary OTPs and durable device-backed sessions."""
import registry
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
REVIEW_USER='google-play-review'
REVIEW_PASSWORD=os.getenv('KB_REVIEW_PASSWORD','')
REVIEW_SECONDS=7*86400

def review_enabled():
    return bool(registry.PATH and len(SECRET)>=32 and len(REVIEW_PASSWORD)>=32)

def is_review_owner(ident):
    return isinstance(ident,str) and bool(re.fullmatch(r'review_[0-9a-f]{40}',ident))

def _review_key():
    return hmac.new(SECRET.encode(),('kb-review-v1:'+REVIEW_PASSWORD).encode(),hashlib.sha256).digest()

def _review_owner(device):
    return 'review_'+hmac.new(SECRET.encode(),('kb-review-device:'+device).encode(),hashlib.sha256).hexdigest()[:40]

def review_login(username,password,ip,device):
    limit('review-login:'+ip,8,900)
    if not review_enabled() or not isinstance(username,str) or not isinstance(password,str) or len(password)>256 or not hmac.compare_digest(username.encode(),REVIEW_USER.encode()) or not hmac.compare_digest(password.encode(),REVIEW_PASSWORD.encode()):
        raise ValueError('Onjuiste beoordelaarsgegevens.')
    device=registry.valid_device(device)
    body=base64.urlsafe_b64encode(json.dumps(dict(device=device,exp=int(time.time())+REVIEW_SECONDS,nonce=secrets.token_urlsafe(24)),separators=(',',':')).encode()).decode().rstrip('=')
    signed='kb-review-v1.'+body
    return signed+'.'+hmac.new(_review_key(),signed.encode(),hashlib.sha256).hexdigest()

def _review_session(token,device):
    try:
        if not review_enabled():raise ValueError()
        version,body,sig=token.split('.')
        if version!='kb-review-v1' or not hmac.compare_digest(sig,hmac.new(_review_key(),(version+'.'+body).encode(),hashlib.sha256).hexdigest()):raise ValueError()
        d=json.loads(base64.urlsafe_b64decode(body+'='*(-len(body)%4)))
        if type(d['exp']) is not int or d['exp']<=time.time() or d['exp']>time.time()+REVIEW_SECONDS+60 or registry.valid_device(device)!=d['device']:raise ValueError()
        return dict(d,owner=_review_owner(device),email='Google Play Review',review=True)
    except (ValueError,TypeError,KeyError,UnicodeError,AttributeError):raise ValueError(SESSION_ERROR) from None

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

async def send(to,subject,text,key=None,activation_url=None):
    import html
    logo=os.getenv("KB_PUBLIC_URL","https://kroegbaas.de-tapkar.nl").rstrip("/")+"/assets/kroegbaas-email.png"
    open_link='' if subject=='Kroegbaas – jouw inlogcode' else f'<p><a style="color:#ffcd64" href="{html.escape(os.getenv("KB_PUBLIC_URL","https://kroegbaas.de-tapkar.nl"),quote=True)}">Open Kroegbaas Live</a></p>'
    markup=f'<!doctype html><html lang="nl"><body style="background:#100922;color:#eee;font-family:Arial,sans-serif;padding:20px"><table role="presentation" style="max-width:560px;margin:auto;background:#241735;padding:24px;border-radius:12px;width:100%"><tr><td><img width="180" alt="De Kroegbaas Live" src="{html.escape(logo,quote=True)}"><h2 style="color:#ffcd64">{html.escape(subject)}</h2><div style="white-space:pre-wrap;line-height:1.55">{html.escape(text)}</div>{open_link}<p style="color:#ccc">De Tapkar · info@de-tapkar.nl</p></td></tr></table></body></html>'
    # Format order details and a separate, readable legal footer. OTP remains in a distinct mail.
    if 'bevestiging testbestelling' in subject or 'bedankt voor je aankoop' in subject:
        lines=text.splitlines();rows=''.join(f'<tr><td style="padding:8px;color:#d4c8eb;border-bottom:1px solid #6b517f">{html.escape(x.split(": ",1)[0])}</td><td style="padding:8px;text-align:right;border-bottom:1px solid #6b517f"><b>{html.escape(x.split(": ",1)[1])}</b></td></tr>' for x in lines[1:5] if ': ' in x)
        public=os.getenv('KB_PUBLIC_URL','https://kroegbaas.de-tapkar.nl').rstrip('/')
        legal=' '.join(lines[7:8])
        target=activation_url or public+'/?account=1'
        instructions=('Klik op de persoonlijke activatielink om jouw aankoop direct te openen. De link is eenmalig bruikbaar, 24 uur geldig en alleen voor jou bestemd. Werkt de link niet meer? Log dan in met het e-mailadres waarmee je hebt betaald.' if activation_url else 'Open het inlogscherm via de knop. Gebruik het e-mailadres waarmee je hebt betaald, vraag een inlogcode aan en vul de meest recente code in op hetzelfde scherm.')
        markup=f'<!doctype html><html lang="nl"><body style="background:#100922;color:#eee;font-family:Arial,sans-serif;padding:16px"><table role="presentation" style="max-width:560px;margin:auto;background:#241735;padding:20px;border-radius:12px;width:100%"><tr><td><img width="180" alt="De Kroegbaas Live" src="{html.escape(logo,quote=True)}"><h1 style="font-size:26px;color:#ffcd64">Bedankt voor je aankoop!</h1><p>{html.escape(lines[0])}</p><table role="presentation" style="width:100%;border-collapse:collapse">{rows}</table><p>{html.escape(instructions)} Je hoeft niet opnieuw te betalen.</p><p><a style="display:inline-block;background:#ffcd64;color:#201232;font-weight:bold;text-decoration:none;padding:14px 18px;border-radius:8px" href="{html.escape(target,quote=True)}">Activeer jouw Kroegbaas</a></p><p style="font-size:13px;color:#d4c8eb;line-height:1.55">{html.escape(legal)}</p><p style="font-size:13px"><a style="color:#74e0ff" href="{html.escape(public,quote=True)}/informatie.html#voorwaarden">Voorwaarden</a> · <a style="color:#74e0ff" href="{html.escape(public,quote=True)}/herroepen.html">Aankoop herroepen</a> · <a style="color:#74e0ff" href="{html.escape(public,quote=True)}/hulp.html">Hulpcentrum</a></p><p style="color:#ccc;font-size:13px">De Tapkar · info@de-tapkar.nl</p></td></tr></table></body></html>'
    if activation_url and 'jouw cadeau' in subject:
        markup=markup.replace(open_link,f'<p><a style="display:inline-block;background:#ffcd64;color:#201232;font-weight:bold;text-decoration:none;padding:14px 18px;border-radius:8px" href="{html.escape(activation_url,quote=True)}">Activeer jouw cadeau</a></p>')
    if not READY:raise ValueError('E-maildienst nog niet ingesteld. Neem contact op met De Tapkar.')
    headers={'Authorization':'Bearer '+KEY}
    if key:headers['Idempotency-Key']=key
    try:
        async with ClientSession(timeout=ClientTimeout(total=15)) as c:
            async with c.post('https://api.resend.com/emails',headers=headers,json={'from':FROM,'to':[email(to)],'subject':subject,'text':text,'html':markup,'reply_to':email(SUPPORT)}) as r:
                if r.status not in (200,201):raise ValueError('E-mail kon niet worden verzonden. Probeer opnieuw of mail De Tapkar.')
    except (OSError,asyncio.TimeoutError):raise ValueError('E-maildienst tijdelijk niet bereikbaar.')

async def start(address,ip,device=None):
    if not READY:raise ValueError('E-mailverificatie nog niet ingesteld.')
    address=email(address);ident=owner(address);
    if registry.PATH:registry.valid_device(device)
    limit('ip:'+ip,8,900);limit('mail:'+ident,3,900)
    if len(CHALLENGES)>=1000:raise ValueError('Te veel aanvragen. Probeer later opnieuw.')
    cid=secrets.token_urlsafe(24);code=f'{secrets.randbelow(1000000):06d}'
    await send(address,'Kroegbaas – jouw inlogcode',f'Je code is {code}. Deze is 5 minuten geldig. Ga terug naar het scherm waarop je de code hebt aangevraagd en vul de meest recente code daar in. Deel de code nooit. Niet aangevraagd? Negeer deze mail.')
    for k,v in list(CHALLENGES.items()):
        if v['owner']==ident and v.get('device')==device:CHALLENGES.pop(k,None)
    CHALLENGES[cid]=dict(email=address,owner=ident,device=device,code=code,tries=0,until=time.monotonic()+300)
    return cid

def activation_token(ref):
    # Purpose-separated HMAC of the immutable provider reference; retry-safe without storing raw tokens.
    if len(SECRET)<32 or not isinstance(ref,str) or not re.fullmatch(r'tr_[A-Za-z0-9]+',ref):raise ValueError('Activatielink niet beschikbaar.')
    return hmac.new(SECRET.encode(),('kb-purchase-activation-v1:'+registry.MODE+':'+ref).encode(),hashlib.sha256).hexdigest()

def activation_hash(token):
    if not isinstance(token,str) or not re.fullmatch(r'[0-9a-f]{64}',token):raise ValueError(registry.ACTIVATION_ERROR)
    return hashlib.sha256(token.encode()).hexdigest()

def gift_activation_token(code):
    if len(SECRET)<32 or not re.fullmatch(r'KB-(?:[0-9A-F]{8}-){3}[0-9A-F]{8}',code):raise ValueError('Ongeldige cadeaucode.')
    body=code+'.'+str(int(time.time())+86400)
    sig=hmac.new(SECRET.encode(),('kb-gift-activation-v1:'+registry.MODE+':'+body).encode(),hashlib.sha256).hexdigest()
    return body+'.'+sig

def verify_gift_activation(token):
    error='Deze cadeaulink is ongeldig of verlopen. Activeer met de cadeaucode en je e-mailadres.'
    if not isinstance(token,str) or len(token)>180 or len(SECRET)<32:raise ValueError(error)
    m=re.fullmatch(r'(KB-(?:[0-9A-F]{8}-){3}[0-9A-F]{8})\.([0-9]{10})\.([0-9a-f]{64})',token)
    if not m:raise ValueError(error)
    code,expiry,sig=m.groups();expected=hmac.new(SECRET.encode(),('kb-gift-activation-v1:'+registry.MODE+':'+code+'.'+expiry).encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig,expected) or int(expiry)<=time.time():raise ValueError(error)
    return code

async def send_gift_activation(address,code,pack):
    url=os.getenv('KB_PUBLIC_URL','https://kroegbaas.de-tapkar.nl').rstrip('/')
    token=gift_activation_token(code);link=url+'/?magic=1#giftActivate='+token
    text=f'Je krijgt {pack} cadeau! Activeer direct via deze persoonlijke, eenmalige link (24 uur geldig): {link}\n\nWerkt de link niet meer? Ga naar {url}/?gift=1, log in met dit e-mailadres en gebruik cadeaucode: {code}\nDeel je persoonlijke link niet.'
    await send(address,'De Kroegbaas Live – jouw cadeau',text,activation_url=link)

def signed_device_session(address,device,nonce):
    exp=int(time.time())+SESSION_DAYS*86400
    data=dict(email=email(address),exp=exp,nonce=nonce,device=device)
    body=base64.urlsafe_b64encode(json.dumps(data,separators=(',',':')).encode()).decode().rstrip('=')
    return 'kb-session-v2.'+body+'.'+hmac.new(SECRET.encode(),('kb-session-v2.'+body).encode(),hashlib.sha256).hexdigest()

def confirm(cid,code,ip,device=None):
    limit('confirm:'+ip,30,900);c=CHALLENGES.get(cid)
    if not c:raise ValueError('Code verlopen. Vraag een nieuwe aan.')
    c['tries']+=1
    if not hmac.compare_digest(str(code),c['code']):
        if c['tries']>=5:CHALLENGES.pop(cid,None)
        raise ValueError('Onjuiste code.')
    if registry.PATH:
        if device!=c['device']:raise ValueError('Vraag een code aan op dit apparaat.')
        nonce=secrets.token_urlsafe(24)
        registry.register(c['owner'],c['email'],device,nonce)
        CHALLENGES.pop(cid,None)
        return signed_device_session(c['email'],device,nonce)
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

def revoke(token,device=None):
    if isinstance(token,str) and token.startswith('kb-review-v1.'):
        s=session(token,device)
        REVOKED[hashlib.sha256(token.encode()).hexdigest()]=s['exp'];return
    if registry.PATH:
        s=session(token,device);registry.logout(s["owner"],s["device"],s["nonce"]);return
    s=SESSIONS.pop(token,None)
    if s:
        REVOKED[hashlib.sha256(token.encode()).hexdigest()]=s.get('exp',time.time()+SESSION_DAYS*86400)
        if BY_OWNER.get(s['owner'])==token:BY_OWNER.pop(s['owner'],None)

def session(token,device=None):
    sweep()
    if not isinstance(token,str) or len(token)>2048 or len(SECRET)<32:raise ValueError(SESSION_ERROR)
    if hashlib.sha256(token.encode()).hexdigest() in REVOKED:raise ValueError(SESSION_ERROR)
    if token.startswith('kb-review-v1.'):return _review_session(token,device)
    if registry.PATH:
        try:
            version,body,sig=token.split('.')
            if version!='kb-session-v2' or not hmac.compare_digest(sig,hmac.new(SECRET.encode(),(version+'.'+body).encode(),hashlib.sha256).hexdigest()):raise ValueError()
            d=json.loads(base64.urlsafe_b64decode(body+'='*(-len(body)%4)))
            if type(d['exp']) is not int or d['exp']<=time.time():raise ValueError()
            if device!=d['device']:raise ValueError()
            ident=owner(d['email'])
            if not registry.valid(ident,d['device'],d['nonce']):raise ValueError()
            return dict(d,owner=ident)
        except (ValueError,TypeError,KeyError,UnicodeError,AttributeError):raise ValueError(SESSION_ERROR) from None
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
