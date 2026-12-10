"""Chromium layout checks with inline assets and mocked transport. No live payments."""
from pathlib import Path
import base64, json
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]/'web'
css=(root/'style.css').read_text()
logo='data:image/webp;base64,'+base64.b64encode((root/'assets/kroegbaas-logo-v14.webp').read_bytes()).decode()
pub='data:image/webp;base64,'+base64.b64encode((root/'assets/pub.webp').read_bytes()).decode()
css=css.replace('assets/pub.webp',pub)
js=(root/'app.js').read_text().replace('assets/kroegbaas-logo-v14.webp',logo)
mock='''window.KB_CONFIG={server:'https://example.test',publicUrl:'https://example.test'};class MockSocket {constructor(){this.readyState=1;setTimeout(()=>this.onopen?.(),0)}send(){}close(){}} window.WebSocket=MockSocket;window.fetch=async (url)=>({ok:true,json:async()=>url.endsWith('/config')?{emailEnabled:true}:{base:false,credit:0,packs:[],enabled:true,emailEnabled:true,quiz:false}});'''
html=(root/'index.html').read_text().replace('assets/kroegbaas-logo-v14.webp',logo).replace('<link rel="stylesheet" href="style.css?v=18.1">','<style>'+css+'</style>').replace('<script src="config.js"></script>','<script>'+mock+'</script>').replace('<script src="app.js?v=18.1"></script>','<script>'+js+'</script>')
# Test fixtures mimic the server's view shape; no networking assertions here.
players=[dict(id='p1',name='Kroegtijger met een lange naam',coins=8,online=True,competing=True),dict(id='p2',name='Feestbeest',coins=5,online=True,competing=True)]
state=dict(code='123456',me='p1',host=True,phase='lobby',players=players,maxPlayers=12,gameMode='classic',djMode='rotate',minutes=30,source='spotify',genre='Basis',packs=['Hollands','Kerst'],ownedPacks=[],ownedBase=False,ownedQuiz=False,trial=True,demo=True,events=[],allowLate=False,locked=False,round=1,total=24,kind='title',label='Kroegkraker',instruction='Raad de titel van het nummer',reward=1,dj='p2',djName='Feestbeest',eligible=['p1'],excluded=[],paused=False,practice=False,tiebreak=False,stealsRemaining=2,stealCost=1,stealAmount=2,canSteal=True,track=dict(title='Example',artist='Artist'),message='Goed antwoord',resultSeconds=15,deadline=9999999999999)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    for w,h in [(320,640),(390,844),(768,1024),(1024,768),(1440,900),(844,390)]:
        page=browser.new_page(viewport={'width':w,'height':h});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        # set_content avoids the environment's blocked localhost navigation; file assets embedded.
        page.set_content(html,wait_until='domcontentloaded');page.locator('#create').wait_for()
        def fit(view):
            overflow=page.evaluate('document.documentElement.scrollWidth > innerWidth+1');assert not overflow,(w,h,view,page.evaluate('document.documentElement.scrollWidth'))
        fit('home');assert page.locator('#create').is_disabled();assert page.locator('#trialEntry').is_visible();assert page.locator('.logo-heading img').evaluate('e=>e.naturalWidth')>0
        if w in [390,1440]:page.screenshot(path=f'/mnt/data/kb181-home-{w}.png',full_page=True)
        page.locator('#hamburger').click();page.locator('#rules').click();page.locator('#rules-end').wait_for();fit('rules');assert page.locator('.round-rule').count()==6;assert page.locator('#rules-quiz').count()==1;assert page.locator('#homeLogo').is_visible();
        if w in [390,1440]:page.screenshot(path=f'/mnt/data/kb181-rules-{w}.png',full_page=True)
        page.locator('#homeLogo').click();page.locator('#create').wait_for();page.locator('#buy').click();page.locator('.featured-grid').wait_for();fit('shop');assert page.locator('[data-shop=Basis]').is_enabled();assert page.locator('[data-shop=Ultimate]').is_enabled();assert page.locator('.shop-grid button:enabled').count()==0;assert page.locator('#restoreProof').is_visible();assert page.locator('#payOrder').is_disabled();assert page.evaluate("!!(document.querySelector('#shopContent').compareDocumentPosition(document.querySelector('#checkoutPanel')) & Node.DOCUMENT_POSITION_FOLLOWING)");page.locator('[data-shop=Basis]').click();page.locator('#guestEmail').wait_for();fit('guest checkout');assert page.locator('#orderAmount').inner_text()=='€ 9,95';page.locator('#guestEmail').fill('test@example.test');page.locator('#restoreProof').fill('test-cadeau');page.locator('[data-shop=Ultimate]').click();assert page.locator('#orderAmount').inner_text()=='€ 19,95';assert page.locator('#guestEmail').input_value()=='test@example.test';assert page.locator('#restoreProof').input_value()=='test-cadeau';page.locator('#cancelGuest').click();assert page.locator('#payOrder').is_disabled();assert page.locator('#restoreProof').is_visible();page.locator('#restoreProof').fill('');page.locator('#guestEmail').fill('');assert page.locator('.shop-grid .pack-price').first.inner_text()=='€ 2,99';assert page.locator('#agreeTerms').count()==1;page.locator('#agreeTerms').check();assert page.locator('#agreeTerms').is_checked()
        if w in [390,1440]:page.screenshot(path=f'/mnt/data/kb181-shop-{w}.png',full_page=True)
        page.locator('#homeLogo').click();page.locator('#create').wait_for();page.evaluate('(v)=>{S=v;render()}',state);page.locator('.lobby-roster').wait_for();fit('lobby')
        page.evaluate("()=>{S={...S,phase:'play'};render()}");page.locator('#buzz').wait_for();fit('bell');assert page.locator('#buzz').bounding_box()['width']>100
        page.evaluate("()=>{S={...S,phase:'result'};render()}");page.locator('.ranks').wait_for();fit('result')
        page.evaluate("()=>{S={...S,phase:'play',gameMode:'quiz',kind:'quiz',label:'Grote Kroegquiz',quizSeconds:30,submitted:false};render()}");page.locator('#quizForm').wait_for();fit('quiz')
        assert not errors,errors
        print(f'PASS {w}x{h}: home, rules, logo navigation, shop, checkout, lobby, bell, ranking, quiz',flush=True);page.close()
    browser.close()
