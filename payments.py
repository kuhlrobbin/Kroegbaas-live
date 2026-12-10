"""Mollie checkout with explicit live gate and isolated test/live entitlements."""
import mailauth as auth
import registry
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlparse
import os, json, hmac, hashlib, base64, secrets, re, asyncio, time
from decimal import Decimal
from aiohttp import web, ClientSession, ClientTimeout
KEY=os.getenv('MOLLIE_API_KEY','')
LIVE=KEY.startswith('live_')
DEMO=os.getenv('KB_DEMO','0')=='1' and not LIVE
ENABLED=(KEY.startswith('test_') and (DEMO or bool(registry.PATH))) or (LIVE and os.getenv('KB_DEMO','0')=='0' and bool(registry.PATH) and auth.READY and os.getenv('KB_LIVE_READY')=='1' and os.getenv('KB_PUBLIC_URL','').startswith('https://') and len(os.getenv('KB_ADMIN_SECRET',''))>=32 and len(os.getenv('KB_ORDER_SECRET',''))>=32)
PAY_MODE='live' if LIVE else 'test'
APP_ID='kb-v18-live' if LIVE else 'kb-v10-test'
PROOF_PREFIX='kblive' if LIVE else 'kbtest'
SIGN=hashlib.sha256(('kb-v18-live:'+os.getenv('KB_ORDER_SECRET','') if LIVE else 'kb-v10-test-only:'+KEY).encode()).digest()
ORDER_LOCKS={}
OPEN_ORDERS={}
MAIL_SENT={}
API='https://api.mollie.com/v2/payments'
BASE=995; PACK=299; ULTIMATE=1995; QUIZ=995
PACKS=[]
GIFT_CHECK=lambda x:None

def configure(packs,gift_check):
    global PACKS,GIFT_CHECK
    PACKS=list(packs);GIFT_CHECK=gift_check

def seal(d):
    raw=base64.urlsafe_b64encode(json.dumps(d,separators=(',',':'),sort_keys=True).encode()).decode().rstrip('=')
    return PROOF_PREFIX+'.'+raw+'.'+hmac.new(SIGN,raw.encode(),hashlib.sha256).hexdigest()
def unseal(s,kind):
    if not ENABLED or not isinstance(s,str) or len(s)>15000:raise ValueError('Ongeldig aankoopbewijs.')
    parts=s.split('.')
    if len(parts)!=3 or parts[0]!=PROOF_PREFIX or not hmac.compare_digest(parts[2],hmac.new(SIGN,parts[1].encode(),hashlib.sha256).hexdigest()):raise ValueError('Ongeldig aankoopbewijs.')
    try:d=json.loads(base64.urlsafe_b64decode(parts[1]+'='*(-len(parts[1])%4)))
    except Exception:raise ValueError('Ongeldig aankoopbewijs.')
    if d.get('kind')!=kind:raise ValueError('Ongeldig aankoopbewijs.')
    return d

def money(c):return {'currency':'EUR','value':f'{c//100}.{c%100:02d}'}
def cents(x):
    if not x:return 0
    if x.get('currency')!='EUR':raise ValueError('Ongeldige valuta.')
    return int(Decimal(x['value'])*100)
def digest(ids):return hashlib.sha256(','.join(ids).encode()).hexdigest()
def bound_gift(code,address):
    secret=os.getenv('KB_GIFT_SECRET','')
    expected='gift_e_'+hmac.new(secret.encode(),auth.email(address).encode(),hashlib.sha256).hexdigest()[:40]
    return len(secret)>=32 and GIFT_CHECK(code)==expected

def blank(root=None,gift='',owner=''):
    return dict(root=root or 'p_'+secrets.token_urlsafe(18),gift=gift,ids=[],base=bool(gift),packs=[],quiz=False,credit=BASE if gift else 0,owner=owner)
def public(s):return {k:s[k] for k in ('base','packs','quiz','credit')}
def quote(s,pack):
    if pack=='Basis':return None if s['base'] else BASE
    if pack=='Ultimate':return None if s['base'] and len(s['packs'])==len(PACKS) else max(1,ULTIMATE-s['credit'])
    if not s['base']:raise ValueError('Koop eerst het basisspel.')
    if pack=='Grote Kroegquiz':return None if s['quiz'] else QUIZ
    if pack not in PACKS:raise ValueError('Onbekend pakket.')
    return None if pack in s['packs'] else min(PACK,ULTIMATE-s['credit'])
