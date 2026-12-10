"""Local 100 connections with real aiohttp WebSockets; not a Render benchmark."""
import asyncio, os, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));os.environ['KB_DEMO']='1'
from aiohttp import web,ClientSession,TCPConnector
import server as s
async def until(w,kind='state',pred=lambda m:True):
    async with asyncio.timeout(30):
        while True:
            m=await w.receive_json()
            if m['type']==kind and pred(m):return m
async def send(w,a,**kw):await w.send_json(dict(action=a,**kw))
async def main():
    runner=web.AppRunner(s.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8794).start();url='http://127.0.0.1:8794/ws'
    try:
      async with ClientSession(connector=TCPConnector(limit=0)) as c:
        h=await c.ws_connect(url);await send(h,'create',name='DJ',gameMode='quiz');ss=await until(h,'session');code=ss['code'];await until(h)
        async def join(i):
            w=await c.ws_connect(url);await send(w,'join',code=code,name=f'P{i}');await until(w,'session');v=await until(w);return w,v['me']
        players=await asyncio.gather(*(join(i) for i in range(1,100)));r=s.ROOMS[code];await until(h,pred=lambda v:len(v['players'])==100);assert len(r['players'])==100;print('100 connected',flush=True)
        overflow=await c.ws_connect(url);await send(overflow,'join',code=code,name='101');await until(overflow,'error');await overflow.close()
        await send(h,'demoBuy',pack='Basis');await until(h,pred=lambda v:v['ownedBase']);await send(h,'demoBuy',pack='Grote Kroegquiz');await until(h,pred=lambda v:v['ownedQuiz']);await send(h,'settings',quizCount=10,quizSeconds=15,genre='Basis');await until(h,pred=lambda v:v['quizCount']==10);await send(h,'start');await until(h,pred=lambda v:v['phase']=='ready')
        await asyncio.gather(*(until(w,pred=lambda v:v['phase']=='ready') for w,_ in players));await send(h,'open');await until(h,pred=lambda v:v['phase']=='play');t=r['tracks'][0];print('quiz open',flush=True)
        async def submit(w):
            v=await until(w,pred=lambda v:v['phase']=='play');assert 'track' not in v;await send(w,'quizSubmit',artist=t['artist'],title=t['title'],round=1)
        await asyncio.gather(*(submit(w) for w,_ in players));await until(h,pred=lambda v:v['submittedCount']==99);assert len(r['quizAnswers'])==99;print('99 answers received',flush=True)
        await s.quiz_end(r);await s.broadcast(r);v=await until(h,pred=lambda v:v['phase']=='result');assert sum(x['coins'] for x in v['players'])==198;assert len(v['quizReview'])==99
        # All sockets received the same result and no answer until round end.
        async def result(w):
            v=await until(w,pred=lambda v:v['phase']=='result');assert v['quizFeedback']['points']==2 and 'track' in v and not v['quizReview']
        await asyncio.gather(*(result(w) for w,_ in players));await s.close_room(r,'done');await asyncio.gather(*(w.close() for w,_ in players));await h.close()
        print('PASS 100 real local WebSockets, 99 answers, all scores and answer secrecy, limit of 100 enforced')
    finally:await runner.cleanup()
asyncio.run(main())
