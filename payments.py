"""Mollie checkout with explicit live gate and isolated test/live entitlements."""
import mailauth as auth
import registry
import socialauth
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
TERMS_VERSION='2026-12-25-v1'
ACCESS_INFO='Eenmalige betaling: minimaal 6 maanden toegang vanaf aankoop. Daarna geen extra kosten zolang De Kroegbaas operationeel is. Geen abonnement of automatische verlenging.'
BASE=799; PACK=199; ULTIMATE=1499; QUIZ=999; SOLO=499; ALLIN=2499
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
    return dict(root=root or 'p_'+secrets.token_urlsafe(18),gift=gift,ids=[],base=bool(gift),packs=[],quiz=False,solo=False,allin=False,allinCredit=0,quizCredit=0,soloCredit=0,credit=BASE if gift else 0,owner=owner)
def complete_group(s):return s['base'] and set(s['packs'])>=set(PACKS)
def allin_credit(s):
    return (ULTIMATE if complete_group(s) else min(ULTIMATE,s['credit']))+(min(QUIZ,s.get('quizCredit',0)) if s['quiz'] else 0)+(min(SOLO,s.get('soloCredit',0)) if s['solo'] else 0)+s.get('allinCredit',0)
def public(s):
    out={k:s[k] for k in ('base','packs','quiz','solo','credit')}
    out['allin']=complete_group(s) and s['quiz'] and s['solo']
    if auth.is_review_owner(s.get('owner')):out['review']=True
    out['prices']={p:quote(s,p) for p in ('Basis','Ultimate','Grote Kroegquiz','Kraak de Hit','All-in',*PACKS) if p not in PACKS or s['base']}
    return out
def entitlement_names(s):
    return sorted(set((['Basis'] if s['base'] else [])+s['packs']+(['Grote Kroegquiz'] if s['quiz'] else [])+(['Kraak de Hit'] if s['solo'] else [])))

def apply_manual(s,grants):
    # Manual access is separate from monetary credits and never changes paid orders.
    if not grants:return s
    original=dict(s,packs=s['packs'].copy())
    s['base']=s['base'] or 'Basis' in grants
    s['packs']=sorted(set(s['packs'])|set(grants).intersection(PACKS))
    s['quiz']=s['quiz'] or 'Grote Kroegquiz' in grants
    s['solo']=s['solo'] or 'Kraak de Hit' in grants
    s['adminOriginal']=original
    return s

def quote(s,pack):
    price_state=s.get('adminOriginal',s)
    if pack=='Kraak de Hit':return None if s['solo'] else SOLO
    if pack=='Grote Kroegquiz':return None if s['quiz'] else QUIZ
    if pack=='All-in':
        if complete_group(s) and s['quiz'] and s['solo']:return None
        return max(1,ALLIN-allin_credit(price_state))
    if pack=='Basis':return None if s['base'] else BASE
    if pack=='Ultimate':return None if complete_group(s) else max(1,ULTIMATE-price_state['credit'])
    if not s['base']:raise ValueError('Koop eerst het basisspel.')
    if pack not in PACKS:raise ValueError('Onbekend pakket.')
    return None if pack in s['packs'] else max(1,min(PACK,ULTIMATE-price_state['credit']))
def grant(s,pack,amount):
    if pack=='All-in':s.update(base=True,packs=PACKS.copy(),quiz=True,solo=True,allin=True,credit=ULTIMATE,quizCredit=QUIZ,soloCredit=SOLO);return
    if pack=='Kraak de Hit':s['solo']=True;s['soloCredit']=max(s.get('soloCredit',0),amount);return
    if pack=='Grote Kroegquiz':s['quiz']=True;s['quizCredit']=max(s.get('quizCredit',0),amount);return
    s['base']=True;s['credit']+=amount
    if pack in PACKS and pack not in s['packs']:s['packs'].append(pack)
    if pack=='Ultimate' or s['credit']>=ULTIMATE:s['packs']=PACKS.copy()
