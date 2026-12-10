import asyncio, os, sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));os.environ['KB_DEMO']='1'
from aiohttp import web,ClientSession
import server as s
async def until(w,kind='state',pred=lambda m:True):
 while True:
  m=await asyncio.wait_for(w.receive_json(),5)
  if m['type']==kind and pred(m):return m
async def main():
 runner=web.AppRunner(s.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8790).start();s.CLASSIC_RESULT_SECONDS=1
 try:
  async with ClientSession() as c:
   async def sock():return await c.ws_connect('http://127.0.0.1:8790/ws')
   async def cmd(w,a,**kw):await w.send_json(dict(action=a,**kw))
   h=await sock();await cmd(h,'create',name='Host');ss=await until(h,'session');code=ss['code'];h0=await until(h);p=await sock();await cmd(p,'join',code=code,name='Speler');await until(p,'session');p0=await until(p);await until(h,pred=lambda v:len(v['players'])==2)
   await cmd(h,'practice');await until(h,pred=lambda v:v['practice'] and v['phase']=='ready');await cmd(h,'open');await until(p,pred=lambda v:v['phase']=='play');await cmd(p,'buzz');await until(h,pred=lambda v:v['phase']=='judge');await cmd(h,'judge',correct=True);await until(h,pred=lambda v:v['phase']=='result');v=await until(h,pred=lambda v:v['phase']=='lobby');assert all(x['coins']==5 for x in v['players']) and not v['practice']
   await h.close();await until(p,pred=lambda v:v['hostOffline']);r=s.ROOMS[code];await cmd(p,'takeover');await until(p,'error');s.find(r,h0['me'])['offlineSince']=time.monotonic()-31;await cmd(p,'takeover');await until(p,pred=lambda v:v['host']);h=await sock();await cmd(h,'resume',code=code,resume=ss['resume']);await until(h,'session');v=await until(h);assert not v['host']
   await cmd(p,'settings',djMode='fixed',allowLate=True,minutes=15);await until(p,pred=lambda v:v['allowLate']);await cmd(p,'start');v=await until(p,pred=lambda v:v['phase']=='ready');j=await sock();await cmd(j,'join',code=code,name='Laat');await until(j,'session');j0=await until(j);assert j0['me'] not in j0['eligible'];s.advance(r);assert j0['me'] in r['eligible'];await s.close_room(r,'done');await h.close();await p.close();await j.close()
   print('PASS practice reset, rotating host takeover grace and reconnect, fixed-DJ late join next round')
 finally:await runner.cleanup()
asyncio.run(main())