def grant(s,pack,amount):
    if pack=='Grote Kroegquiz':s['quiz']=True;return
    s['base']=True;s['credit']+=amount
    if pack in PACKS:s['packs'].append(pack)
    if pack=='Ultimate' or s['credit']>=ULTIMATE:s['packs']=PACKS.copy()

def gift_grant(s,pack):
    if pack=='Basis':
        if not s['base']:s['base']=True;s['credit']+=BASE
    elif pack=='Ultimate':grant(s,'Ultimate',max(0,ULTIMATE-s['credit']))
    elif pack=='Grote Kroegquiz':s['quiz']=True

def receipt(s):return seal(dict(kind='receipt',root=s['root'],gift=s['gift'],ids=s['ids'],owner=s.get('owner','')))
async def mollie(method,pid='',body=None,idempotency=None,query=''):
    if not ENABLED:raise ValueError('Betalingen zijn nog niet ingeschakeld.')
    if pid and not re.fullmatch(r'tr_[A-Za-z0-9]+',pid):raise ValueError('Ongeldige betaalreferentie.')
    headers={'Authorization':'Bearer '+KEY,'Accept':'application/json'}
    if idempotency:headers['Idempotency-Key']=idempotency
    try:
        async with ClientSession(timeout=ClientTimeout(total=12)) as c:
            async with c.request(method,API+('/'+pid if pid else '')+query,headers=headers,json=body) as r:
                data=await r.json()
                if r.status not in (200,201):raise ValueError('Mollie kon de betaling niet verwerken.')
                return data
    except (asyncio.TimeoutError,OSError):raise ValueError('Mollie is tijdelijk niet bereikbaar. Probeer opnieuw.')

def payment_meta(p):
    md=p.get('metadata')
    if isinstance(md,str):md=json.loads(md)
    if not isinstance(md,dict) or md.get('app')!=APP_ID:raise ValueError('Geen Kroegbaas-betaling.')
    if p.get('mode')!=PAY_MODE:raise ValueError('Verkeerde betaalomgeving.')
    return md

def check_paid(p,s):
    md=payment_meta(p);pack=md.get('pack')
    if md.get('root')!=s['root'] or md.get('prior')!=digest(s['ids']) or md.get('owner','')!=s.get('owner',''):raise ValueError('Aankoopbewijs hoort niet bij deze licentie.')
    if md.get('owner') and not hmac.compare_digest(str(md.get('orderSig','')),order_signature(md,p.get('amount'))):raise ValueError('Ongeldige betaalhandtekening.')
    amount=quote(s,pack)
    if amount is None or amount<=0 or p.get('amount')!=money(amount):raise ValueError('Onjuist aankoopbedrag.')
    if p.get('status')!='paid' or cents(p.get('amountRefunded')) or cents(p.get('amountChargedBack')):raise ValueError('Betaling niet geldig of terugbetaald.')
    if p.get('id') in s['ids']:raise ValueError('Dubbele betaalreferentie.')
    grant(s,pack,amount);s['ids'].append(p['id'])
async def verify(code=''):
    if not code:return blank()
    if GIFT_CHECK(code):return blank(GIFT_CHECK(code),code)
    d=unseal(code,'receipt');gift=d.get('gift','');root=d.get('root');ids=d.get('ids')
    if not isinstance(root,str) or not isinstance(ids,list) or len(ids)>9 or (gift and (not GIFT_CHECK(gift) or (not d.get('owner') and GIFT_CHECK(gift)!=root))):raise ValueError('Ongeldig aankoopbewijs.')
    s=blank(root,gift,d.get('owner',''))
    for pid in ids:check_paid(await mollie('GET',pid),s)
    return s