def gift_grant(s,pack):
    if pack=='Basis':
        if not s['base']:s['base']=True;s['credit']+=BASE
    elif pack=='Ultimate':grant(s,'Ultimate',max(0,ULTIMATE-s['credit']))
    elif pack=='Grote Kroegquiz':grant(s,pack,QUIZ)
    elif pack=='Kraak de Hit':grant(s,pack,SOLO)
    elif pack=='All-in':grant(s,pack,0)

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
    if amount is None or amount<=0 or p.get('amount')!=money(amount):
        old=cents(p.get('amount'));legacy={'Basis':995,'Grote Kroegquiz':995,'Kraak de Hit':499,'Ultimate':max(1,1995-s['credit'])}
        if pack in PACKS:legacy[pack]=min(299,max(1,1995-s['credit']))
        if old!=legacy.get(pack):raise ValueError('Onjuist aankoopbedrag.')
        amount=old
    if p.get('status')!='paid' or cents(p.get('amountRefunded')) or cents(p.get('amountChargedBack')):raise ValueError('Betaling niet geldig of terugbetaald.')
    if p.get('id') in s['ids']:raise ValueError('Dubbele betaalreferentie.')
    grant(s,pack,amount);s['ids'].append(p['id'])
async def verify(code=''):
    if not code:return blank()
    if GIFT_CHECK(code):return blank(GIFT_CHECK(code),code)
    d=unseal(code,'receipt');gift=d.get('gift','');root=d.get('root');ids=d.get('ids')
    if not isinstance(root,str) or not isinstance(ids,list) or len(ids)>10 or (gift and (not GIFT_CHECK(gift) or (not d.get('owner') and GIFT_CHECK(gift)!=root))):raise ValueError('Ongeldig aankoopbewijs.')
    s=blank(root,gift,d.get('owner',''))
    for pid in ids:check_paid(await mollie('GET',pid),s)
    return s

# Google Play one-time products. Store stays disabled until Play Console is configured.
PLAY_PRODUCTS={'kraak_de_hit_2026':'Kraak de Hit','het_kroegspel':'Basis','grote_kroegquiz':'Grote Kroegquiz','kroegspel_ultimate':'Ultimate','kroegbaas_all_in':'All-in','hollands':'Hollands','piratenhits':'Piratenhits / Geheime Zender','feest_fout':'Feest & fout','retro_60_80':'60s–80s','nineties_90_00':'90s & 00s','modern_2010_nu':'2010–nu','kerst':'Kerst'}
PLAY_PACKAGE='nl.detapkar.kroegbaas'
def play_enabled():
    return bool(LIVE and ENABLED and registry.PATH and auth.READY and os.getenv('KB_PLAY_BILLING_ENABLED')=='1' and os.getenv('KB_PLAY_SERVICE_ACCOUNT_JSON'))
def play_account(owner):
    return hashlib.sha256(('kb-play:'+owner).encode()).hexdigest()
async def play_provider(sku,token,ack=False):
    import asyncio
    from urllib.parse import quote as urlquote
    if sku not in PLAY_PRODUCTS or not isinstance(token,str) or not 1<=len(token)<=2048:raise ValueError('Ongeldig Google Play-aankoopbewijs.')
    if not os.getenv('KB_PLAY_SERVICE_ACCOUNT_JSON'):raise ValueError('Google Play-aankoopcontrole is tijdelijk niet beschikbaar.')
    def get_access():
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request
        import google.auth
        cred=service_account.Credentials.from_service_account_info(json.loads(os.environ['KB_PLAY_SERVICE_ACCOUNT_JSON']),scopes=['https://www.googleapis.com/auth/androidpublisher'])
        cred.refresh(Request())
        return cred.token
    try:
        access=await asyncio.to_thread(get_access)
        url='https://androidpublisher.googleapis.com/androidpublisher/v3/applications/'+PLAY_PACKAGE+'/purchases/products/'+urlquote(sku,safe='')+'/tokens/'+urlquote(token,safe='')+(':acknowledge' if ack else '')
        async with ClientSession(timeout=ClientTimeout(total=15)) as client:
            async with client.request('POST' if ack else 'GET',url,headers={'Authorization':'Bearer '+access},json={} if ack else None) as response:
                if response.status in (404,410) and not ack:return None
                if response.status not in (200,204):raise ValueError('Google Play-aankoopcontrole is tijdelijk niet beschikbaar.')
                return {} if ack else await response.json()
    except Exception:
        raise ValueError('Google Play-aankoopcontrole is tijdelijk niet beschikbaar.') from None
