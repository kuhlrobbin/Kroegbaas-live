"""OAuth sign-in for the same verified-email account registry.
Tokens stay server-side; the first link always requires our existing email OTP.
A short-lived result code delivered to the completing browser AND a separate
initiator ticket are required. This works in an external Android browser too.
"""
import base64, hashlib, hmac, html, os, re, secrets, time
from urllib.parse import urlencode
from aiohttp import ClientSession, ClientTimeout, web
import mailauth as auth
import registry

PUBLIC='https://kroegbaas.de-tapkar.nl'
TTL=900
FLOWS={}
ERROR='Inloggen is niet gelukt of verlopen. Start opnieuw.'
PROVIDERS=('google','facebook')

def settings(provider):
    if provider not in PROVIDERS:return None
    prefix='KB_'+provider.upper()
    cid=os.getenv(prefix+'_CLIENT_ID','').strip()
    secret=os.getenv(prefix+'_CLIENT_SECRET','').strip()
    version=os.getenv('KB_FACEBOOK_API_VERSION','').strip()
    if not (registry.PATH and auth.READY and cid and secret):return None
    if provider=='facebook' and not re.fullmatch(r'v[0-9]{1,3}\.[0-9]{1,2}',version):return None
    return cid,secret,version

def available():return [p for p in PROVIDERS if settings(p)]
def callback_url(p):return PUBLIC+'/oauth/'+p+'/callback'
def sweep():
    now=time.monotonic()
    for key,v in list(FLOWS.items()):
        if v['until']<=now:FLOWS.pop(key,None)

def digest(value):return hashlib.sha256(value.encode()).hexdigest()
def identity(provider,subject,client_id):
    return hmac.new(auth.SECRET.encode(),('kb-social-v1:'+provider+':'+client_id+':'+subject).encode(),hashlib.sha256).hexdigest()

def start(m,ip):
    sweep()
    if m.get('auth'):raise ValueError('Log eerst uit.')
    provider=m.get('provider')
    if not isinstance(provider,str):raise ValueError(ERROR)
    config=settings(provider)
    if not config:raise ValueError('Deze inlogmethode is nog niet ingesteld.')
    device=registry.valid_device(m.get('device'))
    auth.limit('social-start:'+ip,10,900);auth.limit('social-device:'+device,6,900)
    if len(FLOWS)>=1000:raise ValueError('Probeer later opnieuw.')
    state=secrets.token_urlsafe(32);ticket=secrets.token_urlsafe(32);verifier=secrets.token_urlsafe(48)
    cid,_,version=config
    f=dict(provider=provider,client_id=cid,device=device,ticket=digest(ticket),verifier=verifier,until=time.monotonic()+TTL,status='pending',native=m.get('native') is True,tries=0)
    FLOWS[state]=f
    params=dict(client_id=cid,redirect_uri=callback_url(provider),response_type='code',state=state)
    if provider=='google':
        params.update(scope='openid',prompt='select_account',code_challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('='),code_challenge_method='S256')
        url='https://accounts.google.com/o/oauth2/v2/auth'
    else:
        params.update(scope='public_profile')
        url='https://www.facebook.com/'+version+'/dialog/oauth'
    return dict(flow=state,ticket=ticket,url=url+'?'+urlencode(params))

async def _json(response):
    if response.status!=200:raise ValueError(ERROR)
    data=await response.json(content_type=None)
    if not isinstance(data,dict) or data.get('error'):raise ValueError(ERROR)
    return data

async def exchange(provider,code,f):
    config=settings(provider)
    if not config or config[0]!=f['client_id']:raise ValueError(ERROR)
    cid,secret,version=config
    async with ClientSession(timeout=ClientTimeout(total=15)) as http:
        params=dict(client_id=cid,client_secret=secret,code=code,redirect_uri=callback_url(provider))
        if provider=='google':
            params.update(grant_type='authorization_code',code_verifier=f['verifier'])
            async with http.post('https://oauth2.googleapis.com/token',data=params,allow_redirects=False) as res: token=(await _json(res)).get('access_token')
            if not isinstance(token,str) or not token:raise ValueError(ERROR)
            async with http.get('https://openidconnect.googleapis.com/v1/userinfo',headers={'Authorization':'Bearer '+token},allow_redirects=False) as res:subject=(await _json(res)).get('sub')
        else:
            base='https://graph.facebook.com/'+version
            async with http.get(base+'/oauth/access_token',params=params,allow_redirects=False) as res:token=(await _json(res)).get('access_token')
            if not isinstance(token,str) or not token:raise ValueError(ERROR)
            # Verify the token was issued to our app and identifies the same user.
            async with http.get(base+'/debug_token',params={'input_token':token},headers={'Authorization':'Bearer '+cid+'|'+secret},allow_redirects=False) as res:debug=(await _json(res)).get('data',{})
            if debug.get('is_valid') is not True or str(debug.get('app_id'))!=cid or debug.get('type')!='USER':raise ValueError(ERROR)
            proof=hmac.new(secret.encode(),token.encode(),hashlib.sha256).hexdigest()
            async with http.get(base+'/me',params={'fields':'id','appsecret_proof':proof},headers={'Authorization':'Bearer '+token},allow_redirects=False) as res:subject=(await _json(res)).get('id')
            if str(debug.get('user_id'))!=subject:raise ValueError(ERROR)
        if not isinstance(subject,str) or not 1<=len(subject)<=255:raise ValueError(ERROR)
        return identity(provider,subject,cid)

