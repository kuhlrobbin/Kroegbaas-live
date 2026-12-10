import unicodedata, asyncio, json, os, random, secrets, time, io, re, hmac, hashlib
from pathlib import Path
from aiohttp import web, WSMsgType
import qrcode
import payments
import mailauth
import registry, admin
registry.init()
ROOT=Path(__file__).parent
CAT=json.loads((ROOT/'catalog.json').read_text())
TYPES={'quiz':('Kroegquiz','Vul artiest(en) en titel in.',0),'title':('Kroegkraker','Welke titel hoor je?',1),'artist':('Wie zingt ’m?','Welke artiest hoor je?',1),'gold':('Gouden hit','Noem titel én artiest.',3),'sing':('Zing ’m mee!','Maak de volgende tekstregel af: zing of zeg deze hardop.',4),'duel':('Kroegduel','De twee duellisten raden de titel. Win maximaal 2 munten van je tegenstander.',2),'final':('Laatste rondje','Raad de titel voor de laatste kans op extra munten.',2)}
COIN_TOTAL=300
STEAL_COST=1
STEAL_AMOUNT=2
STEAL_LIMIT={15:1,30:2,60:4}
CLASSIC_RESULT_SECONDS=15
QUIZ_RESULT_SECONDS=8
PACKS=sorted({x['genre'] for x in CAT if x['genre']!='Basis'}); QUIZ_MAX=100
ROOMS={}; ACTIVE={}; DEMO=payments.DEMO; SECRET=os.getenv('KB_TEST_SECRET',''); GIFT_SECRET=os.getenv('KB_GIFT_SECRET',''); TTL=7200

def name(s): return str(s or '').strip()[:20] or 'Kroegtijger'
def token(): return secrets.token_urlsafe(24)
def find(r,p): return next((x for x in r['players'] if x['id']==p),None)
def dj(r): return r.get('extraDJs',{}).get(r['round']) or (r['host'] if r['djMode']=='fixed' else r['players'][r['round']%len(r['players'])]['id'])
def competing(r,p): return present(p) and not (r['djMode']=='fixed' and (p['id']==r['host'] or p['id'] in r.get('retiredDJs',[])))
def valid_license(s):
    # Only for explicit private integration tests; not a payment provider.
    if not SECRET or not isinstance(s,str): return None
    a,sep,b=s.partition('.')
    if not sep or not re.fullmatch(r'[a-zA-Z0-9_-]{8,80}',a): return None
    return a if hmac.compare_digest(b,hmac.new(SECRET.encode(),a.encode(),hashlib.sha256).hexdigest()) else None

def gift_license(s):
    if len(GIFT_SECRET)<32 or not isinstance(s,str):return None
    a,sep,b=s.strip().partition('.')
    if not sep or not re.fullmatch(r'gift_[a-zA-Z0-9_-]{16,80}',a):return None
    return a if hmac.compare_digest(b,hmac.new(GIFT_SECRET.encode(),a.encode(),hashlib.sha256).hexdigest()) else None

payments.configure(PACKS,gift_license)
mailauth.ACTIVE_CHECK=lambda owner:owner in ACTIVE

def room(code,host,license_id):
    return dict(code=code,host=host,license=license_id,players=[],phase='lobby',round=0,tracks=[],kind='title',eligible=[],excluded=[],answerer=None,winner=None,message='',bank=COIN_TOTAL,seq=0,deadline=0,updated=time.monotonic(),minutes=30,source='manual' if not DEMO else 'youtube',genre='Alles',genres=[],djMode='rotate',trial=not license_id,ownedBase=bool(license_id),ownedPacks=[],ownedQuiz=False,gameMode='classic',quizSeconds=30,quizAnswers={},events=[],eventSeq=0,paused=False,pauseRemaining=0,locked=False,quizCount=24,teams=False,lastJudge=None,practice=False,allowLate=False)
async def persist_room(r):
    if not registry.PATH or ROOMS.get(r['code']) is not r:return
    lock=r.setdefault('_persistLock',asyncio.Lock())
    async with lock:
        if ROOMS.get(r['code']) is not r:return
        snapshot={k:v for k,v in r.items() if not k.startswith('_') and k!='players'}
        snapshot['players']=[{k:v for k,v in p.items() if k!='ws'} for p in r['players']]
        snapshot['savedRemaining']=max(1,r['deadline']-int(time.time()*1000)) if r['deadline'] else 0
        if registry.BACKEND=='supabase':
            # Freeze nested structures before offloading DB I/O. Ordered per room.
            snapshot=json.loads(json.dumps(snapshot,ensure_ascii=False))
            await asyncio.to_thread(registry.save_room,r['code'],snapshot)
        else:registry.save_room(r['code'],snapshot)

def restore_rooms():
    if not registry.PATH:return
    for r in registry.load_rooms():
        if r.get('license') and r['license'] in ACTIVE:continue
        r['updated']=time.monotonic();r['extraDJs']={int(k):v for k,v in r.get('extraDJs',{}).items()}
        for p in r['players']:p.update(ws=None,offlineSince=time.monotonic())
        if r['phase'] not in ('lobby','end'):
            if not r['paused']:r['pauseRemaining']=r.get('savedRemaining',0)
            r['paused']=True;r['deadline']=0;r['message']='Server opnieuw gestart. Hervat het spel zodra iedereen weer verbonden is.'
        r.pop('savedRemaining',None);ROOMS[r['code']]=r
        if r.get('license'):ACTIVE[r['license']]=r['code']