async def recover(owner,address=None,gift='',check_open=False):
    """Rebuild an email-bound test purchase chain from Mollie, not local disk.
    Bounded pagination, fail closed on provider/scan errors. Gifts with no payment
    need the original gift code; they are not recorded as Mollie purchases.
    """
    found=[];query='?limit=250';seen=set()
    if LIVE and registry.PATH:
        for pid in registry.order_ids(owner):found.append(await mollie('GET',pid))
    else:
        for _ in range(40):
            data=await mollie('GET',query=query)
            for p in data.get('_embedded',{}).get('payments',[]):
                try:
                    md=payment_meta(p)
                    if md.get('owner')==owner:found.append(p)
                except (ValueError,TypeError):pass
            nxt=data.get('_links',{}).get('next')
            if not nxt:break
            u=urlparse(nxt.get('href',''))
            if u.scheme!='https' or u.netloc!='api.mollie.com' or u.path!='/v2/payments' or not u.query or u.query in seen:raise ValueError('Aankoopherstel tijdelijk niet beschikbaar.')
            seen.add(u.query);query='?'+u.query
        else:raise ValueError('Aankoopherstel vereist hulp van De Tapkar; te veel betaalrecords.')
    if registry.PATH:
        if check_open and any(p.get('status') in ('open','pending','authorized') for p in found):raise ValueError('Er staat al een betaling open. Rond deze af of laat hem verlopen.')
        # Provider-signed individual orders are independent: refunding one order
        # does not invalidate later unrelated purchases. A base is still required.
        s=blank(owner,owner=owner)
        for p in found:
            try:
                md=payment_meta(p);pack=md.get('pack');amount=cents(p.get('amount'))
                if md.get('root')!=owner or not hmac.compare_digest(str(md.get('orderSig','')),order_signature(md,p.get('amount'))):continue
                if p.get('status')!='paid' or cents(p.get('amountRefunded')) or cents(p.get('amountChargedBack')) or not 0<amount<=ULTIMATE:continue
                if pack not in ('Basis','Ultimate','Grote Kroegquiz',*PACKS) or p['id'] in s['ids']:continue
                s['ids'].append(p['id'])
                if pack=='Grote Kroegquiz':s['quiz']=True;continue
                s['credit']+=amount
                if pack in ('Basis','Ultimate'):s['base']=True
                if pack=='Ultimate':s['packs']=PACKS.copy()
                elif pack in PACKS and pack not in s['packs']:s['packs'].append(pack)
            except (ValueError,TypeError,KeyError):continue
        for g in registry.grants(owner):gift_grant(s,g['pack'])
        s['credit']=min(ULTIMATE,s['credit'])
        if s['base'] and s['credit']>=ULTIMATE:s['packs']=PACKS.copy()
        return s
    # A signed email-bound gift may be retained in payment metadata after an upgrade.
    if address:
        for p in found:
            md=payment_meta(p);g=md.get('gift','')
            if g and bound_gift(g,address) and p.get('status')=='paid' and not cents(p.get('amountRefunded')) and not cents(p.get('amountChargedBack')):
                gift=g;break
    if gift and (not address or not bound_gift(gift,address)):raise ValueError('Deze cadeaucode hoort niet bij jouw e-mailadres.')
    # Prefer the paid base chain if present; never merge incompatible purchase chains.
    if any(payment_meta(p).get('pack') in ('Basis','Ultimate') and not payment_meta(p).get('gift') and p.get('status')=='paid' and not cents(p.get('amountRefunded')) for p in found):gift=''
    if check_open and any(p.get('status') in ('open','pending','authorized') for p in found):raise ValueError('Er staat al een betaling open. Rond deze af of laat hem verlopen; neem bij problemen contact op.')
    s=blank(owner,gift,owner)
    # Paid purchases issued with the email-bound root; never accept foreign or stale branches.
    remaining=sorted(found,key=lambda p:(p.get('createdAt',''),p.get('id','')))
    for _ in range(9):
        for p in remaining:
            try:check_paid(p,s)
            except (ValueError,TypeError):continue
            remaining.remove(p);break
        else:break
    return s

def session_for(m):
    if auth.READY:return auth.session(m.get('auth'),m.get('device'))
    if not DEMO:raise ValueError('E-mailverificatie ontbreekt; aankopen zijn nog niet beschikbaar.')
    return None

async def authorized(proof,token,device=None):
    if registry.PATH:
        buyer=auth.session(token,device)
        if proof:
            d=unseal(proof,'receipt')
            if d.get('owner')!=buyer['owner']:raise ValueError('Dit aankoopbewijs hoort niet bij jouw e-mailadres.')
        return await recover(buyer['owner'],buyer['email'])
    s=await verify(proof)
    if auth.READY:
        buyer=auth.session(token,device)
        if proof.startswith('gift_') and bound_gift(proof,buyer['email']):return blank(buyer['owner'],proof,buyer['owner'])
        if s.get('gift') and not bound_gift(s['gift'],buyer['email']):raise ValueError('Deze cadeaucode hoort niet bij jouw e-mailadres.')
        if s.get('owner')!=buyer['owner']:raise ValueError('Dit aankoopbewijs hoort niet bij jouw geverifieerde e-mailadres.')
    return s

