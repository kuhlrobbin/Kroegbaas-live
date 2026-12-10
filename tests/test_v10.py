import os, sys, asyncio, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['MOLLIE_API_KEY']='test_fake_unit_test_only';os.environ['KB_DEMO']='1'
from aiohttp import web, ClientSession
import server as s, payments as p
payments={};calls=[]
async def fake(method,pid='',body=None,idempotency=None):
    if method=='GET':return payments[pid]
    calls.append(body);pid='tr_'+str(len(calls));payments[pid]=dict(id=pid,mode='test',status='open',amount=body['amount'],metadata=body['metadata'],_links={'checkout':{'href':'https://example.test/checkout/'+pid}});return payments[pid]
p.mollie=fake
async def main():
    runner=web.AppRunner(s.app);await runner.setup();site=web.TCPSite(runner,'127.0.0.1',8789);await site.start()
    try:
      async with ClientSession() as c:
        async def api(action,data,expected=200):
            async with c.post('http://127.0.0.1:8789/api/shop/'+action,json=data) as res:
                assert res.status==expected,(res.status,await res.text());return await res.json()
        async def buy(pack,license='',cost=995):
            a=await api('start',dict(pack=pack,license=license,nonce='abcdefghijklmnopqrs'+str(len(calls))));pid='tr_'+str(len(calls));assert payments[pid]['amount']==p.money(cost)
            assert (await api('finish',{'pending':a['pending']}))['status']=='open'
            payments[pid]['status']='paid';v=await api('finish',{'pending':a['pending']});assert v['status']=='paid';return v['license']
        await api('start',dict(pack='Hollands',nonce='abcdefghijklmnopqrst'),400)
        lic=await buy('Basis');assert (await api('status',{'license':lic}))['base']
        lic=await buy('Hollands',lic,299);lic=await buy('Ultimate',lic,701);v=await api('status',{'license':lic});assert len(v['packs'])==7 and not v['quiz']
        lic=await buy('Grote Kroegquiz',lic,995);assert (await api('status',{'license':lic}))['quiz'];await api('status',{'license':lic+'a'},400)
        async with c.ws_connect('http://127.0.0.1:8789/ws') as w:
            await w.send_json(dict(action='create',name='Test',license=lic));session=await w.receive_json();assert session['type']=='session';state=await w.receive_json();assert state['ownedQuiz'] and len(state['ownedPacks'])==7
            async with c.ws_connect('http://127.0.0.1:8789/ws') as w2:
                await w2.send_json(dict(action='create',name='Test2',license=lic));assert (await w2.receive_json())['type']=='error'
            await s.close_room(s.ROOMS[session['code']],'closed')
        payments['tr_2']['amountRefunded']=p.money(299);await api('status',{'license':lic},400)
        print('PASS mocked Mollie HTTP checkout, grant, upgrade 701 cents, separate quiz, tamper/refund, WS entitlement and active room lock')
        r=s.room('123456',None,None);s.ROOMS[r['code']]=r;h=s.add(r,'DJ');a=s.add(r,'A');b=s.add(r,'B');r['host']=h['id'];r['tracks']=s.CAT[:12];s.next_round(r)
        async def cmd(x,action,**kw):await s.command(r,x,dict(action=action,**kw))
        await cmd(h,'open');await cmd(a,'buzz');await cmd(h,'judge',correct=True);assert a['coins']==6
        await cmd(h,'pause');assert r['paused'] and r['deadline']==0;await cmd(h,'unpause');assert r['deadline']>int(time.time()*1000)
        await cmd(h,'correctJudge');assert a['coins']==5 and r['phase']=='judge';await cmd(h,'judge',correct=False);assert a['coins']==4
        await cmd(h,'correctJudge');assert a['coins']==5 and r['phase']=='judge';await cmd(h,'judge',correct=True);assert a['coins']==6
        await cmd(h,'finish');await cmd(h,'rematch');assert r['phase']=='lobby' and all(x['coins']==5 for x in r['players']);await cmd(h,'lockLobby',locked=True)
        async with c.ws_connect('http://127.0.0.1:8789/ws') as w:
            await w.send_json(dict(action='join',name='No',code=r['code']));assert (await w.receive_json())['type']=='error'
        r['gameMode']='quiz';r['djMode']='fixed';r['tracks']=s.CAT[:12];s.next_round(r);await cmd(h,'open');await cmd(h,'pause');assert r['paused'];await cmd(h,'unpause');await cmd(a,'quizSubmit',artist=r['tracks'][0]['artist'],title='wrong',round=1);await s.quiz_end(r);assert a['points']==1;await cmd(h,'quizCorrect',target=a['id'],field='title',correct=True);assert a['points']==2
        assert s.view(r,h)['quizReview'][0]['given']['title']=='wrong' and not s.view(r,a)['quizReview']
        async with c.get('http://127.0.0.1:8789/api/screen/123456') as res:
            data=await res.json();assert 'track' in data and 'quizReview' not in data and 'id' not in data['players'][0]
        r['phase']='ready'
        async with c.get('http://127.0.0.1:8789/api/screen/123456') as res:assert 'track' not in await res.json()
        print('PASS pause/resume, correct judgment, rematch, lock, quiz correction, safe scoreboard')
    finally:await runner.cleanup()
asyncio.run(main())