restore_rooms()

def add(r,n):
    chosen=name(n)
    if any(present(x) and x['name'].casefold()==chosen.casefold() for x in r['players']):raise ValueError('Deze spelersnaam is al in gebruik. Kies een andere naam.')
    p=dict(id=token(),resume=token(),name=chosen,coins=5 if r['gameMode']=='classic' else 0,points=0,stealsUsed=0,lastStealRound=-1,ws=None,djTurns=0,left=False,offlineSince=0);r['players'].append(p);r['bank']-=p['coins'];return p

def event(r,p,kind):
    r['eventSeq']+=1
    r['events']=(r['events']+[dict(id=r['eventSeq'],name=p['name'],kind=kind)])[-5:]
def present(p): return not p['left']
def online(p): return present(p) and p['ws'] is not None and not p['ws'].closed

def view(r,p):
    started=r['phase']!='lobby'; current=dj(r) if started else None
    score='points' if r['gameMode']=='quiz' else 'coins'; rank=sorted(filter(present,r['players']),key=lambda x:-x[score]); players=[dict(id=x['id'],name=x['name'],coins=x[score],online=online(x),competing=competing(r,x),djTurns=x['djTurns'],delta=x[score]-r.get('before',{}).get(x['id'],x[score])) for x in rank]
    result=dict(type='state',code=r['code'],me=p['id'],host=p['id']==r['host'],players=players,phase=r['phase'],round=r['round']+1,total=len(r['tracks']),dj=current,kind=r['kind'],label=TYPES[r['kind']][0],instruction=TYPES[r['kind']][1],eligible=r['eligible'],excluded=r['excluded'],answerer=r['answerer'],winner=r['winner'],message=r['message'],bank=r['bank'],seq=r['seq'],deadline=r['deadline'],minutes=r['minutes'],genre=r['genre'],genres=r.get('genres',[]),source=r['source'],djMode=r['djMode'],trial=r['trial'],demo=DEMO,events=r['events'],djName=find(r,current)['name'] if current else None)
    result.update(gameMode=r['gameMode'],quizSeconds=r['quizSeconds'],maxPlayers=QUIZ_MAX if r['gameMode']=='quiz' else 12,ownedBase=r['ownedBase'],ownedQuiz=r['ownedQuiz'],ownedPacks=r['ownedPacks'],packs=PACKS,submitted=p['id'] in r['quizAnswers'],submittedCount=len(r['quizAnswers']),quizFeedback=r.get('quizFeedback',{}).get(p['id']) if r['phase'] in ('result','end') else None)
    result.update(practice=r['practice'],allowLate=r['allowLate'],hostOffline=not online(find(r,r['host'])),canTakeover=(r['djMode']=='rotate' or (competing(r,p) and sum(competing(r,x) for x in r['players'])>=2)) and p['id']!=r['host'] and online(p) and bool(find(r,r['host']).get('offlineSince')) and time.monotonic()-find(r,r['host'])['offlineSince']>=30,paused=r['paused'],pauseRemaining=r['pauseRemaining'],locked=r['locked'],quizCount=r['quizCount'],teams=r['teams'],canCorrect=bool(r.get('lastJudge')) and r['phase'] in ('play','result') and not any(x['lastStealRound']==r['round'] for x in r['players']),quizReview=[dict(id=x['id'],name=x['name'],given=r['quizAnswers'].get(x['id'],{}),feedback=r.get('quizFeedback',{}).get(x['id'],{})) for x in r['players'] if x['id'] in r.get('quizFeedback',{})] if p['id']==current and r['gameMode']=='quiz' and r['phase']=='result' else [])
    result['tiebreak']=bool(r.get('tiebreak'));result['canTiebreak']=r['phase']=='end' and p['id']==r['host'] and len(rank)>1 and len([x for x in rank if competing(r,x) and x[score]==max((v[score] for v in rank if competing(r,v)),default=-1)])>1 and not r['practice']
    result.update(reward=TYPES[r['kind']][2],resultSeconds=QUIZ_RESULT_SECONDS if r['gameMode']=='quiz' else CLASSIC_RESULT_SECONDS,
                  stealsRemaining=max(0,STEAL_LIMIT[r['minutes']]-p['stealsUsed']) if r['gameMode']=='classic' and competing(r,p) else 0,
                  stealCost=STEAL_COST,stealAmount=STEAL_AMOUNT,
                  canSteal=r['gameMode']=='classic' and r['phase']=='result' and not r['paused'] and not r['practice'] and not r.get('tiebreak') and p.get('joinedRound',-1)!=r['round'] and competing(r,p) and p['coins']>=STEAL_COST and p['stealsUsed']<STEAL_LIMIT[r['minutes']] and p['lastStealRound']!=r['round'] and int(time.time()*1000)<r['deadline'])
    if started and r['tracks'] and (p['id']==current or r['phase'] in ('result','end')): result['track']=r['tracks'][r['round']]
    return result
async def send(ws,data):
    if ws and not ws.closed:
        try: await ws.send_json(data)
        except (ConnectionError,RuntimeError): pass