def play_valid(record,owner):
    return bool(record and record.get('purchaseState')==0 and record.get('consumptionState')==0 and record.get('quantity',1)==1 and record.get('refundableQuantity',1)!=0 and hmac.compare_digest(str(record.get('obfuscatedExternalAccountId','')),play_account(owner)) and (record.get('purchaseType')!=0 or owner in os.getenv('KB_PLAY_TEST_OWNERS','').split(',')))
def play_rows(owner):
    with registry.tx() as c:
        return [dict(row) for row in c.execute('SELECT sku,token FROM play_purchases WHERE mode=? AND owner=?',(registry.MODE,owner)).fetchall()]
def play_store(owner,sku,token):
    token_hash=hashlib.sha256(token.encode()).hexdigest()
    with registry.tx() as c:
        old=c.execute('SELECT owner,sku FROM play_purchases WHERE mode=? AND hash=?',(registry.MODE,token_hash)).fetchone()
        if old and (old['owner']!=owner or old['sku']!=sku):raise ValueError('Deze aankoop is aan een ander account gekoppeld.')
        if not old:c.execute('INSERT INTO play_purchases(mode,hash,owner,sku,token,stamp) VALUES(?,?,?,?,?,?)',(registry.MODE,token_hash,owner,sku,token,time.time()))
async def play_entitlements(s,owner):
    if not LIVE:return s
    rows=play_rows(owner)
    packs=set()
    for row in rows:
        record=await play_provider(row['sku'],row['token'])
        if play_valid(record,owner) and record.get('acknowledgementState')==1:packs.add(PLAY_PRODUCTS[row['sku']])
    if 'All-in' in packs:gift_grant(s,'All-in');return s
    for pack in ('Basis','Ultimate','Kraak de Hit','Grote Kroegquiz'):
        if pack in packs:gift_grant(s,pack)
    # No extra content granted based on Play prices, which vary by currency.
    if s['base']:s['packs']=sorted(set(s['packs'])|packs.intersection(PACKS))
    return s
async def play_endpoint(action,m):
    if action=='playConfig':return {'enabled':play_enabled(),'emailEnabled':auth.READY,'socialProviders':socialauth.available(),'reviewEnabled':auth.review_enabled(),'products':PLAY_PRODUCTS,'termsVersion':TERMS_VERSION}
    buyer=auth.session(m.get('auth'),m.get('device'));owner=buyer['owner']
    if buyer.get('review'):raise ValueError('Beoordelaarsaccount: geen echte betalingen of aankoopherstel.')
    sku=m.get('sku');token=m.get('token')
    if not isinstance(sku,str) or sku not in PLAY_PRODUCTS:raise ValueError('Onbekend Google Play-product.')
    if action=='playPrepare':
        if not play_enabled():raise ValueError('Google Play-verkoop is nog niet geopend.')
        if m.get('termsVersion')!=TERMS_VERSION or m.get('termsAccepted') is not True:raise ValueError('Lees en accepteer de actuele aankoopvoorwaarden. Vernieuw indien nodig de app.')
        s=await recover(owner,buyer['email'],check_open=True)
        pack=PLAY_PRODUCTS[sku]
        # Fixed-price bundles must not double-charge existing purchases.
        if pack=='Ultimate' and (s['base'] or s['packs']) or pack=='All-in' and (s['base'] or s['quiz'] or s['solo'] or s['packs']):raise ValueError('Kies de ontbrekende losse spellen en uitbreidingen.')
        if quote(s,pack) is None:raise ValueError('Dit spel is al in bezit.')
        return {'account':play_account(owner),'sku':sku}
    if action=='playVerify':
        if not LIVE or not registry.PATH:raise ValueError('Google Play-verkoop is nog niet geopend.')
        record=await play_provider(sku,token)
        if not play_valid(record,owner):raise ValueError('Deze Google Play-aankoop is niet betaald of hoort bij een ander account.')
        play_store(owner,sku,token)
        if record.get('acknowledgementState')!=1:await play_provider(sku,token,ack=True)
        s=await recover(owner,buyer['email'])
        return {'license':receipt(s),**public(s)}
    raise ValueError('Onbekende actie.')

