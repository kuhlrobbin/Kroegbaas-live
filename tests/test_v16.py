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
    runner=web.AppRunner(s.app);await runner.setup();await web.TCPSite(runner,'127.0.0.1',8794).start()
    try:
      async with ClientSession() as c:
        async def api(action,data,expected=200):
            async with c.post('http://127.0.0.1:8794/api/shop/'+action,json=data) as res:
                m=await res.json();assert res.status==expected,(action,res.status,m);return m
        async def login(address):
            cid=(await api('emailStart',{'email':address}))['challenge'];code=mail[-1][2].split()[3].rstrip('.')
            return (await api('emailConfirm',{'challenge':cid,'code':code}))['auth']
        q=dict(email='guest@example.test',nonce='abcdefghijklmnopqrstuvwxy1',termsAccepted=True)
        for pack in p.PACKS+['Grote Kroegquiz']:
            await api('start',{**q,'pack':pack},400)
        assert not records
        x=await api('start',{**q,'pack':'Basis'});assert records['tr_1']['amount']==p.money(995)
        assert (await api('finish',{'pending':x['pending']}))['status']=='open'
        records['tr_1']['status']='paid'
        v=await api('finish',{'pending':x['pending']});assert v['needsVerification'] and 'license' not in v and v['mailSent']
        await api('start',{**q,'pack':'Ultimate'},400)
        token=await login(q['email']);lic=(await api('emailRestore',{'auth':token}))['license'];assert lic
        await api('start',{**q,'pack':'Hollands','license':lic},400)
        other=await login('other@example.test');await api('start',{**q,'pack':'Hollands','auth':other,'license':lic},400)
        await api('start',{**q,'pack':'Hollands','auth':other},400)
        p.RATE.clear();x=await api('start',{**q,'pack':'Hollands','auth':token,'license':lic,'nonce':'abcdefghijklmnopqrstuvwxy2'});assert records['tr_2']['amount']==p.money(299)
        records['tr_2']['status']='paid';v=await api('finish',{'pending':x['pending'],'auth':token});assert 'Hollands' in v['packs']
        x=await api('start',{**q,'email':'new@example.test','pack':'Ultimate','nonce':'abcdefghijklmnopqrstuvwxy3'});assert records['tr_3']['amount']==p.money(1995)
        records['tr_3']['status']='paid';v=await api('finish',{'pending':x['pending']});assert v['needsVerification'] and 'license' not in v
        t=await login('new@example.test');v=await api('emailRestore',{'auth':t});assert len(v['packs'])==7 and v['base'] and not v['quiz']
        # Durable browser credential: same proof and auth work after a cold process restart.
        a.SESSIONS.clear();a.BY_OWNER.clear();a.REVOKED.clear();a.RATE.clear();p.RATE.clear()
        assert (await api('status',{'auth':t,'license':v['license']}))['base']
        async with c.ws_connect('http://127.0.0.1:8794/ws') as w:
            await w.send_json(dict(action='create',name='Terugkerende koper',auth=t,license=v['license']))
            info=await receive(w,'session');assert (await receive(w))['ownedBase']
            await s.close_room(s.ROOMS[info['code']],'closed')
        await api('status',{'auth':t[:-1]+('a' if t[-1]!='a' else 'b'),'license':v['license']},400)
        fresh=await login('new@example.test');await api('status',{'auth':t,'license':v['license']},400)
        await api('logout',{'auth':fresh});await api('status',{'auth':fresh,'license':v['license']},400)
        print('PASS: remembered signed browser session after simulated restart; direct paid lobby; tampered token, superseded session and logout denied in same process')
        print('PASS: guest Basis/Ultimate; no license before verification; all 8 add-ons blocked without verified base; wrong-owner proof rejected; verified expansion purchase; duplicate purchase blocked')
    finally:await runner.cleanup()
asyncio.run(main())
