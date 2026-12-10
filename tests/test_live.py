import asyncio,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aiohttp import web, ClientSession
import server
async def until(w,kind='state',phase=None):
 while True:
  m=await asyncio.wait_for(w.receive_json(),3)
  if m['type']==kind and (phase is None or m.get('phase')==phase):return m
async def send(w,a,**kw):await w.send_json(dict(action=a,**kw))
async def main():
 server.CLASSIC_RESULT_SECONDS=1
 runner=web.AppRunner(server.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8766).start()
 try:
  async with ClientSession() as c:
   ws=[];ids=[];ss=[]
   for i in range(12):
    w=await c.ws_connect('http://127.0.0.1:8766/ws');ws.append(w);await send(w,'create' if i==0 else 'join',name=f'P{i}',**({'trial':True} if i==0 else {'code':code}));s=await until(w,'session');ss.append(s);code=s['code'];ids.append((await until(w))['me'])
   w=await c.ws_connect('http://127.0.0.1:8766/ws');await send(w,'join',code=code);assert 'vol' in (await until(w,'error'))['message'];await w.close()
   r=server.ROOMS[code];await send(ws[0],'settings',minutes=15);await send(ws[0],'start');v=await until(ws[0],phase='ready');assert v['total']==12 and v['dj']==ids[0] and 'track' in v;assert 'track' not in await until(ws[1],phase='ready')
   await send(ws[1],'open');await until(ws[1],'error');await send(ws[0],'open');await until(ws[0],phase='play');await send(ws[0],'buzz');await until(ws[0],'error')
   await asyncio.gather(send(ws[1],'buzz'),send(ws[2],'buzz'));await until(ws[0],phase='judge');first=r['answerer'];assert first in ids[1:3];await send(ws[0],'judge',correct=False);await until(ws[0],phase='play');assert first in r['excluded'];assert server.find(r,first)['coins']==4
   await send(ws[3],'buzz');await until(ws[0],phase='judge');await send(ws[0],'judge',correct=True);await until(ws[0],phase='result');assert server.find(r,ids[3])['coins']==6;assert sum(p['coins'] for p in r['players'])+r['bank']==300
   await asyncio.sleep(1.15);assert r['round']==1 and server.dj(r)==ids[1] and r['phase']=='ready'
   await ws[4].close();w=await c.ws_connect('http://127.0.0.1:8766/ws');ws[4]=w;await send(w,'resume',code=code,resume=ss[4]['resume']);await until(w,'session');assert (await until(w))['me']==ids[4];assert len(r['players'])==12
   for j in range(1,12):
    assert server.dj(r)==ids[j];d=server.find(r,ids[j]);await server.command(r,d,{'action':'open'});p=server.find(r,r['eligible'][0]);await server.command(r,p,{'action':'buzz'});await server.command(r,d,{'action':'judge','correct':True})
    if r['phase']=='steal':
     victim=next(x for x in r['players'] if x['id'] not in (p['id'],d['id']) and x['coins']>0);await server.command(r,p,{'action':'steal','target':victim['id']})
    assert r['phase']=='result';assert sum(x['coins'] for x in r['players'])+r['bank']==300
    if j<11:r['round']+=1;server.next_round(r)
   assert all(p['djTurns']==1 for p in r['players']);await asyncio.sleep(1.15);assert r['phase']=='end';await server.close_room(r,'Test klaar');assert code not in server.ROOMS
   for w in ws:await w.close()
   print('PASS: 12 spelers, limiet, autorisatie, verborgen antwoorden, eerste bel, fout/goed, muntenbehoud, automatische tussenstand, DJ-rotatie, reconnect, diefstal, duel, einde, verwijdering')
 finally:await runner.cleanup()
asyncio.run(main())
