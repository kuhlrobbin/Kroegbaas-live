import os,sys,asyncio,time,hmac,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.update(MOLLIE_API_KEY='test_mock_only',KB_DEMO='1',KB_LICENSE_SECRET='x'*64,KB_GIFT_SECRET='g'*64,RESEND_API_KEY='fake',KB_MAIL_FROM='Kroegbaas <test@example.test>')
from aiohttp import web,ClientSession
import server as s, payments as p, mailauth as a
records={};mail=[]
async def fake(method,pid='',body=None,idempotency=None,query=''):
    if method=='GET':return records[pid] if pid else {'_embedded':{'payments':list(records.values())},'_links':{'next':None}}
    pid='tr_'+str(len(records)+1);records[pid]=dict(id=pid,mode='test',status='open',amount=body['amount'],metadata=body['metadata'],createdAt=f'2026-12-10T12:00:{len(records):02d}Z',_links={'checkout':{'href':'https://example.test/checkout/'+pid}});return records[pid]
async def fake_mail(to,subject,text,key=None):mail.append((to,subject,text,key))
p.mollie=fake;a.send=fake_mail
async def receive(w,kind='state',pred=lambda x:True):
    while True:
        m=await asyncio.wait_for(w.receive_json(),5)
        if m['type']==kind and pred(m):return m