async def recover(owner,address=None,gift='',check_open=False):
    """Rebuild an email-bound test purchase chain from Mollie, not local disk.
    Bounded pagination, fail closed on provider/scan errors. Gifts with no payment
    need the original gift code; they are not recorded as Mollie purchases.
    """
    if auth.is_review_owner(owner):
        # Only the separate verified review session can authenticate this namespace.
        if not auth.review_enabled():raise ValueError(auth.SESSION_ERROR)
        s=blank(owner,owner=owner)
        return apply_manual(s,['Basis','Grote Kroegquiz','Kraak de Hit',*PACKS])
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
        s=blank(owner,owner=owner);new_ultimate=0
        for p in found:
            try:
                md=payment_meta(p);pack=md.get('pack');amount=cents(p.get('amount'))
                if md.get('root')!=owner or not hmac.compare_digest(str(md.get('orderSig','')),order_signature(md,p.get('amount'))):continue
                if p.get('status')!='paid' or cents(p.get('amountRefunded')) or cents(p.get('amountChargedBack')) or not 0<amount<=ALLIN:continue
                if pack not in ('Basis','Ultimate','Grote Kroegquiz','Kraak de Hit','All-in',*PACKS) or p['id'] in s['ids']:continue
                s['ids'].append(p['id'])
                if pack=='All-in':s['allinCredit']+=amount;continue
                if pack=='Ultimate' and md.get('priceVersion')=='1.19':new_ultimate+=amount;continue
                if pack=='Grote Kroegquiz':grant(s,pack,amount);continue
                if pack=='Kraak de Hit':
                    if amount==SOLO:grant(s,pack,amount)
                    else:s['ids'].remove(p['id'])
                    continue
                s['credit']+=amount
                if pack in ('Basis','Ultimate'):s['base']=True
                if pack=='Ultimate':s['packs']=PACKS.copy()
                elif pack in PACKS and pack not in s['packs']:s['packs'].append(pack)
            except (ValueError,TypeError,KeyError):continue
        for g in registry.grants(owner):gift_grant(s,g['pack'])
        s['credit']=min(ULTIMATE,s['credit']+new_ultimate)
        if new_ultimate and s['credit']>=ULTIMATE:s['base']=True
        if s['base'] and s['credit']>=ULTIMATE:s['packs']=PACKS.copy()
        if s['allinCredit'] and allin_credit(s)>=ALLIN:grant(s,'All-in',s['allinCredit'])
        return apply_manual(await play_entitlements(s,owner),registry.manual_grants(owner))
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
    for _ in range(10):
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
        if buyer.get('review'):return await recover(buyer['owner'],buyer['email'])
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

def product_name(pack):
    return 'Kraak de Hit – Seizoen 2026' if pack=='Kraak de Hit' else 'All-in (Kraak de Hit seizoen 2026 inbegrepen)' if pack=='All-in' else 'Piratenhits' if pack=='Piratenhits / Geheime Zender' else pack

