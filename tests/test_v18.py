"""Production configuration exercise with simulated Mollie and Resend; no real charge.
Uses real HTTP and WebSocket traffic, real SQLite transactions, and a temporary disk file.
"""
import asyncio, os, sys, tempfile, time, re
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as temp:
    os.environ.update(MOLLIE_API_KEY='live_mock_only',KB_DEMO='0',KB_LIVE_READY='1',KB_PUBLIC_URL='https://kroegbaas.de-tapkar.nl',KB_REGISTRY_PATH=temp+'/registry.sqlite3',KB_LICENSE_SECRET='x'*64,KB_ORDER_SECRET='o'*64,KB_ADMIN_SECRET='a'*64,RESEND_API_KEY='fake',KB_MAIL_FROM='Kroegbaas <test@example.test>')
    from aiohttp import web,ClientSession
    import server as s, payments as p, mailauth as a, registry as reg
    assert p.ENABLED and p.LIVE and not s.DEMO
    records={};mail=[]
    async def fake(method,pid='',body=None,idempotency=None,query=''):
        if method=='GET':return records[pid] if pid else {'_embedded':{'payments':list(records.values())},'_links':{'next':None}}
        pid='tr_'+str(len(records)+1);records[pid]=dict(id=pid,mode='live',status='open',amount=body['amount'],metadata=body['metadata'],createdAt=datetime.now(timezone.utc).isoformat(),_links={'checkout':{'href':'https://example.test/checkout/'+pid}});return records[pid]
    async def fake_mail(to,subject,text,key=None):mail.append((to,subject,text,key))
    p.mollie=fake;a.send=fake_mail
    async def receive(w,kind='state',pred=lambda x:True):
        async with asyncio.timeout(5):
            while True:
                x=await w.receive_json()
                if x['type']==kind and pred(x):return x
    async def main():
        runner=web.AppRunner(s.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8798).start();url='http://127.0.0.1:8798'
        d1,d2,d3=('1'*48,'2'*48,'3'*48);address='buyer@example.test';other='other@example.test'
        try:
          async with ClientSession() as c:
            async def api(action,data={},expected=200):
                async with c.post(url+'/api/shop/'+action,json=data) as res:
                    j=await res.json();assert res.status==expected,(action,res.status,j);return j
            async def admin(action,data={},expected=200,key='a'*64):
                async with c.post(url+'/api/admin/'+action,json=data,headers={'Authorization':'Bearer '+key}) as res:
                    assert res.status==expected,(action,res.status,await res.text());return await res.json() if expected==200 else None
            async def login(email,device,expected=200):
                a.RATE.clear();p.RATE.clear()
                ch=(await api('emailStart',{'email':email,'device':device}))['challenge'];code=re.search(r'\b\d{6}\b',mail[-1][2]).group()
                j=await api('emailConfirm',{'challenge':ch,'device':device,'code':code},expected);return j.get('auth')
            async def order(pack,nonce,auth=None,device=d1,email=address):
                data=dict(pack=pack,nonce=nonce,termsAccepted=True,device=device,email=email,auth=auth)
                j=await api('start',data);pid=list(records)[-1];records[pid]['status']='paid';return pid,await api('finish',{'pending':j['pending'],'device':device,'auth':auth})
            conf=await api('config');assert conf['live'] and conf['registry'] and not conf['demo']
            await admin('overview',expected=401,key='bad')
            async with c.ws_connect(url+'/ws') as w:
                await w.send_json({'action':'create','name':'No'});assert 'Koop eerst' in (await receive(w,'error'))['message']
                await w.send_json({'action':'create','name':'Trial','trial':True});ss=await receive(w,'session');assert (await receive(w))['trial'];await s.close_room(s.ROOMS[ss['code']],'closed')
            # Guest payment produces distinct purchase confirmation and automatically sent OTP.
            pid,v=await order('Basis','nonce_________________1');assert v['needsVerification'] and v['challenge'] and 'license' not in v and len(mail)==2
            otp=re.search(r'\b\d{6}\b',mail[-1][2]).group();t1=(await api('emailConfirm',{'challenge':v['challenge'],'code':otp,'device':d1}))['auth'];q={'auth':t1,'device':d1};own=await api('emailRestore',q);assert own['base'] and own['credit']==995 and own['license'].startswith('kblive.')
            await api('emailConfirm',{'challenge':v['challenge'],'code':otp,'device':d1},400)
            await api('emailRestore',{'auth':t1,'device':d2},400)
            # Webhook repeated does not resend receipt, status is confirmed via provider.
            n=len(mail)
            async with c.post(url+'/api/mollie/webhook',data={'id':pid}) as r:assert r.status==200
            assert len(mail)==n
            t2=await login(address,d2);assert (await api('devices',{'auth':t2,'device':d2}))['count']==2
            await login(address,d3,400);await api('logout',q);await login(address,d3,400)
            t1=await login(address,d1);q={'auth':t1,'device':d1};await api('emailRestore',q)
            # Only admin can reset a device; old session cannot be reused after reset.
            await admin('reset',{'owner':a.owner(address),'device':d2,'confirm':True});await api('emailRestore',{'auth':t2,'device':d2},400)
            t3=await login(address,d3);assert (await api('devices',{'auth':t3,'device':d3}))['count']==2
            reg.init();a.SESSIONS.clear();a.BY_OWNER.clear();a.REVOKED.clear();assert (await api('emailRestore',q))['base']
            await api('emailRestore',{'auth':t2,'device':d2},400)
            # Two independent extensions, then refund the earlier one; later ownership remains.
            p1,v1=await order('Hollands','nonce_________________2',t1);assert 'Hollands' in v1['packs']
            p2,v2=await order('Kerst','nonce_________________3',t1);assert set(v2['packs'])=={'Hollands','Kerst'}
            records[p1]['amountRefunded']=p.money(299);own=await api('emailRestore',q);assert own['packs']==['Kerst'] and own['credit']==1294
            p3,v3=await order('Ultimate','nonce_________________4',t1);assert len(v3['packs'])==7 and records[p3]['amount']==p.money(701)
            # Failed and open payments; provider is the authority, no unlock on return alone.
            j=await api('start',{**q,'pack':'Grote Kroegquiz','nonce':'nonce_________________5','termsAccepted':True});pid5=list(records)[-1]
            assert (await api('finish',{**q,'pending':j['pending']}))['status']=='open'
            await api('start',{**q,'pack':'Grote Kroegquiz','nonce':'nonce_________________6','termsAccepted':True},400)
            records[pid5]['status']='canceled';assert (await api('finish',{**q,'pending':j['pending']}))['status']=='canceled';assert not (await api('emailRestore',q))['quiz']
            # Admin gifts: wrong recipient denied; two concurrent requests yield exactly one success.
            gift=(await admin('issue',{'email':other,'pack':'Ultimate','days':30}))['code'];await api('giftRedeem',{**q,'code':gift},400)
            to=await login(other,d1);qo={'auth':to,'device':d1};p.RATE.clear()
            async def attempt():
                async with c.post(url+'/api/shop/giftRedeem',json={**qo,'code':gift}) as r:return r.status,await r.json()
            z=await asyncio.gather(attempt(),attempt());assert sorted(x[0] for x in z)==[200,400],z;assert len((await api('emailRestore',qo))['packs'])==7
            reg.init();await api('giftRedeem',{**qo,'code':gift},400)
            revoked=await admin('issue',{'email':other,'pack':'Grote Kroegquiz','days':0});g=reg.lookup(revoked['code'],a.owner(other));await admin('revoke',{'hash':g['hash']});await api('giftRedeem',{**qo,'code':revoked['code']},400)
            quizGift=(await admin('issue',{'email':address,'pack':'Grote Kroegquiz','days':0}))['code'];assert (await api('giftRedeem',{**q,'code':quizGift}))['quiz']
            own=await api('emailRestore',q);assert own['quiz'] and len(own['packs'])==7
            # No two paid lobbies from either device, including after simulated server restart.
            async with c.ws_connect(url+'/ws') as h:
                await h.send_json(dict(action='create',name='Host',**q,license=own['license'],settings={'genres':['Kerst','Hollands'],'minutes':15}));ss=await receive(h,'session');v=await receive(h);assert v['genres']==['Kerst','Hollands']
                async with c.ws_connect(url+'/ws') as w:
                    await w.send_json(dict(action='create',name='Second',auth=t3,device=d3,license=own['license']));assert 'actief spel' in (await receive(w,'error'))['message']
                    await w.send_json(dict(action='join',name='Host',code=ss['code']));assert 'in gebruik' in (await receive(w,'error'))['message']
                    await w.send_json(dict(action='join',name='Vriend',code=ss['code']));ps=await receive(w,'session');await receive(w);await receive(h,pred=lambda v:len(v['players'])==2)
                    await h.send_json(dict(action='start'));await receive(h,pred=lambda v:v['phase']=='ready');await receive(w,pred=lambda v:v['phase']=='ready');await h.send_json(dict(action='open'));await receive(h,pred=lambda v:v['phase']=='play');await w.send_json(dict(action='buzz'));await receive(h,pred=lambda v:v['phase']=='judge');await h.send_json(dict(action='judge',correct=True));await receive(h,pred=lambda v:v['phase']=='result');r=s.ROOMS[ss['code']];assert any(x['coins']==6 for x in r['players'])
                await h.close()
            await asyncio.sleep(.2);s.ROOMS.clear();s.ACTIVE.clear();s.restore_rooms();r=s.ROOMS[ss['code']];assert r['paused'] and r['phase']=='result' and any(x['coins']==6 for x in r['players']) and s.ACTIVE[a.owner(address)]==ss['code']
            async with c.ws_connect(url+'/ws') as h:
                await h.send_json({'action':'resume','code':ss['code'],'resume':ss['resume']});await receive(h,'session');assert (await receive(h))['paused'];await s.close_room(r,'done')
            assert not reg.load_rooms();assert (await admin('overview'))['audit'];assert (await admin('catalog'))['groups']['Basis']
            print('PASS: live gate (mock), guest auto OTP, device binding/2 slots/no self-reset, durable revocation, provider order index, refunds, upgrade, canceled/open, gift race & persistence, admin auth/reset/revoke, 2-device room lock, multi-genre and game snapshot recovery')
        finally:await runner.cleanup()
    asyncio.run(main())
