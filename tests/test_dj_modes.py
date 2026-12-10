import asyncio, os, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['KB_DEMO']='1'
from aiohttp import web, ClientSession
import server
async def until(w,kind='state',pred=lambda m:True):
    while True:
        m=await asyncio.wait_for(w.receive_json(),4)
        if m['type']==kind and pred(m):return m
async def send(w,a,**kw):await w.send_json(dict(action=a,**kw))
async def main():
    runner=web.AppRunner(server.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8774).start()
    try:
        async with ClientSession() as c:
            async def sock():return await c.ws_connect('http://127.0.0.1:8774/ws')
            for mode in ('fixed','rotate'):
              for n in (3,8,12):
                ws=[];ids=[];sessions=[]
                for i in range(n):
                    w=await sock();ws.append(w);await send(w,'create' if i==0 else 'join',name=f'P{i}',**({'trial':True} if i==0 else {'code':code}));ss=await until(w,'session');sessions.append(ss);code=ss['code'];ids.append((await until(w))['me'])
                h=ws[0];r=server.ROOMS[code];assert r['djMode']=='rotate'
                await send(ws[1],'settings',djMode='fixed');await until(ws[1],'error');assert r['djMode']=='rotate'
                await send(h,'settings',djMode=mode,minutes=15);await until(h,pred=lambda v:v['djMode']==mode and v['minutes']==15)
                await send(h,'start');v=await until(h,pred=lambda v:v['phase']=='ready');total=12 if mode=="fixed" else min(max(n,round(12/n)*n),12//n*n);assert v['total']==total and v['dj']==ids[0] and 'track' in v
                assert 'track' not in await until(ws[1],pred=lambda v:v['phase']=='ready')
                assert next(p for p in v['players'] if p['id']==ids[0])['competing']==(mode=='rotate')
                assert server.find(r,ids[0])['coins']==(0 if mode=='fixed' else 5)
                await send(h,'settings',djMode='rotate' if mode=='fixed' else 'fixed');await until(h,'error');assert r['djMode']==mode
                await send(h,'open');await until(h,pred=lambda v:v['phase']=='play');await send(h,'buzz');await until(h,'error')
                await send(ws[1],'buzz');await until(h,pred=lambda v:v['phase']=='judge');await send(h,'judge',correct=True);await until(h,pred=lambda v:v['phase']=='result');assert server.find(r,ids[1])['coins']==6
                if mode=='fixed' and n==3:
                    await h.close();await until(ws[1],pred=lambda v:not next(p for p in v['players'] if p['id']==ids[0])['online']);h=await sock();ws[0]=h;await send(h,'resume',code=code,resume=sessions[0]['resume']);await until(h,'session');v=await until(h);assert v['dj']==ids[0] and v['host'] and v['djMode']=='fixed'
                    await asyncio.sleep(15.15);assert r['round']==1 and r['phase']=='ready' and server.dj(r)==ids[0]
                else:server.advance(r)
                for j in range(1,total):
                    assert r['round']==j;d=server.find(r,server.dj(r));assert d['id']==(ids[0] if mode=='fixed' else ids[j%n]);assert d['id'] not in r['eligible']
                    await server.command(r,d,{'action':'open'});p=server.find(r,r['eligible'][0]);await server.command(r,p,{'action':'buzz'});await server.command(r,d,{'action':'judge','correct':True})
                    if r['phase']=='steal':
                        victim=next(x for x in r['players'] if x['id'] not in (d['id'],p['id']) and x['coins']>0);await server.command(r,p,{'action':'steal','target':victim['id']})
                    assert r['phase']=='result';assert sum(x['coins'] for x in r['players'])+r['bank']==300
                    if j<total-1:server.advance(r)
                if mode=='fixed':assert server.find(r,ids[0])['coins']==0 and server.find(r,ids[0])['djTurns']==total
                else:assert all(x['djTurns']==total//n for x in r['players'])
                await send(h,'finish');v=await until(h,pred=lambda v:v['phase']=='end');assert len([p for p in v['players'] if p['competing']])==n-(mode=='fixed')
                await server.close_room(r,'Test klaar')
                for w in ws:await w.close()
                print(f'PASS {mode}, {n} telefoons: autorisatie, DJ, bel, munten, reconnect/eindstand',flush=True)
    finally:await runner.cleanup()
asyncio.run(main())
