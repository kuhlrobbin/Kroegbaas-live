import asyncio,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aiohttp import web,ClientSession
import server
async def until(w,kind='state',pred=lambda m:True):
 while True:
  m=await asyncio.wait_for(w.receive_json(),3)
  if m['type']==kind and pred(m):return m
async def send(w,a,**kw):await w.send_json(dict(action=a,**kw))
async def main():
 runner=web.AppRunner(server.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8768).start()
 try:
  async with ClientSession() as c:
   async def sock():return await c.ws_connect('http://127.0.0.1:8768/ws')
   h=await sock();await send(h,'create',name='Host',trial=True);code=(await until(h,'session'))['code'];await until(h)
   w=[];sessions=[];ids=[]
   for name in ['Een','Twee','Drie']:
    x=await sock();w.append(x);await send(x,'join',code=code,name=name);sessions.append(await until(x,'session'));ids.append((await until(x))['me'])
   await w[0].close();await until(h,pred=lambda m:any(not p['online'] and p['id']==ids[0] for p in m['players']) and m['events'][-1]['kind']=='offline')
   w[0]=await sock();await send(w[0],'resume',code=code,resume=sessions[0]['resume']);await until(w[0],'session');assert (await until(w[0]))['me']==ids[0];await until(h,pred=lambda m:m['events'][-1]['kind']=='online')
   await send(h,'start');await until(h,pred=lambda m:m['phase']=='ready');await send(h,'open');await until(h,pred=lambda m:m['phase']=='play');await send(w[0],'buzz');await until(h,pred=lambda m:m['phase']=='judge');await send(h,'judge',correct=True);await until(h,pred=lambda m:m['phase']=='result');assert server.find(server.ROOMS[code],ids[0])['coins']==6
   await w[0].close();await until(h,pred=lambda m:m['events'][-1]['kind']=='offline');w[0]=await sock();await send(w[0],'resume',code=code,resume=sessions[0]['resume']);await until(w[0],'session');v=await until(w[0]);assert next(p for p in v['players'] if p['id']==ids[0])['coins']==6
   await send(w[1],'leave');await until(w[1],'closed');await until(h,pred=lambda m:m['events'][-1]['kind']=='left' and all(p['id']!=ids[1] for p in m['players']))
   await w[2].close();await until(h,pred=lambda m:m['events'][-1]['kind']=='offline');await send(h,'removeOffline',target=ids[2]);await until(h,pred=lambda m:all(p['id']!=ids[2] for p in m['players']))
   await send(w[0],'finish');await until(w[0],'error');await send(h,'finish');v=await until(h,pred=lambda m:m['phase']=='end');assert v['players'][0]['coins']==6;await until(w[0],pred=lambda m:m['phase']=='end')
   await send(h,'end');await until(h,'closed');await until(w[0],'closed');assert code not in server.ROOMS
   bad=await sock();await send(bad,'resume',code=code,resume=sessions[0]['resume']);await until(bad,'expired');await bad.close();await h.close();await w[0].close()
   print('PASS: offline, resume in lobby/game, coins retained, voluntary departure, remove offline, host-only finish, final score, close and expired session')
 finally:await runner.cleanup()
asyncio.run(main())