def analytics_details(pack, price_cents, payment_id=None):
    # Pure, additive analytics metadata; no credentials, email or provider ID.
    if not LIVE or not ENABLED:
        return {}
    try:
        if not isinstance(pack, str) or pack not in ('Basis','Ultimate','All-in','Kraak de Hit','Grote Kroegquiz',*PACKS) or not isinstance(price_cents,int) or price_cents<=0:
            return {}
        label=product_name(pack)
        value=price_cents/100
        data=dict(currency='EUR',value=value,items=[dict(item_id=label,item_name=label,price=value,quantity=1)])
        if payment_id is not None:
            data['transaction_id']='kb_'+hmac.new(SIGN,('analytics:'+payment_id).encode(),hashlib.sha256).hexdigest()
            return {'analyticsPurchase':data}
        return {'analyticsCheckout':data}
    except Exception:
        return {}

def analytics_paid(p, pack):
    try:
        if p.get('status')!='paid' or cents(p.get('amountRefunded')) or cents(p.get('amountChargedBack')):return {}
        return analytics_details(pack,cents(p['amount']),p['id'])
    except Exception:
        return {}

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
    link=None
    if registry.PATH and auth.READY and p.get('status')=='paid' and not cents(p.get('amountRefunded')) and not cents(p.get('amountChargedBack')) and md.get('owner') and md.get('root')==md['owner'] and auth.owner(buyer['email'])==md['owner'] and auth.email(md.get('buyerEmail'))==auth.email(buyer['email']) and hmac.compare_digest(str(md.get('orderSig','')),order_signature(md,p.get('amount'))):
        key=auth.activation_token(ref)
        registry.issue_activation(md['owner'],ref,auth.activation_hash(key))
        link=url+'/?magic=1#activate='+key
    action_text=('Activeer je aankoop direct via deze persoonlijke, eenmalige link (24 uur geldig). Deel hem niet: '+link+' . Is de link verlopen of al gebruikt? Log in via '+url+'/?account=1' if link else 'Activeer of herstel je aankoop met het e-mailadres waarmee je hebt betaald. Vraag een nieuwe inlogcode aan en vul de meest recente code in op hetzelfde scherm: '+url+'/?account=1')
    prefix='Bedankt voor je aankoop!' if LIVE else 'TESTAANKOOP – geen echte afschrijving.'
    rawdate=p.get('paidAt') or p.get('createdAt') or ''
    try:date=datetime.fromisoformat(rawdate.replace('Z','+00:00')).astimezone(ZoneInfo('Europe/Amsterdam')).strftime('%d-%m-%Y %H:%M')
    except (ValueError,TypeError):date='—'
    access=ACCESS_INFO if md.get('terms')==TERMS_VERSION else 'Eenmalige digitale toegang, geen abonnement of verzending.'
    text=f"{prefix}\nProduct: {product_name(md['pack'])}\nPrijs incl. btw: € {p['amount']['value'].replace(chr(46),chr(44))}\nBetaalreferentie: {ref}\nDatum: {date}\n\n{action_text}\n{access} Eén actieve spellobby per licentie. Medespelers spelen gratis mee. Internet en actuele browser nodig. Consumenten behouden de bedenktijd van 14 dagen na de overeenkomst; bij geldige herroeping volgt terugbetaling binnen 14 dagen via de oorspronkelijke betaalmethode. Geen muziekstreamingabonnement of muziekrechten inbegrepen. Wettelijke consumentenrechten blijven gelden.\nVoorwaarden: {url}/informatie.html#voorwaarden\nHerroepen: {url}/herroepen.html\nContact: info@de-tapkar.nl\n"
    await auth.send(buyer['email'],'Kroegbaas – bedankt voor je aankoop' if LIVE else 'Kroegbaas – bevestiging testbestelling',text,'kb-receipt-'+ref,activation_url=link)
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
    if req.match_info['action'] in ('start','giftRedeem','activateGift','activatePurchase'):
        async with MUTATION_LOCK:return await _endpoint(req)
    return await _endpoint(req)