def order_signature(md,amount):
    data={k:v for k,v in md.items() if k!='orderSig'}
    return hmac.new(SIGN,json.dumps([data,amount],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode(),hashlib.sha256).hexdigest()

RECEIPT_LOCK=asyncio.Lock()
async def send_receipt(buyer,s,p):
    async with RECEIPT_LOCK:return await _send_receipt(buyer,s,p)
async def _send_receipt(buyer,s,p):
    if not buyer:return
    now=time.monotonic()
    for key,stamp in list(MAIL_SENT.items()):
        if now-stamp>86400:MAIL_SENT.pop(key,None)
    if p['id'] in MAIL_SENT or registry.PATH and registry.receipt_sent(p['id']):return
    md=payment_meta(p);ref=p['id'];url=os.getenv('KB_PUBLIC_URL','https://kroegbaas-live.onrender.com').rstrip('/')
    prefix='Bedankt voor je aankoop!' if LIVE else 'TESTAANKOOP – geen echte afschrijving.'
    rawdate=p.get('paidAt') or p.get('createdAt') or ''
    try:date=datetime.fromisoformat(rawdate.replace('Z','+00:00')).astimezone(ZoneInfo('Europe/Amsterdam')).strftime('%d-%m-%Y %H:%M')
    except (ValueError,TypeError):date='—'
    text=f"{prefix}\nProduct: {md['pack']}\nPrijs incl. btw: € {p['amount']['value'].replace(chr(46),chr(44))}\nBetaalreferentie: {ref}\nDatum: {date}\n\nActiveer of herstel je aankoop via Mijn aankopen en de eenmalige e-mailcode: {url}/?shop=1\nEenmalige digitale toegang, geen abonnement of verzending. Eén actieve spellobby per licentie. Medespelers spelen gratis mee. Internet en actuele browser nodig. Consumenten behouden de bedenktijd van 14 dagen na de overeenkomst; bij geldige herroeping volgt terugbetaling binnen 14 dagen via de oorspronkelijke betaalmethode. Geen muziekstreamingabonnement of muziekrechten inbegrepen. Wettelijke consumentenrechten blijven gelden.\nVoorwaarden: {url}/informatie.html#voorwaarden\nHerroepen: {url}/herroepen.html\nContact: info@de-tapkar.nl\n"
    await auth.send(buyer['email'],'Kroegbaas – bedankt voor je aankoop' if LIVE else 'Kroegbaas – bevestiging testbestelling',text,'kb-receipt-'+ref)
    MAIL_SENT[ref]=now
    if registry.PATH:registry.mark_receipt(ref)

# Temporary rate limiting only. No customer data or payment keys in logs.
RATE={}
def throttle(req):
    now=time.monotonic();ip=req.remote or 'unknown'
    if len(RATE)>1000:RATE.clear()
    old=[x for x in RATE.get(ip,[]) if now-x<60]
    if len(old)>=30:raise ValueError('Even wachten en opnieuw proberen.')
    RATE[ip]=old+[now]
MUTATION_LOCK=asyncio.Lock()
async def endpoint(req):
    if req.match_info['action'] in ('start','giftRedeem'):
        async with MUTATION_LOCK:return await _endpoint(req)
    return await _endpoint(req)

async def _endpoint(req):
    try:
        throttle(req)
        origin=req.headers.get('Origin')
        if origin and origin not in ('https://'+req.host,'http://'+req.host):raise ValueError('Open de winkel op de Kroegbaas-server.')
        m=await req.json();action=req.match_info['action'];ip=req.remote or 'unknown'
        if action=='config':return web.json_response({'enabled':ENABLED and (DEMO or auth.READY),'emailEnabled':auth.READY,'demo':DEMO,'live':LIVE and ENABLED,'registry':bool(registry.PATH),'paymentMode':PAY_MODE})
        if action in ('emailStart','emailConfirm') and not registry.PATH and not DEMO:raise ValueError('Permanente registratie nog niet aangesloten.')
        if action=='emailStart':return web.json_response({'challenge':await auth.start(m.get('email'),ip,m.get('device'))})
        if action=='emailConfirm':return web.json_response({'auth':auth.confirm(m.get('challenge'),m.get('code'),ip,m.get('device'))})
        if action=='logout':
            t=m.get('auth');auth.session(t,m.get('device'));auth.revoke(t,m.get('device'))
            return web.json_response({'ok':True})
        if action=='giftRedeem':
            if not registry.PATH or not ENABLED:raise ValueError('Cadeauregister of betaalomgeving nog niet aangesloten.')
            buyer=auth.session(m.get('auth'),m.get('device'));code=str(m.get('code',''))[:150]
            g=registry.lookup(code,buyer['owner'])
            if g['redeemed'] is not None:raise ValueError('Deze cadeaucode is al gebruikt.')
            s=await recover(buyer['owner'],buyer['email'],check_open=True)
            if g['pack']=='Grote Kroegquiz' and not s['base']:raise ValueError('Activeer eerst het basisspel.')
            if quote(s,g['pack']) is None:raise ValueError('Dit pakket is al in bezit.')
            registry.redeem(code,buyer['owner']);s=await recover(buyer['owner'],buyer['email'])
            return web.json_response({'license':receipt(s),**public(s)})
        if action=='devices':
            buyer=auth.session(m.get('auth'),m.get('device'));return web.json_response({'count':len(registry.devices(buyer['owner'])) if registry.PATH else 1,'max':2,'email':buyer['email']})
        if action=='giftBackup':
            if registry.PATH:raise ValueError('Gebruik Mijn aankopen voor jouw cadeaupakket.')
            buyer=auth.session(m.get('auth'),m.get('device'));proof=m.get('license','')
            if not isinstance(proof,str) or not bound_gift(proof,buyer['email']):raise ValueError('Ongeldige of niet gekoppelde cadeaucode.')
            await auth.send(buyer['email'],'Kroegbaas – jouw cadeaucode',f'Bewaar deze persoonlijke code: {proof}\nActiveer in de muziekwinkel na e-mailverificatie.','kb-gift-'+buyer['owner'])
            return web.json_response({'ok':True})
        if action=='emailRestore':
            buyer=auth.session(m.get('auth'),m.get('device'));s=await recover(buyer['owner'],buyer['email']);return web.json_response({'license':receipt(s) if s['base'] else '',**public(s)})
        if action=='withdraw':
            buyer_email=auth.email(m.get('email'));customer=str(m.get('name','')).strip()[:150];ref=str(m.get('reference','')).strip()[:200]
            if not customer or not ref or m.get('confirm') is not True:raise ValueError('Vul je naam en bestelreferentie in en bevestig de herroeping.')
            auth.limit('withdraw:'+ip,5,3600);ident=hashlib.sha256((buyer_email+'|'+ref).encode()).hexdigest();now=time.strftime('%Y-%m-%d %H:%M UTC',time.gmtime())
            body=f'Herroeping ontvangen: {now}\nNaam: {customer}\nE-mail: {buyer_email}\nBestelreferentie: {ref}\nDe klant verklaart de aankoop te herroepen.'
            await auth.send(auth.SUPPORT,'Kroegbaas – herroepingsverzoek',body)
            await auth.send(buyer_email,'Kroegbaas – ontvangstbevestiging herroeping',body+'\nDe Tapkar behandelt je verzoek. Contact: info@de-tapkar.nl.')
            return web.json_response({'ok':True,'reference':ref})
        if action=='status':
            if registry.PATH:
                buyer=auth.session(m['auth'],m.get('device')) if m.get('auth') else None
                s=await authorized('',m['auth'],m.get('device')) if buyer else blank()
                return web.json_response({'enabled':ENABLED and auth.READY,'emailEnabled':auth.READY,**public(s)})
            proof=m.get('license','');
            if auth.READY and m.get('auth'):auth.session(m['auth'],m.get('device'))
            s=await verify(proof) if not auth.READY or not proof else await authorized(proof,m.get('auth'),m.get('device'));return web.json_response({'enabled':ENABLED and (DEMO or auth.READY),'emailEnabled':auth.READY,**public(s)})
        if not ENABLED:raise ValueError('Betalingen zijn nog niet ingeschakeld.')
        if action=='start':
            proof=m.get('license','')
            guest=auth.READY and not m.get('auth')
            if guest:
                if proof or m.get('pack') not in ('Basis','Ultimate'):raise ValueError('Log in met een geldig basisspel om een uitbreiding te kopen.')
                address=auth.email(m.get('email'));auth.limit('guest:'+ip,8,3600)
                buyer={'email':address,'owner':auth.owner(address)}
            else:buyer=session_for(m)
            if buyer and m.get('termsAccepted') is not True:raise ValueError('Accepteer eerst de voorwaarden.')
            if buyer:
                # New email-bound purchases are reconstructed from the payment provider.
                gift=''
                if proof and not registry.PATH:
                    old=await authorized(proof,m.get('auth'),m.get('device'));gift=old['gift']
                s=await recover(buyer['owner'],buyer['email'],gift,check_open=True)
            else:s=await verify(proof)
            if guest and s['base']:raise ValueError('Log in via Mijn aankopen om je aankooprechten en upgradeprijs te controleren.')
            pack=m.get('pack');cost=quote(s,pack)
            if cost is None:raise ValueError('Dit pakket is al in bezit.')
            nonce=m.get('nonce','')
            if not isinstance(nonce,str) or not re.fullmatch(r'[A-Za-z0-9_-]{20,100}',nonce):raise ValueError('Ongeldige bestelcode.')
            # Keep first-purchase identity stable on a retried request.
            if not buyer and not s['base'] and not s['ids']:s['root']='p_'+hashlib.sha256(nonce.encode()).hexdigest()[:32]
            md=dict(app=APP_ID,root=s['root'],owner=s.get('owner',''),gift=s.get('gift',''),prior=digest(s['ids']),pack=pack,terms='2026-12-10-v12' if m.get('termsAccepted') is True else 'demo',nonce=hashlib.sha256(nonce.encode()).hexdigest())
            base_url=os.getenv('KB_PUBLIC_URL','https://kroegbaas-live.onrender.com').rstrip('/');url=base_url+'/?checkout=1'
            if buyer:
                md['buyerEmail']=buyer['email'];md['orderSig']=order_signature(md,money(cost))
            # Same owner and purchase state can have only one open checkout in this process.
            if buyer:
                old=OPEN_ORDERS.get(s['root'])
                if old:
                    prior=await mollie('GET',old)
                    if prior.get('status') in ('open','pending','authorized'):raise ValueError('Er is al een betaling open. Rond deze af of annuleer hem bij Mollie.')
                if s['root'] in ORDER_LOCKS:raise ValueError('Er wordt al een bestelling aangemaakt.')
                ORDER_LOCKS[s['root']]=True
            try:
                p=await mollie('POST',body=dict(amount=money(cost),description=('Kroegbaas - ' if LIVE else 'Kroegbaas TEST - ')+pack,redirectUrl=url,webhookUrl=base_url+'/api/mollie/webhook',metadata=md),idempotency=hashlib.sha256((s['root']+digest(s['ids'])+pack+nonce).encode()).hexdigest())
                if buyer:
                    OPEN_ORDERS[s['root']]=p['id']
                    if registry.PATH:registry.order(buyer['owner'],p['id'])
            finally:ORDER_LOCKS.pop(s['root'],None)
            checkout=p['_links']['checkout']['href']
            if not checkout.startswith('https://'):raise ValueError('Ongeldige betaalpagina.')
            return web.json_response(dict(checkout=checkout,pending=seal(dict(kind='pending',id=p['id'],nonce=md['nonce'],previous=receipt(s)))))
        if action=='finish':
            buyer=session_for(m) if not auth.READY or m.get('auth') else None;d=unseal(m.get('pending'),'pending')
            if registry.PATH:
                p=await mollie('GET',d['id']);md=payment_meta(p);prior=unseal(d['previous'],'receipt')
                address=auth.email(md.get('buyerEmail'))
                if auth.owner(address)!=prior.get('owner') or md.get('owner')!=prior.get('owner') or md.get('nonce')!=d['nonce'] or not hmac.compare_digest(str(md.get('orderSig','')),order_signature(md,p.get('amount'))):raise ValueError('Ongeldig bestelbewijs.')
                if buyer and buyer['owner']!=md['owner']:raise ValueError('Bestelbewijs hoort bij een ander e-mailadres.')
                if p.get('status')!='paid':return web.json_response({'status':p.get('status','unknown'),'checkout':p.get('_links',{}).get('checkout',{}).get('href','')})
                registry.order(md['owner'],p['id']);s=await recover(md['owner'],address)
                if p['id'] not in s['ids']:raise ValueError('Betaling niet geldig of terugbetaald; neem contact op.')
                OPEN_ORDERS.pop(md['owner'],None);mail_sent=False
                try:await send_receipt({'email':address},s,p);mail_sent=True
                except ValueError:pass
                if not buyer:
                    challenge=''
                    try:challenge=await auth.start(address,ip,m.get('device'))
                    except ValueError:pass
                    return web.json_response({'status':'paid','needsVerification':True,'mailSent':mail_sent,'challenge':challenge,'email':address,'pack':md['pack']})
                return web.json_response({'status':'paid','license':receipt(s),'mailSent':mail_sent,'reference':p['id'],'pack':md['pack'],**public(s)})
            s=await verify(d['previous'])
            if buyer and (s.get('owner')!=buyer['owner'] or (s.get('gift') and not bound_gift(s['gift'],buyer['email']))):raise ValueError('Dit bestelbewijs hoort niet bij jouw e-mailadres.')
            p=await mollie('GET',d['id']);md=payment_meta(p)
            if md.get('nonce')!=d['nonce']:raise ValueError('Ongeldig bestelbewijs.')
            if p.get('status')!='paid':
                link=p.get('_links',{}).get('checkout',{}).get('href','')
                return web.json_response(dict(status=p.get('status','unknown'),checkout=link if isinstance(link,str) and link.startswith('https://') else ''))
            check_paid(p,s);mail_sent=False
            if auth.READY and not buyer:
                address=auth.email(md.get('buyerEmail'))
                if auth.owner(address)!=s['owner'] or not hmac.compare_digest(str(md.get('orderSig','')),order_signature(md,p.get('amount'))):raise ValueError('Ongeldig bestelbewijs.')
                if OPEN_ORDERS.get(s['root'])==p['id']:OPEN_ORDERS.pop(s['root'],None)
                try:await send_receipt({'email':address},s,p);mail_sent=True
                except ValueError:pass
                challenge=''
                try:challenge=await auth.start(address,ip,m.get('device'))
                except ValueError:pass
                return web.json_response(dict(status='paid',needsVerification=True,mailSent=mail_sent,challenge=challenge,email=address,pack=md['pack']))
            if OPEN_ORDERS.get(s['root'])==p['id']:OPEN_ORDERS.pop(s['root'],None)
            try:
                await send_receipt(buyer,s,p);mail_sent=bool(buyer)
            except ValueError:pass
            return web.json_response(dict(status='paid',license=receipt(s),mailSent=mail_sent,reference=p['id'],pack=md['pack'],**public(s)))
        raise ValueError('Onbekende actie.')
    except (ValueError,TypeError,KeyError,AttributeError) as e:return web.json_response({'error':str(e)[:180]},status=400)
    except Exception:return web.json_response({'error':'Betaalcontrole tijdelijk niet beschikbaar.'},status=503)

async def webhook(req):
    """Mollie posts an ID only. Confirm payment and own signed order via API.
    No unlock based on callback or browser redirect alone. Retry mail failures.
    """
    if not ENABLED:return web.Response(status=503)
    try:
        data=await req.post();pid=data.get('id','')
        if not isinstance(pid,str) or not re.fullmatch(r'tr_[A-Za-z0-9]+',pid):return web.Response(status=400)
        throttle(req);p=await mollie('GET',pid)
    except Exception:return web.Response(status=503)
    try:md=payment_meta(p)
    except (ValueError,TypeError):return web.Response(status=200)
    if not md.get('owner'):return web.Response(status=200)
    try:
        address=auth.email(md.get('buyerEmail'))
        if auth.owner(address)!=md['owner'] or not hmac.compare_digest(str(md.get('orderSig','')),order_signature(md,p.get('amount'))):return web.Response(status=200)
        if registry.PATH:registry.order(md['owner'],p['id'])
        if p.get('status')=='paid' and not cents(p.get('amountRefunded')) and not cents(p.get('amountChargedBack')):await send_receipt({'email':address},None,p)
        return web.Response(status=200)
    except Exception:return web.Response(status=503)