async def broadcast(r):
    # Coalesce simultaneous join/quiz-submit events. Slow clients must not stall the whole room.
    r['updated']=time.monotonic();r['_dirty']=True
    async def flush():
        while r.get('_dirty'):
            if r['gameMode']=='quiz':await asyncio.sleep(.035)
            r['_dirty']=False;r['seq']+=1
            await persist_room(r)
            snapshots=[(p['ws'],view(r,p)) for p in r['players'] if online(p)]
            async def deliver(ws,data):
                try:await asyncio.wait_for(send(ws,data),3)
                except asyncio.TimeoutError:
                    try:await asyncio.wait_for(ws.close(),1)
                    except Exception:pass
            await asyncio.gather(*(deliver(ws,data) for ws,data in snapshots))
    task=r.get('_broadcastTask')
    if task is None or task.done():
        task=asyncio.create_task(flush());r['_broadcastTask']=task
    await asyncio.shield(task)

def next_round(r):
    r['phase']='ready';r['deadline']=0;r['paused']=False;r['lastJudge']=None;r['answerer']=r['winner']=None;r['excluded']=[];r['message']='';r['before']={p['id']:p['coins'] for p in r['players']};d=dj(r);find(r,d)['djTurns']+=1
    pattern=['title','artist','title','gold','sing','duel','artist','gold'];r['kind']='final' if (r['djMode']=='fixed' and r['round']==len(r['tracks'])-1 or r['djMode']=='rotate' and len(r['tracks'])>=2*len(r['players']) and r['round']>=len(r['tracks'])-len(r['players'])) else pattern[r['round']%len(pattern)]
    r['eligible']=[p['id'] for p in r['players'] if p['id']!=d and competing(r,p) and (not r.get('tiebreak') or p['id'] in r['tied'])]
    if r['gameMode']=='quiz':
        r['kind']='quiz';r['quizAnswers']={};r['quizFeedback']={};r['before']={p['id']:p['points'] for p in r['players']};return
    if r.get('tiebreak'):r['kind']='final'
    if r['kind']=='duel' and len(r['eligible'])<2:r['kind']='title'
    if r['kind']=='duel':
        r['eligible']=[p['id'] for p in sorted([find(r,x) for x in r['eligible']],key=lambda p:p['coins'])[:2]]
def award(r,p,n):
    k=min(r['bank'],n);r['bank']-=k;p['coins']+=k;return k
def transfer(a,b,n):
    k=min(a['coins'],n);a['coins']-=k;b['coins']+=k;return k
def schedule(r):
    phase=r['phase'];roundnum=r['round'];deadline=r['deadline'];code=r['code']
    async def later():
        await asyncio.sleep(max(0,(deadline-int(time.time()*1000))/1000))
        if ROOMS.get(code) is not r or r['paused'] or r['phase']!=phase or r['round']!=roundnum or r['deadline']!=deadline:return
        if phase=='result':
            if r['practice']:reset_lobby(r)
            elif r['round']+1==len(r['tracks']):r['phase']='end';r['deadline']=0
            else:advance(r)
        elif phase=='play' and r['gameMode']=='quiz':await quiz_end(r)
        await broadcast(r)
    asyncio.create_task(later())
async def result(r,msg):
    seconds=QUIZ_RESULT_SECONDS if r['gameMode']=='quiz' else CLASSIC_RESULT_SECONDS
    r['phase']='result';r['message']=msg;r['deadline']=int(time.time()*1000)+seconds*1000;r['paused']=False
    schedule(r)
def advance(r):
    # Keep the original rotation; permanently departed players no longer take turns.
    if sum(competing(r,x) for x in r['players'])<(1 if r['djMode']=='fixed' else 2):
        r['phase']='end';r['deadline']=0;return
    while r['round']+1<len(r['tracks']):
        r['round']+=1
        if present(find(r,dj(r))):
            next_round(r);return
    r['phase']='end';r['deadline']=0

def reset_lobby(r):
    r['players']=[x for x in r['players'] if present(x)]
    for x in r['players']:x.update(coins=5 if r['gameMode']=='classic' else 0,points=0,stealsUsed=0,lastStealRound=-1,djTurns=0,joinedRound=-1)
    r.update(phase='lobby',round=0,tracks=[],bank=COIN_TOTAL-sum(x['coins'] for x in r['players']),eligible=[],excluded=[],answerer=None,winner=None,message='',deadline=0,paused=False,locked=False,quizAnswers={},quizFeedback={},lastJudge=None,before={},practice=False,tiebreak=False,tied=[],extraDJs={},retiredDJs=[])

def finish(r):
    r['paused']=False;r['phase']='end';r['deadline']=0;r['message']='Spel beëindigd door de organisator.'