async def _endpoint(req):
    try:
        throttle(req)
        origin=req.headers.get('Origin')
        if origin and origin not in ('https://'+req.host,'http://'+req.host):raise ValueError('Open de winkel op de Kroegbaas-server.')
        m=await req.json();action=req.match_info['action'];ip=req.remote or 'unknown'
        if action in ('playConfig','playPrepare','playVerify'):return web.json_response(await play_endpoint(action,m))
        if action=='config':return web.json_response({'enabled':ENABLED and (DEMO or auth.READY),'emailEnabled':auth.READY,'socialProviders':socialauth.available(),'demo':DEMO,'live':LIVE and ENABLED,'registry':bool(registry.PATH),'paymentMode':PAY_MODE,'reviewEnabled':auth.review_enabled(),'termsVersion':TERMS_VERSION})
        if action in ('socialStart','socialFinish','socialCancel','socialLinkStart','socialLinkConfirm'):return web.json_response(await socialauth.endpoint(action,m,ip))
        if action=='reviewLogin':
            if m.get('auth'):raise ValueError('Log eerst uit.')
            return web.json_response({'auth':auth.review_login(m.get('username'),m.get('password'),ip,m.get('device'))})
        # Review credentials can use actual gameplay, never money, account activation or gifts.
        if isinstance(m.get('auth'),str) and m['auth'].startswith('kb-review-v1.') and action not in ('status','emailRestore','devices','logout'):
            auth.session(m['auth'],m.get('device'))
            raise ValueError('Beoordelaarsaccount: alleen speltoegang, geen betalingen of accountwijzigingen.')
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
            
            if quote(s,g['pack']) is None:raise ValueError('Dit pakket is al in bezit.')
            registry.redeem(code,buyer['owner']);s=await recover(buyer['owner'],buyer['email'])
            return web.json_response({'license':receipt(s),**public(s)})
        if action=='devices':
            buyer=auth.session(m.get('auth'),m.get('device'));return web.json_response({'count':1,'max':None,'email':buyer['email'],'review':True} if buyer.get('review') else {'count':len(registry.devices(buyer['owner'])) if registry.PATH else 1,'max':None,'email':buyer['email']})
        if action=='giftBackup':
            if registry.PATH:raise ValueError('Gebruik Mijn aankopen voor jouw cadeaupakket.')
            buyer=auth.session(m.get('auth'),m.get('device'));proof=m.get('license','')
            if not isinstance(proof,str) or not bound_gift(proof,buyer['email']):raise ValueError('Ongeldige of niet gekoppelde cadeaucode.')
            await auth.send(buyer['email'],'Kroegbaas – jouw cadeaucode',f'Bewaar deze persoonlijke code: {proof}\nKies Cadeaucode activeren in het menu en verifieer je e-mailadres.','kb-gift-'+buyer['owner'])
            return web.json_response({'ok':True})
        if action in ('activatePurchase','activateGift'):
            if not (registry.PATH and ENABLED and auth.READY):raise ValueError('Activatie tijdelijk niet beschikbaar. Log in met een inlogcode.')
            auth.limit('activate:'+ip,15,900)
            device=registry.valid_device(m.get('device'));existing=None
            if m.get('auth'):
                try:existing=auth.session(m['auth'],device)
                except ValueError:pass
            if action=='activateGift':
                code=auth.verify_gift_activation(m.get('token'));row=registry.gift_for_activation(code)
                address=auth.email(row['email']);owner=row['owner'];pack=row['pack']
                if auth.owner(address)!=owner:raise ValueError('Dit cadeau hoort niet bij een geldig account.')
                if existing and existing['owner']!=owner:raise ValueError('Je bent ingelogd met een ander e-mailadres. Log eerst uit en open de activatielink opnieuw.')
                if row['redeemed'] is not None:
                    if not existing:raise ValueError('Deze cadeaulink is al gebruikt. Log in met je e-mailadres om het cadeau te herstellen.')
                    state=await recover(owner,address)
                    return web.json_response({'auth':m['auth'],'license':receipt(state),'pack':pack,**public(state)})
                state=await recover(owner,address)
                # Build a response before the atomic mutation; purchases and manual rights stay intact.
                original=state.get('adminOriginal',state);state=dict(original,packs=original['packs'].copy())
                gift_grant(state,pack);state=apply_manual(state,registry.manual_grants(owner))
                proof=receipt(state);ent=public(state);nonce=secrets.token_urlsafe(24)
                session=auth.signed_device_session(address,device,nonce)
                registry.claim_gift_activation(code,owner,address,device,nonce)
                return web.json_response({'auth':session,'license':proof,'pack':pack,**ent})
            token_hash=auth.activation_hash(m.get('token'))
            row=registry.lookup_activation(token_hash,allow_used=bool(existing))
            if existing and existing['owner']!=row['owner']:raise ValueError('Je bent ingelogd met een ander e-mailadres. Log eerst uit en open de activatielink opnieuw.')
            payment=await mollie('GET',row['ref']);md=payment_meta(payment);address=auth.email(md.get('buyerEmail'))
            if payment.get('id')!=row['ref'] or md.get('owner')!=row['owner'] or md.get('root')!=row['owner'] or auth.owner(address)!=row['owner'] or payment.get('status')!='paid' or cents(payment.get('amountRefunded')) or cents(payment.get('amountChargedBack')) or not hmac.compare_digest(str(md.get('orderSig','')),order_signature(md,payment.get('amount'))):raise ValueError('Deze aankoop is niet meer geldig. Neem contact op met De Tapkar.')
            # Repair a missing order-index entry only after validating the signed, settled payment.
            registry.order(row['owner'],row['ref']);state=await recover(row['owner'],address)
            if row['ref'] not in state['ids']:raise ValueError('Deze aankoop is niet meer geldig. Neem contact op met De Tapkar.')
            proof=receipt(state);ent=public(state)
            if row['used'] is not None:
                if not existing:raise ValueError(registry.ACTIVATION_ERROR)
                session=m['auth']
            else:
                nonce=secrets.token_urlsafe(24);session=auth.signed_device_session(address,device,nonce)
                registry.claim_activation(token_hash,row['owner'],row['ref'],address,device,nonce)
            return web.json_response({'auth':session,'license':proof,'pack':md['pack'],'reference':row['ref'],**ent})
        if action=='emailRestore':
            buyer=auth.session(m.get('auth'),m.get('device'));s=await recover(buyer['owner'],buyer['email']);return web.json_response({'license':receipt(s) if not buyer.get('review') and (s['base'] or s['solo'] or s['quiz']) else '',**public(s)})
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
                return web.json_response({'enabled':ENABLED and auth.READY,'emailEnabled':auth.READY,'socialProviders':socialauth.available(),**public(s)})
            proof=m.get('license','');
            if auth.READY and m.get('auth'):auth.session(m['auth'],m.get('device'))
            s=await verify(proof) if not auth.READY or not proof else await authorized(proof,m.get('auth'),m.get('device'));return web.json_response({'enabled':ENABLED and (DEMO or auth.READY),'emailEnabled':auth.READY,'socialProviders':socialauth.available(),**public(s)})
        if not ENABLED:raise ValueError('Betalingen zijn nog niet ingeschakeld.')
        if action=='start':
            proof=m.get('license','')
            guest=auth.READY and not m.get('auth')
            if guest:
                if proof or m.get('pack') not in ('Basis','Ultimate','Kraak de Hit','Grote Kroegquiz','All-in'):raise ValueError('Log in met een geldig basisspel om een uitbreiding te kopen.')
                address=auth.email(m.get('email'));auth.limit('guest:'+ip,8,3600)
                buyer={'email':address,'owner':auth.owner(address)}
            else:buyer=session_for(m)
            if buyer and (m.get('termsAccepted') is not True or m.get('termsVersion')!=TERMS_VERSION):raise ValueError('Accepteer de actuele voorwaarden. Vernieuw zo nodig de pagina.')
            if buyer:
                # New email-bound purchases are reconstructed from the payment provider.
                gift=''
                if proof and not registry.PATH:
                    old=await authorized(proof,m.get('auth'),m.get('device'));gift=old['gift']
                s=await recover(buyer['owner'],buyer['email'],gift,check_open=True)
            else:s=await verify(proof)
            if guest and (s['base'] or s['solo'] or s['quiz'] or s['ids']):raise ValueError('Log in via Mijn aankopen om je aankooprechten en upgradeprijs te controleren.')
            pack=m.get('pack');cost=quote(s,pack)
            if cost is None:raise ValueError('Dit pakket is al in bezit.')
            nonce=m.get('nonce','')
            if not isinstance(nonce,str) or not re.fullmatch(r'[A-Za-z0-9_-]{20,100}',nonce):raise ValueError('Ongeldige bestelcode.')
            # Keep first-purchase identity stable on a retried request.
            if not buyer and not s['base'] and not s['ids']:s['root']='p_'+hashlib.sha256(nonce.encode()).hexdigest()[:32]
            md=dict(app=APP_ID,root=s['root'],owner=s.get('owner',''),gift=s.get('gift',''),prior=digest(s['ids']),pack=pack,priceVersion='1.19',terms=TERMS_VERSION if m.get('termsAccepted') is True and m.get('termsVersion')==TERMS_VERSION else 'demo',nonce=hashlib.sha256(nonce.encode()).hexdigest())
            if pack in ('Kraak de Hit','All-in'):md['hitSeason']=2026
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
                p=await mollie('POST',body=dict(amount=money(cost),description=('Kroegbaas - ' if LIVE else 'Kroegbaas TEST - ')+product_name(pack),redirectUrl=url,webhookUrl=base_url+'/api/mollie/webhook',metadata=md),idempotency=hashlib.sha256((s['root']+digest(s['ids'])+pack+nonce).encode()).hexdigest())
                if buyer:
                    OPEN_ORDERS[s['root']]=p['id']
                    if registry.PATH:registry.order(buyer['owner'],p['id'])
            finally:ORDER_LOCKS.pop(s['root'],None)
            checkout=p['_links']['checkout']['href']
            if not checkout.startswith('https://'):raise ValueError('Ongeldige betaalpagina.')
            registry.metric('checkoutResponses')
            return web.json_response(dict(checkout=checkout,pending=seal(dict(kind='pending',id=p['id'],nonce=md['nonce'],previous=receipt(s))),**analytics_details(pack,cost)))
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
                    # Only the purchase confirmation is sent automatically; OTP is requested manually if needed.
                    return web.json_response({'status':'paid','needsVerification':True,'magicActivation':True,'activationAvailable':registry.activation_available(p['id']),'mailSent':mail_sent,'email':address,'pack':md['pack'],**analytics_paid(p,md['pack'])})
                return web.json_response({'status':'paid','license':receipt(s),'mailSent':mail_sent,'reference':p['id'],'pack':md['pack'],**public(s),**analytics_paid(p,md['pack'])})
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
                return web.json_response(dict(status='paid',needsVerification=True,mailSent=mail_sent,challenge=challenge,email=address,pack=md['pack'],**analytics_paid(p,md['pack'])))
            if OPEN_ORDERS.get(s['root'])==p['id']:OPEN_ORDERS.pop(s['root'],None)
            try:
                await send_receipt(buyer,s,p);mail_sent=bool(buyer)
            except ValueError:pass
            return web.json_response(dict(status='paid',license=receipt(s),mailSent=mail_sent,reference=p['id'],pack=md['pack'],**public(s),**analytics_paid(p,md['pack'])))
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