def callback_page(f=None,code=None):
    if code and f:
        if not f['native']:
            # Fragment is not transmitted to the server or in an HTTP referrer.
            return web.Response(status=303,headers={'Location':'/?account=1#socialCode='+code,'Cache-Control':'no-store'})
        heading='Inloggen voltooien'
        body='<p>Wissel via je recente apps terug naar De Kroegbaas en vul deze eenmalige code in:</p><strong class="code">'+html.escape(code)+'</strong><p>Deel deze code nooit met iemand anders.</p>'
    else:
        heading='Inloggen niet voltooid'
        body='<p>Ga terug naar De Kroegbaas en probeer opnieuw.</p><p><a href="'+PUBLIC+'/?account=1">Naar mijn account</a></p>'
    return web.Response(text='<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+heading+'</title><style>body{background:#160d25;color:#fff;font:18px/1.5 system-ui;margin:0;padding:24px}main{max-width:480px;margin:8vh auto;text-align:center;padding:24px;border:1px solid #76549c;border-radius:20px;background:#281a3d}img{width:160px;max-width:100%}a{display:inline-block;background:#ffcd64;color:#26192a;font-weight:700;padding:12px 18px;border-radius:12px;text-decoration:none}.code{display:block;color:#ffcd64;font-size:30px;letter-spacing:5px;margin:16px 0}</style><main><img src="/assets/kroegbaas-logo-v14.webp" alt="De Kroegbaas"><h1>'+heading+'</h1>'+body+'</main></html>',content_type='text/html',headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})

async def callback(req):
    sweep()
    provider=req.match_info['provider'];state=req.query.get('state','')
    f=FLOWS.get(state)
    if not f or f['provider']!=provider or f['status']!='pending':return callback_page()
    f['status']='exchanging'
    code=req.query.get('code','')
    try:
        if 'error' in req.query or not code or len(code)>4096:raise ValueError(ERROR)
        f['identity']=await exchange(provider,code,f)
        if f['until']<=time.monotonic():raise ValueError(ERROR)
        result=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(10))
        f['result']=digest(result);f['status']='verified';f.pop('verifier',None)
        return callback_page(f,result)
    except Exception:
        f['status']='failed';f.pop('verifier',None)
        # Web must be able to start again after an error.
        if not f['native']:return web.Response(status=303,headers={'Location':'/?account=1#socialError=1','Cache-Control':'no-store'})
        return callback_page()

def flow(m):
    sweep()
    if m.get('auth'):raise ValueError('Log eerst uit.')
    state=m.get('flow');ticket=m.get('ticket')
    if not isinstance(state,str) or not isinstance(ticket,str) or len(ticket)>100:raise ValueError(ERROR)
    f=FLOWS.get(state)
    if not f or f['device']!=m.get('device') or not hmac.compare_digest(f['ticket'],digest(ticket)):raise ValueError(ERROR)
    return state,f

def complete(state,f,address):
    nonce=secrets.token_urlsafe(24)
    registry.register(auth.owner(address),address,f['device'],nonce)
    token=auth.signed_device_session(address,f['device'],nonce)
    FLOWS.pop(state,None)
    return {'auth':token}

async def endpoint(action,m,ip):
    if action=='socialStart':return start(m,ip)
    state,f=flow(m)
    if action=='socialCancel':
        FLOWS.pop(state,None);return {'ok':True}
    if action=='socialFinish':
        auth.limit('social-finish:'+ip,30,900)
        if f['status']!='verified':raise ValueError('Rond eerst de aanmelding af in je browser.')
        result=m.get('result')
        if not isinstance(result,str) or len(result)>30 or not hmac.compare_digest(digest(result.strip().upper()),f['result']):
            f['tries']+=1
            if f['tries']>=5:FLOWS.pop(state,None)
            raise ValueError('Onjuiste voltooiingscode.')
        address=registry.social_email(f['provider'],f['identity'])
        if address:return complete(state,f,address)
        f['status']='link';f.pop('result',None)
        return {'link':True}
    if f['status']!='link':raise ValueError(ERROR)
    if action=='socialLinkStart':
        if f.get('sending'):raise ValueError('Er wordt al een code verzonden.')
        address=auth.email(m.get('email'));f['sending']=True
        try:
            challenge=await auth.start(address,ip,f['device'])
            if FLOWS.get(state) is not f or f['until']<=time.monotonic():raise ValueError(ERROR)
            f.update(challenge=challenge,email=address)
            return {'ok':True}
        finally:f['sending']=False
    if action=='socialLinkConfirm':
        if f.get('sending') or not f.get('challenge'):raise ValueError('Vraag eerst een inlogcode aan.')
        token=auth.confirm(f['challenge'],m.get('code'),ip,f['device'])
        # This OTP belongs to this provider-link attempt and email/device.
        registry.social_link(f['provider'],f['identity'],f['email'])
        FLOWS.pop(state,None)
        return {'auth':token}
    raise ValueError(ERROR)