async def depart(r,p,permanent=False):
    if permanent:
        event(r,p,'left');p['left']=True
        if r['phase']=='lobby':r['players'].remove(p);r['bank']+=p['coins']
        elif r['phase'] not in ('end','result'):
            if sum(competing(r,x) for x in r['players'])<(1 if r['djMode']=='fixed' else 2):finish(r)
            elif dj(r)==p['id']:await result(r,'De DJ heeft het spel verlaten. Ronde overgeslagen.')
            elif r['phase']=='judge' and r['answerer']==p['id']:
                r['answerer']=None;r['phase']='play';r['message']='De speler heeft het spel verlaten. De bel is weer vrij!'
            if r['kind']=='duel' and p['id'] in r['eligible'] and r['phase'] in ('ready','play','judge'):await result(r,'Een duellist heeft het spel verlaten. Ronde overgeslagen.')
            if r['gameMode']=='classic' and r['phase']=='play' and not any(present(find(r,i)) and i not in r['excluded'] for i in r['eligible']):await result(r,'Geen deelnemers meer in deze ronde.')
    else:
        p['offlineSince']=time.monotonic();event(r,p,'offline')
        if r['phase']=='judge' and r['answerer']==p['id']:
            # Keep the answer opportunity on temporary loss: DJ can judge or skip.
            r['message']='De snelste speler is tijdelijk offline.'
    await broadcast(r)

def normalized(value):
    value=unicodedata.normalize('NFKD',str(value or '').casefold().replace('&',' en '))
    return ''.join(c for c in value if c.isalnum() and not unicodedata.combining(c))
def matching(given,expected):
    a,b=normalized(given),normalized(expected)
    if not a:return False
    if a==b:return True
    # Only tolerate a single edit in longer answers. DJ can override.
    if min(len(a),len(b))<7 or abs(len(a)-len(b))>1:return False
    if len(a)==len(b):return sum(x!=y for x,y in zip(a,b))==1 or any(a==b[:i]+b[i+1]+b[i]+b[i+2:] for i in range(len(b)-1))
    if len(a)>len(b):a,b=b,a
    return any(a==b[:i]+b[i+1:] for i in range(len(b)))
async def quiz_end(r):
    if r['phase']!='play':return
    t=r['tracks'][r['round']];r['quizFeedback']={}
    for x in r['players']:
        if x['id'] not in r['eligible']:continue
        a=r['quizAnswers'].get(x['id'],{});artist=matching(a.get('artist'),t['artist']);title=matching(a.get('title'),t['title']);x['points']+=int(artist)+int(title);r['quizFeedback'][x['id']]=dict(artist=artist,title=title,points=int(artist)+int(title))
    await result(r,'Tijd om!')
async def quiz_open(r):
    r['phase']='play';r['deadline']=int(time.time()*1000)+r['quizSeconds']*1000;schedule(r)
