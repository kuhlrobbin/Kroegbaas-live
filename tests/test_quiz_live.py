import asyncio, os, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));os.environ['KB_DEMO']='1'
from aiohttp import web,ClientSession
import server as s
async def until(w,kind='state',pred=lambda m:True):
 while True:
  m=await asyncio.wait_for(w.receive_json(),20)
  if m['type']==kind and pred(m):return m
async def send(w,a,**kw):await w.send_json(dict(action=a,**kw))
async def main():
 runner=web.AppRunner(s.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8777).start()
 try:
  async with ClientSession() as c:
   for game,mode,n in [('classic','fixed',2),('classic','rotate',2),('quiz','fixed',13)]:
    ws=[];ids=[]
    for i in range(n):
     w=await c.ws_connect('http://127.0.0.1:8777/ws');ws.append(w);await send(w,'create' if i==0 else 'join',name=f'P{i}',**({'gameMode':game} if i==0 else {'code':code}));ss=await until(w,'session');code=ss['code'];ids.append((await until(w))['me'])
    h=ws[0];r=s.ROOMS[code];await send(h,'demoBuy',pack='Hollands');await until(h,'error');await send(h,'demoBuy',pack='Ultimate');await until(h,pred=lambda v:len(v['ownedPacks'])==7);
    if game=='quiz':
     await send(h,'demoBuy',pack='Grote Kroegquiz');await until(h,pred=lambda v:v['ownedQuiz'])
    await send(h,'settings',djMode=mode,minutes=15,quizSeconds=15,genre='Basis');await until(h,pred=lambda v:v['genre']=='Basis');await send(h,'start');v=await until(h,pred=lambda v:v['phase']=='ready');assert v['dj']==ids[0];assert 'track' not in await until(ws[1],pred=lambda v:v['phase']=='ready');await send(h,'open');await until(h,pred=lambda v:v['phase']=='play')
    if game=='quiz':
     t=r['tracks'][0];await send(ws[1],'quizSubmit',artist=t['artist'],title=t['title'],round=1);await until(h,pred=lambda v:v['submittedCount']==1);await send(ws[2],'quizSubmit',artist=t['artist'],title='wrong',round=1);await until(h,pred=lambda v:v['submittedCount']==2);v=await until(h,pred=lambda v:v['phase']=='result');assert s.find(r,ids[1])['points']==2 and s.find(r,ids[2])['points']==1;await send(ws[3],'quizSubmit',artist=t['artist'],title=t['title'],round=1);await until(ws[3],'error');print('PASS automatic 15-second deadline',flush=True)
    else:
     await send(ws[1],'buzz');await until(h,pred=lambda v:v['phase']=='judge');await send(h,'judge',correct=True);await until(h,pred=lambda v:v['phase']=='result');s.advance(r);assert r['phase']=='ready'
    await s.close_room(r,'Test klaar')
    for w in ws:await w.close()
    print('PASS websockets',game,mode,n,flush=True)
 finally:await runner.cleanup()
asyncio.run(main())
