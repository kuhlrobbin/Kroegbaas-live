import asyncio, json, os, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['KB_DEMO']='1'
from aiohttp import web, ClientSession
import server
GENRE='Piratenhits / Geheime Zender'
async def until(ws,kind='state',phase=None):
    while True:
        msg=await asyncio.wait_for(ws.receive_json(),5)
        if msg['type']==kind and (phase is None or msg.get('phase')==phase):return msg
async def main():
    assert len(server.CAT)==800
    assert len({x['id'] for x in server.CAT})==800
    assert sum(x['genre']==GENRE for x in server.CAT)==100
    assert GENRE in (server.ROOT/'web/app.js').read_text()
    runner=web.AppRunner(server.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8771).start()
    try:
        async with ClientSession() as c:
            for n in (3,8,12):
                sockets=[]
                for i in range(n):
                    ws=await c.ws_connect('http://127.0.0.1:8771/ws');sockets.append(ws)
                    await ws.send_json(dict(action='create' if i==0 else 'join',name=f'P{i}',**({} if i==0 else dict(code=code))))
                    code=(await until(ws,'session'))['code'];await until(ws)
                h=sockets[0]
                await h.send_json(dict(action='demoBuy',pack='Ultimate'))
                while GENRE not in (await until(h))['ownedPacks']:pass
                await h.send_json(dict(action='settings',genre=GENRE,minutes=60))
                while (await until(h))['genre']!=GENRE:pass
                await h.send_json(dict(action='start'))
                state=await until(h,phase='ready');r=server.ROOMS[code]
                assert state['total']==48 and len(r['tracks'])==48 and all(x['genre']==GENRE for x in r['tracks'])
                assert len({x['id'] for x in r['tracks']})==48
                assert 'track' in state and 'track' not in await until(sockets[1],phase='ready')
                await server.close_room(r,'Test klaar')
                for ws in sockets:await ws.close()
                print(f'PASS: {n} spelers, 48 unieke piratenhits, genre-filter en verborgen antwoorden')
    finally:await runner.cleanup()
asyncio.run(main())