async def command(r,p,m):
    a=m.get('action');pid=p['id'];phase=r['phase']; isdj=phase!='lobby' and pid==dj(r)
    if a=='takeover' and pid!=r['host'] and online(p):
        old=find(r,r['host'])
        if online(old) or not old.get('offlineSince') or time.monotonic()-old['offlineSince']<30:raise ValueError('De organisator moet minstens 30 seconden offline zijn.')
        if r['djMode']=='fixed':
            if not competing(r,p) or sum(competing(r,x) for x in r['players'])<2:raise ValueError('Er moet minimaal één andere deelnemer overblijven.')
            r.setdefault('retiredDJs',[]).append(old['id']);r['host']=pid
            if phase not in ('lobby','result','end'):await result(r,'Nieuwe vaste DJ. Ronde overgeslagen.')
        else:r['host']=pid
        event(r,p,'host')
    elif a=='tiebreak' and phase=='end' and pid==r['host']:
        score='points' if r['gameMode']=='quiz' else 'coins';rank=[x for x in r['players'] if competing(r,x)];top=max((x[score] for x in rank),default=-1);tied=[x['id'] for x in rank if x[score]==top]
        if len(tied)<2 or any(not online(find(r,i)) for i in tied):raise ValueError('Minimaal twee gelijkstaande, verbonden spelers nodig.')
        if r['djMode']=='fixed':djs=[r['host']]
        else:
            neutral=next((x['id'] for x in r['players'] if online(x) and x['id'] not in tied),None)
            djs=[neutral] if neutral else tied[:] # equal DJ turns when every remaining player is tied
        if any(not online(find(r,i)) for i in djs):raise ValueError('De DJ moet verbonden zijn.')
        used={x['id'] for x in r['tracks']};pool=[x for x in CAT if x['id'] not in used and x['genre'] in ['Basis',*r['ownedPacks']] and (x['genre'] in r['genres'] if r.get('genres') else r['genre']=='Alles' or x['genre']==r['genre'])]
        if r['trial'] or len(pool)<len(djs):raise ValueError('Geen extra nummers beschikbaar voor een beslissingsronde.')
        r['tiebreak']=True;r['tied']=tied;start=len(r['tracks']);r.setdefault('extraDJs',{}).update({start+i:d for i,d in enumerate(djs)} if r['djMode']=='rotate' else {});r['tracks'].extend(random.sample(pool,len(djs)));r['round']=start;next_round(r)
    elif a=='practice' and phase=='lobby' and pid==r['host'] and r['gameMode']=='classic':
        if len(r['players'])<2 or any(not online(x) for x in r['players']):raise ValueError('Minimaal twee verbonden personen nodig.')
        r['practice']=True;r['tracks']=[random.choice([x for x in CAT if x['genre']=='Basis'][:12] if r['trial'] else [x for x in CAT if x['genre']=='Basis'])];next_round(r)
    elif a=='pause' and phase not in ('lobby','end') and (pid==r['host'] or isdj) and not r['paused']:
        r['pauseRemaining']=max(1,r['deadline']-int(time.time()*1000)) if r['deadline'] else 0;r['deadline']=0;r['paused']=True
    elif a=='unpause' and r['paused'] and (pid==r['host'] or isdj):
        r['paused']=False
        if r['pauseRemaining']:r['deadline']=int(time.time()*1000)+r['pauseRemaining'];schedule(r)
        r['pauseRemaining']=0
    elif a=='lockLobby' and phase=='lobby' and pid==r['host']:
        r['locked']=bool(m.get('locked'))
    elif a=='rematch' and phase=='end' and pid==r['host']:
        reset_lobby(r)
    elif a=='correctJudge' and r['gameMode']=='classic' and isdj and phase in ('play','result') and r.get('lastJudge') and not any(x['lastStealRound']==r['round'] for x in r['players']):
        snap=r['lastJudge'];r.update(snap['state']);r['deadline']=0;r['phase']='judge';r['paused']=False;r['lastJudge']=None
        for x in r['players']:
            if x['id'] in snap['coins']:x['coins']=snap['coins'][x['id']]
            else:r['bank']-=x['coins']
    elif a=='quizCorrect' and r['gameMode']=='quiz' and phase=='result' and isdj:
        x=find(r,m.get('target'));f=r.get('quizFeedback',{}).get(m.get('target'))
        field=m.get('field');value=m.get('correct')
        if not x or not f or field not in ('artist','title') or not isinstance(value,bool):raise ValueError('Ongeldige correctie.')
        x['points']+=int(value)-int(f[field]);f[field]=value;f['points']=int(f['artist'])+int(f['title'])
    elif r['paused'] and a not in ('finish','leave','end','removeOffline'):
        raise ValueError('Het spel is gepauzeerd.')
    elif a=='finish' and phase not in ('lobby','end') and pid==r['host']:
        if r['practice']:reset_lobby(r)
        else:finish(r)
    elif a=='leave' and pid!=r['host']:
        await send(p['ws'],{'type':'closed','message':'Je hebt het spel verlaten.'});old=p['ws'];p['ws']=None
        if phase=='end':
            p['resume']=token();event(r,p,'left');await broadcast(r)
        else:await depart(r,p,True)
        if old:await old.close()
        return
    elif a=='removeOffline' and pid==r['host'] and phase not in ('lobby','end'):
        x=find(r,m.get('target'))
        if not x or x['id']==pid or not present(x) or online(x):raise ValueError('Deze speler is niet offline.')
        await depart(r,x,True);return
    elif a=='demoBuy' and phase=='lobby' and pid==r['host'] and DEMO:
        pack=m.get('pack')
        if pack=='Basis':r['ownedBase']=True
        elif pack=='Ultimate':r['ownedBase']=True;r['ownedPacks']=PACKS.copy()
        elif pack=='Grote Kroegquiz' and r['ownedBase']:r['ownedQuiz']=True
        elif pack in PACKS and r['ownedBase']:
            if pack not in r['ownedPacks']:r['ownedPacks'].append(pack)
        else:raise ValueError('Koop eerst het basisspel.')
        r['trial']=not r['ownedBase']
    elif a=='settings' and phase=='lobby' and pid==r['host']:
        requested=m.get('gameMode',r['gameMode'])
        if requested=='quiz' and not r['ownedQuiz'] and not DEMO:raise ValueError('Koop eerst de Grote Kroegquiz.')
        if requested in ('classic','quiz') and requested!=r['gameMode']:
            if requested=='classic' and len(r['players'])>12:raise ValueError('Verwijder spelers tot maximaal 12.')
            r['gameMode']=requested
            for x in r['players']:x['coins']=5 if requested=='classic' else 0
            r['bank']=COIN_TOTAL-sum(x['coins'] for x in r['players'])
        if m.get('djMode') in ('fixed','rotate'):r['djMode']=m['djMode']
        if r['gameMode']=='quiz':r['djMode']='fixed'
        if m.get('quizCount') in (10,15,20,24,30,40,50,60,75,100):r['quizCount']=m['quizCount']
        if isinstance(m.get('teams'),bool):r['teams']=m['teams']
        if isinstance(m.get('allowLate'),bool):r['allowLate']=m['allowLate']
        if m.get('quizSeconds') in (15,20,30,45,60):r['quizSeconds']=m['quizSeconds']
        if m.get('minutes') in (15,30,60):r['minutes']=m['minutes']
        if m.get('source')=='manual' or DEMO and m.get('source') in ('spotify','youtube'):r['source']=m['source']
        if m.get('genre') in ['Alles','Basis',*r['ownedPacks']]:r['genre']=m['genre'];r['genres']=[]
        if isinstance(m.get('genres'),list) and 1<=len(m['genres'])<=8 and all(x in ['Basis',*r['ownedPacks']] for x in m['genres']):r['genres']=list(dict.fromkeys(m['genres']));r['genre']='Alles'
    elif a=='start' and phase=='lobby' and pid==r['host']:
        n=len(r['players']);
        if n<2:raise ValueError('Minimaal twee personen nodig.')
        if r['gameMode']=='quiz' and not r['ownedQuiz']:raise ValueError('De Grote Kroegquiz is een aparte uitbreiding. Activeer deze eerst.')
        if any(not online(x) for x in r['players']):raise ValueError('Niet iedereen is verbonden.')
        pool=[x for x in CAT if x['genre'] in ['Basis',*r['ownedPacks']] and (x['genre'] in r['genres'] if r.get('genres') else r['genre']=='Alles' or x['genre']==r['genre'])];target=r['quizCount'] if r['gameMode']=='quiz' else {15:12,30:24,60:48}[r['minutes']]
        if r['trial']:target=min(target,12);pool=pool[:12]
        if r['djMode']=='fixed':count=min(target,len(pool))
        else:count=min(max(n,round(target/n)*n),len(pool)//n*n)
        if count<1 or len(pool)<count:raise ValueError('Te weinig nummers in deze categorie.')
        if r['djMode']=='fixed':
            r['bank']+=p['coins'];p['coins']=0
        r['tracks']=random.sample(pool,count);next_round(r)
    elif a=='kick' and phase=='lobby' and pid==r['host']:
        x=find(r,m.get('target'))
        if not x or x['id']==pid:raise ValueError('Ongeldige speler.')
        old=x['ws'];x['ws']=None;event(r,x,'removed');x['left']=True;r['players'].remove(x);r['bank']+=x['coins'];await send(old,{'type':'closed','message':'Je bent uit de lobby verwijderd.'})
        if old:await old.close()
    elif a=='open' and phase=='ready' and isdj:
        if r['gameMode']=='quiz':await quiz_open(r)
        else:r['phase']='play'
    elif a=='quizSubmit' and r['gameMode']=='quiz' and phase=='play' and pid in r['eligible']:
        if m.get('round')!=r['round']+1 or int(time.time()*1000)>=r['deadline']:raise ValueError('De tijd is om of de ronde is gewijzigd.')
        if pid in r['quizAnswers']:raise ValueError('Antwoord al ingeleverd.')
        artist=str(m.get('artist',''))[:150].strip();title=str(m.get('title',''))[:150].strip()
        r['quizAnswers'][pid]=dict(artist=artist,title=title)
    elif a=='buzz' and r['gameMode']=='classic' and phase=='play' and pid in r['eligible'] and pid not in r['excluded']:
        r['lastJudge']=None;r['answerer']=pid;r['phase']='judge'
    elif a=='judge' and phase=='judge' and isdj:
        x=find(r,r['answerer']);
        r['lastJudge']=dict(state={k:(list(r[k]) if isinstance(r[k],list) else r[k]) for k in ('answerer','winner','excluded','message','bank')},coins={x['id']:x['coins'] for x in r['players']})
        if m.get('correct') is True:
            r['winner']=x['id'];kind=r['kind']
            k=transfer(find(r,next(i for i in r['eligible'] if i!=x['id'])),x,TYPES[kind][2]) if kind=='duel' else award(r,x,TYPES[kind][2]);await result(r,f"{x['name']} wint {k} munt{'en' if k!=1 else ''}!")
        else:
            k=0 if r.get('tiebreak') else min(1,x['coins']);x['coins']-=k;r['bank']+=k;r['excluded'].append(x['id']);r['answerer']=None
            if any(i not in r['excluded'] and present(find(r,i)) for i in r['eligible']):r['phase']='play';r['message']=f"{x['name']} had het fout. De bel is weer vrij!"
            else:await result(r,'Niemand had het juiste antwoord.')
    elif a=='steal' and phase=='result' and r['gameMode']=='classic':
        if m.get('round')!=r['round']+1 or int(time.time()*1000)>=r['deadline']:raise ValueError('De tussenstand is afgelopen.')
        if r['practice'] or r.get('tiebreak') or p.get('joinedRound',-1)==r['round'] or not competing(r,p) or p['coins']<STEAL_COST or p['stealsUsed']>=STEAL_LIMIT[r['minutes']] or p['lastStealRound']==r['round']:raise ValueError('Je kunt nu geen Kroegendief inzetten.')
        x=find(r,m.get('target'))
        if not x or x['id']==pid or not competing(r,x) or x['coins']<STEAL_AMOUNT:raise ValueError('Kies een tegenstander met minstens twee munten.')
        p['coins']-=STEAL_COST;r['bank']+=STEAL_COST;transfer(x,p,STEAL_AMOUNT);p['stealsUsed']+=1;p['lastStealRound']=r['round']
        event(r,p,'theft');r['events'][-1]['target']=x['name']
    elif a=='skip' and ((isdj and phase in ('ready','play','judge')) or (pid==r['host'] and phase in ('ready','play','judge') and not online(find(r,dj(r))))):await result(r,'Ronde overgeslagen.')
    elif a=='end' and pid==r['host']:
        await close_room(r,'De organisator heeft het spel gesloten.');return
    else: raise ValueError('Deze actie is nu niet mogelijk.')
    assert sum(x['coins'] for x in r['players'])+r['bank']==COIN_TOTAL
    await broadcast(r)
async def close_room(r,msg):
    ROOMS.pop(r['code'],None)
    if registry.PATH:
        async with r.setdefault('_persistLock',asyncio.Lock()):
            if registry.BACKEND=='supabase':await asyncio.to_thread(registry.delete_room,r['code'])
            else:registry.delete_room(r['code'])
    if r['license'] and ACTIVE.get(r['license'])==r['code']:ACTIVE.pop(r['license'],None)
    for p in r['players']:await send(p['ws'],{'type':'closed','message':msg})
async def socket(req):
    origin=req.headers.get('Origin');allowed=os.getenv('KB_ORIGINS','').split(',')
    if origin and (origin not in allowed if allowed!=[''] else origin not in ('https://'+req.host,'http://'+req.host)):raise web.HTTPForbidden()
    ws=web.WebSocketResponse(heartbeat=12,max_msg_size=32768);await ws.prepare(req);r=p=None
    async for msg in ws:
        if msg.type!=WSMsgType.TEXT:continue
        try:
            m=json.loads(msg.data)
            if not isinstance(m,dict):raise ValueError('Ongeldig bericht.')
            a=m.get('action')
            if a=='ping':await send(ws,{'type':'pong'});continue
            if a=='create' and not p:
                proof=m.get('license',''); purchased=None
                if registry.PATH and m.get('auth') and m.get('trial') is not True:
                    purchased=await payments.authorized(proof,m.get('auth'),m.get('device'));license_id=purchased['root'] if purchased['base'] else None
                    if not license_id:raise ValueError('Koop eerst Kroegbaas of activeer je cadeaucode.')
                elif isinstance(proof,str) and proof and mailauth.READY and not registry.PATH:
                    purchased=await payments.authorized(proof,m.get('auth'),m.get('device'));license_id=purchased['root'] if purchased['base'] else None
                elif isinstance(proof,str) and proof.startswith('kbtest.') and DEMO:
                    purchased=await payments.verify(proof);license_id=purchased['root'] if purchased['base'] else None
                else:license_id=(gift_license(proof) or valid_license(proof)) if DEMO else None
                if not DEMO and not license_id and m.get('trial') is not True:raise ValueError('Koop eerst Kroegbaas. Het gratis proefspel is apart beschikbaar.')
                if m.get('trial') is True and m.get('gameMode')=='quiz':raise ValueError('Het proefspel is alleen beschikbaar voor Kroegbaas Live.')
                if m.get('gameMode')=='quiz' and purchased and not purchased['quiz']:raise ValueError('Koop eerst de Grote Kroegquiz.')
                if m.get('license') and not license_id:raise ValueError('Ongeldige activatiecode. Controleer je code.')
                if license_id in ACTIVE:raise ValueError('Deze licentie heeft al een actief spel.')
                if len(ROOMS)>=200:raise ValueError('Server is vol. Probeer later opnieuw.')
                code=str(secrets.randbelow(900000)+100000)
                while code in ROOMS:code=str(secrets.randbelow(900000)+100000)
                r=room(code,None,license_id)
                if purchased:r.update(ownedBase=purchased['base'],ownedPacks=purchased['packs'],ownedQuiz=purchased['quiz'],trial=not purchased['base'])
                if m.get('gameMode')=='quiz':r['gameMode']='quiz';r['djMode']='fixed'
                opts=m.get('settings')
                if isinstance(opts,dict):
                    if opts.get('minutes') in (15,30,60):r['minutes']=opts['minutes']
                    if opts.get('djMode') in ('fixed','rotate') and r['gameMode']=='classic':r['djMode']=opts['djMode']
                    if isinstance(opts.get('genres'),list) and 1<=len(opts['genres'])<=8 and all(x in ['Basis',*r['ownedPacks']] for x in opts['genres']):r['genres']=list(dict.fromkeys(opts['genres']))
                    if opts.get('quizSeconds') in (15,20,30,45,60):r['quizSeconds']=opts['quizSeconds']
                    if opts.get('quizCount') in (10,15,20,24,30,40,50,60,75,100):r['quizCount']=opts['quizCount']
                    if isinstance(opts.get('teams'),bool):r['teams']=opts['teams']
                p=add(r,m.get('name'));r['host']=p['id'];ROOMS[code]=r
                if license_id:ACTIVE[license_id]=code
            elif a=='join' and not p:
                r=ROOMS.get(str(m.get('code','')))
                if not r:raise ValueError('Spelcode niet gevonden.')
                if r['phase']!='lobby' and not (r['allowLate'] and r['djMode']=='fixed' and r['phase'] in ('ready','play','judge','result') and not r['practice']):raise ValueError('Dit spel is al begonnen.')
                if r['locked']:raise ValueError('De organisator heeft de lobby vergrendeld.')
                if len(r['players'])>=(QUIZ_MAX if r['gameMode']=='quiz' else 12):raise ValueError('Deze lobby is vol.')
                p=add(r,m.get('name'));p['joinedRound']=r['round'] if r['phase']!='lobby' else -1;event(r,p,'joined')
            elif a=='resume' and not p:
                r=ROOMS.get(str(m.get('code','')))
                p=next((x for x in r['players'] if present(x) and secrets.compare_digest(x['resume'],str(m.get('resume','')))),None) if r else None
                if not p:
                    await send(ws,{'type':'expired','message':'Sessie verlopen. Maak een nieuw spel aan.'});continue
                old=p['ws'];p['ws']=ws
                if old and old is not ws:
                    await send(old,{'type':'replaced','message':'Je sessie is op een andere verbinding geopend.'});await old.close()
                p['offlineSince']=0;event(r,p,'online')
            elif r and p and ROOMS.get(r['code']) is r and p['ws'] is ws:
                await command(r,p,m);continue
            else:raise ValueError('Maak een spel aan of neem deel.')
            p['ws']=ws;p['offlineSince']=0;await send(ws,{'type':'session','code':r['code'],'resume':p['resume']});await broadcast(r)
        except (ValueError,TypeError,KeyError,registry.RegistryUnavailable) as e:await send(ws,{'type':'error','message':str(e)[:150]})
    if r and p and p['ws'] is ws:
        p['ws']=None
        if ROOMS.get(r['code']) is r and present(p):await depart(r,p)
    return ws
async def qr(req):
    code=req.match_info['code'];base=req.query.get('base','')
    if not re.fullmatch(r'\d{6}',code) or not re.fullmatch(r'https?://[A-Za-z0-9.\-:\[\]]+(?:/[A-Za-z0-9_/-]*)?',base) or len(base)>200:raise web.HTTPBadRequest()
    out=io.BytesIO();qrcode.make(base.rstrip('/')+'/?join='+code).save(out,format='PNG');return web.Response(body=out.getvalue(),content_type='image/png',headers={'Cache-Control':'no-store'})
async def cleanup(app):
    async def sweep():
        while True:
            await asyncio.sleep(60)
            mailauth.sweep()
            for r in list(ROOMS.values()):
                idle=time.monotonic()-r['updated'];has_online=any(online(p) for p in r['players'])
                if idle>TTL or (not has_online and idle>900) or (r['phase']=='end' and idle>900):await close_room(r,'Deze tijdelijke sessie is verlopen.')
                elif has_online:await persist_room(r)
    task=asyncio.create_task(sweep());yield;task.cancel()
async def scoreboard(req):
    r=ROOMS.get(req.match_info['code'])
    if not r:raise web.HTTPNotFound()
    v=view(r,find(r,r['host']))
    safe={k:v[k] for k in ('phase','round','total','label','gameMode','djName','deadline','paused','teams')}
    safe['players']=[{'name':x['name'],'coins':x['coins']} for x in v['players'] if x['competing']]
    if r['phase'] in ('result','end') and 'track' in v:safe['track']={k:v['track'][k] for k in ('artist','title')}
    return web.json_response(safe,headers={'Cache-Control':'no-store'})
async def registry_health(req):
    if not registry.PATH:return web.json_response({'ok':False,'registry':'none'},status=503)
    def check():
        with registry.tx() as c:c.execute('SELECT 1 FROM devices LIMIT 1').fetchone()
    try:await asyncio.to_thread(check)
    except Exception:return web.json_response({'ok':False,'registry':registry.BACKEND},status=503)
    return web.json_response({'ok':True,'registry':registry.BACKEND,'version':'0.18.2'})
async def index(req):return web.FileResponse(ROOT/'web/index.html')
@web.middleware
async def no_cache(req,handler):
    response=await handler(req)
    if req.path.startswith('/api/'):response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
    return response
async def public_info(req):
    path=req.path.lstrip('/');content=(ROOT/'web'/path).read_text()
    if payments.LIVE and payments.ENABLED:
        content=content.replace('TESTOMGEVING — verkoop nog niet geopend','Eenmalig kopen · direct spelen').replace('Bekijk de muziekwinkel (test)','Bekijk de muziekwinkel').replace('uitsluitend testbetalingen, zonder echte afschrijving. De testomgeving ondersteunt e-mailverificatie en aankoopherstel wanneer de e-maildienst is geconfigureerd. Testbewijzen zijn niet geldig voor latere verkoop.','echte betalingen via Mollie. Testaankopen geven geen toegang tot deze verkoopomgeving.').replace('Er zijn momenteel geen echte aankopen mogelijk. ','').replace('De huidige omgeving gebruikt uitsluitend testbetalingen.','')
    return web.Response(text=content,content_type='text/html',headers={'Cache-Control':'no-store'})
async def beheer(req):return web.FileResponse(ROOT/'web/beheer.html',headers={'Cache-Control':'no-store','X-Robots-Tag':'noindex'})
app=web.Application(client_max_size=32*1024,middlewares=[no_cache]);app['rooms']=ROOMS;app['active']=ACTIVE;app['close_room']=close_room;app.router.add_get('/beheer',beheer);app.router.add_get('/informatie.html',public_info);app.router.add_get('/hulp.html',public_info);app.router.add_post('/api/admin/{action}',admin.endpoint);app.router.add_post('/api/shop/{action}',payments.endpoint);app.router.add_post('/api/mollie/webhook',payments.webhook);app.cleanup_ctx.append(cleanup);app.router.add_get('/api/screen/{code}',scoreboard);app.router.add_get('/ws',socket);app.router.add_get('/qr/{code}',qr);app.router.add_get('/health/registry',registry_health);app.router.add_get('/health',lambda r:web.json_response({'ok':True}));app.router.add_get('/',index);app.router.add_static('/',ROOT/'web')
if __name__=='__main__':web.run_app(app,host='0.0.0.0',port=int(os.getenv('PORT','8080')),access_log=None)
