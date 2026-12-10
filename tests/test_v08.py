import os,sys,asyncio,hmac,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));os.environ['KB_DEMO']='1';os.environ['KB_GIFT_SECRET']='x'*64
import server as s
from aiohttp import web,ClientSession
async def until(w,kind='state',pred=lambda m:True):
 while True:
  m=await asyncio.wait_for(w.receive_json(),5)
  if m['type']==kind and pred(m):return m
async def send(w,a,**kw):await w.send_json(dict(action=a,**kw))
async def main():
 ident='gift_test1234567890123456';gift=ident+'.'+hmac.new(s.GIFT_SECRET.encode(),ident.encode(),hashlib.sha256).hexdigest();assert s.gift_license(gift)==ident and s.gift_license(gift+'x') is None
 runner=web.AppRunner(s.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8778).start()
 try:
  async with ClientSession() as c:
   h=await c.ws_connect('http://127.0.0.1:8778/ws');await send(h,'create',name='H',license=gift+'x');await until(h,'error');await send(h,'create',name='H',license=gift,gameMode='quiz');ss=await until(h,'session');code=ss['code'];v=await until(h);assert v['ownedBase'] and not v['ownedQuiz'] and not v['ownedPacks']
   p=await c.ws_connect('http://127.0.0.1:8778/ws');await send(p,'create',name='P',license=gift);await until(p,'error');await send(p,'join',code=code,name='P');await until(p,'session');await until(p)
   await send(h,'demoBuy',pack='Ultimate');v=await until(h,pred=lambda m:len(m['ownedPacks'])==7);assert not v['ownedQuiz'];await send(h,'start');await until(h,'error');await send(h,'demoBuy',pack='Grote Kroegquiz');await until(h,pred=lambda m:m['ownedQuiz']);await send(h,'start');v=await until(h,pred=lambda m:m['phase']=='ready');assert v['kind']=='quiz';assert 'track' not in await until(p,pred=lambda m:m['phase']=='ready');await send(h,'end');await until(h,'closed');await h.close();await p.close()
   print('PASS gift validation, active lobby lock, quiz purchase, Ultimate exclusion')
  for n in (2,3,8,12):
   for mode in ('rotate','fixed'):
    r=s.room('123456',None,None);r['djMode']=mode
    for i in range(n):s.add(r,str(i))
    r['host']=r['players'][0]['id'];r['tracks']=s.CAT[:48];r['round']=4;s.next_round(r);assert r['kind']=='sing';d=s.find(r,s.dj(r));p=s.find(r,r['eligible'][0]);assert s.view(r,p)['label']=='Zing ’m mee!' and 'track' not in s.view(r,p)
    await s.command(r,d,{'action':'open'});await s.command(r,p,{'action':'buzz'});await s.command(r,d,{'action':'judge','correct':True});assert p['coins']==9 and r['phase']=='result';assert r['bank']+sum(x['coins'] for x in r['players'])==300
  print('PASS singing round in both DJ modes with 2, 3, 8, 12 participants')
 finally:await runner.cleanup()
asyncio.run(main())