async def main():
    runner=web.AppRunner(s.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8793).start();url='http://127.0.0.1:8793'
    try:
      async with ClientSession() as c:
        async def api(action,data,expected=200):
            async with c.post(url+'/api/shop/'+action,json=data) as res:
                m=await res.json();assert res.status==expected,(action,res.status,m);assert res.headers.get('Cache-Control')=='no-store';return m
        async def login(address):
            cid=(await api('emailStart',{'email':address}))['challenge'];code=mail[-1][2].split()[3].rstrip('.')
            assert len(code)==6;await api('emailConfirm',{'challenge':cid,'code':'x'},400)
            token=(await api('emailConfirm',{'challenge':cid,'code':code}))['auth'];await api('emailConfirm',{'challenge':cid,'code':code},400);return token
        owner='buyer@example.test';token=await login(owner);assert not (await api('emailRestore',{'auth':token}))['base']
        async def buy(pack,token,license='',cost=995):
            p.RATE.clear() # simulate passage of time between separate customer purchases
            q=dict(pack=pack,auth=token,license=license,nonce='abcdefghijklmnopqrstuvwxyz'+str(len(records)),termsAccepted=True)
            x=await api('start',q);pid='tr_'+str(len(records));assert records[pid]['amount']==p.money(cost);assert records[pid]['metadata']['owner']==a.session(token)['owner'];await api('start',q,400);await api('finish',{'auth':token,'pending':x['pending']});records[pid]['status']='paid'
            before=len(mail)
            async with c.post(url+'/api/mollie/webhook',data={'id':pid}) as response:assert response.status==200
            assert len(mail)==before+1 and mail[-1][0]==a.session(token)['email']
            async with c.post(url+'/api/mollie/webhook',data={'id':pid}) as response:assert response.status==200
            assert len(mail)==before+1
            out=await api('finish',{'auth':token,'pending':x['pending']});assert out['mailSent'] and len(mail)==before+1;return out['license']
        await api('start',{'auth':token,'pack':'Basis','nonce':'abcdefghijklmnopqrstuvwxyz'},400)
        lic=await buy('Basis',token);lic=await buy('Hollands',token,lic,299);lic=await buy('Ultimate',token,lic,701);lic=await buy('Grote Kroegquiz',token,lic,995)
        assert len((await api('status',{'auth':token,'license':lic}))['packs'])==7
        # copying proof alone, or verification as a different email, cannot host.
        await api('status',{'license':lic},400);other=await login('other@example.test');await api('status',{'license':lic,'auth':other},400)
        async with c.ws_connect(url+'/ws') as w:
            await w.send_json(dict(action='create',name='No',license=lic,auth=other));await receive(w,'error')
            await w.send_json(dict(action='create',name='Host',license=lic,auth=token));ss=await receive(w,'session');assert (await receive(w))['ownedQuiz']
            # New device activation blocked during game.
            cid=(await api('emailStart',{'email':owner}))['challenge'];code=mail[-1][2].split()[3].rstrip('.');await api('emailConfirm',{'challenge':cid,'code':code},400)
            await s.close_room(s.ROOMS[ss['code']],'closed');p.RATE.clear();new=(await api('emailConfirm',{'challenge':cid,'code':code}))['auth'];await api('status',{'auth':token,'license':lic},400)
        # Simulated server restart: no local purchase history; Mollie reconstructs all rights.
        a.SESSIONS.clear();a.BY_OWNER.clear();a.RATE.clear();p.RATE.clear();p.OPEN_ORDERS.clear();token=await login(owner);restored=await api('emailRestore',{'auth':token});assert restored['base'] and restored['quiz'] and len(restored['packs'])==7
        # Gift bound to rental customer's email, upgrade after gift, restore upgrade from provider.
        giftowner='renter@example.test';gt=await login(giftowner);ident='gift_e_'+hmac.new(s.GIFT_SECRET.encode(),giftowner.encode(),hashlib.sha256).hexdigest()[:40];gift=ident+'.'+hmac.new(s.GIFT_SECRET.encode(),ident.encode(),hashlib.sha256).hexdigest()
        assert (await api('status',{'auth':gt,'license':gift}))['base'];await api('status',{'auth':other,'license':gift},400);await api('giftBackup',{'auth':gt,'license':gift});giftlic=await buy('Ultimate',gt,gift,1000);assert len((await api('emailRestore',{'auth':gt}))['packs'])==7
        # Withdrawal is public, explicit confirmation required, sends two messages.
        await api('withdraw',dict(name='Test',email=owner,reference='tr_1'),400);before=len(mail);await api('withdraw',dict(name='Test',email=owner,reference='tr_1',confirm=True));assert len(mail)==before+2 and mail[-2][0]==a.SUPPORT and mail[-1][0]==owner
        for path in ['/','/informatie.html','/herroepen.html','/withdraw.js']:
            async with c.get(url+path) as res:assert res.status==200
        print('PASS: email challenge, one-time code, owner-bound receipt, active-game device lock, restore after restart, gift binding & upgrade, confirmation and withdrawal mail (mocked)')
        # Fake live websocket objects for deterministic fixed host takeover/tiebreak test.
        class WS:
            closed=False
            async def send_json(self,d):pass
        for mode,n in [('fixed',3),('rotate',2),('rotate',3)]:
            r=s.room('123456',None,'test');r['djMode']=mode;players=[s.add(r,str(i)) for i in range(n)];h=players[0];r['host']=h['id'];r['tracks']=s.CAT[:12];r['phase']='end';r['round']=11
            for x in players:x['ws']=WS()
            if mode=='fixed':
                h['ws']=None;h['offlineSince']=time.monotonic()-31;await s.command(r,players[1],{'action':'takeover'});assert r['host']==players[1]['id'] and not s.competing(r,h) and not s.competing(r,players[1]);continue
            await s.command(r,h,{'action':'tiebreak'});assert r['tiebreak'] and len(r['tracks'])==12+n;assert len(r['eligible'])==n-1
            for _ in range(n):
                d=s.find(r,s.dj(r));x=s.find(r,r['eligible'][0]);await s.command(r,d,{'action':'open'});await s.command(r,x,{'action':'buzz'});await s.command(r,d,{'action':'judge','correct':True});s.advance(r)
            assert r['phase']=='end' and sum(x['coins'] for x in players)+r['bank']==s.COIN_TOTAL
        print('PASS: fixed DJ takeover, balanced tiebreak (2/3 players), coin conservation')
    finally:await runner.cleanup()
asyncio.run(main())
