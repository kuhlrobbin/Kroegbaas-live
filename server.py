import asyncio, json, os, random, secrets, time, io, re, hmac, hashlib
from pathlib import Path
from aiohttp import web, WSMsgType
import qrcode
ROOT=Path(__file__).parent
CAT=json.loads((ROOT/'catalog.json').read_text())
TYPES={'title':('Kroegkraker','Welke titel hoor je?',2),'artist':('Wie zingt ’m?','Welke artiest hoor je?',2),'gold':('Gouden hit','Noem titel én artiest.',3),'steal':('Kroegdief','Raad de titel en steel maximaal 2 munten.',0),'duel':('Kroegduel','De twee duellisten raden de titel.',0),'final':('Laatste rondje','Raad de titel. Win maximaal 2 munten.',2)}
ROOMS={}; ACTIVE={}; DEMO=os.getenv('KB_DEMO','0')=='1'; SECRET=os.getenv('KB_TEST_SECRET',''); TTL=7200

def name(s): return str(s or '').strip()[:20] or 'Kroegtijger'
def token(): return secrets.token_urlsafe(24)
def find(r,p): return next((x for x in r['players'] if x['id']==p),None)
def dj(r): return r['players'][r['round']%len(r['players'])]['id']
def valid_license(s):
    # Only for explicit private integration tests; not a payment provider.
    if not SECRET or not isinstance(s,str): return None
    a,sep,b=s.partition('.')
    if not sep or not re.fullmatch(r'[a-zA-Z0-9_-]{8,80}',a): return None
    return a if hmac.compare_digest(b,hmac.new(SECRET.encode(),a.encode(),hashlib.sha256).hexdigest()) else None

def room(code,host,license_id):
    return dict(code=code,host=host,license=license_id,players=[],phase='lobby',round=0,tracks=[],kind='title',eligible=[],excluded=[],answerer=None,winner=None,message='',bank=100,seq=0,deadline=0,updated=time.monotonic(),minutes=30,source='youtube',genre='Alles',trial=not DEMO and not license_id)
def add(r,n):
    p=dict(id=token(),resume=token(),name=name(n),coins=5,ws=None,djTurns=0);r['players'].append(p);r['bank']-=5;return p

def view(r,p):
    started=r['phase']!='lobby'; current=dj(r) if started else None
    rank=sorted(r['players'],key=lambda x:-x['coins']); players=[dict(id=x['id'],name=x['name'],coins=x['coins'],online=x['ws'] is not None,djTurns=x['djTurns'],delta=x['coins']-r.get('before',{}).get(x['id'],x['coins'])) for x in rank]
    result=dict(type='state',code=r['code'],me=p['id'],host=p['id']==r['host'],players=players,phase=r['phase'],round=r['round']+1,total=len(r['tracks']),dj=current,kind=r['kind'],label=TYPES[r['kind']][0],instruction=TYPES[r['kind']][1],eligible=r['eligible'],excluded=r['excluded'],answerer=r['answerer'],winner=r['winner'],message=r['message'],bank=r['bank'],seq=r['seq'],deadline=r['deadline'],minutes=r['minutes'],genre=r['genre'],source=r['source'],trial=r['trial'],demo=DEMO)
    if started and r['tracks'] and (p['id']==current or r['phase'] in ('result','end')): result['track']=r['tracks'][r['round']]
    return result
async def send(ws,data):
    if ws and not ws.closed:
        try: await ws.send_json(data)
        except (ConnectionError,RuntimeError): pass
async def broadcast(r):
    r['seq']+=1;r['updated']=time.monotonic()
    await asyncio.gather(*(send(p['ws'],view(r,p)) for p in r['players'] if p['ws']))

def next_round(r):
    r['phase']='ready';r['deadline']=0;r['answerer']=r['winner']=None;r['excluded']=[];r['message']='';r['before']={p['id']:p['coins'] for p in r['players']};d=dj(r);find(r,d)['djTurns']+=1
    pattern=['title','artist','steal','gold','title','duel','artist','steal'];r['kind']='final' if len(r['tracks'])>=2*len(r['players']) and r['round']>=len(r['tracks'])-len(r['players']) else pattern[r['round']%len(pattern)]
    r['eligible']=[p['id'] for p in r['players'] if p['id']!=d]
    if r['kind']=='duel':
        r['eligible']=[p['id'] for p in sorted([find(r,x) for x in r['eligible']],key=lambda p:p['coins'])[:2]]
