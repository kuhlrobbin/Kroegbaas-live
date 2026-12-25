"""Local SQLite/HTTP/WS and Chromium regression; no production provider calls."""
import asyncio, os, sys, tempfile
from pathlib import Path
from aiohttp import web, ClientSession
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory() as tmp:
    os.environ.pop('KB_DATABASE_URL',None)
    os.environ.update(MOLLIE_API_KEY='live_mock_only',KB_DEMO='0',KB_LIVE_READY='1',KB_PUBLIC_URL='https://kroegbaas.de-tapkar.nl',KB_REGISTRY_PATH=tmp+'/db.sqlite',KB_LICENSE_SECRET='x'*64,KB_ORDER_SECRET='o'*64,KB_ADMIN_SECRET='a'*64,RESEND_API_KEY='fake',KB_MAIL_FROM='Test <test@example.test>',KB_REVIEW_PASSWORD='test-secret-not-for-production-'+('q'*40),KB_PLAY_BILLING_ENABLED='0')
    import server as s, payments as p, mailauth as a, registry as reg
    if os.getenv('KB_TEST_BROWSER')=='1':
        from playwright.async_api import async_playwright
    # An empty normal customer must never acquire reviewer entitlement.
    mail=[]
    async def fake_mail(to,subject,text,*args,**kwargs):mail.append((to,subject,text))
    async def fail_provider(*args,**kwargs):raise AssertionError('Unexpected payment provider call')
    a.send=fake_mail;p.mollie=fail_provider;p.play_provider=fail_provider
    async def main():
        runner=web.AppRunner(s.app);await runner.setup();site=web.TCPSite(runner,'127.0.0.1',0);await site.start();port=site._server.sockets[0].getsockname()[1];url=f'http://127.0.0.1:{port}'
        d='d'*48;d2='e'*48
        try:
          async with ClientSession() as c:
            async def post(path,data,expected=200):
                async with c.post(url+path,json=data) as res:
                    j=await res.json();assert res.status==expected,(path,res.status,j);return j
            async def shop(action,data={},expected=200):return await post('/api/shop/'+action,data,expected)
            async def login(device):return (await shop('reviewLogin',dict(username=a.REVIEW_USER,password=a.REVIEW_PASSWORD,device=device)))['auth']
            assert (await shop('config'))['reviewEnabled']
            assert (await shop('playConfig'))['termsVersion']==p.TERMS_VERSION
            await shop('reviewLogin',dict(username=a.REVIEW_USER,password='wrong',device=d),400)
            t=await login(d);q=dict(auth=t,device=d)
            assert a.session(t,d)['review'];assert a.is_review_owner(a.session(t,d)['owner'])
            await shop('emailRestore',dict(auth=t,device=d2),400)
            await shop('emailRestore',dict(auth=t[:-1]+('0' if t[-1]!='0' else '1'),device=d),400)
            v=await shop('emailRestore',q);assert v['base'] and v['solo'] and v['quiz'] and v['allin'] and len(v['packs'])==7 and v['review'] and not v['license']
            assert (await shop('devices',q))['review']
            for action in ('start','giftRedeem','finish','activatePurchase','withdraw','playPrepare','playVerify'):
                await shop(action,{**q,'sku':'het_kroegspel','token':'dummy'},400)
            # Three and more distinct review devices can sign in; the normal two-device limit is not bypassed for buyers.
            for device in ('f'*48,'g'*48):assert (await shop('emailRestore',dict(auth=await login(device),device=device)))['review']
            # Do one real solo round, including rank insertion, and check isolation.
            v=await post('/api/solo/start',{**q,'nick':'Review Test'});rid=v['id']
            for idx in range(s.HIT_COUNT):
                await post('/api/solo/skip',{**q,'id':rid,'idx':idx})
                v=await post('/api/solo/next',{**q,'id':rid,'idx':idx})
            assert v['finished']
            board=await post('/api/solo/board',q);assert len(board['top'])==1 and board['top'][0]['name']=='Review Test'
            public=await post('/api/solo/board',{'device':d2});assert public['top']==[]
            # Group lobby creation through actual websocket and access check for both modes.
            for game in ('classic','quiz'):
                async with c.ws_connect(url+'/ws') as ws:
                    await ws.send_json(dict(action='create',name='Review host',gameMode=game,**q))
                    async with asyncio.timeout(5):
                        while True:
                            msg=await ws.receive_json()
                            assert msg['type']!='error',msg
                            if msg['type']=='state':break
                    code=msg['code'];assert s.ROOMS[code]['gameMode']==game
                    await s.close_room(s.ROOMS[code],'Test klaar')
            # OTP still works for a normal buyer, no review grants, and device limit stays two.
            for device in (d,d2,'h'*48):
                ch=(await shop('emailStart',{'email':'normal@example.test','device':device}))['challenge']
                otp=a.CHALLENGES[ch]['code']
                normal=await shop('emailConfirm',{'challenge':ch,'code':otp,'device':device},400 if device=='h'*48 else 200)
                if 'auth' in normal:
                    n=await shop('emailRestore',dict(auth=normal['auth'],device=device));assert not n['base'] and not n['solo'] and not n['quiz'] and not n.get('review')
            # Paid legacy orders retain access. New checkout requires the current terms,
            # and the signed purchase metadata / confirmation carry the new wording.
            p.RATE.clear()
            owner=a.owner('normal@example.test')
            with reg.tx() as cdb:
                nonce=cdb.execute('SELECT nonce FROM devices WHERE mode=? AND owner=? AND device=?',(reg.MODE,owner,d)).fetchone()['nonce']
            normal_q={'auth':a.signed_device_session('normal@example.test',d,nonce),'device':d}
            md=dict(app=p.APP_ID,root=owner,owner=owner,pack='Basis',buyerEmail='normal@example.test',terms='2026-12-10-v12')
            md['orderSig']=p.order_signature(md,p.money(p.BASE))
            records={'tr_legacy':dict(id='tr_legacy',mode='live',status='paid',metadata=md,amount=p.money(p.BASE),createdAt='2020-01-01T10:00:00Z')}
            reg.order(owner,'tr_legacy')
            async def simulated_mollie(method,pid='',body=None,**kwargs):
                if method=='GET':return records[pid]
                records['tr_new']=dict(id='tr_new',mode='live',status='open',metadata=body['metadata'],amount=body['amount'],_links={'checkout':{'href':'https://example.test/checkout/tr_new'}})
                return records['tr_new']
            p.mollie=simulated_mollie
            n=await shop('emailRestore',normal_q);assert n['base'] and not n['solo'] and n['license']
            order={**normal_q,'pack':'Kraak de Hit','nonce':'a'*25,'termsAccepted':True}
            await shop('start',order,400)
            await shop('start',{**order,'termsVersion':p.TERMS_VERSION})
            assert records['tr_new']['metadata']['terms']==p.TERMS_VERSION
            records['tr_new']['status']='paid';await p._send_receipt({'email':'normal@example.test'},None,records['tr_new']);assert p.ACCESS_INFO in mail[-1][2]
            await p._send_receipt({'email':'normal@example.test'},None,records['tr_legacy']);assert p.ACCESS_INFO not in mail[-1][2]
            os.environ['KB_PLAY_BILLING_ENABLED']='1';os.environ['KB_PLAY_SERVICE_ACCOUNT_JSON']='test-only'
            await shop('playPrepare',{**normal_q,'sku':'grote_kroegquiz'},400)
            prepared=await shop('playPrepare',{**normal_q,'sku':'grote_kroegquiz','termsAccepted':True,'termsVersion':p.TERMS_VERSION});assert prepared['account']==p.play_account(owner)
            os.environ['KB_PLAY_BILLING_ENABLED']='0';os.environ.pop('KB_PLAY_SERVICE_ACCOUNT_JSON',None)
            p.mollie=fail_provider
            p.RATE.clear()  # simulate a fresh rate-limit window after the dense test sequence
            # Browser: real UI in a simulated Android user agent. No native billing required.
            if os.getenv('KB_TEST_BROWSER')=='1':
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv('KB_CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
                    page=await browser.new_page(viewport={'width':390,'height':844},user_agent='Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 Chrome/130.0 Mobile Safari/537.36 KroegbaasAndroid/1.3')
                    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                    await page.goto(url+'/?account=1',wait_until='domcontentloaded');await page.locator('#reviewForm').wait_for(state='attached');await page.get_by_text('Google Play reviewer sign-in',exact=True).click();await page.locator('#reviewUser').fill(a.REVIEW_USER);await page.locator('#reviewPassword').fill(a.REVIEW_PASSWORD);await page.locator('#reviewForm button').click();await page.locator('#playSoloOwned').wait_for();assert await page.locator('#playOwned').is_visible();assert await page.locator('#playQuizOwned').is_visible();assert 'testaccount' in await page.locator('#accountContent').inner_text();await page.reload();await page.locator('#playSoloOwned').wait_for();assert not errors,errors
                    await browser.close()
            p.RATE.clear()
            await shop('logout',q);await shop('emailRestore',q,400)
            t=await login(d);a.REVIEW_PASSWORD='rotated-'+('z'*40);await shop('emailRestore',dict(auth=t,device=d),400)
            a.REVIEW_PASSWORD='';assert not (await shop('config'))['reviewEnabled'];await shop('reviewLogin',dict(username=a.REVIEW_USER,password='wrong',device=d),400)
          print('PASS: review login, wrong password, tamper, device binding, paid entitlements, payment blocks, separate score ranking, both lobby modes, normal OTP/device limit, legacy purchase retained, current checkout terms and receipt, Play order preparation, optional Android-size browser login + reload, logout, rotation, disabled mode.')
        finally:await runner.cleanup()
    asyncio.run(main())