def award(r,p,n):
    k=min(r['bank'],n);r['bank']-=k;p['coins']+=k;return k
def transfer(a,b,n):
    k=min(a['coins'],n);a['coins']-=k;b['coins']+=k;return k
async def result(r,msg):
    r['phase']='result';r['message']=msg;r['deadline']=int(time.time()*1000)+8000
    code=r['code'];roundnum=r['round'];deadline=r['deadline']
    async def later():
        await asyncio.sleep(8)
        if ROOMS.get(code) is not r or r['phase']!='result' or r['round']!=roundnum or r['deadline']!=deadline:return
        if r['round']+1==len(r['tracks']):r['phase']='end';r['deadline']=0
        else:r['round']+=1;next_round(r)
        await broadcast(r)
    asyncio.create_task(later())
async def command(r,p,m):
    a=m.get('action');pid=p['id'];phase=r['phase']; isdj=phase!='lobby' and pid==dj(r)
    if a=='settings' and phase=='lobby' and pid==r['host']:
        if m.get('minutes') in (15,30,60):r['minutes']=m['minutes']
        if m.get('source') in ('spotify','youtube'):r['source']=m['source']
        if m.get('genre') in {'Alles',*(x['genre'] for x in CAT)}:r['genre']=m['genre']
    elif a=='start' and phase=='lobby' and pid==r['host']:
        n=len(r['players']);
        if n<3:raise ValueError('Minimaal drie spelers nodig.')
        if any(not x['ws'] for x in r['players']):raise ValueError('Niet iedereen is verbonden.')
        pool=[x for x in CAT if r['genre']=='Alles' or x['genre']==r['genre']];target={15:12,30:24,60:48}[r['minutes']];count=n if r['trial'] else min(max(n,round(target/n)*n),len(pool)//n*n)
        if count<n or len(pool)<count:raise ValueError('Te weinig nummers in deze categorie.')
        r['tracks']=random.sample(pool,count);next_round(r)
    elif a=='kick' and phase=='lobby' and pid==r['host']:
        x=find(r,m.get('target'))
        if not x or x['id']==pid:raise ValueError('Ongeldige speler.')
        r['players'].remove(x);r['bank']+=x['coins'];await send(x['ws'],{'type':'closed','message':'Je bent uit de lobby verwijderd.'});
        if x['ws']:await x['ws'].close()
    elif a=='open' and phase=='ready' and isdj:r['phase']='play'
    elif a=='buzz' and phase=='play' and pid in r['eligible'] and pid not in r['excluded']:
        r['answerer']=pid;r['phase']='judge'
    elif a=='judge' and phase=='judge' and isdj:
        x=find(r,r['answerer']);
        if m.get('correct') is True:
            r['winner']=x['id'];kind=r['kind']
            if kind=='steal' and any(y['coins']>0 and y['id'] not in (pid,x['id']) for y in r['players']):r['phase']='steal'
            else:
                k=transfer(find(r,next(i for i in r['eligible'] if i!=x['id'])),x,2) if kind=='duel' else award(r,x,1 if kind=='steal' else TYPES[kind][2]);await result(r,f"{x['name']} wint {k} munt{'en' if k!=1 else ''}!")
        else:
            k=min(1,x['coins']);x['coins']-=k;r['bank']+=k;r['excluded'].append(x['id']);r['answerer']=None
            if any(i not in r['excluded'] for i in r['eligible']):r['phase']='play';r['message']=f"{x['name']} had het fout. De bel is weer vrij!"
            else:await result(r,'Niemand had het juiste antwoord.')
    elif a=='steal' and phase=='steal' and pid==r['winner']:
        x=find(r,m.get('target'))
        if not x or x['id'] in (pid,dj(r)):raise ValueError('Ongeldig doelwit.')
        k=transfer(x,p,2);await result(r,f"{p['name']} steelt {k} munt(en) van {x['name']}!")
    elif a=='skip' and ((isdj and phase in ('ready','play','judge','steal')) or (pid==r['host'] and phase in ('ready','play','judge','steal') and not find(r,dj(r))['ws'])):await result(r,'Ronde overgeslagen.')
    elif a=='end' and pid==r['host']:
        await close_room(r,'De organisator heeft het spel gesloten.');return
    else: raise ValueError('Deze actie is nu niet mogelijk.')
    assert sum(x['coins'] for x in r['players'])+r['bank']==100
    await broadcast(r)
async def close_room(r,msg):
    ROOMS.pop(r['code'],None)
    if r['license'] and ACTIVE.get(r['license'])==r['code']:ACTIVE.pop(r['license'],None)
    for p in r['players']:await send(p['ws'],{'type':'closed','message':msg})
async def socket(req):
    origin=req.headers.get('Origin');allowed=os.getenv('KB_ORIGINS','').split(',')
    if origin and allowed!=[''] and origin not in allowed:raise web.HTTPForbidden()
    ws=web.WebSocketResponse(heartbeat=25,max_msg_size=4096);await ws.prepare(req);r=p=None
    async for msg in ws:
        if msg.type!=WSMsgType.TEXT:continue
        try:
            m=json.loads(msg.data)
            if not isinstance(m,dict):raise ValueError('Ongeldig bericht.')
            a=m.get('action')
            if a=='create' and not p:
                license_id=valid_license(m.get('license'))
                if license_id in ACTIVE:raise ValueError('Deze licentie heeft al een actief spel.')
                if len(ROOMS)>=200:raise ValueError('Server is vol. Probeer later opnieuw.')
                code=str(secrets.randbelow(900000)+100000)
                while code in ROOMS:code=str(secrets.randbelow(900000)+100000)
                r=room(code,None,license_id);p=add(r,m.get('name'));r['host']=p['id'];ROOMS[code]=r
                if license_id:ACTIVE[license_id]=code
            elif a=='join' and not p:
                r=ROOMS.get(str(m.get('code','')))
                if not r:raise ValueError('Spelcode niet gevonden.')
                if r['phase']!='lobby':raise ValueError('Dit spel is al begonnen.')
                if len(r['players'])>=12:raise ValueError('Deze lobby is vol.')
                p=add(r,m.get('name'))
            elif a=='resume' and not p:
                r=ROOMS.get(str(m.get('code','')))
                p=next((x for x in r['players'] if secrets.compare_digest(x['resume'],str(m.get('resume','')))),None) if r else None
                if not p:raise ValueError('Sessie verlopen. Maak een nieuw spel aan.')
                if p['ws'] and p['ws'] is not ws:await p['ws'].close()
            elif r and p and ROOMS.get(r['code']) is r and p['ws'] is ws:
                await command(r,p,m);continue
            else:raise ValueError('Maak een spel aan of neem deel.')
            p['ws']=ws;await send(ws,{'type':'session','code':r['code'],'resume':p['resume']});await broadcast(r)
        except (ValueError,TypeError,KeyError) as e:await send(ws,{'type':'error','message':str(e)[:150]})
    if r and p and p['ws'] is ws:p['ws']=None;await broadcast(r)
    return ws
async def qr(req):
    code=req.match_info['code'];base=req.query.get('base','')
    if not re.fullmatch(r'\d{6}',code) or not re.fullmatch(r'https?://[A-Za-z0-9.\-:\[\]]+(?:/[A-Za-z0-9_/-]*)?',base) or len(base)>200:raise web.HTTPBadRequest()
    out=io.BytesIO();qrcode.make(base.rstrip('/')+'/?join='+code).save(out,format='PNG');return web.Response(body=out.getvalue(),content_type='image/png',headers={'Cache-Control':'no-store'})
async def cleanup(app):
    async def sweep():
        while True:
            await asyncio.sleep(60)
            for r in list(ROOMS.values()):
                idle=time.monotonic()-r['updated'];online=any(p['ws'] for p in r['players'])
                if idle>TTL or (not online and idle>900) or (r['phase']=='end' and idle>900):await close_room(r,'Deze tijdelijke sessie is verlopen.')
    task=asyncio.create_task(sweep());yield;task.cancel()
async def index(req):return web.FileResponse(ROOT/'web/index.html')
app=web.Application();app.cleanup_ctx.append(cleanup);app.router.add_get('/ws',socket);app.router.add_get('/qr/{code}',qr);app.router.add_get('/health',lambda r:web.json_response({'ok':True}));app.router.add_get('/',index);app.router.add_static('/',ROOT/'web')
if __name__=='__main__':web.run_app(app,host='0.0.0.0',port=int(os.getenv('PORT','8080')),access_log=None)
