"""Apply the Kroegbaas v0.18.2 cumulative release update at image build time.
The original v18.1 web assets must be present in the repository.
Fail on unexpected source rather than silently deploying a partial change.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def replace(s, old, new, n=1):
    found = s.count(old)
    if found != n:
        raise RuntimeError(f'Unexpected v0.18.2 source ({found}/{n} matches): {old[:100]}')
    return s.replace(old, new)

def cut(s, start, end):
    """Remove one precisely bounded section, keeping its end marker."""
    if s.count(start) != 1:
        raise RuntimeError(f'Unexpected section: {start}')
    a = s.index(start)
    b = s.index(end, a + len(start))
    return s[:a] + s[b:]

GIFT_PAGE = r'''let giftChallenge='',giftVerifiedEmail='';
async function giftPage(){
  root.innerHTML=card(`<p class="eyebrow">Jouw Kroegbaas</p><h2>🎁 Cadeaucode activeren</h2><p>Heb je Kroegbaas cadeau gekregen? Activeer hier gratis jouw pakket.</p><div id="giftContent"><p>Even controleren…</p></div><p id="giftMessage" class="inline-message" role="status" hidden></p>${button('back','Terug naar hoofdmenu','outline')}`,'account-shell gift-shell');
  bind('back',()=>navTo('home'));let el=$('giftContent');
  try{
    const conf=await shopApi('config',{});
    if(mode!=='gift'||!el.isConnected)return;
    shopConfig=conf;giftVerifiedEmail='';
    if(buyerAuth&&conf.registry){
      try{const d=await shopApi('devices',{});giftVerifiedEmail=d.email||''}
      catch(e){if(!e.message.startsWith('Verifieer eerst je e-mailadres'))throw e;forgetAuth();paidLicense=giftCode='';saveLocal('kb-paid-license','');saveLocal('kb-gift','')}
    }
    if(mode!=='gift'||!el.isConnected)return;
    const needEmail=conf.emailEnabled&&!buyerAuth;
    el.innerHTML=`<form id="giftForm"><label for="restoreProof">Cadeaucode</label><textarea id="restoreProof" rows="2" maxlength="150" required autocomplete="off" spellcheck="false" placeholder="Plak hier je cadeaucode">${esc(giftDraft)}</textarea>${needEmail?`<label for="giftEmail">E-mailadres</label><input id="giftEmail" type="email" autocomplete="email" maxlength="254" required placeholder="jij@voorbeeld.nl" value="${esc(checkoutEmail)}"><p class="small">Gebruik het e-mailadres waarvoor je cadeau is bedoeld.</p>`:buyerAuth?`<p class="small returning-player">✓ ${giftVerifiedEmail?'Ingelogd als '+esc(giftVerifiedEmail):'Je e-mailadres is geverifieerd.'}</p>`:''}<button id="restore" type="submit" class="gold">Cadeaucode activeren</button></form><form id="otpForm" ${needEmail&&history.state?.layer==='otp'&&giftChallenge?'':'hidden'}><p class="small">Vul de zescijferige code uit je e-mail in.</p><label for="otp">Verificatiecode</label><input id="otp" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" required><button class="gold" type="submit">Verifiëren en cadeau activeren</button><p id="otpMessage" class="inline-message" role="status" hidden></p></form>${buyerAuth?button('giftOtherEmail','Ander e-mailadres gebruiken','outline'):''}<p class="small">Een persoonlijke cadeaucode is eenmalig. Je pakket staat na activatie bij Mijn aankopen. Je hoeft niets te betalen.</p>`;
    $('restoreProof').addEventListener('input',e=>giftDraft=e.target.value);
    $('giftEmail')?.addEventListener('input',e=>{checkoutEmail=e.target.value;giftChallenge='';emailChallenge='';$('otpForm').hidden=true;$('otp').value='';localMessage('giftMessage','');if(history.state?.layer==='otp')writeRoute('gift','',true)});
    $('giftForm').onsubmit=async e=>{
      e.preventDefault();if(shopBusy)return;giftDraft=$('restoreProof').value.trim();
      if(!giftDraft){localMessage('giftMessage','Vul eerst je cadeaucode in.');return}
      if(!needEmail){await activateCheckoutGift();return}
      const b=$('restore');shopBusy=true;b.disabled=true;
      try{
        const emailInput=$('giftEmail');checkoutEmail=emailInput.value;const requestedEmail=checkoutEmail;emailInput.disabled=true;const v=await shopApi('emailStart',{email:requestedEmail});
        if(mode!=='gift'||!el.isConnected||checkoutEmail!==requestedEmail)return;
        giftChallenge=emailChallenge=v.challenge;setNavLayer('otp');$('otpForm').hidden=false;$('otp').value='';
        localMessage('giftMessage','Inlogcode verzonden naar '+checkoutEmail+'. Controleer je e-mail.');$('otp').focus();
      }catch(e){if(el.isConnected)localMessage('giftMessage',e.message)}finally{shopBusy=false;b.disabled=false;if(el.isConnected&&$('giftEmail'))$('giftEmail').disabled=false}
    };
    $('otpForm').onsubmit=async e=>{
      e.preventDefault();if(shopBusy||!giftChallenge)return;
      const b=e.target.querySelector('button');const first=$('restore');const emailInput=$('giftEmail');shopBusy=true;b.disabled=true;first.disabled=true;if(emailInput)emailInput.disabled=true;
      try{
        const v=await shopApi('emailConfirm',{challenge:giftChallenge,code:$('otp').value});
        buyerAuth=v.auth;saveLocal('kb-buyer-auth',buyerAuth);giftChallenge=emailChallenge='';
        const own=await shopApi('emailRestore',{});ownedState=own;paidLicense=own.license||'';saveLocal('kb-paid-license',paidLicense);
        if(mode!=='gift'||!el.isConnected)return;
        if(history.state?.layer==='otp')writeRoute('gift','',true);
        // Refresh the form to reflect the verified account, then redeem the code.
        await giftPage();shopBusy=false;if(mode==='gift')await activateCheckoutGift();
      }catch(e){if(el.isConnected){if(buyerAuth){await giftPage();localMessage('giftMessage',e.message)}else localMessage('otpMessage',e.message)}}
      finally{shopBusy=false;b.disabled=false;first.disabled=false;if(emailInput)emailInput.disabled=false}
    };
    bind('giftOtherEmail',async()=>{
      if(shopBusy||!confirm('Uitloggen op dit apparaat om een ander e-mailadres te gebruiken?'))return;
      try{await shopApi('logout',{})}catch{}
      forgetAuth();paidLicense=giftCode='';for(const k of ['kb-paid-license','kb-gift'])saveLocal(k,'');checkoutEmail='';giftChallenge=emailChallenge='';
      if(mode==='gift'){writeRoute('gift','',true);giftPage()}
    });
  }catch(e){if(mode==='gift'&&el.isConnected){el.innerHTML='<p>'+esc(e.message)+'</p>'+button('giftRetry','Opnieuw proberen','outline');bind('giftRetry',giftPage)}}
}
function giftSuccess(message){
  if(mode!=='gift')return;
  if(history.state?.layer)writeRoute('gift','',true);
  root.innerHTML=card(`<p class="eyebrow">Jouw Kroegbaas</p><h2>🎁 Cadeau geactiveerd!</h2><p class="returning-player">${esc(message)}</p>${button('giftPurchases','Mijn aankopen','gold')}${button('back','Terug naar hoofdmenu','outline')}`,'account-shell gift-shell');
  bind('giftPurchases',showAccount);bind('back',()=>navTo('home'));window.scrollTo(0,0);
}
'''

def patch_app(s):
    s=replace(s,"?'buy':new URLSearchParams(location.search).has('join')", "?'buy':new URLSearchParams(location.search).has('gift')?'gift':new URLSearchParams(location.search).has('join')")
    s=replace(s,"if(giftFromLink){mode='buy';history.replaceState(null,'',location.pathname+'?shop=1')}","if(giftFromLink){mode='gift';history.replaceState(null,'',location.pathname+'?gift=1')}")
    s=replace(s,"'join','buy','rules','account','preferences','activation','game'","'join','buy','gift','rules','account','preferences','activation','game'")
    s=replace(s,"&&!new URLSearchParams(location.search).has('checkout')){mode=", "&&!new URLSearchParams(location.search).has('checkout')&&!new URLSearchParams(location.search).has('gift')){mode=")
    # Consume the direct gift URL, leaving the view in browser history. Reloading then
    # restores the gift view without adding an extra history entry or exposing a code.
    s=replace(s,"if(direct!=='home')writeRoute(direct)}navReady=true;", "if(direct!=='home')writeRoute(direct)}if(direct==='gift'&&new URLSearchParams(location.search).has('gift'))history.replaceState(history.state,'',location.pathname);navReady=true;")
    s=replace(s,"activation:'activationMessage',buy:'checkoutMessage'", "activation:'activationMessage',buy:'checkoutMessage',gift:'giftMessage'")
    s=replace(s,"buy,rules,account,preferences,activation:activationPage", "buy,gift:giftPage,rules,account,preferences,activation:activationPage")
    s=replace(s,"${button('giftShortcut','🎁 Cadeaucode activeren','outline')}","")
    s=cut(s,"bind('giftShortcut',()=>{","let box=$('shopContent');")
    s=replace(s,"E-mail geverifieerd. Je kunt nu kopen of je cadeaucode activeren.","E-mail geverifieerd. Je kunt nu kopen.")
    s=replace(s,"Kies hierboven één pakket. Je kunt ook direct je cadeaucode activeren, zonder betaling.","Kies hierboven één pakket.")
    s=cut(s,'<div class="checkout-gift">','<label class="agree"><input id="agreeTerms"')
    s=replace(s,"$('restoreProof').addEventListener('input',e=>giftDraft=e.target.value);", "")
    s=cut(s,"bind('backup',async()=>{","refreshCheckout(offers);if(giftFromLink)")
    s=replace(s,"refreshCheckout(offers);if(giftFromLink){$('checkoutPanel').scrollIntoView({block:'start'});$('restoreProof').focus()}}", "refreshCheckout(offers)}")
    s=replace(s,"giftAfterLogin=false,accountRequested=false", "accountRequested=false")
    s=replace(s,"if(giftAfterLogin){giftAfterLogin=false;await activateCheckoutGift()}", "")
    s=replace(s,"giftAfterLogin=false;beginPayment", "beginPayment")
    s=replace(s,"shopBusy=false;await buy();localMessage('giftMessage',message)","shopBusy=false;giftSuccess(message)")
    s=replace(s,"async function activateCheckoutGift(){",GIFT_PAGE+"\nasync function activateCheckoutGift(){")
    # The same direct, clearly labelled withdrawal link remains in the shared footer.
    s=replace(s,'<a class="btn outline" href="/herroepen.html">Aankoop herroepen</a>','')
    s=replace(s,'<a class="btn outline support-link" href="/herroepen.html">Aankoop herroepen</a>','')
    # Keep the existing backend, license validation, and server-side redemption code.
    assert "checkout-gift" not in s and "giftShortcut" not in s and "giftAfterLogin" not in s
    s=replace(s,"${conf.live?'':'Dit is een testbetaling.'}","${conf.live?'':conf.paymentMode==='live'?'Verkoop nog niet geopend.':'Dit is een testbetaling.'}")
    return s

def patch_index(s):
    s=replace(s,'<button data-nav="buy">Muziekwinkel &amp; cadeaucode</button>','<button data-nav="buy">Muziekwinkel</button><button data-nav="gift">Cadeaucode activeren</button>')
    s=replace(s,'app.js?v=18.1','app.js?v=1.0')
    return replace(s,'style.css?v=18.1','style.css?v=1.0')

def remove_public_back(s, label):
    # The brand logo stays a real, accessible link back to the main menu.
    return replace(s, '<a class="public-back" href="/">'+label+'</a>', '')

def patch_help(s):
    s=remove_public_back(s,'Naar het spel ↗')
    s=cut(s,'<div class="support-grid">','</section><nav class="support-topics"')
    s=cut(s,'<nav class="support-topics"','<section class="card public-section faq-group" id="start">')
    s=replace(s,'Aankopen, licenties en cadeaus','Aankopen en licenties')
    s=cut(s,'<details><summary>Hoe activeer ik mijn Tapkar-cadeau?</summary>','<details><summary>Hoe werkt een upgrade naar Ultimate?</summary>')
    s=replace(s,'Neem bij voorkeur per e-mail contact met ons op: <a href="mailto:info@de-tapkar.nl?subject=Kroegbaas%20-%20klantenservice">info@de-tapkar.nl</a>. Kies hieronder je onderwerp; je e-mailprogramma opent met het juiste onderwerp. Verstuur het bericht zelf.','Neem per e-mail contact met ons op via info@de-tapkar.nl. Vermeld kort waar je hulp bij nodig hebt.')
    s=cut(s,'<div class="support-actions">','<p class="small">Vermeld bij een aankoopvraag')
    s=replace(s,'<p class="small">Vermeld bij een aankoopvraag','<a class="btn gold support-contact" href="mailto:info@de-tapkar.nl?subject=Kroegbaas%20-%20klantenservice">Mail ons</a><p class="small">Vermeld bij een aankoopvraag')
    s=replace(s,'je wachtwoord, inlogcode, cadeaucode of betaalgegevens','je wachtwoord, persoonlijke codes of betaalgegevens')
    s=replace(s,'Gebruik de knop Aankoop herroepen.','Gebruik de link Aankoop herroepen onderaan de website.')
    return replace(s,'style.css?v=18.1','style.css?v=1.0')

def patch_information(s):
    s=remove_public_back(s,'Naar het spel ↗')
    # Convert only the upper navigation. The footer keeps every original link.
    old_nav='<nav class="legal-nav" aria-label="Bedrijfsinformatie"><a href="/informatie.html">Over Kroegbaas</a><a href="/informatie.html#prijzen">Prijzen</a><a href="/informatie.html#voorwaarden">Voorwaarden</a><a href="/informatie.html#privacy">Privacy</a><a href="/herroepen.html">Aankoop herroepen</a><a href="/hulp.html">Hulp</a><a href="/informatie.html#contact">Contact</a></nav>'
    new_nav='<nav class="info-nav" aria-label="Informatienavigatie"><a href="/informatie.html">Over Kroegbaas</a><a href="/informatie.html#prijzen">Prijzen</a><a href="/informatie.html#voorwaarden">Voorwaarden</a><a href="/informatie.html#privacy">Privacy</a><a href="/hulp.html">Hulp</a><a href="/informatie.html#contact">Contact</a></nav>'
    if s.count(old_nav)!=2 or s.index(old_nav)>s.index('<footer>'):
        raise RuntimeError('Unexpected information page navigation')
    s=s.replace(old_nav,new_nav,1)
    # Keep the legal explanation and the direct text link, rather than a gold CTA.
    s=replace(s,'<a class="btn gold" href="/herroepen.html">Aankoop herroepen</a>','<p>Je kunt je aankoop herroepen via de link <a href="/herroepen.html">Aankoop herroepen</a> in de footer.</p>')
    s=replace(s,'Op de permanente hostingschijf bewaren we tijdelijke spelsnapshots om recente spellen na een herstart te kunnen hervatten. Deze snapshots worden bij afsluiten verwijderd of na inactiviteit gewist.','In de afgeschermde database bij Supabase bewaren we tijdelijke spelsnapshots om recente spellen na een herstart te kunnen hervatten. De applicatie verwijdert deze snapshots bij normaal afsluiten of bij het verlopen van een sessie. Bij een herstart worden verouderde snapshots in de betreffende omgeving opgeruimd.')
    s=replace(s,'Render verzorgt hosting; hosting- en betaalproviders kunnen technische logs en persoonsgegevens verwerken.','Render verzorgt de hosting, Supabase de PostgreSQL-database en Resend de e-mailverzending. Mollie verwerkt de betalingen. Deze dienstverleners kunnen in het kader van hun dienstverlening technische logs en persoonsgegevens verwerken. Test- en livegegevens worden in het licentieregister afzonderlijk bijgehouden. De database is uitsluitend via de server toegankelijk; klanten krijgen geen rechtstreekse databasetoegang.')
    s=replace(s,'De online functie is beschikbaar zodra de maildienst is aangesloten. Je kunt ook altijd rechtstreeks mailen.','Via de online functie kun je een herroepingsverzoek indienen. Je kunt ook altijd rechtstreeks mailen.')
    return replace(s,'style.css?v=18.1','style.css?v=1.0')

def patch_withdraw(s):
    s=remove_public_back(s,'Start')
    return replace(s,'style.css?v=18.1','style.css?v=1.0')

def patch_css(s):
    return s+'''\n/* v1.0: dedicated gift activation and simplified help. */
.gift-shell textarea{width:100%;resize:vertical;min-height:70px;box-sizing:border-box;font:inherit;color:inherit;background:#160f28;border:1px solid #735392;border-radius:14px;padding:12px;line-height:1.4}
.gift-shell form{margin:0 0 14px}.gift-shell .returning-player{overflow-wrap:anywhere}.gift-shell #otpForm:not([hidden]){border-top:1px solid #735392;padding-top:16px;margin-top:16px}.gift-shell #giftOtherEmail{margin:0 0 12px}
/* Uniform, readable legal navigation with equal-sized touch targets. */
footer .legal-nav{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:0 12px;padding:4px 0 7px;font-size:13px;font-weight:400;line-height:1.35;letter-spacing:0}
footer .legal-nav a{color:#d9cde8;font:inherit;text-decoration:none;display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:4px 0;box-sizing:border-box;white-space:nowrap;letter-spacing:0}
footer .legal-nav a:hover,footer .legal-nav a:focus-visible{color:#f5eaff;text-decoration:underline;text-underline-offset:3px}
footer .legal-nav a:focus-visible{outline:2px solid #ffce55;outline-offset:2px;border-radius:4px}
/* Retain the existing compact game and presentation layouts. */
body[data-view=lobby] footer .legal-nav,body[data-view=round] footer .legal-nav,body[data-view=result] footer .legal-nav,.presentation footer .legal-nav{display:none}
/* Public pages share a calm, centered logo header. */
main.public-page>header{justify-content:center;min-height:48px;margin-bottom:16px;padding-bottom:10px}
main.public-page>header .home-logo-link{display:inline-flex;margin:0 auto}
main.public-page>header .header-logo{display:block;visibility:visible;width:clamp(112px,28vw,150px);height:auto;max-height:64px;object-position:center}
/* Information sections: compact navigation chips, not bare blue links. */
.info-nav{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:8px;margin:12px 0 18px;letter-spacing:0}
.info-nav a{display:inline-flex;align-items:center;justify-content:center;min-height:44px;box-sizing:border-box;padding:8px 14px;border:1px solid #735392;border-radius:999px;background:#251937;color:#f1e7ff;font-size:13px;font-weight:550;line-height:1.3;text-decoration:none;white-space:nowrap;transition:background .15s,border-color .15s}
.info-nav a:hover,.info-nav a:focus-visible{background:#34234e;border-color:#ffce55;color:#fff4d2;text-decoration:none}
.info-nav a:focus-visible{outline:2px solid #ffce55;outline-offset:2px}
@media(max-width:480px){.info-nav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}.info-nav a{padding:8px 5px;white-space:normal;text-align:center}.info-nav a:first-child{font-size:12px}}
@media(max-width:330px){.info-nav{grid-template-columns:repeat(2,minmax(0,1fr))}}
.support-page a{text-decoration:none}.support-page a:focus-visible{outline:2px solid #ffce55;outline-offset:3px}.support-page .support-contact{display:block;text-align:center;margin:14px 0}.support-page .faq-group summary{text-decoration:none}.support-page .faq-group details{padding:0}.support-page .faq-group{scroll-margin-top:12px}
'''

def patch_admin(s):
    return replace(s,'/?shop=1','/?gift=1',2)

def patch_beheer(s):
    s=replace(s,'Mijn aankopen / cadeaucode · alleen voor dit e-mailadres','Menu → Cadeaucode activeren · alleen voor dit e-mailadres')
    return replace(s,'style.css?v=18.1','style.css?v=1.0')

def patch_payments(s):
    # Wording for the historical non-registry gift backup path only.
    return replace(s,'Activeer in de muziekwinkel na e-mailverificatie.','Kies Cadeaucode activeren in het menu en verifieer je e-mailadres.')

def patch_sw(s):
    return replace(s,'kroegbaas-static-v18.1','kroegbaas-static-v1.0')


def patch_server(s):
    # The source repository also contains accidental uploads under web/ (Python,
    # SQL and installation notes). Never expose these through a catch-all static
    # mount. Only explicitly named site files and image assets are public.
    s=replace(s,"async def index(req):return web.FileResponse(ROOT/'web/index.html')", "async def index(req):return web.FileResponse(ROOT/'web/index.html',headers={'Cache-Control':'no-store'})")
    s=replace(s,"    if req.path.startswith('/api/'):response.headers['Cache-Control']='no-store'", "    if req.path.startswith('/api/') or req.path in ('/health','/health/registry'):response.headers['Cache-Control']='no-store'")
    s=replace(s,"        with registry.tx() as c:c.execute('SELECT 1 FROM devices LIMIT 1').fetchone()", "        with registry.tx() as c:\n            for table in ('devices','gifts','audit','customers','rooms','receipts','orders'):\n                c.execute('SELECT 1 FROM '+table+' LIMIT 1').fetchone()")
    s=replace(s,"'version':'0.18.2'", "'version':'1.0'")
    s=replace(s,"    return web.Response(text=content,content_type='text/html',headers={'Cache-Control':'no-store'})", '''    elif payments.LIVE:
        content=content.replace('TESTOMGEVING — verkoop nog niet geopend','Verkoop nog niet geopend').replace('Bekijk de muziekwinkel (test)','Bekijk de muziekwinkel').replace('uitsluitend testbetalingen, zonder echte afschrijving. De testomgeving ondersteunt e-mailverificatie en aankoopherstel wanneer de e-maildienst is geconfigureerd. Testbewijzen zijn niet geldig voor latere verkoop.','Nieuwe betalingen zijn momenteel niet beschikbaar.').replace('De huidige omgeving gebruikt uitsluitend testbetalingen.','Nieuwe betalingen zijn momenteel niet beschikbaar.')
    return web.Response(text=content,content_type='text/html',headers={'Cache-Control':'no-store'})''')
    s=replace(s,"app.router.add_static('/',ROOT/'web')", '''app.router.add_get('/index.html',index);app.router.add_get('/beheer.html',beheer)
# All non-public files (including source, SQL and instructions) are unreachable.
PUBLIC_FILES=('app.js','style.css','config.js','sw.js','manifest.webmanifest','beheer.js','withdraw.js','herroepen.html','kroegbaas-logo-v14.webp')
PUBLIC_IMAGES=('icon-192.png','icon-512.png','kroegbaas-email.png','kroegbaas-logo-v14.webp','logo.png','pub.webp')
async def public_file(req):
    return web.FileResponse(ROOT/'web'/req.path.lstrip('/'),headers={'Cache-Control':'no-cache'})
for filename in PUBLIC_FILES:
    app.router.add_get('/'+filename,public_file)
for filename in PUBLIC_IMAGES:
    app.router.add_get('/assets/'+filename,public_file)''')
    return s

# Additional v1.0 gameplay update. Applied after the original release patch.
GAME_HELPERS = r'''
let lobbyHidden=false;
const gameVisible=()=>!!S&&!lobbyHidden;
function lobbyTile(){
  const b=$('openLobbyTile');if(!b)return;
  const active=S?{code:S.code}:savedSession||session;
  b.hidden=!!screenCode||gameVisible()||!active||!/^\d{6}$/.test(String(active.code));
  if(!b.hidden){b.querySelector('small').textContent=String(active.code);b.setAttribute('aria-label','Terug naar open lobby '+active.code)}
}
function minimizeLobby(push=true){
  if(!S){navTo('home');return}
  lobbyHidden=true;mode='home';pending=null;closeNav();
  if(push&&navReady)writeRoute('home');notice('');render();window.scrollTo(0,0);
}
function resumeLobby(){
  if(S){lobbyHidden=false;mode='home';if(navReady&&history.state?.view!=='game')writeRoute('game');notice('');render();window.scrollTo(0,0);return}
  if(savedSession||session){lobbyHidden=false;session=savedSession||session;pending=null;connect(true);notice('Lobby herstellen…')}
}

function sourceOptions(source){return `<option value="spotify" ${source==='spotify'?'selected':''}>Spotify</option><option value="youtube" ${source==='youtube'?'selected':''}>YouTube</option>`}
function sourceSelect(source='spotify'){return `<label for="source">Muziekbron</label><select id="source">${sourceOptions(source)}</select><p class="small">De DJ speelt zelf muziek af via Spotify of YouTube. Tijdens de ronde staan beide knoppen klaar.</p>`}
function trackQuery(t){return encodeURIComponent(t.artist+' '+t.title)}
function externalTrackURL(t,source){const q=trackQuery(t);return source==='spotify'?'https://open.spotify.com/search/'+q:'https://www.youtube.com/results?search_query='+q}
function musicServiceIcon(kind){
  if(kind==='spotify')return `<span class="music-brand-icon" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><circle cx="12" cy="12" r="12" fill="#121212"></circle><path d="M6.2 9.3c3.9-1.2 7.9-.8 11.7 1" stroke="#fff" stroke-width="1.8" stroke-linecap="round" fill="none"></path><path d="M7.1 12.3c3.1-.8 6.2-.5 9 1" stroke="#fff" stroke-width="1.6" stroke-linecap="round" fill="none"></path><path d="M8.1 15c2.2-.5 4.3-.2 6.2.8" stroke="#fff" stroke-width="1.4" stroke-linecap="round" fill="none"></path></svg></span>`;
  return `<span class="music-brand-icon" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><rect x="1.5" y="4.5" width="21" height="15" rx="4.2" fill="currentColor"></rect><path d="M10 8.4 16.2 12 10 15.6Z" fill="#ff0000"></path></svg></span>`;
}
function musicActionButtons(t,source){
  const services=[
    {key:'spotify',label:'Spotify',className:'spotify-link',url:externalTrackURL(t,'spotify')},
    {key:'youtube',label:'YouTube',className:'youtube-link',url:externalTrackURL(t,'youtube')}
  ];
  if(source==='youtube')services.reverse();
  return `<div class="music-source-actions">${services.map(service=>`<a class="btn music-source-link ${service.className}" href="${esc(service.url)}" target="_blank" rel="noopener noreferrer">${musicServiceIcon(service.key)}<span>Open ${service.label}</span></a>`).join('')}</div>`;
}
'''
TRACK_FUNCTION = r'''function track(){let t=S.track;if(!t)return '';return `<div class="record"></div><p class="eyebrow">Alleen de DJ ziet dit</p><h3>${esc(t.title)}</h3><p>${esc(t.artist)}</p><section class="dj-music-step" aria-label="Stap 1: muziek afspelen"><h3 class="dj-step-title"><span>1</span> Muziek afspelen</h3><p class="dj-step-help">Open Spotify of YouTube en start het juiste nummer. Ga daarna terug naar De Kroegbaas.</p>${musicActionButtons(t,S.source)}<p class="small dj-source-note">Gebruik alleen een bron die voor jouw situatie is toegestaan.</p></section>`}'''

def patch_game_app(s):
    s=replace(s,"function goHome(){",GAME_HELPERS+"\nfunction leaveGame(){")
    # Keep destructive leave/close as a separate explicit action, not Home/back.
    s=replace(s,"window.addEventListener('online',", "function goHome(){if(gameVisible()){minimizeLobby();return}navTo('home')}\nwindow.addEventListener('online',")
    s=replace(s,"if(S&&!isReady)root.querySelectorAll", "if(gameVisible()&&!isReady)root.querySelectorAll")
    s=replace(s,"if(!preserve)render()", "if(lobbyHidden){lobbyTile();connectionUI()}else if(!preserve)render()")
    s=replace(s,"function reset(){clearTimeout(reconnect);", "function reset(){const keepPage=lobbyHidden&&mode!=='home';clearTimeout(reconnect);")
    s=replace(s,"S=null;session=null;pending=null;screenKey='';", "S=null;lobbyHidden=false;session=null;pending=null;screenKey='';")
    s=replace(s,"mode='home';joinCode='';if(navReady)writeRoute('home','',true);if(location.search){try{history.replaceState(history.state,'',location.pathname)}catch{}}notice('');connect(true);render()", "if(!keepPage){mode='home';joinCode='';if(navReady)writeRoute('home','',true);if(location.search){try{history.replaceState(history.state,'',location.pathname)}catch{}}}notice('');connect(true);if(keepPage)lobbyTile();else render()")
    # Resume in place when an existing room is already connected. Never allow
    # create/join commands to be sent over the socket of an existing lobby.
    s=replace(s,"function navTo(view){if(S){goHome();return}","function navTo(view){if(gameVisible()){minimizeLobby();return}if((S||session||savedSession)&&['create','trial','join'].includes(view)){resumeLobby();return}")
    s=replace(s,"function backView(){if(S){goHome();return}","function backView(){if(gameVisible()){minimizeLobby();return}")
    s=replace(s,"let target=e.state;if(S){writeRoute('game');goHome();return}","let target=e.state;if(S&&target?.kbNav&&target.view==='game'){lobbyHidden=false;notice('');render();return}if(gameVisible()){minimizeLobby(false);if(navReady)writeRoute('home','',true);return}")
    # When returning to main menu, display a single persistent compact tile in header.
    s=replace(s,"${savedSession&&!session?button('resumeSaved','↻ Spel hervatten','gold'):''}","")
    s=replace(s,"bind('resumeSaved',()=>{session=savedSession;connect(true)});","")
    s=replace(s,"function render(){if(S&&navReady&&history.state?.view!=='game')writeRoute('game');if($('headerBack'))$('headerBack').hidden=!S&&mode==='home';closeNav();if($('hamburger'))$('hamburger').hidden=!!S;document.body.dataset.view=S?", "function render(){const visible=gameVisible();if(visible&&navReady&&history.state?.view!=='game')writeRoute('game');if($('headerBack'))$('headerBack').hidden=!visible&&mode==='home';closeNav();if($('hamburger'))$('hamburger').hidden=visible;lobbyTile();document.body.dataset.view=visible?")
    s=replace(s,"document.body.dataset.host=S?.host?'yes':'no';if(!S){", "document.body.dataset.host=visible&&S?.host?'yes':'no';if(!visible){")
    s=replace(s,"if(S){closeNav();goHome();return}if(v===mode)","if(gameVisible()){closeNav();goHome();return}if(v===mode)")
    s=replace(s,"bind('headerBack',backView);", "bind('headerBack',backView);bind('openLobbyTile',resumeLobby);")
    # Explicit leave action for non-hosts; original close and finish remain for hosts.
    s=replace(s,"bind('mainmenu',goHome);", "bind('mainmenu',goHome);bind('leaveGame',leaveGame);")
    # Source chosen on step 3 of the wizard, for trial, and inside the lobby.
    s=replace(s,"let wizardStep=0,wizardState={gameMode:'classic',", "let wizardStep=0,wizardState={source:'spotify',gameMode:'classic',")
    s=replace(s,"<h2>Kies jouw muziek</h2><p class=\"small\">Selecteer één of meer pakketten", "<h2>Kies jouw muziek</h2>${sourceSelect(wizardState.source)}<p class=\"small\">Selecteer één of meer pakketten")
    s=replace(s,"else wizardState.genres=Array.from(root.querySelectorAll('input[name=genre]:checked'),x=>x.value)","else{wizardState.source=$('source').value;wizardState.genres=Array.from(root.querySelectorAll('input[name=genre]:checked'),x=>x.value)}")
    s=replace(s,"trial?'<p class=\"small\">Maximaal 12 nummers, geen aankoop of account nodig.</p>'", "trial?'<p class=\"small\">Maximaal 12 nummers, geen aankoop of account nodig.</p>'+sourceSelect(wizardState.source)")
    s=replace(s,"extra.trial=true;extra.gameMode='classic'", "extra.trial=true;extra.gameMode='classic';extra.settings={source:$('source').value}")
    s=replace(s,"<label for=\"source\">Muziekbron (zelf afspelen)</label><select id=\"source\"><option value=\"manual\" ${S.source==='manual'?'selected':''}>Eigen toegestane muziekbron</option>${S.demo?`<option value=\"youtube\" ${S.source==='youtube'?'selected':''}>YouTube (privégebruik)</option><option value=\"spotify\" ${S.source==='spotify'?'selected':''}>Spotify (privégebruik)</option>`:''}</select>", "${sourceSelect(S.source)}")
    s=replace(s,"JSON.stringify({gameMode:S.gameMode,djMode:S.djMode,minutes:S.minutes,", "JSON.stringify({source:S.source,gameMode:S.gameMode,djMode:S.djMode,minutes:S.minutes,")
    # The catalog has titles and artists only: links are external search URLs.
    start=s.index('function track(){');end=s.index('\nlet drafts={};',start)
    s=s[:start]+TRACK_FUNCTION+s[end:]
    s=replace(s,"bind('copyTrack',async()=>{try{await navigator.clipboard.writeText(S.track.artist+' '+S.track.title);notice('Artiest en titel gekopieerd.')}catch{notice('Kopiëren niet beschikbaar; zoek handmatig.')}});", "")
    return s

def patch_game_server(s):
    s=replace(s,"if m.get('source')=='manual' or DEMO and m.get('source') in ('spotify','youtube'):r['source']=m['source']", "if m.get('source') in ('manual','spotify','youtube'):r['source']=m['source']")
    s=replace(s,"if isinstance(opts,dict):\n                    if opts.get('minutes')", "if isinstance(opts,dict):\n                    if opts.get('source') in ('manual','spotify','youtube'):r['source']=opts['source']\n                    if opts.get('minutes')")
    return s

def patch_game_index(s):
    s=replace(s,'<span id="status" class="status">● Verbinden</span>', '<span id="status" class="status">● Verbinden</span><button id="openLobbyTile" class="outline open-lobby-tile" type="button" hidden aria-label="Terug naar open lobby"><span>Open lobby</span><small></small></button>')
    return replace(s,'app.js?v=1.0','app.js?v=1.0-game1').replace('style.css?v=1.0','style.css?v=1.0-game1')

def patch_game_css(s):
    return s+'''
/* v1.0 gameplay maintenance: compact resume tile and source actions. */
.open-lobby-tile{width:auto!important;min-width:66px;max-width:84px;min-height:44px!important;margin:0!important;padding:5px 7px!important;flex-shrink:0;display:inline-flex!important;flex-direction:column;justify-content:center;align-items:center;gap:2px;line-height:1.15;font-size:11px!important;white-space:nowrap;border-color:#ffce55!important;color:#ffdc79!important;border-radius:9px!important;box-shadow:none!important}
.open-lobby-tile[hidden]{display:none!important}.open-lobby-tile small{font-size:11px;letter-spacing:1px;color:#f5eaff}.open-lobby-tile:focus-visible{outline:2px solid #ffce55;outline-offset:2px}.music-source-actions{display:grid;gap:10px;margin:0 0 12px}.music-source-link{display:flex!important;align-items:center;justify-content:center;gap:10px;width:100%;text-align:center;box-sizing:border-box;color:#fff!important}.music-source-link:focus-visible{outline:2px solid #ffce55;outline-offset:2px}.music-brand-icon{display:inline-flex;width:20px;height:20px;flex:0 0 20px}.music-brand-icon svg{width:100%;height:100%;display:block}.spotify-link{background:#1db954!important;border-color:#1db954!important;color:#fff!important}.spotify-link:hover,.spotify-link:focus-visible{background:#18a74a!important;border-color:#18a74a!important}.youtube-link{background:#ff0000!important;border-color:#ff0000!important;color:#fff!important}.youtube-link:hover,.youtube-link:focus-visible{background:#db0000!important;border-color:#db0000!important}
body[data-view=home] header:has(.open-lobby-tile:not([hidden])){min-height:50px!important}body[data-view=home] header:has(.open-lobby-tile:not([hidden])) .home-logo-link{display:none}
'''


def patch_party_app(s):
    s=replace(s,'<p><b>Ken de hit. Sla de bel. Pak de macht.</b></p>', '<p><b>Ken de hit. Sla de bel. Pak de macht.</b></p><p class="party-intro"><strong>Het muziekgezelschapsspel voor thuis en op feestjes.</strong><br>Kom bij elkaar, speel samen op één locatie en gebruik je telefoon als spelcontroller.</p>')
    s=replace(s,'<h3>Wat heb je nodig?</h3><div>🎧', '<h3>Wat heb je nodig?</h3><div>👥 <b>Iedereen op dezelfde locatie</b><small>Alle spelers luisteren naar dezelfde muziek van de DJ en spelen samen in dezelfde ruimte.</small></div><div>🎧')
    s=replace(s,'''<h2>${trial?'Gratis proefspel':create?'Start spel':'Doe mee!'}</h2><form id="entry">''', '''<h2>${trial?'Gratis proefspel':create?'Start spel':'Doe mee!'}</h2>${create?'':'<p class="party-note">Zorg dat je bij de organisator en de andere spelers bent, zodat je dezelfde muziek hoort.</p>'}<form id="entry">''')
    s=replace(s,'<h2>Wachten op je vrienden</h2><div class="center">','<h2>Wachten op je vrienden</h2><p class="party-note">Iedereen op dezelfde locatie? Laat je medespelers de QR-code scannen of de spelcode invullen.</p><div class="center">')
    s=replace(s,'<h2>Jouw Kroegbaas</h2><div class="shop-shortcuts">','<h2>Jouw Kroegbaas</h2><p class="party-note">Een gezelschapsspel om samen op één locatie te spelen. De DJ speelt de muziek af voor iedereen. Dit is geen spel om op afstand te spelen.</p><div class="shop-shortcuts">')
    s=replace(s,'<h3>01 · Voorbereiden</h3><div class="rules-grid">','<h3>01 · Voorbereiden</h3><p>Kom bij elkaar op dezelfde locatie. Iedereen moet de muziek van de DJ kunnen horen. Bij Kroegbaas geef je antwoorden hardop; bij de Grote Kroegquiz vul je ze in op je telefoon.</p><div class="rules-grid">')
    return s


def patch_party_info(s):
    s=replace(s,'Een online muziekgezelschapsspel voor telefoons, zonder verplichte installatie.', 'Een digitaal muziekgezelschapsspel dat je samen op één locatie speelt, bijvoorbeeld thuis, in de kroeg of op een feest. Iedereen luistert naar dezelfde muziek van de DJ en gebruikt een telefoon om mee te spelen. Een app installeren is niet nodig. Het spel is niet bedoeld om op afstand te spelen.')
    return s.replace('style.css?v=1.0"','style.css?v=1.0-game4"')


def patch_party_help(s):
    s=replace(s,'<summary>Wat heb ik nodig?</summary><p>Iedere speler', '<summary>Wat heb ik nodig?</summary><p>Alle deelnemers zijn bij elkaar op dezelfde locatie en moeten dezelfde muziek kunnen horen. Het is een gezelschapsspel, geen spel voor deelname op afstand. Iedere speler')
    return s.replace('style.css?v=1.0"','style.css?v=1.0-game4"')


def patch_party_css(s):
    return s+"\n/* Samen op locatie */\n.party-intro{font-size:.95rem;line-height:1.45;margin:8px auto 10px;max-width:36rem}.party-intro strong{color:inherit}.party-note{font-size:.9rem;line-height:1.45;margin:8px 0 14px}\n"


def patch_dj_steps(s):
    s=replace(s,"button('open','Activeer de bellen','gold')", "djStartStep(false)")
    s=replace(s,"button('open','Start antwoordtijd','gold')", "djStartStep(true)")
    s=replace(s,'<p class="small">Zoek het nummer op het DJ-apparaat en speel het af. Beoordeel daarna het antwoord.</p>','')
    s=replace(s,'<p class="small">Start en stop de muziek zelf via een toegestane muziekbron.</p>','')
    helper=r'''function djStartStep(quiz){return `<section class="dj-start-step" aria-label="Stap 2: speelronde starten"><h3 class="dj-step-title"><span>2</span> ${quiz?'Antwoordtijd starten':'Bellen activeren'}</h3><p class="dj-step-help">${quiz?'Speelt de muziek? Start de antwoordtijd zodat iedereen kan antwoorden.':'Speelt de muziek? Activeer nu de bellen zodat iedereen kan meedoen.'}</p>${button('open',quiz?'Start antwoordtijd':'Activeer de bellen','gold')}</section>`}'''
    return replace(s,'\nlet drafts={};','\n'+helper+'\nlet drafts={};')


def patch_dj_css(s):
    return s+'''
/* Two separate DJ actions: music first, game second. */
.dj-music-step{margin:18px 0 0;padding:16px 0 4px;border-top:1px solid #735392;text-align:left}
.dj-step-title{display:flex;align-items:center;gap:9px;font-size:1.04rem;line-height:1.3;margin:0 0 9px!important;color:#f5eaff;text-align:left}
.dj-step-title span{display:inline-flex;align-items:center;justify-content:center;flex:0 0 28px;width:28px;height:28px;border-radius:50%;background:#3a2854;color:#fff;font-size:.9rem;font-weight:800}
.dj-step-help{font-size:.92rem;line-height:1.45;margin:0 0 12px!important;color:#e3d8f2;text-align:left}
.dj-source-note{font-size:.78rem;text-align:left;margin:0 0 6px!important}
.dj-start-step{margin:22px 0 18px;padding:17px 14px 14px;border:1px solid #b98d40;border-top:3px solid #ffce55;border-radius:15px;background:rgba(255,206,85,.07);text-align:left}
.dj-start-step .dj-step-title{color:#ffdc79}.dj-start-step .dj-step-title span{background:#ffce55;color:#241421}.dj-start-step button{width:100%;margin:4px 0 0!important}
'''



# Optional central music device: private, read-only, never a player.
DJ_DEVICE_JS=r''' 
const djDeviceParams=new URLSearchParams(location.hash.slice(1));
const djDeviceCode=djDeviceParams.get('dj'),djDeviceKey=djDeviceParams.get('key');
const isDjDevice=/^\d{6}$/.test(djDeviceCode||'')&&/^[A-Za-z0-9_-]{32}$/.test(djDeviceKey||'');
let lastDjNotice='';
function djNotice(){
  if(!S||!S.dj||S.phase!=='ready'||S.paused)return '';
  const mine=S.me===S.dj,whoName=esc(S.djName||person(S.dj)?.name||'De DJ');
  const key=S.code+':'+S.round+':'+S.dj;
  if(key!==lastDjNotice){lastDjNotice=key;if(mine&&S.djMode==='rotate'&&prefs.vibrate)try{navigator.vibrate?.([120,70,120])}catch{}}
  const instruction=mine?(S.musicDevice==='central'?'Pak het gekoppelde muziekapparaat.':'Speel het nummer af op je eigen telefoon.'):(S.musicDevice==='central'&&S.djMode==='rotate'?'Geef het muziekapparaat door aan '+whoName+'.':'Wacht tot '+whoName+' de muziek start.');
  return `<section class="dj-turn-notice ${mine?'my-dj-turn':''}" role="status" aria-live="polite"><div class="dj-turn-kicker">${S.djMode==='rotate'?'DJ-WISSEL':'DJ'}</div><h2>${mine?'JIJ BENT DE DJ!':whoName+' IS DE DJ!'}</h2><p>${instruction}</p></section>`;
}
function musicDeviceSetting(){return `<label for="musicDevice">Waar speelt de DJ de muziek af?</label><select id="musicDevice"><option value="phone" ${S.musicDevice!=='central'?'selected':''}>Eigen telefoon (geen extra apparaat)</option><option value="central" ${S.musicDevice==='central'?'selected':''}>Extra muziekapparaat (optioneel)</option></select><p class="small">${S.musicDevice==='central'?'Verbind één extra telefoon, tablet of laptop met de speaker en koppel die hieronder.':'Iedere DJ gebruikt zijn eigen telefoon. Iedereen moet de muziek kunnen horen.'}</p>${S.musicDevice==='central'&&S.musicKey?button('pairMusicDevice','Koppel extra muziekapparaat','outline'):''}`}
function pairingLink(){const u=new URL(publicUrl,location.origin);u.search='';u.hash=new URLSearchParams({dj:S.code,key:S.musicKey}).toString();return u.href}
async function pairMusicDevice(){
  if(!S?.host||S.musicDevice!=='central'||!S.musicKey)return;
  const old=$('djPairDialog');if(old)old.remove();
  const code=S.code,key=S.musicKey,link=pairingLink();let qrUrl='';
  const d=document.createElement('dialog');d.id='djPairDialog';d.className='dj-pair-dialog';
  d.innerHTML=`<h2>Koppel muziekapparaat</h2><p>Scan deze QR-code met het extra apparaat dat de muziek afspeelt. Open de koppeling alleen op dat apparaat: het toont de antwoorden van de DJ.</p><div id="djPairQr" class="dj-pair-qr" role="status">QR-code maken…</div><a class="btn outline" href="${esc(link)}" target="_blank" rel="noopener noreferrer">Open DJ-scherm</a><button type="button" class="outline" id="djPairCopy">Kopieer koppeling</button><button type="button" class="gold" id="djPairClose">Klaar</button>`;
  document.body.appendChild(d);
  const close=()=>{if(qrUrl)URL.revokeObjectURL(qrUrl);d.remove()};
  d.addEventListener('close',close,{once:true});d.addEventListener('cancel',e=>{e.preventDefault();close()});
  $('djPairClose').onclick=close;$('djPairCopy').onclick=async()=>{try{await navigator.clipboard.writeText(link);$('djPairCopy').textContent='Gekopieerd'}catch{prompt('Kopieer de koppeling voor het muziekapparaat:',link)}};
  if(d.showModal)d.showModal();else d.setAttribute('open','');
  try{const response=await fetch(base+'/api/dj-device',{method:'POST',headers:{'Content-Type':'application/json'},cache:'no-store',body:JSON.stringify({code,key,qr:true,base:publicUrl})});if(!response.ok)throw Error();const blob=await response.blob();if(!d.isConnected)return;qrUrl=URL.createObjectURL(blob);const img=document.createElement('img');img.src=qrUrl;img.alt='QR-code voor het extra muziekapparaat';$('djPairQr').replaceChildren(img)}catch{if(d.isConnected)$('djPairQr').textContent='QR-code niet beschikbaar. Gebruik de koppeling hieronder.'}
}
function startDjDevice(){
  document.body.classList.add('presentation','dj-device-view');if($('publicOffer'))$('publicOffer').hidden=true;if($('connection'))$('connection').hidden=true;if($('hamburger'))$('hamburger').hidden=true;if($('headerBack'))$('headerBack').hidden=true;if($('openLobbyTile'))$('openLobbyTile').hidden=true;
  let previous='',dead=false;
  const show=html=>{if(previous!==html){root.innerHTML=html;previous=html}};
  async function poll(){
    if(dead)return;
    try{const res=await fetch(base+'/api/dj-device',{method:'POST',headers:{'Content-Type':'application/json'},cache:'no-store',body:JSON.stringify({code:djDeviceCode,key:djDeviceKey})});
      if(res.status===404){dead=true;show('<div class="card center"><h2>Koppeling niet meer actief</h2><p>Vraag de organisator om een nieuwe QR-code.</p><a class="btn outline" href="/">Hoofdmenu</a></div>');return}
      if(!res.ok)throw Error();const v=await res.json();if($('status'))$('status').textContent='● DJ-scherm';
      const heading=v.djName?esc(v.djName)+' IS DE DJ!':'Wachten op de spelers';
      const trackBlock=v.track?`<p class="eyebrow">ALLEEN VOOR DE DJ</p><h2>${esc(v.track.title)}</h2><p>${esc(v.track.artist)}</p>${musicActionButtons(v.track,v.source)}<p class="small">Speel het nummer af. De DJ activeert de bellen of antwoordtijd op zijn eigen telefoon.</p>`:v.phase==='end'?'<p>Het spel is afgelopen.</p>':v.phase==='result'?'<p>Stop de muziek. Wacht op de volgende ronde.</p>':'<p>De organisator start het spel.</p>';
      show(`<div class="card center dj-device-card"><p class="eyebrow">MUZIEKAPPARAAT · LOBBY ${esc(djDeviceCode)}</p><h1>${heading}</h1>${v.paused?'<p class="party-note">Het spel is gepauzeerd.</p>':''}${v.track?`<p>Ronde ${v.round} / ${v.total}</p>`:''}${trackBlock}<p class="small">Dit scherm telt niet mee als speler. Gebruik alleen muziekbronnen die voor jouw situatie zijn toegestaan.</p></div>`);
    }catch{if($('status'))$('status').textContent='● Verbinden';show('<div class="card center"><h2>Verbinding herstellen…</h2><p>Laat dit scherm open.</p></div>')}
    if(!dead)setTimeout(poll,1200);
  }
  poll();
}
'''

DJ_DEVICE_SERVER=r'''
async def dj_device(req):
    # Private capability sent in a POST body, never in the request URL.
    try:m=await req.json()
    except (ValueError,TypeError):raise web.HTTPBadRequest()
    if not isinstance(m,dict):raise web.HTTPBadRequest()
    code=m.get('code');key=m.get('key')
    if not isinstance(code,str) or not re.fullmatch(r'\d{6}',code) or not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{32}',key):raise web.HTTPNotFound()
    r=ROOMS.get(code)
    if not r or r.get('musicDevice')!='central' or not hmac.compare_digest(r.get('musicKey',''),key):raise web.HTTPNotFound()
    if m.get('qr') is True:
        base=m.get('base','')
        if not isinstance(base,str) or len(base)>200 or not re.fullmatch(r'https?://[A-Za-z0-9.\-:\[\]]+(?:/[A-Za-z0-9_/-]*)?',base):raise web.HTTPBadRequest()
        out=io.BytesIO();qrcode.make(base.rstrip('/')+'/#dj='+code+'&key='+key).save(out,format='PNG');return web.Response(body=out.getvalue(),content_type='image/png',headers={'Cache-Control':'no-store'})
    started=r['phase'] not in ('lobby','end');current=find(r,dj(r)) if started else None
    result=dict(phase=r['phase'],round=r['round']+1,total=len(r['tracks']),djName=current['name'] if current else None,source=r['source'],paused=r['paused'])
    if r['phase'] in ('ready','play','judge') and r['tracks']:
        t=r['tracks'][r['round']];result['track']={k:t[k] for k in ('artist','title')}
    return web.json_response(result,headers={'Cache-Control':'no-store'})

'''

def patch_optional_dj_server(s):
    s=replace(s,"source='manual' if not DEMO else 'youtube',genre=", "source='spotify',musicDevice='phone',musicKey=token(),genre=")
    s=replace(s,"    return result\nasync def send(ws,data):", "    result['musicDevice']=r.get('musicDevice','phone')\n    if result['host'] and result['musicDevice']=='central':\n        if not r.get('musicKey'):r['musicKey']=token()\n        result['musicKey']=r['musicKey']\n    return result\nasync def send(ws,data):")
    s=replace(s,"        if m.get('source') in ('manual','spotify','youtube'):r['source']=m['source']", "        if m.get('source') in ('spotify','youtube'):r['source']=m['source']\n        if m.get('musicDevice') in ('phone','central') and m['musicDevice']!=r.get('musicDevice','phone'):\n            r['musicDevice']=m['musicDevice'];r['musicKey']=token()")
    s=replace(s,"if opts.get('source') in ('manual','spotify','youtube'):r['source']=opts['source']", "if opts.get('source') in ('spotify','youtube'):r['source']=opts['source']")
    s=replace(s,'async def registry_health(req):',DJ_DEVICE_SERVER+'async def registry_health(req):')
    s=replace(s,"app.router.add_get('/api/screen/{code}',scoreboard);", "app.router.add_get('/api/screen/{code}',scoreboard);app.router.add_post('/api/dj-device',dj_device);")
    return s

def patch_optional_dj_app(s):
    s=replace(s,'\nlet drafts={};','\n'+DJ_DEVICE_JS+'\nlet drafts={};')
    s=replace(s,'${sourceSelect(S.source)}<label>Muziekkeuze</label>','${sourceSelect(S.source)}${musicDeviceSetting()}<label>Muziekkeuze</label>')
    s=replace(s,"source:$('source').value,genres:","source:$('source').value,musicDevice:$('musicDevice').value,genres:")
    s=replace(s,"['quizCount','teams','allowLate','minutes','source','djMode','gameMode','quizSeconds']","['quizCount','teams','allowLate','minutes','source','musicDevice','djMode','gameMode','quizSeconds']")
    s=replace(s,"action('start','start');bind('end'","action('start','start');bind('pairMusicDevice',pairMusicDevice);bind('end'")
    s=replace(s,'${roundBanner()}`}','${djNotice()}${roundBanner()}`}')
    s=replace(s,'<p class="eyebrow">Koptelefoon op</p>','<p class="eyebrow">Muziek voor iedereen</p>')
    s=replace(s,'Open Spotify of YouTube en start het juiste nummer. Ga daarna terug naar De Kroegbaas.',"${S.musicDevice==='central'?'Gebruik het gekoppelde muziekapparaat om het nummer te starten. De knoppen hieronder zijn ook beschikbaar als reserve.':'Open Spotify of YouTube op je eigen telefoon en start het nummer. Ga daarna terug naar De Kroegbaas.'}")
    s=replace(s,"Bij wisselende DJ's een apart apparaat.","Een extra apparaat is optioneel; de DJ kan ook zijn eigen telefoon gebruiken.")
    s=replace(s,'Gebruik bij wisselende DJ’s een apart apparaat, zodat iedereen zijn eigen telefoon houdt.','Gebruik je eigen telefoon of koppel optioneel een extra muziekapparaat dat je aan de volgende DJ doorgeeft.')
    s=replace(s,'function connect(force=false){if(screenCode)return;', 'function connect(force=false){if(screenCode||isDjDevice)return;')
    s=replace(s,"window.addEventListener('offline',()=>{isReady=false;", "window.addEventListener('offline',()=>{if(isDjDevice)return;isReady=false;")
    s=replace(s,"if(homeLink&&!screenCode)homeLink.addEventListener", "if(homeLink&&!screenCode&&!isDjDevice)homeLink.addEventListener")
    s=replace(s,"if(!S||S.phase==='end'||document.hidden||wakeLock||!navigator.wakeLock)return;","if((!isDjDevice&&(!S||S.phase==='end'))||document.hidden||wakeLock||!navigator.wakeLock)return;")
    s=replace(s,"if(!S||S.phase==='end'){wakeLock?.release()","if(!isDjDevice&&(!S||S.phase==='end')){wakeLock?.release()")
    s=replace(s,'if(screenCode&&/^\\d{6}$/.test(screenCode))','if(isDjDevice){startDjDevice()}else if(screenCode&&/^\\d{6}$/.test(screenCode))')
    s=replace(s,"if (\"serviceWorker\" in navigator && window.isSecureContext) navigator.serviceWorker.register(\"sw.js?v=18.1\")", "if (!isDjDevice && \"serviceWorker\" in navigator && window.isSecureContext) navigator.serviceWorker.register(\"sw.js?v=1.0-game5\")") if 'sw.js?v=18.1' in s else s
    return s

def patch_optional_dj_info(s):
    s=replace(s,'bij wisselende DJ’s een apart apparaat.','een extra muziekapparaat is optioneel; de DJ kan ook zijn eigen telefoon gebruiken.')
    return s

def patch_optional_dj_help(s):
    s=replace(s,'Bij wisselende DJ’s gebruik je een extra telefoon, tablet of computer als centraal DJ-apparaat.','Bij wisselende DJ’s gebruik je je eigen telefoon of koppel je optioneel een extra telefoon, tablet of computer als centraal muziekapparaat.')
    s=replace(s,'Laat het aparte DJ-apparaat verbonden met de box. De DJ ziet op zijn eigen Kroegbaas-scherm welk nummer nodig is en speelt het handmatig af op het DJ-apparaat. De volgende DJ neemt de bediening over, niet de Bluetooth-verbinding.','Kies bij het aanmaken van het spel een extra muziekapparaat. Scan daarna de aparte QR-code in de lobby met dat apparaat. Laat het verbonden met de box. Het scherm toont automatisch het nummer en wie de DJ is. De DJ activeert de bellen op zijn eigen telefoon. Zonder extra apparaat speelt iedere DJ de muziek af op zijn eigen telefoon.')
    return s

def patch_optional_dj_css(s):
    return s+'''
/* Optional music device and clear DJ handover */
.dj-turn-notice{margin:12px 0;padding:16px 12px;border:1px solid #a68bcb;border-radius:15px;background:#302343;text-align:center}.dj-turn-notice.my-dj-turn{border:2px solid #ffce55;background:rgba(255,206,85,.09)}.dj-turn-kicker{font-size:.77rem;letter-spacing:.13em;font-weight:800;color:#ffce55}.dj-turn-notice h2{color:#ffdc79;font-size:clamp(1.25rem,5vw,1.9rem);line-height:1.2;overflow-wrap:anywhere;margin:7px 0!important}.dj-turn-notice p{font-size:.93rem;margin:4px 0!important}.dj-pair-dialog{box-sizing:border-box;width:min(92vw,460px);max-height:90vh;overflow:auto;background:#241638;color:#fff;border:1px solid #a68bcb;border-radius:18px;padding:20px;text-align:center}.dj-pair-dialog::backdrop{background:rgba(0,0,0,.72)}.dj-pair-dialog h2{margin-top:0}.dj-pair-qr img{width:min(230px,75vw);height:auto;max-width:100%;margin:12px auto;display:block;border-radius:10px}.dj-pair-dialog .btn,.dj-pair-dialog button{width:100%;box-sizing:border-box;margin:6px 0}.dj-device-card{max-width:560px;margin:12px auto}.dj-device-card h1{font-size:clamp(1.35rem,5vw,2.4rem);color:#ffce55}.dj-device-card .music-source-actions{max-width:460px;margin:20px auto}.dj-device-view footer,.dj-device-view #presence{display:none!important}.dj-device-view .music-source-link{font-size:1.1rem;min-height:54px}
'''


# DJ choices before creation, separate live pairing in the lobby.
DJ_SETUP_JS=r'''
function choiceTile(name,value,checked,title,description,icon){
  const pictures={fixed:'🎧',rotate:'🔄',phone:'📱',central:'▣'};
  return `<label class="dj-choice-tile"><input type="radio" name="${name}" value="${value}" ${checked?'checked':''} required><span class="dj-choice-body"><span class="dj-choice-icon" aria-hidden="true">${pictures[icon]}</span><strong>${title}</strong><small>${description}</small><span class="dj-choice-mark" aria-hidden="true"></span></span></label>`;
}
function djSetupChoices(settings,quiz=false){
  const fixed=quiz||settings.djMode==='fixed',central=settings.musicDevice==='central';
  return `<fieldset class="dj-choice-group"><legend>Wie is de DJ?</legend><div class="dj-mode-grid ${quiz?'single':''}">${choiceTile('setupDj','fixed',fixed,'Vaste DJ','Eén persoon blijft DJ en speelt niet mee voor de eindstand.','fixed')}${quiz?'':choiceTile('setupDj','rotate',!fixed,'Wisselende DJ','Iedereen is automatisch om de beurt DJ.','rotate')}</div>${quiz?'<p class="small">De Grote Kroegquiz heeft altijd één vaste DJ.</p>':''}</fieldset><fieldset class="dj-choice-group"><legend>Waar speel je de muziek af?</legend><div class="dj-device-grid">${choiceTile('setupDevice','phone',!central,'Eigen telefoon',fixed?'De vaste DJ gebruikt zijn eigen telefoon.':'Iedere DJ gebruikt zijn eigen telefoon. Geen extra apparaat nodig.','phone')}${choiceTile('setupDevice','central',central,'Extra muziekapparaat','Eén centrale telefoon, tablet of laptop die verbonden blijft met de speaker.','central')}</div><p id="setupPairHint" class="dj-pair-hint" ${central?'':'hidden'}>▦ Na het aanmaken van de lobby verschijnt een aparte QR-code om het muziekapparaat te koppelen.</p></fieldset>`;
}
function selectedSetup(name,fallback){return root.querySelector('input[name="'+name+'"]:checked')?.value||fallback}
function syncSetupChoices(){
  const hint=$('setupPairHint');if(!hint)return;
  const fixed=selectedSetup('setupDj','rotate')==='fixed';
  hint.hidden=selectedSetup('setupDevice','phone')!=='central';
  const desc=root.querySelector('input[name="setupDevice"][value="phone"]')?.parentElement?.querySelector('small');
  if(desc)desc.textContent=fixed?'De vaste DJ gebruikt zijn eigen telefoon.':'Iedere DJ gebruikt zijn eigen telefoon. Geen extra apparaat nodig.';
}
function readDjSetup(settings){settings.djMode=selectedSetup('setupDj',settings.djMode==='fixed'?'fixed':'rotate');settings.musicDevice=selectedSetup('setupDevice','phone')}
let pairingImage=null,pairingStatusBusy=false;
function pairIdentity(){return S?.host&&S.phase==='lobby'&&S.musicDevice==='central'&&S.musicKey?S.code+':'+S.musicKey:''}
function pairingCard(){return card(`<p class="eyebrow">EXTRA MUZIEKAPPARAAT</p><h2>DJ-station koppelen</h2><p>Scan deze aparte QR-code met de telefoon of tablet die de muziek afspeelt. Gebruik voor een laptop de koppeling.</p><div id="inlineDjQr" class="dj-pair-qr" aria-label="QR-code voor DJ-station">QR-code maken…</div><p id="inlineDjStatus" class="dj-pair-state" role="status" aria-live="polite">Verbinding controleren…</p><button id="copyDjLink" class="outline" type="button">Kopieer koppeling</button><button id="shareDjLink" class="outline" type="button">Deel koppeling</button><p class="small">Dit apparaat telt niet mee als speler. Deel de koppeling alleen met het muziekapparaat: dit scherm toont de antwoorden van de DJ.</p><p class="small">Lukt koppelen niet? De DJ kan ook zijn eigen telefoon gebruiken.</p>`,'dj-pair-inline center')}
function pairingRequest(extra={}){return fetch(base+'/api/dj-device',{method:'POST',headers:{'Content-Type':'application/json'},cache:'no-store',body:JSON.stringify({code:S.code,key:S.musicKey,...extra})})}
function setPairStatus(connected,known=true){const el=$('inlineDjStatus');if(!el)return;el.classList.toggle('connected',connected);el.textContent=known?(connected?'✓ Muziekapparaat verbonden':'● Wachten op verbinding'):'Verbinding controleren…'}
async function refreshPairingStatus(){
  const identity=pairIdentity();if(!identity||!$('inlineDjStatus')||pairingStatusBusy)return;
  pairingStatusBusy=true;
  try{const response=await pairingRequest({status:true});if(!response.ok)throw Error();const v=await response.json();if(pairIdentity()===identity)setPairStatus(v.connected===true)}catch{if(pairIdentity()===identity)setPairStatus(false,false)}finally{pairingStatusBusy=false}
}
function showPairImage(){const el=$('inlineDjQr');if(!el||!pairingImage||pairingImage.id!==pairIdentity())return;if(pairingImage.url){if(el.querySelector('img')?.src!==pairingImage.url){const img=document.createElement('img');img.src=pairingImage.url;img.alt='Scan om het DJ-station te koppelen';el.replaceChildren(img)}}else if(pairingImage.failed){el.textContent='QR-code niet beschikbaar. Gebruik de koppeling hieronder.'}}
function mountPairing(){
  const identity=pairIdentity();
  if(pairingImage&&pairingImage.id!==identity){if(pairingImage.url)URL.revokeObjectURL(pairingImage.url);pairingImage=null}
  if(!identity||!$('inlineDjQr'))return;
  if(!pairingImage){const cache={id:identity,url:'',failed:false};pairingImage=cache;
    pairingRequest({qr:true,base:publicUrl}).then(r=>{if(!r.ok)throw Error();return r.blob()}).then(blob=>{if(pairingImage!==cache||pairIdentity()!==identity)return;cache.url=URL.createObjectURL(blob);showPairImage()}).catch(()=>{if(pairingImage===cache){cache.failed=true;showPairImage()}});
  }else if(pairingImage.failed){showPairImage()}
  showPairImage();
  const copy=async()=>{if(pairIdentity()!==identity)return;const link=pairingLink();try{await navigator.clipboard.writeText(link);if($('copyDjLink')&&pairIdentity()===identity)$('copyDjLink').textContent='Gekopieerd ✓'}catch{prompt('Kopieer de koppeling voor het muziekapparaat:',link)}};
  bind('copyDjLink',copy);bind('shareDjLink',async()=>{if(pairIdentity()!==identity)return;try{if(navigator.share){await navigator.share({title:'Kroegbaas DJ-station',url:pairingLink()});return}}catch(e){if(e.name==='AbortError')return}await copy()});
  refreshPairingStatus();
}
setInterval(()=>{if(!isDjDevice&&gameVisible())refreshPairingStatus()},2500);
'''

def patch_dj_setup_app(s):
    s=replace(s,'\nlet drafts={};','\n'+DJ_SETUP_JS+'\nlet drafts={};')
    s=replace(s,"let wizardStep=0,wizardState={source:'spotify',gameMode:'classic',", "let wizardStep=0,wizardState={source:'spotify',musicDevice:'phone',gameMode:'classic',")
    old='''<label for="djMode">Wie is de DJ?</label><select id="djMode"><option value="rotate" ${wizardState.djMode==='rotate'?'selected':''}>Wisselende DJ</option><option value="fixed" ${wizardState.djMode==='fixed'?'selected':''}>Vaste DJ</option></select>'''
    s=replace(s,old,'${djSetupChoices(wizardState)}')
    s=replace(s,'<p>De Grote Kroegquiz heeft één vaste DJ.</p>','${djSetupChoices(wizardState,true)}')
    s=replace(s,"else if(wizardStep===1){if(q){", "else if(wizardStep===1){readDjSetup(wizardState);if(q){")
    s=replace(s,"wizardState.djMode=$('djMode').value;wizardState.minutes=", "wizardState.minutes=")
    s=replace(s,"$('wizardForm').onsubmit=e=>", "$('wizardForm').onchange=syncSetupChoices;syncSetupChoices();$('wizardForm').onsubmit=e=>")
    s=replace(s,"trial?'<p class=\"small\">Maximaal 12 nummers, geen aankoop of account nodig.</p>'+sourceSelect(wizardState.source)", "trial?'<p class=\"small\">Maximaal 12 nummers, geen aankoop of account nodig.</p>'+djSetupChoices({djMode:'rotate',musicDevice:'phone'})+sourceSelect(wizardState.source)")
    s=replace(s,"extra.settings={source:$('source').value}", "extra.settings={source:$('source').value,djMode:selectedSetup('setupDj','rotate'),musicDevice:selectedSetup('setupDevice','phone')}")
    s=replace(s,"$('entry').onsubmit=e=>", "$('entry').onchange=syncSetupChoices;syncSetupChoices();$('entry').onsubmit=e=>")
    s=replace(s,"JSON.stringify({source:S.source,gameMode:S.gameMode,djMode:S.djMode,minutes:S.minutes,", "JSON.stringify({source:S.source,musicDevice:S.musicDevice||'phone',gameMode:S.gameMode,djMode:S.djMode,minutes:S.minutes,")
    s=replace(s,"</div>`,'lobby-roster')+(S.host?card(", "</div>`,'lobby-roster')+(S.host&&S.musicDevice==='central'&&S.musicKey?pairingCard():'')+(S.host?card(")
    s=replace(s,"bind('pairMusicDevice',pairMusicDevice);", "mountPairing();")
    # The inline QR has replaced the old modal. Retain the selection in the lobby as a fallback.
    start=s.index('function musicDeviceSetting(){');end=s.index('function pairingLink(){',start)
    s=s[:start]+'''function musicDeviceSetting(){return `<label for="musicDevice">Waar speelt de DJ de muziek af?</label><select id="musicDevice"><option value="phone" ${S.musicDevice!=='central'?'selected':''}>Eigen telefoon (geen extra apparaat)</option><option value="central" ${S.musicDevice==='central'?'selected':''}>Extra muziekapparaat (optioneel)</option></select><p class="small">${S.musicDevice==='central'?'Koppel het muziekapparaat met de aparte QR-code hierboven.':'De DJ gebruikt zijn eigen telefoon. Iedereen moet de muziek kunnen horen.'}</p>`}
'''+s[end:]
    s=cut(s,'async function pairMusicDevice(){','function startDjDevice(){')
    s=replace(s,"if(!res.ok)throw Error();const v=await res.json();if($('status'))$('status').textContent='● DJ-scherm';", "if(!res.ok)throw Error();const v=await res.json();if($('status'))$('status').textContent='● DJ-station';")
    s=replace(s,'<p class="eyebrow">MUZIEKAPPARAAT · LOBBY ${esc(djDeviceCode)}</p><h1>${heading}</h1>', '<p class="eyebrow">DJ-STATION</p><p class="dj-station-connected">✓ Verbonden met lobby ${esc(djDeviceCode)}</p>${v.djName?\'<p class="small">HUIDIGE DJ</p>\':\'\'}<h1>${heading}</h1>')
    s=replace(s,"v.phase==='end'?'<p>Het spel is afgelopen.</p>'", "v.phase==='end'?'<p>Het spel is afgelopen. Stop de muziek.</p>'")
    return s.replace('sw.js?v=1.0-game5','sw.js?v=1.0-game6')


def patch_dj_setup_server(s):
    s=replace(s,"if opts.get('source') in ('spotify','youtube'):r['source']=opts['source']", "if opts.get('source') in ('spotify','youtube'):r['source']=opts['source']\n                    if opts.get('musicDevice') in ('phone','central'):r['musicDevice']=opts['musicDevice']")
    s=replace(s,"r['musicDevice']=m['musicDevice'];r['musicKey']=token()", "r['musicDevice']=m['musicDevice'];r['musicKey']=token();r.pop('_musicDeviceSeen',None)")
    # Checking status or requesting the QR does not itself count as a paired device.
    s=replace(s,"    if m.get('qr') is True:\n", "    if m.get('status') is True:\n        seen=r.get('_musicDeviceSeen')\n        return web.json_response({'connected':seen is not None and time.monotonic()-seen<25},headers={'Cache-Control':'no-store'})\n    if m.get('qr') is True:\n")
    s=replace(s,"    started=r['phase'] not in ('lobby','end');current=find(r,dj(r)) if started else None", "    r['_musicDeviceSeen']=time.monotonic()\n    started=r['phase'] not in ('lobby','end');current=find(r,dj(r)) if started else None")
    return s


def patch_dj_setup_css(s):
    return s+'''
/* DJ setup cards and separate QR pairing. */
.dj-choice-group{min-width:0;margin:20px 0;padding:0;border:0;text-align:left}.dj-choice-group legend{font-weight:750;font-size:1.12rem;margin-bottom:12px;padding:0;color:#f5eaff}.dj-mode-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.dj-mode-grid.single{grid-template-columns:1fr}.dj-device-grid{display:grid;gap:10px}.dj-choice-tile{position:relative;display:block!important;margin:0!important;cursor:pointer;min-width:0;color:inherit}.dj-choice-tile input{position:absolute!important;opacity:0;width:1px!important;height:1px!important;margin:0!important;padding:0!important}.dj-choice-body{position:relative;display:flex;flex-direction:column;align-items:center;text-align:center;gap:7px;box-sizing:border-box;height:100%;padding:14px 10px 12px;border:2px solid #735392;border-radius:15px;background:#251638;line-height:1.35}.dj-choice-icon{font-size:1.7rem;line-height:1.3}.dj-choice-body strong{font-size:1.03rem;color:#fff}.dj-choice-body small{font-size:.84rem;color:#d9c9ed;line-height:1.4;font-weight:400}.dj-choice-mark{display:grid;place-items:center;width:22px;height:22px;border:1px solid #9a7fba;border-radius:50%;margin-top:auto}.dj-choice-tile input:checked+.dj-choice-body{border-color:#ffce55;background:#39283e}.dj-choice-tile input:checked+.dj-choice-body .dj-choice-mark{background:#ffce55;border-color:#ffce55;color:#241421}.dj-choice-tile input:checked+.dj-choice-body .dj-choice-mark::after{content:'✓';font-weight:900}.dj-choice-tile input:focus-visible+.dj-choice-body{outline:2px solid #ffce55;outline-offset:3px}.dj-device-grid .dj-choice-body{display:grid;grid-template-columns:38px minmax(0,1fr) 24px;align-items:center;gap:5px 10px;text-align:left}.dj-device-grid .dj-choice-icon{grid-row:1/3;grid-column:1}.dj-device-grid strong{grid-row:1;grid-column:2}.dj-device-grid small{grid-row:2;grid-column:2}.dj-device-grid .dj-choice-mark{grid-row:1/3;grid-column:3;margin:0}.dj-pair-hint{margin:12px 0!important;padding:12px;border:1px solid #b98d40;border-radius:12px;color:#ffdc79;font-size:.88rem;line-height:1.4}.dj-pair-hint[hidden]{display:none!important}.dj-pair-inline{border:1px solid #ffce55!important;background:#30213d!important}.dj-pair-inline h2{color:#ffdc79}.dj-pair-inline .dj-pair-qr{margin:12px auto;min-height:44px}.dj-pair-inline .dj-pair-qr img{background:#fff;padding:6px;box-sizing:border-box}.dj-pair-state{color:#ffce55!important;font-weight:700}.dj-pair-state.connected,.dj-station-connected{color:#54df9b!important;font-weight:700}.dj-device-card .dj-station-connected{margin:8px 0 20px}.dj-pair-inline button{width:100%}@media(max-width:350px){.dj-mode-grid{grid-template-columns:1fr}}
'''


CATALOG_CHANGES = [(221, 'replacement', 'The Mozam Skiffle Group', "'t Stalen Monster", 'Henk Wijngaard', 'Met de vlam in de pijp'),
 (212, 'replacement', 'The Sparkings', 'Kleine Muis', 'Het Sneeuwbal Trio', "Adé, m'n kleine Paloma"),
 (291, 'replacement', 'Ricky Clair', 'Bij De Acrapolis', 'Jantje Koopmans', 'Rode rozen'),
 (292, 'replacement', 'Peggy', 'De Ware Man', 'Hepie & Hepie', 'Ik lig op mijn kussen stil te dromen'),
 (300, 'replacement', 'Maren', 'Mein Schatz Dein Platz Is Neben Mir', 'Lucas en Gea Hulshof', 'Steeds weer huil je'),
 (293, 'replacement', 'Sandy Van Ry', "Ob Ich Einfach Mit Dem Regenbogen Geh'", 'Canyon', 'Mooi Volendam'),
 (225, 'replacement', 'Silvertop', 'Oh Als Je Bij Me Bent', 'De Heikrekels', 'Waarom heb jij me laten staan?'),
 (226, 'replacement', 'Harm Wierstra', 'Het Jochie', 'Jannes', 'Een beetje meer'),
 (281, 'replacement', 'De Teddy Boys', 'Ik Gaf Je Bloemen', 'De Makkers', 'Zomerzon'),
 (251, 'replacement', 'Carola Britten', 'Alle Reden Von Liebe', 'Jantje Koopmans', 'Mooie ogen'),
 (255, 'replacement', 'Anna Lena', 'Fällt Es Dir So Leicht', 'Henk Wijngaard', "Ik heb m'n wagen volgeladen"),
 (241, 'replacement', 'Alias Berger', 'Rocky Mountain Music', 'Corry en de Rekels', 'Huilen is voor jou te laat'),
 (301, 'replacement', 'Die Crazy Girls', 'Lass Dir Zeit', 'Henk Wijngaard', 'De kleuter langs de autobaan'),
 (258, 'replacement', 'Herman Lippinkhof', 'Mario De Muzikant', 'Jannes', 'Die Engel, Dat Ben Jij'),
 (269, 'replacement', 'Thomas Berge', 'Ik Wil Alleen Maar Vrede', 'De Havenzangers', 'Trouw niet voor je veertig bent'),
 (299, 'replacement', 'Dennie Christian', 'Auto Kino', 'Henk Wijngaard', '120 varkens naar Beiroet'),
 (262, 'replacement', 'Het Radi Ensemble', 'Roza Linda', 'Het Radi Ensemble', 'Ramona'),
 (275, 'replacement', 'Highway', 'Droom', 'Highway', 'Meisje ik wil met je vrijen'),
 (295, 'version', 'De Muiters', 'Me & Bobby Megee', 'Tumbleweeds', 'Me and Bobby McGee'),
 (236, 'version', 'Karst & Company', 'Samen Zeilen', 'René Karst', 'Samen Zeilen'),
 (256, 'version', 'Con Amour', 'Je Bent Zo Veranderd', 'Wesley Wassenaar', 'Je bent zo veranderd'),
 (210, 'version', 'Sanne', 'Welterusten', 'Rosita', 'Welterusten kleine jongen'),
 (205, 'metadata', 'Paladijns', 'Jouw Liefste Wens', 'De Paladijns', 'Jouw Liefste Wens'),
 (208, 'metadata', "Siska & De Rainaldo's", 'De Zilveren Ster', "Siska & The Rainaldo's", 'De Zilveren Ster'),
 (288, 'metadata', 'Paladijns', 'Marion', 'De Paladijns', 'Marion'),
 (284, 'metadata', 'Henk Wijngaard', 'Jou Flat', 'Henk Wijngaard', 'Jouw Flat'),
 (229, 'metadata', 'Geschwister Messner', 'Bohmischer Traum', 'Geschwister Messner', 'Böhmischer Traum'),
 (274, 'metadata', "De Rodeo's", 'Zon & Maan', "De Rodeo's", 'Zon en Maan'),
 (558,
  'metadata',
  'Snollebollekes',
  'Feest waarvan ik morgen niks meer weet',
  'Snollebollekes & Coen & Sander',
  'Feest waarvan ik morgen niks meer weet')]


def patch_music_catalog(s):
    import json
    import unicodedata
    from collections import Counter
    tracks = json.loads(s)
    expected_genres = {'Basis', 'Hollands', 'Piratenhits / Geheime Zender', 'Feest & fout', '60s–80s', '90s & 00s', '2010–nu', 'Kerst'}
    if not isinstance(tracks, list) or len(tracks) != 800:
        raise ValueError('Muziekcatalogus: verwacht 800 nummers.')
    by_id = {t['id']: t for t in tracks}
    if len(by_id) != 800 or Counter(t['genre'] for t in tracks) != Counter({g: 100 for g in expected_genres}):
        raise ValueError('Muziekcatalogus: ongeldige ID’s of pakketverdeling.')
    for number, kind, old_artist, old_title, artist, title in CATALOG_CHANGES:
        row = by_id.get(number)
        if row is None or row['genre'] != ('Feest & fout' if number == 558 else 'Piratenhits / Geheime Zender'):
            raise ValueError(f'Muziekcatalogus: onbekend nummer of pakket voor ID {number}.')
        original = (row['artist'], row['title'])
        if original not in ((old_artist, old_title), (artist, title)):
            raise ValueError(f'Muziekcatalogus: onverwachte artiest/titel voor ID {number}: {original!r}.')
        row['artist'], row['title'] = artist, title
    def normalize(value):
        return ''.join(c for c in unicodedata.normalize('NFKD', value).casefold() if c.isalnum())
    keys = [(normalize(t['artist']), normalize(t['title'])) for t in tracks]
    if any(not a or not b for a,b in keys) or len(set(keys)) != 800:
        raise ValueError('Muziekcatalogus: lege of dubbele artiest/titel na wijzigingen.')
    return json.dumps(tracks, ensure_ascii=False, indent=2) + '\n'


# v1.1 user experience layer, applied after the v1.0 cumulative update.
def patch_ux_app(s):
    s=replace(s,"function localMessage(id,message){let el=$(id);if(el){el.hidden=!message;el.textContent=message||''}}",r'''let feedbackTimer;
function feedback(message){
  const box=$('uxFeedback');if(!box||!message)return;
  clearTimeout(feedbackTimer);$('uxFeedbackText').textContent=String(message);box.hidden=false;
  const success=!/niet|mislukt|fout|ongeldig|verbroken|onbeschikbaar/i.test(message)&&/verzonden|opgeslagen|hersteld!|geslaagd|geactiveerd|geverifieerd|gekopieerd/i.test(message);
  box.dataset.tone=success?'success':'info';
  if(success)feedbackTimer=setTimeout(()=>{box.hidden=true},6500);
}
function clearFeedback(){clearTimeout(feedbackTimer);if($('uxFeedback'))$('uxFeedback').hidden=true}
function localMessage(id,message){let el=$(id);if(el){el.hidden=!message;el.textContent=message||''}if(message)feedback(message)}''')
    s=replace(s,"function checkoutMessage(message){localMessage('notice','');if($('checkoutMessage')){$('checkoutMessage').textContent=message;$('checkoutMessage').hidden=!message}}","function checkoutMessage(message){localMessage('notice','');localMessage('checkoutMessage',message)}")
    s=replace(s,"function navTo(view){if(gameVisible())", "function navTo(view){clearFeedback();if(gameVisible())")
    s=replace(s,"function wizardMove(step){wizardStep=step;", "function wizardMove(step){clearFeedback();wizardStep=step;")
    s=replace(s,"function onNavPop(e){if(!navReady)", "function onNavPop(e){clearFeedback();if(!navReady)")
    s=replace(s,"function reset(){const keepPage", "function reset(){clearFeedback();const keepPage")
    s=replace(s,"let oldState=S;S=m;bellFeedback", "let oldState=S;if(oldState?.phase!==m.phase||oldState?.round!==m.round)clearFeedback();S=m;bellFeedback")
    s=replace(s,"el.hidden=isReady;el.innerHTML=isReady?", "el.hidden=isReady||(!gameVisible()&&!pending&&!['join','create','trial'].includes(mode));el.innerHTML=isReady?")
    start=s.index('function home(){');end=s.index('function entry(){',start)
    s=s[:start]+r'''let ownershipChecking=false,ownershipError=false;
function home(){
  const own=remembered(),checking=!!buyerAuth&&!ownedState&&!ownershipError;
  document.body.dataset.customer=own?'owner':checking?'checking':'visitor';
  const logo='<h1 class="logo-heading"><img src="assets/kroegbaas-logo-v14.webp" alt="De Kroegbaas Live – het muziekspel van De Tapkar"></h1>';
  if(own){root.innerHTML=`<div class="owner-home"><div class="hero brand-hero">${logo}</div><div class="card home-actions"><h2>De kroeg is open!</h2>${button('create','▶ Start spel','gold')}${button('join','Deelnemen met spelcode')}${button('buy','♫ Muziekwinkel','outline')}</div></div>`}
  else if(checking){root.innerHTML=`<div class="owner-home"><div class="hero brand-hero">${logo}</div><div class="card home-actions"><p role="status">Jouw aankopen controleren…</p>${button('join','Deelnemen met spelcode')}${button('myPurchases','Mijn aankopen / inloggen','outline')}</div></div>`}
  else{root.innerHTML=`<div class="visitor-home"><div class="hero brand-hero">${logo}<h2>Wie wordt de Kroegbaas?</h2><p>Herken de hits, sla de bel en versla je vrienden.</p><div class="hero-tags"><span>2–12 spelers</span><span>15–60 min.</span><span>Op je telefoon</span></div></div><div class="card home-actions">${button('buy','Koop Kroegbaas · vanaf €9,95','gold')}${button('trialEntry','▶ Gratis proberen','trial-button')}${button('join','Deelnemen met spelcode','outline')}${button('myPurchases',buyerAuth?'Mijn aankopen':'Al gekocht? Inloggen','text-button')}<p class="small center">Eenmalig betalen · vrienden spelen gratis mee</p></div><section class="card quick-explain"><h2>Zo werkt het</h2><div class="ux-steps"><div><b>1. Nodig vrienden uit</b><small>Iedereen doet mee via QR-code of spelcode.</small></div><div><b>2. Herken de hits</b><small>De DJ draait muziek. Sla als eerste op de bel.</small></div><div><b>3. Word Kroegbaas</b><small>Verzamel de meeste munten!</small></div></div><details><summary>Wat heb je nodig?</summary><p>Iedereen op één locatie, een telefoon per speler, internet en een muziekdienst voor de DJ. Een speaker of extra muziekapparaat is optioneel.</p></details><details><summary>Met een grotere groep spelen?</summary><p>De Grote Kroegquiz is een aparte uitbreiding voor maximaal 100 personen, ook in teams.</p></details><p class="small center"><a href="/hulp.html">Veelgestelde vragen</a> · <button class="text-button inline-link" id="homeGift">Cadeaucode activeren</button></p></section></div>`}
  bind('create',()=>{if(remembered()){wizardStep=0;navTo('create')}});bind('join',()=>navTo('join'));bind('trialEntry',()=>navTo('trial'));bind('buy',()=>navTo('buy'));bind('myPurchases',showAccount);bind('homeGift',()=>navTo('gift'));
}
''' +s[end:]
    # Keep temporary validation failures on a calm account screen, not the sales page.
    s=replace(s,"const own=remembered(),checking=!!buyerAuth&&!ownedState&&!ownershipError;","const own=remembered(),checking=!!buyerAuth&&!ownedState;")
    s=replace(s,"""<p role="status">Jouw aankopen controleren…</p>${button('join','Deelnemen met spelcode')}""",r'''<p role="status">${ownershipError?'Jouw aankopen konden niet worden opgehaald.':'Jouw aankopen controleren…'}</p>${ownershipError?button('retryOwned','Opnieuw proberen','gold'):''}${button('join','Deelnemen met spelcode')}''')
    s=replace(s,"bind('homeGift',()=>navTo('gift'));", "bind('homeGift',()=>navTo('gift'));bind('retryOwned',()=>{ownershipError=false;home();checkOwned()});")
    # Collapse long instructions during setup; keep them accessible.
    s=replace(s,'<div class="needs"><h3>Wat heb je nodig?</h3>', '<details class="needs"><summary>Wat heb je nodig?</summary>')
    s=replace(s,'Optioneel: muziekbox of geluidsinstallatie</b></div></div>`','Optioneel: muziekbox of geluidsinstallatie</b></div></details>`')
    s=replace(s,'De DJ speelt zelf muziek af via Spotify of YouTube. Tijdens de ronde staan beide knoppen klaar.','De DJ speelt de muziek zelf af.')
    s=replace(s,"wizardStep=0,wizardState=", "wizardStep=0,hasPreviousSettings=false,wizardState=")
    s=replace(s,"try{Object.assign(wizardState,JSON.parse(localStorage.getItem('kb-last-settings')||'{}'))}catch{};", "try{const previous=JSON.parse(localStorage.getItem('kb-last-settings')||'null');if(previous&&Array.isArray(previous.genres)){Object.assign(wizardState,previous);hasPreviousSettings=true}nickname=localStorage.getItem('kb-last-nick')||nickname}catch{};")
    s=replace(s,"${button('wizardBack','Terug','outline')}", r'''${wizardStep===0&&hasPreviousSettings?button('quickStart','Snel starten met vorige instellingen','outline'):''}${button('wizardBack','Terug','outline')}''')
    s=replace(s,"bind('wizardBack',backView);readWizardDraft=readWizard;",r'''bind('wizardBack',backView);bind('quickStart',()=>{nickname=$('nick').value.trim()||'Kroegtijger';createConfiguredLobby()});readWizardDraft=readWizard;''')
    old="try{localStorage.setItem('kb-last-settings',JSON.stringify(wizardState))}catch{}let extra={name:nickname||'Kroegtijger',gameMode:wizardState.gameMode,license:licenseCode(),auth:buyerAuth,device:deviceId,settings:wizardState};if(isReady)send('create',extra);else{pending={action:'create',extra};notice('Bezig met verbinden…')}}}"
    new="createConfiguredLobby()}}\nfunction createConfiguredLobby(){if(!remembered()||!wizardState.genres.length)return;try{localStorage.setItem('kb-last-settings',JSON.stringify(wizardState));localStorage.setItem('kb-last-nick',nickname);hasPreviousSettings=true}catch{}let extra={name:nickname||'Kroegtijger',gameMode:wizardState.gameMode,license:licenseCode(),auth:buyerAuth,device:deviceId,settings:wizardState};if(isReady)send('create',extra);else{pending={action:'create',extra};notice('Bezig met verbinden…')}}"
    s=replace(s,old,new)
    # No marketing flash for returning buyers. On temporary server errors provide account access.
    s=replace(s,"async function checkOwned(){if(!buyerAuth)return;try{", "async function checkOwned(){if(!buyerAuth)return;ownershipChecking=true;ownershipError=false;try{")
    s=replace(s,"if(mode==='home'&&!S)home()}}}\nfunction showAccount", "if(mode==='home'&&!S)home()}else{ownershipError=true;if(mode==='home'&&!S){home();feedback('Je aankopen konden niet worden gecontroleerd. Open Mijn aankopen om opnieuw te proberen.')}}}finally{ownershipChecking=false}}\nfunction showAccount")
    # Account and shop: only products relevant to the customer, checkout only after selection.
    s=replace(s,'<p class="party-note">Een gezelschapsspel om samen op één locatie te spelen. De DJ speelt de muziek af voor iedereen. Dit is geen spel om op afstand te spelen.</p><div class="shop-shortcuts">${button(\'accountShortcut\',\'Mijn aankopen / inloggen\',\'outline\')}</div>', '<div class="shop-shortcuts">${button(\'accountShortcut\',buyerAuth?\'Mijn aankopen\':\'Al gekocht? Inloggen\',\'text-button\')}${button(\'giftShortcut\',\'Cadeaucode activeren\',\'text-button\')}</div>')
    s=replace(s,"bind('accountShortcut',showAccount);let box=", "bind('accountShortcut',showAccount);bind('giftShortcut',()=>navTo('gift'));let box=")
    s=replace(s,"<h3 class=\"shop-heading\">Kies jouw spel</h3><div class=\"featured-grid\">`+item('Basis','100 hits · alle spelrondes',995,v.base)+item('Ultimate','800 hits · alle zeven muziekgenres',left,v.packs.length===7)+`</div><h3 class=\"shop-heading\">Muziekuitbreidingen</h3>", "<h3 class=\"shop-heading\">${v.base?'Jouw spel uitbreiden':'Kies jouw spel'}</h3><div class=\"featured-grid\">`+(v.base?'':item('Basis','100 hits · alle klassieke spelrondes',995,false))+item('Ultimate',v.base?'Upgrade naar alle 800 hits':'800 hits · alle 8 collecties',left,v.packs.length===7)+`</div><div ${v.base?'':'hidden'}><h3 class=\"shop-heading\">Muziekuitbreidingen</h3>")
    s=replace(s,"<h3 class=\"shop-heading\">Apart spelpakket</h3>", "</div><h3 class=\"shop-heading\">Apart spelpakket</h3>")
    s=replace(s,"Eerdere muziekuitbreidingen worden verrekend. Bij het bereiken van €19,95 aan muziek (inclusief Basis) wordt Ultimate automatisch vrijgespeeld. De quiz blijft apart.","${v.base?'Eerdere muziekaankopen worden verrekend bij een upgrade.':'Eenmalig betalen. Vrienden spelen gratis mee.'} De quiz blijft apart. Licentie: maximaal twee geregistreerde apparaten.")
    s=replace(s,"$('cancelGuest').hidden=!offer;}","$('cancelGuest').hidden=!offer;$('checkoutPanel').hidden=!offer;}")
    s=replace(s,'<p class="small">Kies hierboven één pakket.</p>','')
    # Don't clutter an owner's shop with products already owned.
    s=replace(s,"+item('Ultimate',v.base?'Upgrade naar alle 800 hits':'800 hits · alle 8 collecties',left,v.packs.length===7)", "+(v.packs.length===7?'<p class=\"returning-player\">✓ Alle 800 muzieknummers in bezit</p>':item('Ultimate',v.base?'Upgrade naar alle 800 hits':'800 hits · alle 8 collecties',left,false))")
    s=replace(s,"shopGenres.map(x=>item(x,'100 extra nummers',Math.min(299,left||299),v.packs.includes(x),!v.base)).join('')", "shopGenres.filter(x=>!v.packs.includes(x)).map(x=>item(x,'100 extra nummers',Math.min(299,left||299),false,!v.base)).join('')")
    s=replace(s,"<div ${v.base?'':'hidden'}><h3 class=\"shop-heading\">Muziekuitbreidingen</h3>", "<div ${v.base&&v.packs.length<7?'':'hidden'}><h3 class=\"shop-heading\">Muziekuitbreidingen</h3>")
    s=replace(s,"+item('Grote Kroegquiz','Tot 100 personen · individueel of teams',995,v.quiz,!v.base)", "+(v.quiz?'<p class=\"returning-player\">✓ Grote Kroegquiz in bezit</p>':item('Grote Kroegquiz','Tot 100 personen · individueel of teams',995,false,!v.base))")
    # Keep all legal consents and actual payment code intact.
    s=replace(s,"${button('try','Terug naar hoofdmenu','outline')}","")
    # Collapsible lobby settings: keep all old controls, handlers and permissions.
    s=replace(s,"function lobby(){let url=", "function lobby(){const settingsOpen=!!$('lobbyAdvanced')?.open;let url=")
    s=replace(s,'<p class="party-note">Iedereen op dezelfde locatie? Laat je medespelers de QR-code scannen of de spelcode invullen.</p>','<p class="party-note">Laat vrienden de QR-code scannen of de spelcode invullen.</p>')
    s=replace(s,"<p class=\"eyebrow\">Spel instellen</p><label for=\"gameMode\">",r'''<div class="lobby-summary"><strong>${S.gameMode==='quiz'?'Grote Kroegquiz':S.trial?'Proefspel':'Kroegbaas'}</strong><p class="small">${S.gameMode==='quiz'?S.quizCount+' vragen':S.minutes+' min.'} · ${S.djMode==='fixed'?'Vaste DJ':'Wisselende DJ'} · ${S.source==='youtube'?'YouTube':'Spotify'}</p></div><details id="lobbyAdvanced" ${settingsOpen?'open':''}><summary>Spelinstellingen wijzigen</summary><label for="gameMode">''')
    s=replace(s,"${button('start','START HET SPEL','gold',S.players.length<2||S.players.some(p=>!p.online)||(S.gameMode==='quiz'&&!S.ownedQuiz))}","")
    s=replace(s,"${S.gameMode==='classic'?button('practice','Gratis oefenronde','outline',S.players.length<2||S.players.some(p=>!p.online)):''}","")
    s=replace(s,"${needs()}${store()}${button('end','Lobby sluiten','outline')}`,'lobby-settings')",r'''${store()}${button('end','Lobby sluiten','outline')}</details>`,'lobby-settings')''')
    s=replace(s,"bind('share',async()=>{try{if(navigator.share)",r'''if(S.host){const blocked=S.players.length<2||S.players.some(p=>!p.online)||(S.gameMode==='quiz'&&!S.ownedQuiz);root.insertAdjacentHTML('beforeend',`<div class="lobby-start"><p class="small center">${S.players.length<2?'Wacht op minimaal één medespeler':S.players.some(p=>!p.online)?'Wacht op offline spelers of verwijder ze uit de lobby':S.gameMode==='quiz'&&!S.ownedQuiz?'Activeer eerst de Grote Kroegquiz':'Iedereen klaar?'}</p>${button('start','▶ Start het spel','gold',blocked)}${S.gameMode==='classic'?button('practice','Oefenronde','outline',blocked):''}</div>`)}bind('share',async()=>{try{if(navigator.share)''')
    # Concise DJ controls, secondary source retained, no music buttons while judging.
    a=s.index('function track(){');b=s.index('const djDeviceCode',a) if 'const djDeviceCode' in s[a:] else -1
    # Limit replacement to function boundaries; keep all pairing functions.
    end=s.index('\n',a)
    s=s[:a]+r'''function track(){let t=S.track;if(!t)return '';return `<div class="ux-track"><p class="eyebrow">Alleen de DJ ziet dit</p><h3>${esc(t.title)}</h3><p>${esc(t.artist)}</p></div>${S.phase==='ready'?`<section class="dj-music-step"><h3 class="dj-step-title"><span>1</span> Muziek starten</h3><p class="dj-step-help">${S.musicDevice==='central'?'Start op het extra muziekapparaat.':'Open de muziek en ga daarna terug.'}</p>${musicActionButtons(t,S.source)}</section>`:''}`}''' +s[end:]
    s=replace(s,"${services.map(service=>`<a class=\"btn music-source-link ${service.className}\" href=\"${esc(service.url)}\" target=\"_blank\" rel=\"noopener noreferrer\">${musicServiceIcon(service.key)}<span>Open ${service.label}</span></a>`).join('')}","${services.map((service,i)=>`<a class=\"btn music-source-link ${service.className} ${i?'secondary-source':''}\" href=\"${esc(service.url)}\" target=\"_blank\" rel=\"noopener noreferrer\">${musicServiceIcon(service.key)}<span>${i?'Of open':'Open'} ${service.label}</span></a>`).join('')}")
    s=replace(s,"Speelt de muziek? Start de antwoordtijd zodat iedereen kan antwoorden.","Speelt de muziek? Start de antwoordtijd.")
    s=replace(s,"Speelt de muziek? Activeer nu de bellen zodat iedereen kan meedoen.","Speelt de muziek? Activeer de bellen.")
    s=replace(s,"${djNotice()}${roundBanner()}","${djNotice()}${roundBanner()}")
    # Compact game menu without hiding recovery or pause controls.
    s=replace(s,"function render(){const visible=gameVisible();", "function render(){const gameMenuOpen=!!$('gameControls')?.open;const visible=gameVisible();")
    s=replace(s,"document.body.dataset.host=visible&&S?.host?'yes':'no';", "document.body.dataset.host=visible&&S?.host?'yes':'no';document.body.dataset.role=visible&&S?.me===S?.dj?'dj':'player';document.body.dataset.game=visible?S.gameMode:'';")
    s=replace(s,"<nav class=\"game-nav\">${S.host", "<details id=\"gameControls\" class=\"game-controls\" ${gameMenuOpen?'open':''}><summary>Spelmenu</summary><nav class=\"game-nav\">${S.host")
    s=replace(s,"${button('mainmenu','⌂  Hoofdmenu','outline')}</nav>`", "${button('mainmenu','⌂  Hoofdmenu','outline')}</nav></details>`")
    s=replace(s,"bind('mainmenu',goHome);bind('leaveGame'", "for(const id of ['correctJudge','pause']){const el=$(id);if(el)$('gameControls').querySelector('.game-nav').prepend(el)}if(S.paused&&$('pause')){$('gameControls').open=true;$('pause').disabled=false}bind('mainmenu',goHome);bind('leaveGame'")
    # Native back button remains available, no loss of existing game state.
    s=replace(s,"${wave()}<button id=\"buzz\"", "<button id=\"buzz\"")
    s=replace(s,"<p>${S.answerer===S.me?(S.kind==='sing'?'Zing of zeg de volgende tekstregel.':'Roep je antwoord hardop.'):esc(S.message||'Luister goed naar de muziek.')}</p>","<p>${S.answerer===S.me?(S.kind==='sing'?'Zing of zeg de volgende tekstregel.':'Roep je antwoord hardop.'):S.phase==='ready'?'Luister zodra de muziek start.':esc(S.message||'Luister goed naar de muziek.')}</p>")
    s=replace(s,"try{navigator.vibrate?.(60)}catch{}ringTone();", "try{if(prefs.vibrate)navigator.vibrate?.(60)}catch{}if(prefs.sound)ringTone();")
    # Move the existing buy-after flow to deterministic post-leave routing, no timeout race.
    s=replace(s,"let feedbackTimer;", "let feedbackTimer,buyAfterLeaving=false;")
    s=replace(s,"reset();notice(m.message)}};", "reset();if(buyAfterLeaving){buyAfterLeaving=false;navTo('buy')}else notice(m.message)}};")
    s=replace(s,"if(confirm('Verlaat de eindstand en open de muziekwinkel?')){sessionStorage.removeItem('kb-live-session');send('leave');setTimeout(()=>{if(!S)navTo('buy')},350)}", "if(confirm('Open de muziekwinkel?')){buyAfterLeaving=send('leave')}")
    # Capture browser validation errors too, scroll/focus remains native.
    s=replace(s,"if(isDjDevice){startDjDevice()}",r'''bind('uxFeedbackClose',clearFeedback);
document.addEventListener('invalid',e=>{if(root.contains(e.target))feedback(e.target.validationMessage||'Controleer het invoerveld.')},true);
if(isDjDevice){startDjDevice()}''')
    return s


def patch_ux_index(s):
    s=replace(s,'<button data-nav="gift">Cadeaucode activeren</button>','')
    s=replace(s,'<div id="notice" role="status" hidden></div>','<div id="uxFeedback" class="ux-feedback" hidden><span id="uxFeedbackText" role="status" aria-live="polite"></span><button id="uxFeedbackClose" type="button" aria-label="Melding sluiten">×</button></div><div id="notice" role="status" hidden></div>')
    return s


def patch_ux_css(s):
    return s+r'''
/* v1.1: simple customer journeys, visible feedback and compact game screens. */
.ux-feedback{position:fixed;z-index:2000;left:50%;transform:translateX(-50%);bottom:calc(12px + env(safe-area-inset-bottom));width:min(calc(100% - 24px),520px);box-sizing:border-box;display:flex;align-items:center;gap:12px;padding:12px 14px;background:#39284f;border:1px solid #d6b7ff;border-radius:12px;box-shadow:0 6px 30px #0009;color:#fff;line-height:1.35;font-size:15px;overflow-wrap:anywhere}.ux-feedback{top:calc(8px + env(safe-area-inset-top));bottom:auto}.ux-feedback[hidden]{display:none!important}.ux-feedback[data-tone=success]{background:#194433;border-color:#65dda3}.ux-feedback span{flex:1;min-width:0}.ux-feedback button{width:44px!important;min-width:44px;min-height:44px!important;margin:0!important;padding:0!important;background:transparent!important;color:#fff!important;box-shadow:none!important;border:1px solid #ffffff50;font-size:24px}.ux-feedback:focus-within{outline:2px solid #ffce55}body[data-view=round] .ux-feedback{bottom:auto;top:calc(8px + env(safe-area-inset-top))}
.owner-home,.visitor-home{max-width:570px;margin:auto}.owner-home .brand-hero{padding:10px 0!important}.owner-home .brand-hero img{max-height:180px;object-fit:contain}.owner-home .home-actions{padding:18px!important}.owner-home .home-actions h2{text-align:center}.visitor-home .brand-hero{padding:4px 0!important}.visitor-home .brand-hero h2{margin:6px 0;font-size:clamp(23px,6vw,32px)}.visitor-home .brand-hero p{margin:6px 0 10px}.visitor-home .brand-hero img{max-height:145px;object-fit:contain}.visitor-home .home-actions{padding:13px!important}.home-actions button{margin:5px 0!important;min-height:48px}.text-button{background:transparent!important;border:0!important;box-shadow:none!important;color:#e3d4f4!important;font-weight:600!important;text-decoration:underline;text-underline-offset:3px}.inline-link{display:inline!important;width:auto!important;min-height:44px!important;margin:0!important;padding:4px!important}.quick-explain h2{font-size:21px}.ux-steps{display:grid;gap:8px;margin:10px 0}.ux-steps>div{background:#251638;border-radius:10px;padding:10px}.ux-steps small{display:block;color:#dbcaed;margin-top:3px}.quick-explain details{margin:6px 0;padding:9px 0;border-top:1px solid #735392}.quick-explain summary,.game-controls summary,#lobbyAdvanced summary{cursor:pointer;font-weight:700;min-height:44px;display:list-item;padding:12px 0;box-sizing:border-box}.quick-explain details p{font-size:.9rem}.shop-shortcuts{display:flex;flex-wrap:wrap;gap:4px}.shop-shortcuts button{flex:1 1 130px;margin:0!important}.shop-shell #checkoutPanel[hidden]{display:none!important}.shop-shell #checkoutPanel{scroll-margin:12px}.shop-shell .support-link{font-size:.9rem}.shop-shell .featured-grid .shop-tile:only-child{grid-column:1/-1}.lobby-summary p{margin:4px 0!important}.lobby-start{position:sticky;bottom:0;z-index:10;padding:8px 10px calc(8px + env(safe-area-inset-bottom));background:#211431;border:1px solid #a48bc1;border-radius:12px;box-shadow:0 -4px 24px #0007;margin-top:8px}body[data-view=lobby][data-host=yes] #app>.lobby-start,body[data-view=lobby][data-host=yes] #app>.game-controls{grid-column:1/-1}.lobby-start p{margin:0 0 4px!important}.lobby-start button{min-height:44px;margin:3px 0!important}.game-controls{margin:8px 0;border:1px solid #735392;border-radius:10px;padding:0 10px}.game-controls .game-nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:7px}.game-controls .game-nav button{width:100%;margin:0!important}.ux-track h3{margin:4px 0!important;color:#ffce55;font-size:clamp(20px,5vw,27px)}.ux-track p{margin:3px 0!important}.secondary-source{min-height:44px!important;font-size:14px!important;background:#39284f!important;border-color:#735392!important}.dj-music-step{margin:10px 0 0!important;padding:9px 0 0!important}.dj-start-step{margin:9px 0!important;padding:10px!important}.dj-step-help{margin-bottom:6px!important}.dj-turn-notice{margin:5px 0!important;padding:6px!important}.dj-turn-notice h2{font-size:clamp(16px,4vw,22px);margin:2px 0!important}.dj-turn-notice p{font-size:12px;margin:0!important}.dj-turn-kicker{display:none}.round-banner{margin:5px 0!important;padding:8px!important}.round-banner .round-kicker{display:none}.round-banner h2{margin:0!important;font-size:clamp(18px,4.6vw,24px)!important}.round-banner p{margin:2px 0!important;font-size:13px!important}body[data-view=round] footer{display:none!important}body[data-view=round] header{min-height:35px!important;margin-bottom:4px!important;padding-bottom:4px!important}body[data-view=round] header .header-logo{max-height:34px!important;width:100px!important}body[data-view=round] #presence:not([hidden]){font-size:11px;padding:4px 8px;margin-bottom:4px}body[data-view=round][data-role=player][data-game=classic] #app .card:has(.bell){padding:6px!important;margin:5px 0!important}body[data-view=round][data-role=player][data-game=classic] .bell{width:min(59vw,33dvh,230px);margin:6px auto!important}body[data-view=round][data-role=player][data-game=classic] .card:has(.bell) h2{font-size:clamp(17px,5vw,25px);margin:3px 0!important}body[data-view=round][data-role=player][data-game=classic] .card:has(.bell) p{font-size:13px;margin:3px 0!important}body[data-view=round] .game-controls{margin:3px 0}body[data-view=round] .game-controls summary{font-size:13px;padding:8px 0;min-height:38px}#connection:not([hidden]){position:sticky;top:0;z-index:30}body[data-view=round] #connection:not([hidden]){position:fixed;top:env(safe-area-inset-top);left:8px;right:8px;max-width:560px;margin:0 auto;z-index:1000}body[data-view=round] #connection button{min-height:44px}button:focus-visible,summary:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid #ffce55;outline-offset:3px}input,select,textarea{scroll-margin:70px}html{scroll-padding-bottom:90px} @media(prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;transition-duration:.01ms!important;scroll-behavior:auto!important}} @media(max-width:390px){.visitor-home .hero-tags{gap:4px}.visitor-home .hero-tags span{font-size:11px}.shop-shortcuts button{font-size:13px}} @media(max-height:520px) and (orientation:landscape){body[data-view=round][data-role=player][data-game=classic] .bell{width:min(140px,34dvh)!important}}
'''




def patch_gameplay_server(s):
    s=replace(s,'CLASSIC_RESULT_SECONDS=15\nQUIZ_RESULT_SECONDS=8','CLASSIC_RESULT_SECONDS=10\nQUIZ_RESULT_SECONDS=8\nSTATS={"gamesStarted":0,"roundsFinished":0,"tracksReplaced":0,"gamesFinished":0}\nMISSING_TRACKS={}')
    s=replace(s,'resultSeconds=QUIZ_RESULT_SECONDS if r[\'gameMode\']==\'quiz\' else CLASSIC_RESULT_SECONDS,','resultSeconds=r.get("resultSeconds",QUIZ_RESULT_SECONDS if r["gameMode"]=="quiz" else CLASSIC_RESULT_SECONDS),')
    s=replace(s,'    seconds=QUIZ_RESULT_SECONDS if r[\'gameMode\']==\'quiz\' else CLASSIC_RESULT_SECONDS\n    r[\'phase\']=\'result\';', '''    if r['gameMode']=='quiz':
        review=any(any(a.get(f) and not r['quizFeedback'].get(pid,{}).get(f) for f in ('artist','title')) for pid,a in r['quizAnswers'].items())
        seconds=12 if review else 5
    else:
        steal_possible=not r['practice'] and not r.get('tiebreak') and any(competing(r,p) and p['coins']>=STEAL_COST and p['stealsUsed']<STEAL_LIMIT[r['minutes']] and p.get('joinedRound',-1)!=r['round'] and any(q is not p and competing(r,q) and q['coins']>=STEAL_AMOUNT for q in r['players']) for p in r['players'])
        seconds=CLASSIC_RESULT_SECONDS if steal_possible else 5
    r['resultSeconds']=seconds
    if not r['practice'] and r.get('_countedRound')!=r['round']:
        STATS['roundsFinished']+=1;r['_countedRound']=r['round']
    r['phase']='result';''')
    s=replace(s,"elif r['round']+1==len(r['tracks']):r['phase']='end';r['deadline']=0", "elif r['round']+1==len(r['tracks']):r['phase']='end';r['deadline']=0;STATS['gamesFinished']+=1")
    s=replace(s,"r['tracks']=random.sample(pool,count);next_round(r)","r['tracks']=random.sample(pool,count);next_round(r);STATS['gamesStarted']+=1")
    s=replace(s,"    elif a=='open' and phase=='ready' and isdj:",'''    elif a=='replaceTrack' and phase=='ready' and isdj:
        if m.get('round')!=r['round']+1 or m.get('trackId')!=r['tracks'][r['round']]['id']:raise ValueError('Dit nummer is al gewijzigd.')
        used={x['id'] for x in r['tracks']}|set(r.get('replacedTracks',[]))
        pool=[x for x in CAT if x['genre'] in ['Basis',*r['ownedPacks']] and (x['genre'] in r['genres'] if r.get('genres') else r['genre']=='Alles' or x['genre']==r['genre'])]
        if r['trial']:pool=pool[:12]
        pool=[x for x in pool if x['id'] not in used]
        if not pool:raise ValueError('Geen ander nummer beschikbaar binnen deze muziekkeuze.')
        old=r['tracks'][r['round']];r.setdefault('replacedTracks',[]).append(old['id']);r['tracks'][r['round']]=random.choice(pool)
        STATS['tracksReplaced']+=1;MISSING_TRACKS[str(old['id'])]=MISSING_TRACKS.get(str(old['id']),0)+1
    elif a=='open' and phase=='ready' and isdj:''')
    s=replace(s,"        if pid in r['quizAnswers']:raise ValueError('Antwoord al ingeleverd.')\n",'')
    s=replace(s,"        r['quizAnswers'][pid]=dict(artist=artist,title=title)","        r['quizAnswers'][pid]=dict(artist=artist,title=title)\n        if all(i in r['quizAnswers'] for i in r['eligible'] if present(find(r,i))):await quiz_end(r)")
    s=replace(s,"r.update(phase='lobby',round=0,tracks=[],", "r.update(phase='lobby',round=0,tracks=[],replacedTracks=[],_countedRound=-1,")
    s=replace(s,"    result=dict(phase=r['phase'],round=r['round']+1,total=len(r['tracks']),djName=current['name'] if current else None,source=r['source'],paused=r['paused'])",'''    if m.get('action'):
        action=m['action']
        if action not in ('open','judge','skip','replaceTrack','pause','unpause'):raise web.HTTPBadRequest()
        if not current or m.get('round')!=r['round']+1 or m.get('phase')!=r['phase'] or m.get('dj')!=current['id'] or m.get('answerer')!=r['answerer'] or m.get('trackId')!=(r['tracks'][r['round']]['id'] if r['tracks'] else None) or m.get('paused') is not r['paused']:
            return web.json_response({'error':'De ronde is gewijzigd. Probeer opnieuw.'},status=409)
        try:await command(r,current,m)
        except (ValueError,TypeError,KeyError) as e:return web.json_response({'error':str(e)[:150]},status=400)
        started=r['phase'] not in ('lobby','end');current=find(r,dj(r)) if started else None
    result=dict(phase=r['phase'],round=r['round']+1,total=len(r['tracks']),djName=current['name'] if current else None,dj=current['id'] if current else None,source=r['source'],paused=r['paused'],gameMode=r['gameMode'],answerer=r['answerer'],answererName=find(r,r['answerer'])['name'] if r['answerer'] else None,kind=r['kind'],instruction=TYPES[r['kind']][1],trackId=r['tracks'][r['round']]['id'] if r['tracks'] and started else None)''')
    s=replace(s,"app['rooms']=ROOMS;app['active']=ACTIVE;", "app['rooms']=ROOMS;app['active']=ACTIVE;app['stats']=STATS;app['missing_tracks']=MISSING_TRACKS;app['track_labels']={str(x['id']):x['artist']+' — '+x['title'] for x in CAT};")
    return s


def patch_gameplay_app(s):
    s=replace(s,"${musicActionButtons(t,S.source)}</section>","${musicActionButtons(t,S.source)}${button('replaceTrack','Ander nummer','outline')}</section>")
    s=replace(s,"action('open','open');action('skip','skip');let form=", "action('open','open');action('skip','skip');action('replaceTrack','replaceTrack',{round:S.round,trackId:S.track?.id});let form=")
    s=replace(s,"action('open','open');action('good','judge'", "action('replaceTrack','replaceTrack',{round:S.round,trackId:S.track?.id});action('open','open');action('good','judge'")
    s=replace(s,"'Ronde overslaan','outline'", "'Niemand weet het / overslaan','outline'", n=2)
    s=replace(s,"S.submitted?`${time}<h2>✓ Antwoord ingeleverd</h2><p>Wacht tot de tijd voorbij is.</p>`:`${time}<h2>Welk nummer hoor je?</h2>","`${time}<h2>${S.submitted?'✓ Antwoord ingeleverd':'Welk nummer hoor je?'}</h2>")
    s=replace(s,"<button class=\"gold\" type=\"submit\">Antwoord inleveren</button></form><p class=\"small\">1 punt per goed veld. Na inleveren kun je niets meer wijzigen.</p>","<button class=\"gold\" type=\"submit\">${S.submitted?'Antwoord bijwerken':'Antwoord inleveren'}</button></form><p class=\"small\">Wijzigen kan tot iedereen klaar is of de tijd om is.</p>")
    s=replace(s,"&&!m.submitted&&$('quizForm')", "&&S.submitted===m.submitted&&$('quizForm')")
    s=replace(s,"if(S.paused&&$('pause')){$('gameControls').open=true;$('pause').disabled=false}","if(S.gameMode==='quiz'&&S.phase==='result'&&S.me===S.dj&&$('pause')){const pause=$('pause'),review=$('showAllReview');if(review)review.before(pause)}if(S.paused&&$('pause')){$('gameControls').open=true;$('pause').disabled=false}")
    # Compact theft instructions and direct actions in the ranking.
    a=s.index('function theftCard()');b=s.index('function quizReview()',a)
    s=s[:a]+'''function theftCard(){if(S.practice||S.tiebreak||S.gameMode!=='classic'||!me().competing||S.phase!=='result'||!S.canSteal||!S.players.some(p=>p.id!==S.me&&p.competing&&p.coins>=S.stealAmount))return '';return `<div class="theft-hint"><b>🪙 Kroegendief</b> · Betaal ${S.stealCost}, steel ${S.stealAmount}. Nog ${S.stealsRemaining}×.</div>`}
'''+s[b:]
    s=replace(s,"${p.coins} ${S.gameMode==='quiz'?'pt':'🟡'}</span></div>","${p.coins} ${S.gameMode==='quiz'?'pt':'🟡'}</span>${S.canSteal&&p.id!==S.me&&p.coins>=S.stealAmount?`<button class=\"mini outline steal-direct\" data-steal=\"${esc(p.id)}\" aria-label=\"Steel van ${esc(p.name)}\">Steel</button>`:''}</div>")
    a=s.index("if($('stealTarget'))",s.index('function result()'));b=s.index("action('rematch'",a)
    s=s[:a]+'''document.querySelectorAll('[data-steal]').forEach(b=>b.onclick=()=>{const round=S.round;b.disabled=true;if(!send('steal',{target:b.dataset.steal,round}))b.disabled=false});'''+s[b:]
    s=replace(s,"if(!left&&$('stealAction'))$('stealAction').disabled=true", "if(!left)document.querySelectorAll('[data-steal]').forEach(b=>b.disabled=true)")
    # Review only wrong nonempty answers by default; all remain accessible.
    s=replace(s,"${S.quizReview.map(x=>", "${S.quizReview.map(x=>")
    s=replace(s,"<h3>Antwoorden nakijken</h3><p class=\"small\">Pauzeer de tussenstand als je meer tijd nodig hebt.</p>","<h3>Antwoorden nakijken</h3><p class=\"small\">Pauzeer voor extra tijd.</p>")
    s=replace(s,"<article class=\"review\"><b>${esc(x.name)}</b>","<article class=\"review ${['artist','title'].some(f=>x.given[f]&&!x.feedback[f])?'needs-review':'checked-review'}\"><b>${esc(x.name)}</b>")
    s=replace(s,"</article>`).join('')}</div>`):''}","</article>`).join('')}<button id=\"showAllReview\" class=\"outline\">Alle antwoorden tonen</button>`):''}")
    s=replace(s,"document.querySelectorAll('[data-correct]').forEach(x=>x.onclick=", "bind('showAllReview',()=>{document.querySelectorAll('.checked-review').forEach(el=>el.classList.toggle('show-review'));$('showAllReview').textContent=$('showAllReview').textContent==='Alle antwoorden tonen'?'Alleen twijfelgevallen tonen':'Alle antwoorden tonen'});document.querySelectorAll('[data-correct]').forEach(x=>x.onclick=")
    # station commands use private capability + exact current phase, round and answerer.
    a=s.index('function startDjDevice(){');b=s.index('function choiceTile(',a)
    s=s[:a]+'''function startDjDevice(){
  document.body.classList.add('presentation','dj-device-view');for(const id of ['publicOffer','connection','hamburger','headerBack','openLobbyTile'])if($(id))$(id).hidden=true;
  let previous='',dead=false,busy=false,v=null,polling=false,revision=0;
  const request=extra=>fetch(base+'/api/dj-device',{method:'POST',headers:{'Content-Type':'application/json'},cache:'no-store',body:JSON.stringify({code:djDeviceCode,key:djDeviceKey,...extra})});
  const show=html=>{if(previous!==html){root.innerHTML=html;previous=html}};
  function display(){const active=['ready','play','judge'].includes(v.phase),ready=v.phase==='ready',judge=v.phase==='judge';let controls='';
    if(v.paused)controls=button('stationResume','▶ Hervat spel','gold');
    else if(ready)controls=musicActionButtons(v.track,v.source)+button('stationOpen',v.gameMode==='quiz'?'Start antwoordtijd':'Activeer de bellen','gold')+button('stationReplace','Ander nummer','outline');
    else if(judge)controls=`<h2>${esc(v.answererName)} mag antwoorden</h2><div class="split">${button('stationGood','✓ Goed','good')}${button('stationWrong','✕ Fout','danger')}</div>`;
    else if(v.phase==='play')controls='<p>Wachten op antwoord…</p>';
    if(active&&!v.paused)controls+=`<details class="game-controls"><summary>Spelmenu</summary>${button('stationSkip','Niemand weet het / overslaan','outline')}${button('stationPause','Pauzeer spel','outline')}</details>`;
    show(`<div class="card center dj-device-card"><p class="eyebrow">DJ-STATION · ${esc(djDeviceCode)}</p><h2>${v.djName?esc(v.djName)+' is de DJ':'Wachten op de spelers'}</h2>${active?`<p>Ronde ${v.round} / ${v.total} · ${esc(v.instruction)}</p><h3>${esc(v.track?.title)}</h3><p>${esc(v.track?.artist)}</p>`:v.phase==='result'?'<p>Stop de muziek. Volgende ronde komt eraan.</p>':v.phase==='end'?'<p>Spel afgelopen. Stop de muziek.</p>':'<p>De organisator start het spel.</p>'}${controls}</div>`);
    for(const [id,action,extra] of [['stationOpen','open'],['stationReplace','replaceTrack'],['stationGood','judge',{correct:true}],['stationWrong','judge',{correct:false}],['stationSkip','skip'],['stationPause','pause'],['stationResume','unpause']])bind(id,()=>operate(action,extra));
  }
  async function operate(action,extra={}){if(busy||!v)return;busy=true;revision++;root.querySelectorAll('button').forEach(b=>b.disabled=true);try{const res=await request({action,round:v.round,phase:v.phase,dj:v.dj,answerer:v.answerer,trackId:v.trackId,paused:v.paused,...extra});const next=await res.json();if(!res.ok)throw Error(next.error||'Actie niet gelukt.');v=next;previous='';display()}catch(e){feedback(e.message);previous=''}finally{busy=false;root.querySelectorAll('button').forEach(b=>b.disabled=false)}}
  async function poll(){if(dead)return;if(!busy&&!polling){polling=true;const rev=revision;try{const res=await request({});if(res.status===404){dead=true;show('<div class="card center"><h2>Koppeling niet meer actief</h2><p>Scan een nieuwe QR-code.</p><a class="btn outline" href="/">Hoofdmenu</a></div>');return}if(!res.ok)throw Error();const next=await res.json();if(!busy&&rev===revision){v=next;display();if($('status'))$('status').textContent='● DJ-station'}}catch{if(!busy&&rev===revision){v=null;show('<div class="card center"><h2>Verbinding herstellen…</h2><p>Laat dit scherm open.</p></div>')}}finally{polling=false}}if(!dead)setTimeout(poll,800)}
  poll();
}

'''+s[b:]
    # Respect preferences; play a short confirmation only on earned points, animate final once via CSS.
    s=replace(s,"function bellFeedback(old,v){if(!old||old.phase==='judge'||v.phase!=='judge')return;", "function bellFeedback(old,v){if(!old)return;if(old.phase!=='result'&&v.phase==='result'&&v.players.find(p=>p.id===v.me)?.delta>0){if(prefs.vibrate)try{navigator.vibrate?.([45,35,45])}catch{}if(prefs.sound)ringTone();return}if(old.phase==='judge'||v.phase!=='judge')return;")
    s=replace(s,"${end?'<div class=\"trophy\">🏆</div>':''}","${end?'<div class=\"trophy finale-trophy\">🏆</div>':''}")
    s=replace(s,"'Zelf Kroegbaas kopen','outline'", "'Zelf Kroegbaas kopen','gold'")
    s=replace(s,"Je ziet 15 seconden lang de uitslag en ranglijst.","Je ziet de uitslag 5 seconden, of 10 seconden als Kroegendief beschikbaar is.")
    s=replace(s,"async function shareResult(){", "const shareLogo=new Image();shareLogo.src='/assets/kroegbaas-logo-v14.webp';\nasync function shareResult(){")
    s=replace(s,"g.fillText('DE KROEGBAAS LIVE',540,100);", "if(shareLogo.complete&&shareLogo.naturalWidth){const h=105,w=Math.min(480,h*shareLogo.naturalWidth/shareLogo.naturalHeight);g.drawImage(shareLogo,540-w/2,12,w,w*shareLogo.naturalHeight/shareLogo.naturalWidth)}else g.fillText('DE KROEGBAAS LIVE',540,100);")
    return s


def patch_gameplay_css(s):
    return s+'''\n/* v1.2 gameplay */\n.theft-hint{background:#39284f;border-radius:10px;padding:10px;margin:6px 0;color:#ffe8b5}.rankrow .steal-direct{min-width:52px!important;width:auto!important;min-height:44px!important;margin:0!important;padding:5px!important}.rankrow:has(.steal-direct){gap:5px}.rankrow strong{overflow-wrap:anywhere}.checked-review:not(.show-review){display:none}.review.needs-review{border-left:3px solid #ffce55;padding-left:8px}.dj-device-card .game-controls{margin-top:12px}.finale-trophy{animation:finale-pop .65s ease-out}@keyframes finale-pop{0%{transform:scale(.6);opacity:.2}65%{transform:scale(1.13)}100%{transform:scale(1);opacity:1}}@media(prefers-reduced-motion:reduce){.finale-trophy{animation:none}}\n'''


def patch_gameplay_admin(s):
    return replace(s,"            return web.json_response(out)","            out['runtimeStats']=req.app.get('stats',{});out['replacedTracks']=[{'id':k,'count':v,'label':req.app.get('track_labels',{}).get(k,k)} for k,v in sorted(req.app.get('missing_tracks',{}).items(),key=lambda x:-x[1])[:20]]\n            return web.json_response(out)")


def patch_gameplay_adminjs(s):
    s=replace(s,"['Cadeaus geactiveerd',used+' / '+v.gifts.length]", "['Cadeaus geactiveerd',used+' / '+v.gifts.length],['Spellen gestart (sessie)',v.runtimeStats?.gamesStarted??0],['Rondes afgerond (sessie)',v.runtimeStats?.roundsFinished??0],['Spellen voltooid (sessie)',v.runtimeStats?.gamesFinished??0],['Nummers vervangen (sessie)',v.runtimeStats?.tracksReplaced??0]")
    s=replace(s,"msg('refreshMsg','Overzicht bijgewerkt.')", "rows('replacedRows',(v.replacedTracks||[]).map(t=>`<article><b>${esc(t.label||t.id)}</b><span>${t.count}× vervangen</span></article>`));msg('refreshMsg','Overzicht bijgewerkt.')")
    s=replace(s,"rows('salesRows',v.sales.map(s=>", "const totals=new Map();for(const sale of paid){const key=sale.pack||'Onbekend';const item=totals.get(key)||{count:0,net:0};item.count++;item.net+=sale.amount-sale.refunded;totals.set(key,item)}rows('salesPackRows',[...totals].map(([key,item])=>`<article><b>${esc(key)} · ${item.count}×</b><strong>${money(item.net)}</strong></article>`));rows('salesRows',v.sales.map(s=>")
    return s


def patch_gameplay_adminhtml(s):
    s=replace(s,'<div id="salesRows" class="admin-list"></div>','<h3>Betaalde verkopen per pakket</h3><div id="salesPackRows" class="admin-list"></div><h3>Orders</h3><div id="salesRows" class="admin-list"></div>')
    return replace(s,'<div id="metrics" class="admin-metrics"></div>','<div id="metrics" class="admin-metrics"></div><p class="small">Speltellers sinds de laatste serverstart. Geen historische bezoekerstatistieken.</p><details><summary>Meest vervangen nummers</summary><div id="replacedRows" class="admin-list"></div></details>')


# v1.3: additive, no changes to payment or licensing authorization.
COMMERCIAL_METRICS = r'''
# Anonymous, aggregate daily operational counters. No email, IP, cookie or player ID.
from collections import Counter
from datetime import datetime, timezone
_METRIC_PENDING=Counter()
_METRIC_LOCK=threading.Lock()
_METRIC_FLUSH_LOCK=threading.Lock()
METRIC_NAMES=frozenset(('pageOpens','trialLobbies','paidLobbies','gamesStarted','gamesFinished','roundsFinished','tracksReplaced','checkoutResponses','serverErrors','rating1','rating2','rating3','rating4','rating5','classicStarted','quizStarted','practiceStarted'))
def metric(name,amount=1):
    if name not in METRIC_NAMES or type(amount) is not int or amount<1:return
    day=datetime.now(timezone.utc).date().isoformat()
    with _METRIC_LOCK:_METRIC_PENDING[day,name]+=amount

def flush_metrics():
    if not PATH:return False
    with _METRIC_FLUSH_LOCK:
        with _METRIC_LOCK:batch=dict(_METRIC_PENDING)
        if not batch:return True
        try:
            with tx() as c:
                for (day,name),n in batch.items():
                    c.execute('INSERT INTO daily_metrics(mode,day,event,total) VALUES(?,?,?,?) ON CONFLICT(mode,day,event) DO UPDATE SET total=daily_metrics.total+excluded.total',(MODE,day,name,n))
        except Exception:return False
        with _METRIC_LOCK:
            for k,n in batch.items():
                _METRIC_PENDING[k]-=n
                if not _METRIC_PENDING[k]:del _METRIC_PENDING[k]
        return True

def metrics_overview():
    from datetime import timedelta
    start=(datetime.now(timezone.utc).date()-timedelta(days=29)).isoformat()
    with tx() as c:
        return [dict(r) for r in c.execute('SELECT day,event,total FROM daily_metrics WHERE mode=? AND day>=? ORDER BY day,event',(MODE,start))]
'''

def patch_commercial_registry(s):
    return replace(s,"        c.execute('CREATE INDEX IF NOT EXISTS order_owner", "        c.execute('CREATE TABLE IF NOT EXISTS daily_metrics (mode TEXT, day TEXT, event TEXT, total BIGINT NOT NULL, PRIMARY KEY(mode,day,event))')\n        c.execute('CREATE INDEX IF NOT EXISTS order_owner")+COMMERCIAL_METRICS

def patch_commercial_sql(s):
    return replace(s,'COMMIT;','''CREATE TABLE IF NOT EXISTS kroegbaas_private.daily_metrics (mode TEXT, day TEXT, event TEXT, total BIGINT NOT NULL, PRIMARY KEY(mode,day,event));
ALTER TABLE kroegbaas_private.daily_metrics ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE kroegbaas_private.daily_metrics FROM PUBLIC, anon, authenticated, service_role;
COMMIT;''')

def patch_commercial_server(s):
    for key in ('gamesStarted','gamesFinished','roundsFinished','tracksReplaced'):
        s=replace(s,f"STATS['{key}']+=1",f"STATS['{key}']+=1;registry.metric('{key}')")
    s=replace(s,"STATS['gamesStarted']+=1;registry.metric('gamesStarted')","STATS['gamesStarted']+=1;registry.metric('gamesStarted');registry.metric('quizStarted' if r['gameMode']=='quiz' else 'classicStarted')")
    s=replace(s,"r['practice']=True;r['tracks']", "r['practice']=True;registry.metric('practiceStarted');r['tracks']")
    s=replace(s,"p=add(r,m.get('name'));r['host']=p['id'];ROOMS[code]=r", "p=add(r,m.get('name'));r['host']=p['id'];ROOMS[code]=r;registry.metric('trialLobbies' if r['trial'] else 'paidLobbies')")
    s=replace(s,"    if a=='takeover' and pid!=r['host'] and online(p):", """    if a=='rateGame':
        rating=m.get('rating')
        if phase!='end' or type(rating) is not int or not 1<=rating<=5:raise ValueError('Beoordelen kan na het spel.')
        if not p.get('ratedGame'):
            p['ratedGame']=True;registry.metric('rating'+str(rating));await persist_room(r)
        await send(p['ws'],view(r,p));return
    if a=='takeover' and pid!=r['host'] and online(p):""")
    s=replace(s,"    result['tiebreak']=", "    result['ratedGame']=bool(p.get('ratedGame'));result['tiebreak']=")
    s=replace(s,"djTurns=0,joinedRound=-1)","djTurns=0,joinedRound=-1,ratedGame=False)")
    s=replace(s,"            mailauth.sweep()", "            await asyncio.to_thread(registry.flush_metrics)\n            mailauth.sweep()")
    s=replace(s,"task=asyncio.create_task(sweep());yield;task.cancel()","task=asyncio.create_task(sweep());yield;task.cancel();await asyncio.gather(task,return_exceptions=True);await asyncio.to_thread(registry.flush_metrics)")
    s=replace(s,"async def index(req):return web.FileResponse(ROOT/'web/index.html',headers={'Cache-Control':'no-store'})","""async def index(req):
    if req.method=='GET':registry.metric('pageOpens')
    return web.FileResponse(ROOT/'web/index.html',headers={'Cache-Control':'no-store'})""")
    s=replace(s,"    response=await handler(req)\n    if req.path.startswith('/api/')", """    try:response=await handler(req)
    except web.HTTPException as e:
        if e.status>=500:registry.metric('serverErrors')
        raise
    except Exception:
        registry.metric('serverErrors');raise
    if response.status>=500:registry.metric('serverErrors')
    if req.path.startswith('/api/')""")
    return s

def patch_commercial_payments(s):
    return replace(s,"            return web.json_response(dict(checkout=checkout,pending=", "            registry.metric('checkoutResponses')\n            return web.json_response(dict(checkout=checkout,pending=")

def patch_commercial_admin(s):
    return replace(s,"        if action=='catalog':", """        if action=='metrics':
            import asyncio
            saved=await asyncio.to_thread(registry.flush_metrics)
            daily=await asyncio.to_thread(registry.metrics_overview)
            return web.json_response({'daily':daily,'saved':saved,'days':30})
        if action=='catalog':""")

def patch_commercial_adminhtml(s):
    return replace(s,'id="metrics"', 'id="metrics"') .replace('</main>', '''<section class="card" id="commercialMetrics" hidden><h2>Gebruik · laatste 30 dagen (UTC)</h2><p class="small">Anonieme tellingen vanaf v1.3. Pagina-openingen zijn geen unieke bezoekers. Herlaad om nieuwe cijfers op te halen.</p><div id="dailyMetrics" class="metrics"></div><p id="dailyMsg" role="status" class="small"></p><details><summary>Dagoverzicht</summary><div id="dailyRows" class="admin-rows"></div></details><p class="small">Verkoopstatus en omzet staan bij Verkopen; de cijfers zijn geen persoonsgebonden conversiefunnel.</p></section></main>''')

def patch_commercial_adminjs(s):
    s=replace(s,"msg('refreshMsg','Overzicht bijgewerkt.')}","msg('refreshMsg','Overzicht bijgewerkt.');await refreshDaily()}")
    s=replace(s,"msg('salesMsg',`${paid.length} betaalde orders", "const failed=v.sales.filter(s=>['failed','canceled','expired'].includes(s.status)).length,open=v.sales.filter(s=>['open','pending','authorized'].includes(s.status)).length;msg('salesMsg',`${paid.length} betaald · ${failed} mislukt/geannuleerd/verlopen · ${open} nog open. ${paid.length} betaalde orders")
    return s+r'''
async function refreshDaily(){
  $('commercialMetrics').hidden=false;
  try{const v=await api('metrics'),t={},days={};for(const x of v.daily){t[x.event]=(t[x.event]||0)+Number(x.total);(days[x.day]??={})[x.event]=Number(x.total)}
  const ratings=[1,2,3,4,5].map(i=>t['rating'+i]||0),count=ratings.reduce((a,b)=>a+b,0),avg=count?ratings.reduce((a,b,i)=>a+(i+1)*b,0)/count:0;
  $('dailyMetrics').innerHTML=[['Pagina-openingen',t.pageOpens||0],['Proeflobby’s',t.trialLobbies||0],['Betaalde lobby’s',t.paidLobbies||0],['Betaallinks verstrekt',t.checkoutResponses||0],['Spellen gestart',t.gamesStarted||0],['Spellen voltooid',t.gamesFinished||0],['Klassiek gestart',t.classicStarted||0],['Quiz gestart',t.quizStarted||0],['Oefenrondes',t.practiceStarted||0],['Rondes afgerond',t.roundsFinished||0],['Nummers vervangen',t.tracksReplaced||0],['HTTP/serverfouten',t.serverErrors||0],['Spelbeoordeling',count?avg.toFixed(1)+' / 5 ('+count+')':'Nog geen beoordelingen']].map(([k,n])=>`<div><small>${esc(k)}</small><strong>${esc(n)}</strong></div>`).join('');
  rows('dailyRows',Object.entries(days).reverse().map(([day,x])=>`<article><b>${esc(day)}</b><small>${x.pageOpens||0} openingen · ${x.gamesStarted||0} gestart · ${x.gamesFinished||0} voltooid · ${x.checkoutResponses||0} betaallinks</small></article>`));
  $('dailyMsg').textContent=v.saved?'Permanente dagtotalen uit het register.':'Opslag tijdelijk niet beschikbaar; recente tellingen kunnen ontbreken.';
  }catch(e){$('dailyMsg').textContent='Statistieken tijdelijk niet beschikbaar.'}
}
'''

def patch_commercial_index(s):
    return replace(s,'<title>Kroegbaas Live • De Tapkar</title>','''<title>De Kroegbaas – muziekspel voor vrienden | De Tapkar</title><meta name="description" content="Herken de hits, sla de bel en word de Kroegbaas. Speel met vrienden op je telefoon. Probeer gratis of koop het spel eenmalig vanaf €9,95."><link rel="canonical" href="https://kroegbaas.de-tapkar.nl/"><meta property="og:type" content="website"><meta property="og:title" content="Wie wordt de Kroegbaas?"><meta property="og:description" content="Herken de hits en versla je vrienden. Eenmalig kopen, vrienden spelen gratis mee."><meta property="og:url" content="https://kroegbaas.de-tapkar.nl/"><meta property="og:image" content="https://kroegbaas.de-tapkar.nl/assets/kroegbaas-logo-v14.webp">''')

def patch_commercial_app(s):
    # Install help is deliberately confined to preferences, plus an optional link after activation.
    s=replace(s,"<p id=\"preferencesMessage\"", "${installMarkup()}<p id=\"preferencesMessage\"")
    s=replace(s,"bind('fullScreen',fullScreen);bind('back',backView)}", "bind('fullScreen',fullScreen);bindInstall();bind('back',backView)}")
    s=replace(s,"${button('seePurchases','Mijn aankopen','outline')}","${button('seePurchases','Mijn aankopen','outline')}${installMarkup()}")
    s=replace(s,"function activationPage(){let a=activation;", "function activationPage(){let a=activation;")
    # Render rating after game actions, never interrupt play or put up a popup.
    s=replace(s,"(end?button('homeend',S.host?'Spel afsluiten':'Terug naar start','gold'):'');document.querySelectorAll", "(end?button('homeend',S.host?'Spel afsluiten':'Terug naar start','outline')+ratingMarkup():'');bindRating();document.querySelectorAll")
    s=replace(s,"if(confirm('Open de muziekwinkel?')){buyAfterLeaving=send('leave')}","buyAfterLeaving=send('leave')")
    # Practice already exists as a real multiplayer round: context-sensitive instruction, no extra modal.
    s=replace(s,"function roundHeader(){return `", "function roundHeader(){return `${S.practice?practiceHint():''}")
    # Install handler uses delegated click because activation can render asynchronously.
    return r''''use strict';
let kbInstallPrompt=null;
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();kbInstallPrompt=e});
window.addEventListener('appinstalled',()=>{kbInstallPrompt=null;document.querySelectorAll('.install-help').forEach(e=>e.remove())});
function installMarkup(){if(window.matchMedia('(display-mode: standalone)').matches||navigator.standalone)return '';return `<details class="install-help"><summary>Op je startscherm zetten</summary><button id="kbInstall" class="outline" type="button">Kroegbaas installeren</button><p id="kbInstallHelp" class="small" hidden></p></details>`}
function bindInstall(){} // delegated below, also covers post-purchase screens
function ratingMarkup(){return S.ratedGame?'<p class="small center">Bedankt voor je beoordeling!</p>':`<details class="card rating-card"><summary>Hoe leuk was het spel? (optioneel)</summary><div class="rating-buttons" role="group" aria-label="Beoordeel het spel van 1 tot 5">${[1,2,3,4,5].map(i=>`<button class="outline" data-rating="${i}" aria-label="${i} van 5 sterren">${i} ★</button>`).join('')}</div></details>`}
function bindRating(){document.querySelectorAll('[data-rating]').forEach(b=>b.onclick=()=>{if(send('rateGame',{rating:Number(b.dataset.rating)}))document.querySelectorAll('[data-rating]').forEach(x=>x.disabled=true)})}
function practiceHint(){const dj=S.me===S.dj;const text=S.phase==='ready'?(dj?'Start de muziek, activeer daarna de bellen.':'Wacht tot de bel actief wordt.'):S.phase==='play'?(dj?'Wacht tot iemand belt.':'Weet je het antwoord? Sla op de bel.'):S.phase==='judge'?(dj?'Beoordeel het hardop gegeven antwoord.':S.answerer===S.me?'Roep je antwoord hardop.':'Wacht op de beoordeling.'): 'Oefenronde klaar. Je gaat terug naar de lobby.';return `<p class="practice-hint" role="status">${text}</p>`}
document.addEventListener('click',async e=>{if(e.target.id!=='kbInstall')return;const p=document.getElementById('kbInstallHelp');if(!p)return;if(kbInstallPrompt){const prompt=kbInstallPrompt;kbInstallPrompt=null;try{await prompt.prompt();const choice=await prompt.userChoice;p.textContent=choice.outcome==='accepted'?'Installatie aangevraagd.':'Je kunt later alsnog installeren.'}catch{p.textContent='Open het browsermenu en kies Installeren of Toevoegen aan startscherm.'}}else{p.textContent=/iPhone|iPad|iPod/.test(navigator.userAgent)||navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1?'Open Kroegbaas in Safari. Tik op Delen en kies Zet op beginscherm.':'Open het browsermenu (⋮) en kies App installeren of Toevoegen aan startscherm.'}p.hidden=false;p.scrollIntoView({block:'nearest'})});
'''+replace(s,"'use strict';",'')

def patch_commercial_css(s):
    return s+'''
.install-help{margin-top:.7rem;text-align:left}.install-help button{margin-top:.6rem}.rating-card{margin-top:.8rem}.rating-buttons{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.3rem;margin-top:.7rem}.rating-buttons button{padding:.5rem .15rem;min-height:44px;font-size:.9rem}.practice-hint{margin:.25rem 0;padding:.4rem .6rem;border-left:3px solid #ffce55;font-size:.85rem}.admin-page #dailyMetrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:.65rem}.admin-page #dailyMetrics>div{padding:.7rem;border:1px solid #ffffff25;border-radius:.65rem}.admin-page #dailyMetrics strong{display:block;font-size:1.2rem}@media(prefers-reduced-motion:reduce){.finale-trophy{animation:none!important}}
'''

def patch_commercial_info(s):
    return replace(s,'<h3>Jouw rechten</h3>','<p>Voor het verbeteren van Kroegbaas bewaren we anonieme dagtotalen van pagina-openingen, spelacties, verstrekte betaallinks, serverfouten en vrijwillige spelbeoordelingen. Deze statistieken bevatten geen namen, e-mailadressen, IP-adressen, browseridentificaties of individuele spelgeschiedenis. Er worden hiervoor geen trackingcookies geplaatst.</p><h3>Jouw rechten</h3>')


import re
from pathlib import Path

def patch_design_app(s):
    s=replace(s,"new URLSearchParams(location.search).has('join')?'join':'home'", "new URLSearchParams(location.search).has('join')?'join':new URLSearchParams(location.search).has('account')?'account':new URLSearchParams(location.search).has('rules')?'rules':new URLSearchParams(location.search).has('preferences')?'preferences':'home'")
    s=replace(s, '<p class="small center"><a href="/hulp.html">Veelgestelde vragen</a> · <button class="text-button inline-link" id="homeGift">Cadeaucode activeren</button></p>', '<div class="utility-actions"><a class="btn outline" href="/hulp.html">Veelgestelde vragen</a><button class="outline" id="homeGift" type="button">Cadeaucode activeren</button></div>')
    s=replace(s,"'Al gekocht? Inloggen','text-button'", "'Al gekocht? Inloggen','outline'", 2)
    s=replace(s,"'Cadeaucode activeren','text-button'", "'Cadeaucode activeren','outline'")
    s=replace(s, "${buyerAuth?'Jouw aankopen worden automatisch gecontroleerd.':'Al gekocht? <button id=\"openAccount\" class=\"outline\">Mijn aankopen herstellen</button>'}", "")
    # The shop already has a prominent account shortcut to its dedicated page.
    s=replace(s,"$('accountContent').innerHTML=emailPanel(conf);bindEmail();if(accountRequested){accountRequested=false;openShopAccount()}","$('accountContent').innerHTML='';accountRequested=false;")
    s=replace(s,"forgetAuth();accountRequested=true;$('accountContent').innerHTML=emailPanel(conf);bindEmail();accountRequested=false;", "forgetAuth();accountRequested=false;$('accountShortcut').textContent='Al gekocht? Inloggen';")
    # Keep one heading for DJ handoff in ready phase, not two identical headings.
    s=replace(s,"let body=dj?`<h2>JIJ BENT DE DJ</h2>${track()}","let body=dj?`${S.phase==='ready'&&!S.paused?'':'<h2>Jij bent de DJ</h2>'}${track()}")
    s=replace(s,"<p class=\"eyebrow\">Muziek voor iedereen</p><h2>${S.djMode==='fixed'?'JIJ BENT DE VASTE DJ!':'JIJ BENT DJ!'}</h2>${track()}","${S.phase==='ready'&&!S.paused?'':`<h2>${S.djMode==='fixed'?'Jij bent de vaste DJ':'Jij bent de DJ'}</h2>`}${track()}")
    # One header menu in game; reuse the existing game controls and all action bindings.
    s=replace(s,"$('hamburger').hidden=visible", "$('hamburger').hidden=false")
    s=replace(s,"if(S.paused&&$('pause')){$('gameControls').open=true;$('pause').disabled=false}","if(S.paused&&$('pause')){const pause=$('pause');$('gameControls').before(pause);pause.disabled=false}syncGameMenu()")
    # semicolon before the following bind
    s=s.replace('syncGameMenu()bind(', 'syncGameMenu();bind(')
    s=replace(s,"function closeNav(){", """function syncGameMenu(){const b=$('hamburger'),g=$('gameControls');if(!b)return;b.setAttribute('aria-controls',gameVisible()?'gameControls':'hamburgerNav');b.setAttribute('aria-expanded',String(!!(gameVisible()&&g?.open)));b.setAttribute('aria-label',gameVisible()?'Spelmenu':'Menu')}
function toggleGameMenu(force){const g=$('gameControls');if(!g)return;g.open=force===undefined?!g.open:force;syncGameMenu()}
function closeNav(){""")
    s=replace(s,"if($('hamburger')){$('hamburger').onclick=()=>{if(!$('hamburgerNav').hidden)","if($('hamburger')){$('hamburger').onclick=()=>{if(gameVisible()){toggleGameMenu();return}if(!$('hamburgerNav').hidden)")
    s=replace(s,"if(e.key==='Escape'&&!$('hamburgerNav').hidden)dismissNav()", "if(e.key==='Escape'){if(gameVisible())toggleGameMenu(false);else if(!$('hamburgerNav').hidden)dismissNav()}")
    s=replace(s,"if(!$('hamburgerNav').hidden&&!$('hamburgerNav').contains(e.target)","if(gameVisible()){if(e.target.closest('#gameControls button')||!$('gameControls')?.contains(e.target)&&!$('hamburger').contains(e.target))toggleGameMenu(false);return}if(!$('hamburgerNav').hidden&&!$('hamburgerNav').contains(e.target)")
    # Reset accessible header on regular pages; normal menu still uses history.
    s=replace(s,"if(!visible){let out=", "if(!visible){syncGameMenu();let out=")
    # Avoid repeating the exit action on the final screen, where a direct exit button exists.
    # Keep menu usable at game end with a non-destructive return to main menu.
    # The specialist screens get their own small menu, not customer account links.
    s=replace(s,"function startDjDevice(){", """function setupDisplayMenu(){document.body.classList.add('display-menu');const b=$('hamburger'),n=$('hamburgerNav');b.hidden=false;n.innerHTML='<div id="stationMenuActions"></div><button id="displayFullscreen" type="button">Volledig scherm aan / uit</button><a href="/">Hoofdmenu</a>';bind('displayFullscreen',fullScreen)}
function startDjDevice(){""")
    s=replace(s,"let previous='',dead=false,busy=false,v=null,polling=false,revision=0;", "setupDisplayMenu();let previous='',dead=false,busy=false,v=null,polling=false,revision=0;")
    s=replace(s,"const show=html=>{if(previous!==html){root.innerHTML=html;previous=html}};", "const show=html=>{if(previous!==html){root.innerHTML=html;previous=html;const actions=$('stationMenuActions'),next=$('stationActions');actions.replaceChildren(...(next?Array.from(next.children):[]));next?.remove()}};")
    s=replace(s,'<details class="game-controls"><summary>Spelmenu</summary>${button(\'stationSkip\'','<div id="stationActions" hidden>${button(\'stationSkip\'')
    s=replace(s,"${button('stationPause','Pauzeer spel','outline')}</details>","${button('stationPause','Pauzeer spel','outline')}</div>")
    s=replace(s,"busy=true;revision++;root.querySelectorAll('button').forEach(b=>b.disabled=true)","busy=true;revision++;document.querySelectorAll('#app button,#stationMenuActions button').forEach(b=>b.disabled=true)")
    s=replace(s,"busy=false;root.querySelectorAll('button').forEach(b=>b.disabled=false)","busy=false;document.querySelectorAll('#app button,#stationMenuActions button').forEach(b=>b.disabled=false)")
    s=replace(s,"$('status').textContent='Presentatie';async function showScreen()", "$('status').textContent='Presentatie';setupDisplayMenu();async function showScreen()")
    return s

MENU_ICON='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg>'
BACK_ICON='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg>'

def patch_design_index(s):
    s=replace(s,'aria-controls="hamburgerNav">☰</button>', 'aria-controls="hamburgerNav">'+MENU_ICON+'</button>')
    s=replace(s,'aria-label="Vorige scherm" hidden>‹</button>', 'aria-label="Vorige scherm" hidden>'+BACK_ICON+'</button>')
    return s

def patch_design_public(s):
    links=[('/','Hoofdmenu'),('/?account=1','Mijn aankopen / inloggen'),('/?shop=1','Muziekwinkel'),('/?rules=1','Spelregels'),('/?preferences=1','Instellingen'),('/hulp.html','Hulp &amp; veelgestelde vragen')]
    menu='<details class="public-menu"><summary class="hamburger outline" aria-label="Menu">'+MENU_ICON+'</summary><nav class="hamburger-nav" aria-label="Hoofdmenu">'+''.join(f'<a href="{url}">{label}</a>' for url,label in links)+'</nav></details>'
    s=replace(s,'</header>',menu+'</header>')
    # The public information page already has the logo in the shared header.
    if '<nav class="info-nav"' in s:
        s=re.sub(r'<h1 class="logo-heading"><img[^>]+></h1>', '<h1 class="public-info-title">Over Kroegbaas</h1>',s,count=1)
    return s

def patch_design_admin(s):
    menu='<details class="public-menu"><summary class="hamburger outline" aria-label="Menu">'+MENU_ICON+'</summary><nav class="hamburger-nav" aria-label="Beheernavigatie"><a href="/">Hoofdmenu</a><a href="/hulp.html">Hulpcentrum</a></nav></details>'
    return replace(s,'</header>',menu+'</header>')

DESIGN_CSS=r'''
/* v1.4 – shared visual system. Existing game geometry and behaviour remain intact. */
:root{--bg:#100b1b;--card:#21172f;--muted:#c7bdd8;--gold:#ffce55;--line:#59456e;--surface:#2a203b;--ink:#f8f3ff;--radius:16px;--gap:14px;--content:1000px}
body{color:var(--ink);background:radial-gradient(ellipse at 10% 0%,#3a1c50 0,transparent 42%),radial-gradient(ellipse at 100% 65%,#102d48 0,transparent 52%),#100b1b;background-attachment:fixed;line-height:1.45}
main{padding-top:max(12px,env(safe-area-inset-top));padding-bottom:max(18px,env(safe-area-inset-bottom))}
#app>.card,.public-page>.card{margin-bottom:var(--gap)}
.card{background:linear-gradient(145deg,#2c203d,#21172f);border:1px solid var(--line);border-radius:var(--radius);box-shadow:0 6px 20px #08051245;padding:clamp(16px,2.4vw,25px)}
h1,h2,h3{color:var(--ink);letter-spacing:-.025em;line-height:1.18}h2{font-size:clamp(22px,3.8vw,30px);margin-bottom:12px}h3{font-size:clamp(17px,2.5vw,21px)}p{color:#e4dcee;line-height:1.5}.small,small{color:var(--muted);font-size:.83rem}.eyebrow{letter-spacing:.13em;color:#e5c46e;font-size:11px;margin-bottom:7px}
/* Controls look like controls, including old text-button variants. */
button,a.btn,.public-back,.utility-actions a{font-family:inherit;text-decoration:none!important;letter-spacing:0;border-radius:12px;min-height:46px;font-size:15px;font-weight:750;line-height:1.25;box-shadow:none;transition:background .15s,border-color .15s,filter .15s;white-space:normal;overflow-wrap:anywhere}
button,a.btn{background:linear-gradient(145deg,#7146ab,#56327f);border:1px solid #9770ca;padding:12px 14px;color:#fff}
button.gold,a.btn.gold{background:linear-gradient(145deg,#ffe28a,#f6ba42)!important;border:1px solid #ffe4a0!important;color:#24172a!important;box-shadow:0 3px 0 #9c6924!important}
button.outline,a.btn.outline,button.text-button,button.inline-link,.public-back{background:#30243f!important;border:1px solid #78648e!important;color:#f5edff!important;box-shadow:none!important;text-decoration:none!important;font-weight:700!important}
button.good,a.btn.good,.trial-button{background:#24684d!important;border:1px solid #70b993!important;color:#fff!important;box-shadow:none!important}button.danger{background:#843448!important;border:1px solid #d27d90!important;color:#fff!important}
button.text-button,button.inline-link{display:block!important;width:100%!important;padding:12px 14px!important;margin:7px 0!important;min-height:46px!important}
button:disabled,a.btn[aria-disabled=true]{opacity:.48;filter:saturate(.6);cursor:not-allowed;box-shadow:none!important}
@media(hover:hover){button:not(:disabled):hover,a.btn:hover,.public-back:hover{filter:brightness(1.13)}}
button:focus-visible,a:focus-visible,summary:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:2px solid #ffce55;outline-offset:3px}
button.mini,.player .mini{min-height:38px;padding:7px 10px;border-radius:9px;font-size:13px;width:auto}
button.bell{border-radius:50%;padding:0;box-shadow:0 0 15px #42ddff,0 0 32px #a249ef88,inset 0 0 25px #bb54fd88!important}
button.bell:disabled{opacity:.55}
button.steal-direct{font-size:12px}
/* Same navigation bar on all customer screens. */
main>header,main.public-page>header{position:relative;display:flex;align-items:center;justify-content:flex-start;gap:10px;min-height:56px;padding:0 0 10px;margin:0 0 14px;border-bottom:1px solid #ffffff20}
main>header .home-logo-link,main.public-page>header .home-logo-link,main:has(.brand-hero)>header .home-logo-link{display:inline-flex!important;align-items:center;flex:0 1 auto;min-width:0;margin:0!important;filter:none}
main>header .header-logo,main.public-page>header .header-logo{display:block!important;visibility:visible!important;width:clamp(104px,27vw,140px)!important;height:auto!important;max-height:48px!important;object-position:left center}
main>header .status{margin-left:auto;font-size:11px;letter-spacing:0;white-space:normal;text-align:right;line-height:1.2}
body[data-view=home] main>header .home-logo-link{display:none!important}body[data-view=home] main>header{min-height:50px;padding-bottom:8px}body[data-view=home] main>header .status{margin-left:0;margin-right:auto}
main>header .hamburger,main>header .header-back{display:inline-flex;align-items:center;justify-content:center;flex:0 0 44px;width:44px!important;height:44px!important;min-height:44px!important;margin:0!important;padding:0!important;border-radius:11px;line-height:1;box-shadow:none!important;background:#30243f!important;color:#f8f3ff!important;border:1px solid #78648e!important}
main>header .header-back{flex-basis:40px;width:40px!important}main>header .hamburger[aria-expanded=true]{border-color:var(--gold)!important;color:var(--gold)!important}
.hamburger-nav,#gameControls[open]{position:absolute;z-index:60;top:66px;right:clamp(12px,3vw,34px);width:min(310px,calc(100% - 24px));max-height:calc(100dvh - 82px);overflow:auto;padding:8px;background:#231a33;border:1px solid #806a99;border-radius:14px;box-shadow:0 14px 40px #0009}
.hamburger-nav button,.hamburger-nav a{min-height:44px;display:flex;align-items:center;justify-content:flex-start;background:transparent;border:0;border-radius:8px;padding:11px 12px;margin:0;text-align:left;box-shadow:none;text-decoration:none!important;color:#f5edff;font-size:14px;font-weight:650;line-height:1.35}
.hamburger-nav button:hover,.hamburger-nav a:hover,.hamburger-nav button:focus-visible,.hamburger-nav a:focus-visible{background:#443253;color:#fff}
.public-menu{position:relative;flex:0 0 auto;margin-left:auto;max-width:100%}.public-menu>summary{list-style:none;cursor:pointer}.public-menu>summary::-webkit-details-marker{display:none}.public-menu[open]>summary{border-color:var(--gold)!important}.public-menu .hamburger-nav{top:52px;right:0;width:min(310px,calc(100vw - 32px));margin:0}.public-menu:not([open]) .hamburger-nav{display:none}
body[data-view=round] main>header{min-height:48px!important;margin-bottom:5px!important;padding-bottom:4px!important}body[data-view=round] main>header .header-logo{max-height:34px!important;width:94px!important}body[data-view=round] #gameControls[open]{top:57px}
#gameControls>summary{display:none!important}#gameControls:not([open]){display:none!important}#gameControls[open]{margin:0;padding:10px}#gameControls .game-nav{display:flex;flex-direction:column;margin:0;gap:6px}#gameControls .game-nav button{min-height:44px;text-align:left;padding:10px 12px;margin:0!important}
.presentation #hamburger,.presentation #headerBack,.presentation #hamburgerNav{display:none!important}
/* Homes: one logo, one prominent action, no extra chrome. */
.owner-home,.visitor-home{max-width:560px;display:grid;gap:14px;margin:0 auto}.owner-home .brand-hero,.visitor-home .brand-hero{min-height:0;border-radius:18px;border:1px solid #80649a;box-shadow:0 8px 26px #0005;padding:16px 14px!important;background:linear-gradient(0deg,#170e29f0,#20132d78 70%,#1d103766),url('assets/pub.webp') center/cover}
.owner-home .brand-hero img{max-height:clamp(115px,23dvh,185px)}.visitor-home .brand-hero img{max-height:clamp(100px,19dvh,145px)}.brand-hero .logo-heading{margin:0 auto 6px}.visitor-home .brand-hero h2{font-size:clamp(23px,5vw,30px);line-height:1.15}.visitor-home .brand-hero p{font-size:14px;margin:5px 0 9px}.hero-tags{gap:6px;margin:8px 0 0}.hero-tags span{background:#251b37;border:1px solid #685478;border-radius:20px;padding:5px 9px;color:#eee6fa;font-size:11px}
.owner-home .home-actions,.visitor-home .home-actions{margin:0;padding:16px!important;display:grid;gap:10px}.home-actions button{margin:0!important;min-height:49px}.home-actions h2{margin:0 0 2px;text-align:center}.home-actions p{margin:2px 0 0}.quick-explain{margin:0}.quick-explain h2{font-size:21px}.ux-steps>div{background:#30243f;border:1px solid #ffffff15;padding:12px;border-radius:11px}.utility-actions,.shop-shortcuts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin:12px 0 0}.utility-actions>a,.utility-actions>button,.shop-shortcuts button{display:flex!important;align-items:center;justify-content:center;margin:0!important;font-size:13px;min-width:0;min-height:48px;padding:9px!important}
/* Shop, checkout and account: distinct groups and no repeated collapsed account block. */
.shop-shell,.rules-shell{width:100%;margin-inline:auto}.shop-shell h2,.account-shell h2,.activation-shell h2{margin-bottom:14px}.shop-shortcuts{margin:0 0 20px}.shop-shell #accountContent:empty{display:none}.shop-heading{margin:22px 0 11px;color:#f3e8ff;font-size:19px}.shop-grid,.featured-grid{gap:12px}.shop-tile{background:#21182f;border-color:#66517d;border-radius:14px;box-shadow:0 4px 12px #0003;overflow:hidden}.shop-tile.ultimate{border-color:#d6ad61}.shop-tile.selected-pack{outline:2px solid var(--gold);outline-offset:1px}.pack-art{border-radius:0;box-shadow:none}.pack-details{padding:10px 12px!important}.pack-details h3{font-size:16px;margin-bottom:5px}.pack-details p{font-size:12px}.pack-price{font-size:19px;color:var(--gold)}.shop-tile button{min-height:44px;font-size:13px}.checkout-summary,.shop-pending,.returning-player{border-radius:13px;background:#251c36;border:1px solid #725c89;padding:15px}.checkout-summary{margin:16px 0}.order-total{border-top:1px solid #89739f;padding-top:12px}.account-shell #accountPanel>summary{display:none}.account-shell #accountPanel{border:0;padding:0;margin:0}.account-shell,.activation-shell{max-width:620px;width:100%}.library-row{padding:12px 8px;border-color:#ffffff20}.gift-shell textarea{min-height:80px}
/* Forms, accordions and readable content. */
label{font-weight:650;font-size:13px;color:#e8ddf5;margin:12px 0 6px}input:not([type=checkbox]):not([type=radio]),select,textarea{border:1px solid #78648e;background:#171125;border-radius:11px;color:#fff;font-size:16px;min-height:46px;padding:11px 12px}textarea{width:100%;font-family:inherit;resize:vertical}input::placeholder,textarea::placeholder{color:#9e90b3}input[type=checkbox],input[type=radio]{accent-color:#ffce55}.agree{line-height:1.4}.quick-explain details,.faq-group details,.install-help,.account-panel,#lobbyAdvanced,.rating-card{border:1px solid #59456e;border-radius:12px;background:#241a34;padding:0 12px;margin:9px 0}.quick-explain summary,.faq-group summary,.install-help summary,.account-panel summary,#lobbyAdvanced summary,.rating-card summary,.dj-device-card summary{min-height:44px;padding:12px 0;cursor:pointer;font-weight:700;color:#f5edff;line-height:1.35}.quick-explain details p,.faq-group details p,.install-help p{margin-bottom:12px}.rules-nav a,.info-nav a,.public-back{border-radius:10px;min-height:44px;border:1px solid #78648e;background:#30243f;color:#f5edff;text-decoration:none!important;font-weight:650}.public-page{max-width:850px}.public-page .brand-hero{min-height:0;margin-bottom:12px}.public-section{scroll-margin-top:16px}.public-section p,.public-section li{line-height:1.6}.public-section a:not(.btn),.agree a{color:#92dcff;text-underline-offset:3px}footer{padding-top:16px;letter-spacing:0}.legal-nav{gap:0 14px!important}.legal-nav a{font-size:12px!important;text-decoration:none!important;min-height:40px!important;color:#d4c8e5!important}.copyright{color:#ac9dbf;font-size:11px;letter-spacing:0}
/* Game surfaces: compact, stable and legible. */
.lobby-summary,.dj-turn-notice,.ux-track,.dj-start-step,.dj-pair-inline,.theft-hint{border-radius:12px}.lobby-start{background:#251b35;border-color:#79648f;border-radius:14px}.round-banner{border-width:1px;border-radius:13px;box-shadow:none;background:linear-gradient(120deg,#30223f,#21172f)}.round-banner h2{letter-spacing:0}.round-emblem{filter:none}.dj-turn-notice{background:#32243f;border:1px solid #876d9e}.dj-turn-notice.my-dj-turn{border:1px solid #e6bb60}.dj-start-step{border:1px solid #c5a45d;background:#342c36}.rankrow{background:#30243f;border-radius:10px;animation:none}.rankrow:first-child{background:linear-gradient(90deg,#61462b,#39283e)}.music-source-link{border-radius:12px!important}.spotify-link{background:#167943!important;border-color:#5ac88c!important}.youtube-link{background:#a82d38!important;border-color:#ec8992!important}.secondary-source{background:#30243f!important;border:1px solid #78648e!important}.ux-feedback{border-radius:13px;background:#332640;border-color:#b69acb;box-shadow:0 6px 24px #0008}.ux-feedback[data-tone=success]{background:#194433;border-color:#65dda3}.admin-page .card{border-color:#59456e}.admin-metrics>div,.admin-page #dailyMetrics>div{background:#2c203d;border-color:#59456e!important;border-radius:10px}.admin-page .public-menu{margin-left:0}
@media(max-width:380px){main{padding-inline:11px}.card{padding:14px}.shop-shortcuts,.utility-actions{gap:7px}.shop-shortcuts button,.utility-actions>a,.utility-actions>button{font-size:12px}.header-logo{max-width:100px}.open-lobby-tile{max-width:96px}.hero-tags span{font-size:10px;padding:4px 7px}}
@media(min-width:700px){.visitor-home{max-width:790px;grid-template-columns:1.05fr .95fr;align-items:stretch}.visitor-home .quick-explain{grid-column:1/-1}.visitor-home .brand-hero{justify-content:center}.visitor-home .home-actions{align-content:center}.visitor-home .ux-steps{grid-template-columns:repeat(3,minmax(0,1fr))}.owner-home{max-width:620px}}
@media(max-height:520px) and (orientation:landscape){main>header{min-height:45px;padding-bottom:4px;margin-bottom:7px}.owner-home,.visitor-home{grid-template-columns:1fr 1fr;max-width:800px}.visitor-home .quick-explain{grid-column:1/-1}.owner-home .brand-hero img,.visitor-home .brand-hero img{max-height:28dvh}.hamburger-nav,#gameControls[open]{max-height:calc(100dvh - 66px)}}
body[data-view=round][data-role=dj] #app>.card{padding:14px!important;margin-bottom:8px}body[data-view=round][data-role=dj] .music-source-actions{gap:7px;margin:0 0 7px}body[data-view=round][data-role=dj] .music-source-actions a.btn{margin:0!important;min-height:44px;padding:10px 12px}body[data-view=round][data-role=dj] .dj-music-step button,body[data-view=round][data-role=dj] #skip{margin:6px 0!important;min-height:44px;padding:10px 12px}body[data-view=round][data-role=dj] .dj-start-step{margin:8px 0!important;padding:9px!important}body[data-view=round][data-role=dj] .dj-step-title{margin-bottom:5px!important}body[data-view=round][data-role=dj] .dj-step-help{margin-bottom:5px!important}body[data-view=round][data-role=dj] .progress{margin-bottom:7px}
.presentation.display-menu #hamburger:not([hidden]){display:inline-flex!important}.presentation.display-menu #hamburgerNav:not([hidden]){display:block!important}#stationMenuActions:empty{display:none}.public-info-title{font-size:clamp(24px,4vw,36px)!important;font-style:normal!important;letter-spacing:-.03em!important;text-shadow:0 2px 6px #000!important;margin:0 0 8px!important}.public-page .brand-hero:has(.public-info-title){padding:24px 12px}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;animation-duration:.01ms!important}}
'''



FIT_GAME_JS = '// v1.5: viewport-sized game surface. No game rules or server actions are changed.\nlet fitKey=\'\',fitTab=\'\',fitPages={},fitFrame=0;\nfunction fitViewport(){const vv=window.visualViewport;document.documentElement.style.setProperty(\'--kb-game-height\',Math.round(vv&&Math.abs(vv.scale-1)<.01?vv.height:window.innerHeight)+\'px\');scheduleFitPages()}\nfunction scheduleFitPages(){cancelAnimationFrame(fitFrame);fitFrame=requestAnimationFrame(()=>document.querySelectorAll(\'.fit-pager\').forEach(p=>p.kbLayout?.()))}\nwindow.addEventListener(\'resize\',fitViewport);window.visualViewport?.addEventListener(\'resize\',fitViewport);fitViewport();\nfunction makeFitPager(list,key,filter=()=>true){\n  if(!list||list.parentElement.classList.contains(\'fit-pager\'))return;\n  const items=Array.from(list.children),wrap=document.createElement(\'div\'),bar=document.createElement(\'div\');wrap.className=\'fit-pager\';bar.className=\'fit-pagination\';\n  list.before(wrap);wrap.append(list,bar);list.classList.add(\'fit-page-list\');\n  bar.innerHTML=\'<button type="button" class="outline" aria-label="Vorige pagina">‹</button><span aria-live="polite"></span><button type="button" class="outline" aria-label="Volgende pagina">›</button>\';\n  const [prev,label,next]=bar.children;\n  function layout(delta=0){if(!wrap.getClientRects().length)return;const eligible=items.filter(filter);items.forEach(e=>e.classList.add(\'fit-row-hidden\'));bar.hidden=false;\n    if(!eligible.length){bar.hidden=true;list.dataset.empty=\'true\';return}delete list.dataset.empty;\n    // Measure real rows at the current width, then pack into available space.\n    eligible.forEach(e=>e.classList.remove(\'fit-row-hidden\'));\n    const heights=eligible.map(e=>{const c=getComputedStyle(e);return e.getBoundingClientRect().height+parseFloat(c.marginTop||0)+parseFloat(c.marginBottom||0)});\n    const avail=list.clientHeight;let pages=[[]],used=0;\n    for(let i=0;i<eligible.length;i++){let p=pages[pages.length-1];if(p.length&&used+heights[i]>avail+1){pages.push([]);p=pages[pages.length-1];used=0}p.push(eligible[i]);used+=heights[i]}\n    const ix=Math.max(0,Math.min(pages.length-1,(fitPages[key]||0)+delta));fitPages[key]=ix;const shown=new Set(pages[ix]);items.forEach(e=>e.classList.toggle(\'fit-row-hidden\',!shown.has(e)));label.textContent=`${ix+1} / ${pages.length}`;prev.disabled=ix===0;next.disabled=ix===pages.length-1;bar.hidden=pages.length===1;\n  }\n  prev.onclick=()=>layout(-1);next.onclick=()=>layout(1);wrap.kbLayout=layout;\n}\nfunction fitGameView(){\n  const active=gameVisible()&&S.phase!==\'lobby\';document.body.classList.toggle(\'game-fit\',active);document.body.dataset.phase=active?S.phase:\'\';if(!active)return;\n  const key=S.code+\':\'+S.round+\':\'+S.phase;if(key!==fitKey){fitKey=key;fitTab=\'\';fitPages={}}\n  const controls=$(\'gameControls\')?.querySelector(\'.game-nav\');\n  document.body.classList.toggle(\'fit-review-mode\',S.gameMode===\'quiz\'&&S.phase===\'result\'&&S.me===S.dj&&!!S.quizReview?.length);\n  const replacement=$(\'replaceTrack\'),startStep=root.querySelector(\'.dj-start-step\');if(replacement&&startStep){const open=$(\'open\');if(open){const actionRow=document.createElement(\'div\');actionRow.className=\'fit-dj-actions\';open.before(actionRow);actionRow.append(open,replacement)}}\n  if(S.kind===\'sing\'&&S.me===S.dj){const instruction=Array.from(root.querySelectorAll(\'.card p.small\')).find(e=>e.textContent.startsWith(\'Pauzeer de muziek\'));if(instruction)instruction.textContent=\'Pauzeer vóór een herkenbare tekstregel. Laat de speler de volgende regel zingen of zeggen.\'}\n\n  // Nonessential actions remain available through the existing game menu.\n  if(controls){for(const id of [\'skip\',\'takeover\']){const el=$(id);if(el&&!(id===\'skip\'&&S.host&&S.me!==S.dj))controls.prepend(el)}\n    const rating=root.querySelector(\'.rating-card\');if(rating)controls.prepend(rating);\n    const presence=$(\'presence\');if(presence&&!presence.hidden){const events=Array.from(presence.children),offline=S.players.filter(p=>!p.online);const summary=document.createElement(\'div\');summary.className=\'fit-presence-details\';summary.append(...events);controls.prepend(summary);const latest=(S.events||[]).at(-1);presence.textContent=offline.length?`${offline.length} speler(s) offline · zie spelmenu`:latest?.kind===\'theft\'?`${latest.name} gebruikt Kroegendief`:\'\';presence.hidden=!presence.textContent;}\n  }\n  if(S.paused&&!(S.gameMode===\'quiz\'&&S.phase===\'result\'&&S.me===S.dj&&S.quizReview?.length)){\n    const pause=root.querySelector(\'.pausebanner\');if(pause){pause.textContent=\'⏸ Spel gepauzeerd\';const info=document.createElement(\'p\');info.textContent=\'Wacht tot de DJ of organisator het spel hervat.\';pause.append(info)}\n    Array.from(root.children).forEach(e=>{if(!e.matches(\'.pausebanner,#pause,#gameControls,#gameMessage\'))e.classList.add(\'fit-paused-hidden\')});\n    return;\n  }\n  if([\'result\',\'end\'].includes(S.phase)){\n    const ranks=root.querySelector(\'.ranks\'),rankCard=ranks?.closest(\'.card\'),review=root.querySelector(\'.review\')?.closest(\'.card\');\n    if(rankCard)rankCard.classList.add(\'fit-rank-card\');\n    if(review){review.classList.add(\'fit-review-card\');const reviews=document.createElement(\'div\');reviews.className=\'fit-review-list\';review.querySelector(\'.review\').before(reviews);reviews.append(...review.querySelectorAll(\'.review\'));makeFitPager(reviews,\'review\',e=>!e.classList.contains(\'checked-review\')||e.classList.contains(\'show-review\'));const tabs=document.createElement(\'div\');tabs.className=\'fit-tabs\';tabs.innerHTML=\'<button type="button" class="outline">Nakijken</button><button type="button" class="outline">Stand</button>\';review.before(tabs);const switchTab=name=>{fitTab=name;review.hidden=name!==\'review\';rankCard.hidden=name===\'review\';tabs.children[0].setAttribute(\'aria-pressed\',String(name===\'review\'));tabs.children[1].setAttribute(\'aria-pressed\',String(name===\'rank\'));scheduleFitPages()};tabs.children[0].onclick=()=>switchTab(\'review\');tabs.children[1].onclick=()=>switchTab(\'rank\');switchTab(fitTab||\'review\');const all=$(\'showAllReview\');if(all){all.disabled=false;all.addEventListener(\'click\',()=>{fitPages.review=0;scheduleFitPages()})}const pause=$(\'pause\');if(pause){tabs.append(pause);pause.textContent=S.paused?\'▶ Hervat\':\'⏸ Pauze\';tabs.classList.add(\'fit-tabs-three\')}\n    }\n    if(ranks)makeFitPager(ranks,\'rank\');\n    if(S.phase===\'end\'){\n      const actions=document.createElement(\'div\');actions.className=\'fit-end-actions\';const ids=[\'tiebreak\',\'rematch\',\'shareResult\',\'buyAfter\',\'homeend\'];for(const id of ids){const e=$(id);if(e)actions.append(e)}if(actions.children.length)root.insertBefore(actions,$(\'gameControls\'));const thanks=Array.from(root.children).find(e=>e.matches(\'p.small.center\')&&e.textContent.includes(\'Bedankt\'));if(thanks&&controls)controls.prepend(thanks)\n    }\n  }\n  scheduleFitPages();\n}\nfunction render(){renderBase();fitGameView()}\nfunction fitDisplay(){document.body.classList.add(\'game-fit\',\'fit-display\');const ranks=root.querySelector(\'.screen-ranks\');if(ranks){makeFitPager(ranks,\'display\');ranks.parentElement.kbLayout?.()}scheduleFitPages()}\n'
FIT_GAME_CSS = "/* v1.5 — game surfaces use the available viewport, not a document-length page. */\nbody.game-fit{height:var(--kb-game-height,100dvh);min-height:0!important;overflow:hidden;overscroll-behavior:none}\nbody.game-fit main{height:100%;min-height:0!important;max-height:100%;padding:max(4px,env(safe-area-inset-top)) max(10px,env(safe-area-inset-right)) max(6px,env(safe-area-inset-bottom)) max(10px,env(safe-area-inset-left));gap:4px;overflow:visible}\nbody.game-fit main>header{flex:0 0 auto;min-height:44px!important;height:44px;margin:0!important;padding:0!important;gap:7px}\nbody.game-fit main>header .header-logo{width:90px!important;max-height:31px!important}\nbody.game-fit main>header .hamburger,body.game-fit main>header .header-back{height:44px!important;min-height:44px!important}\nbody.game-fit footer{display:none!important}\nbody.game-fit #app{flex:1 1 0;min-height:0;display:flex;flex-direction:column;gap:5px;overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;padding:2px 2px 4px;scrollbar-width:thin}\nbody.game-fit #app>*{flex-shrink:0;min-width:0}\nbody.game-fit #app [hidden],body.game-fit .fit-row-hidden,body.game-fit .fit-paused-hidden{display:none!important}\nbody.game-fit #app>.card,body.game-fit #app>.round-banner{margin:0!important;padding:8px 10px!important;border-radius:12px;box-shadow:none}\nbody.game-fit #app h2{font-size:clamp(17px,4.6vw,24px);line-height:1.13;letter-spacing:0;margin:0 0 4px!important;overflow-wrap:anywhere}\nbody.game-fit #app h3{font-size:17px;line-height:1.16;margin:0 0 3px!important;overflow-wrap:anywhere}\nbody.game-fit #app p{font-size:13px;line-height:1.25;margin:0 0 4px!important;overflow-wrap:anywhere}\nbody.game-fit #app .small{font-size:12px}\nbody.game-fit #app .eyebrow{font-size:10px;letter-spacing:.8px;margin:0 0 3px!important}\nbody.game-fit #app button:not(.bell),body.game-fit #app a.btn{min-height:44px;padding:8px 10px;margin:3px 0!important;font-size:14px;line-height:1.15}\nbody.game-fit #app .progress{height:4px;min-height:4px;margin:0!important}\nbody.game-fit #app .roundhead{font-size:11px;gap:8px;line-height:1.2}\nbody.game-fit #app .round-banner{gap:9px;padding:6px 9px!important}\nbody.game-fit .round-banner .round-emblem{font-size:27px}\nbody.game-fit .round-banner .round-kicker{display:none}\nbody.game-fit .round-banner h2{font-size:17px!important;margin:0 0 2px!important}\nbody.game-fit .round-banner p{font-size:12px!important;margin:0!important}\nbody.game-fit .round-reward{font-size:11px;line-height:1}\nbody.game-fit .dj-turn-notice{margin:0!important;padding:4px 8px!important}\nbody.game-fit .dj-turn-notice h2{font-size:15px!important;margin:0!important}\nbody.game-fit .dj-turn-kicker{display:none}\nbody.game-fit .dj-turn-notice p{font-size:11px!important;margin:1px 0 0!important}\nbody.game-fit #app>.card:has(.bell){flex:1 1 0;min-height:150px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px}\nbody.game-fit #app .bell{width:min(68vw,clamp(108px,calc(var(--kb-game-height,100dvh) - 330px),280px));height:auto;max-height:none;min-height:0;flex-shrink:0;margin:3px auto!important;aspect-ratio:1}\nbody.game-fit #app .card:has(.bell) h2{font-size:clamp(17px,5vw,25px);margin:0!important}\nbody.game-fit #app .card:has(.bell) p{margin:0!important}\nbody.game-fit #app>.coin{font-size:16px;line-height:1.2;margin:0!important}\nbody.game-fit #app .ux-track{padding:5px 7px!important;margin:0 0 5px!important}\nbody.game-fit #app .ux-track p:last-child{margin:0!important}\nbody.game-fit #app .dj-start-step{padding:5px 7px!important;margin:5px 0 0!important}\nbody.game-fit #app .dj-step-title{font-size:13px!important;margin:0 0 2px!important}\nbody.game-fit #app .dj-step-help{font-size:11px!important;margin:0 0 3px!important}\nbody.game-fit #app .dj-step-title span{width:18px;height:18px;font-size:11px}\nbody.game-fit #app .music-source-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;margin:0!important}\nbody.game-fit #app .music-source-actions a.btn{padding:6px 4px!important;min-height:44px;margin:0!important;font-size:12px!important;gap:4px}\nbody.game-fit .music-brand-icon{width:19px;height:19px;flex-shrink:0}\nbody.game-fit #app .wave{height:20px;margin:3px 0}\nbody.game-fit #app .practice-hint{padding:4px 7px;margin:0!important;font-size:11px!important}\nbody.game-fit #app .theft-hint{padding:5px 7px;margin:0!important;font-size:12px;line-height:1.2}\nbody.game-fit #app .countdown{font-size:13px;margin:3px 0!important;line-height:1.2}\nbody.game-fit #app .fit-rank-card,body.game-fit #app .fit-review-card{flex:1 1 0;min-height:110px;display:flex;flex-direction:column;gap:3px}\nbody.game-fit .fit-pager{display:flex;flex-direction:column;flex:1 1 0;min-height:0;gap:3px}\nbody.game-fit .fit-page-list{flex:1 1 0;min-height:0;max-height:none!important;height:auto;overflow:auto;scrollbar-width:thin}\nbody.game-fit .fit-page-list .rankrow{padding:4px 6px;margin:3px 0;font-size:13px;min-height:32px;gap:5px}\nbody.game-fit .rankrow .ranknum{min-width:19px}\nbody.game-fit .rankrow .coin{white-space:nowrap}\nbody.game-fit #app .rankrow button.steal-direct{width:auto;min-width:54px;padding:5px 7px!important;margin:0!important;min-height:44px;font-size:12px}\nbody.game-fit .fit-pagination{display:grid;grid-template-columns:55px 1fr 55px;gap:6px;align-items:center;text-align:center;font-size:12px;flex:0 0 auto}\nbody.game-fit #app .fit-pagination button{font-size:24px;padding:0;margin:0!important;min-height:44px}\nbody.game-fit .fit-tabs,body.game-fit .fit-end-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px}\nbody.game-fit .fit-tabs button[aria-pressed=true]{border-color:#ffce55!important;color:#ffce55!important}\nbody.game-fit #app .fit-end-actions button{margin:0!important;font-size:13px}\nbody.game-fit #app .trophy{font-size:38px;line-height:1;margin:0 auto 3px}\nbody.game-fit #app .review{padding:5px 6px;margin:4px 0;font-size:12px;overflow-wrap:anywhere}\nbody.game-fit #app .review>div{display:flex;align-items:center;justify-content:space-between;gap:4px}\nbody.game-fit #app .review button{width:auto;min-width:65px;font-size:12px;margin:1px 0!important}\nbody.game-fit #app #quizForm label{font-size:12px;margin:4px 0 2px}\nbody.game-fit #app #quizForm input{min-height:44px;padding:7px;font-size:16px}\nbody.game-fit #app .pausebanner{margin:auto 0 0;padding:14px;font-size:20px;line-height:1.3}\nbody.game-fit #app .pausebanner p{margin:8px 0 0!important;font-weight:400}\nbody.game-fit #app #pause:not(.game-nav #pause){margin-bottom:4px!important}\nbody.game-fit #presence,body.game-fit #connection,body.game-fit #notice{flex:0 0 auto;padding:4px 7px;margin:0;font-size:12px;line-height:1.2}\nbody.game-fit #connection button{min-height:44px;margin:4px 0 0!important}\nbody.game-fit #gameControls[open],body.game-fit #hamburgerNav:not([hidden]){position:fixed;top:max(52px,calc(env(safe-area-inset-top) + 48px));right:max(10px,calc((100vw - 490px)/2));max-height:calc(var(--kb-game-height,100dvh) - 65px);overflow:auto;z-index:90}\nbody.game-fit #gameControls .game-nav button{min-height:44px;margin:0!important}\nbody.game-fit .fit-presence-details{font-size:12px;line-height:1.25;padding:6px;color:#e3d8f4}\nbody.game-fit .fit-presence-details:empty{display:none}\nbody.game-fit.fit-display #app>.dj-device-card{margin:auto 0!important;flex-shrink:0}\nbody.game-fit.fit-display #app>.hero{min-height:0;margin:0;padding:8px 10px;width:100%}\nbody.game-fit.fit-display #app>.hero h1{font-size:clamp(22px,5vw,50px);margin:0 0 4px}\nbody.game-fit.fit-display .screen-ranks{display:block;max-height:none;min-height:0}\nbody.game-fit.fit-display .screen-ranks .rankrow{display:flex}\n@media (max-height:650px){body.game-fit #app{gap:3px}body.game-fit #app>.card{padding:6px 8px!important}body.game-fit #app .round-banner{padding:4px 7px!important}body.game-fit #app .round-banner h2{font-size:15px!important}body.game-fit .round-banner .round-emblem{font-size:23px}body.game-fit #app .dj-step-help{font-size:11px!important}body.game-fit #app .dj-turn-notice p{display:none}body.game-fit #app .fit-rank-card,body.game-fit #app .fit-review-card{min-height:100px}}\n@media (orientation:landscape) and (max-height:520px){body.game-fit:not(.fit-display) main{max-width:780px}body.game-fit #app>.card:has(.bell){display:grid;grid-template-columns:minmax(100px,32%) 1fr;grid-template-rows:1fr 1fr;align-items:center;min-height:100px}body.game-fit #app .bell{grid-row:1/3;width:min(28vw,calc(var(--kb-game-height,100dvh) - 140px),160px);min-width:90px}body.game-fit #app .card:has(.bell) h2{align-self:end}body.game-fit #app .card:has(.bell) p{align-self:start}}\n/* Keep the action area compact without hiding the actual game instructions. */\nbody.game-fit #app .fit-dj-actions{display:grid;grid-template-columns:1.35fr 1fr;gap:5px}\nbody.game-fit #app .fit-dj-actions button{margin:0!important;font-size:13px!important}\nbody.game-fit #app .dj-start-step .dj-step-help{margin-bottom:5px!important}\nbody.game-fit #app .ux-track{border-bottom:0!important;padding:3px 4px!important;margin-bottom:3px!important}\nbody.game-fit #app .ux-track h3{margin:0 0 2px!important}\nbody.game-fit #app .dj-music-step{margin:0!important;padding:0!important}\nbody.game-fit[data-phase=result] #app>.round-banner,body.game-fit[data-phase=result] #app>.dj-turn-notice{display:none!important}\nbody.game-fit.fit-review-mode #app>.pausebanner{display:none!important}\nbody.game-fit.fit-review-mode #app .fit-tabs-three{grid-template-columns:1fr 1fr 1fr;gap:4px}\nbody.game-fit.fit-review-mode #app .fit-tabs button{font-size:12px!important;margin:0!important}\nbody.game-fit.fit-review-mode #app .fit-review-card>h3,body.game-fit.fit-review-mode #app .fit-review-card>p.small{display:none}\nbody.game-fit.fit-review-mode #app .fit-review-card{min-height:180px}\nbody.game-fit .fit-review-list[data-empty=true]::before{content:'Geen twijfelgevallen. Bekijk alle antwoorden of ga naar de stand.';display:block;padding:12px;font-size:13px;color:#ddd0ee}\nbody.game-fit #app .fit-review-card #showAllReview{margin:0!important;font-size:12px}\n@media (max-height:650px){body.game-fit[data-role=dj][data-phase=ready] #app>.practice-hint{display:none!important}body.game-fit #app .dj-turn-notice{padding:3px 6px!important}body.game-fit[data-role=dj] #app>.card.center:has(.ux-track){padding:6px 8px!important}body.game-fit #app .dj-step-title span{width:16px;height:16px}body.game-fit #app .round-reward{display:inline-block}body.game-fit #app .fit-dj-actions button{font-size:12px!important}}\n@media (orientation:landscape) and (max-height:520px){\n body.game-fit:not(.fit-display):is([data-phase=ready],[data-phase=play],[data-phase=judge]):is([data-role=dj],[data-game=quiz]) #app{display:grid;grid-template-columns:minmax(0,.75fr) minmax(0,1.25fr);grid-template-rows:auto auto auto auto 1fr;align-content:start;align-items:start;gap:4px 8px}\n body.game-fit:not(.fit-display):is([data-phase=ready],[data-phase=play],[data-phase=judge]):is([data-role=dj],[data-game=quiz]) #app>.card{grid-column:2;grid-row:1/7;align-self:start;margin:0!important}\n body.game-fit:not(.fit-display):is([data-phase=ready],[data-phase=play],[data-phase=judge]):is([data-role=dj],[data-game=quiz]) #app>:is(.roundhead,.progress,.round-banner,.dj-turn-notice,.coin,.practice-hint,p.small.center){grid-column:1}\n body.game-fit #app .fit-review-card{min-height:160px}\n body.game-fit[data-phase=result] #app>.card.center{display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:4px 10px;padding:4px 7px!important}\n body.game-fit[data-phase=result] #app>.card.center :is(h2,p){margin:0!important}\n body.game-fit[data-phase=result] #app>.card.center .eyebrow{display:none}\n body.game-fit[data-phase=end] #app>.card.center{display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:6px;padding:4px 6px!important}\n body.game-fit[data-phase=end] #app>.card.center .eyebrow{display:none}\n body.game-fit[data-phase=end] #app>.card.center .trophy{font-size:28px;margin:0}\n body.game-fit[data-phase=end] #app>.card.center :is(h2,p){margin:0!important}\n body.game-fit[data-phase=end] #app .fit-end-actions{display:flex;flex-wrap:wrap;gap:4px}\n body.game-fit[data-phase=end] #app .fit-end-actions button{flex:1 1 0;width:auto}\n body.game-fit[data-phase=result] #app>.fit-rank-card{min-height:106px}\n body.game-fit #app #quizForm label{margin:2px 0 0}\n body.game-fit #app #quizForm input{min-height:40px}\n body.game-fit #app #quizForm button{margin-top:5px!important}\n}\n@media (orientation:landscape) and (max-height:520px){body.game-fit #app .review{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px 8px}body.game-fit #app .review>b{grid-column:1/-1}body.game-fit #app .review>div{min-width:0}body.game-fit #app .review>div button{flex-shrink:0}}\nbody.game-fit.fit-display #app .screen-ranks{margin-top:0}\n"
def patch_fit_game(s):
    s=replace(s,'function render(){const gameMenuOpen','function renderBase(){const gameMenuOpen')
    s=replace(s,'if(isDjDevice){startDjDevice()}else if(screenCode',FIT_GAME_JS+'\nif(isDjDevice){startDjDevice()}else if(screenCode')
    s=replace(s,"next?.remove()}};","next?.remove();fitDisplay()}};")
    s=replace(s,"showScreen();setInterval(showScreen,1500)","const refreshScreen=async()=>{await showScreen();fitDisplay()};refreshScreen();setInterval(refreshScreen,1500)")
    return s

NIGHTLIFE_CSS = "\n/* v1.6 – Kroegbaas nightlife: luminous accents, warm gold and depth.\n   No new block heights: the v1.5 viewport layout stays in charge. */\n:root{color-scheme:dark;--gold:#ffcf67;--ink:#fff5ee;--muted:#c7bad6;--line:#77598f}\nhtml{background:#100922}\nbody{background:radial-gradient(ellipse at 9% 4%,#56266599 0,transparent 49%),radial-gradient(ellipse at 95% 16%,#c2803d24 0,transparent 38%),radial-gradient(ellipse at 91% 88%,#154b6388 0,transparent 46%),linear-gradient(145deg,#170b2b,#100922 55%,#11192f);background-attachment:fixed}\nmain>header,main.public-page>header{border-bottom-color:#b995e645}\nmain>header .hamburger,main>header .header-back{background:linear-gradient(150deg,#452b60,#261936)!important;border-color:#946db5!important;box-shadow:inset 0 1px #ffffff18,0 3px 8px #0003!important;text-decoration:none!important}\n.card{background:linear-gradient(145deg,#352143 0,#251831 55%,#21162e);border-color:#795c916b;box-shadow:inset 0 1px #ffffff0f,0 8px 24px #08041255}\n.owner-home .brand-hero,.visitor-home .brand-hero{background:linear-gradient(0deg,#180b2bed,#31183b44 56%,#32183933),url('assets/pub.webp') center/cover;border-color:#c49b697a;box-shadow:0 10px 28px #08041299,inset 0 0 25px #e6a65818}\n.brand-hero .logo-heading{filter:drop-shadow(0 3px 9px #0009)}\n.visitor-home .brand-hero h2,.owner-home .brand-hero h2{color:#ffe8b5;text-shadow:0 2px 6px #000b}\n.hero-tags span{background:linear-gradient(145deg,#48284f,#2b1d3c);border-color:#aa80b56b;color:#fff4e6}\n.home-actions{border-color:#9c74bb88;box-shadow:0 10px 30px #08041270,inset 0 1px #ffffff12}\nbutton,a.btn{background:linear-gradient(150deg,#8052b8,#51317e);border-color:#b08add;box-shadow:inset 0 1px #ffffff22,0 3px 8px #08041230}\nbutton.gold,a.btn.gold{background:linear-gradient(158deg,#fff1bc 0%,#ffd268 49%,#eab144 100%)!important;border-color:#ffe8ac!important;box-shadow:0 3px 0 #976324,0 5px 15px #e8ab3b25,inset 0 1px #fff9!important}\nbutton.outline,a.btn.outline,button.text-button,button.inline-link,.public-back{background:linear-gradient(145deg,#412a53,#292039)!important;border-color:#8f71a4!important;box-shadow:inset 0 1px #ffffff10!important}\nbutton.good,a.btn.good,.trial-button{background:linear-gradient(145deg,#267a58,#18513f)!important;border-color:#6bcda0!important;box-shadow:inset 0 1px #ffffff15!important}\nbutton.danger{background:linear-gradient(145deg,#a44259,#702d43)!important}\nbutton:not(:disabled):active,a.btn:active{filter:brightness(.92)}\n.shop-tile{background:linear-gradient(150deg,#372443,#23172e);border-color:#8a65a7;box-shadow:0 7px 16px #0a041d60}\n.shop-tile.ultimate{border-color:#e8bc66;box-shadow:0 6px 20px #c69b3c18,inset 0 1px #ffe19a35}\n.pack-price{color:#ffdc8c;text-shadow:0 1px 5px #0004}\n.quick-explain details,.faq-group details,.install-help,.account-panel,#lobbyAdvanced,.rating-card,.ux-steps>div{background:linear-gradient(145deg,#352341,#24182f);border-color:#80609980}\n.checkout-summary,.shop-pending,.returning-player{background:linear-gradient(145deg,#392646,#261b32)}\nbody.game-fit #app>.card{background:linear-gradient(155deg,#362045,#20162e 76%);border-color:#9d77b57d;box-shadow:inset 0 1px #ffffff13}\nbody.game-fit #app>.card:has(.bell){background:radial-gradient(ellipse at 50% 40%,#563477aa,transparent 70%),linear-gradient(145deg,#291b40,#171328)}\nbody.game-fit #app .bell:not(:disabled){filter:drop-shadow(0 0 12px #fbc86f44);box-shadow:0 0 16px #ca8bff88,0 0 32px #d59bfe44,inset 0 0 18px #edc17666!important}\nbody.game-fit[data-phase=judge] #app .card:has(.bell){border-color:#dab875a0}\nbody.game-fit #app .round-banner{background:linear-gradient(145deg,#392345,#261a35);box-shadow:inset 0 1px #ffffff16}\nbody.game-fit #app .round-banner.round-cyan{background:linear-gradient(145deg,#14364a,#25203a);border-color:#51dcf4}\nbody.game-fit #app .round-banner.round-pink{background:linear-gradient(145deg,#50243e,#2c1a38);border-color:#f58bd4}\nbody.game-fit #app .round-banner.round-gold{background:linear-gradient(145deg,#4a3429,#302039);border-color:#fbd37e}\nbody.game-fit #app .round-banner.round-violet{background:linear-gradient(145deg,#492c65,#2d1f42);border-color:#c5a1ff}\nbody.game-fit #app .round-banner .round-emblem{filter:drop-shadow(0 2px 5px #0006)}\nbody.game-fit #app .progress i{background:linear-gradient(90deg,#d186ff,#ffcd69);box-shadow:0 0 7px #dca4ff66}\nbody.game-fit .dj-turn-notice{background:linear-gradient(100deg,#51313b,#39283b);border-color:#e0bb70;color:#ffe4a1}\nbody.game-fit #app>.competition-score{display:flex;align-items:center;justify-content:center;gap:7px;line-height:1.2;font-size:13px;font-variant-numeric:tabular-nums;white-space:nowrap;color:#e4d7f0;min-width:0}\n.competition-score .score-main{color:#ffdc8c;font-weight:800}.competition-score .score-position{border-inline-start:1px solid #9777b08c;padding-inline-start:7px;font-size:12px;color:#e8dbf5}.competition-score .score-lead{color:#ffe1a0;font-weight:750}.competition-score .score-gap{color:#d5c9e6;font-size:12px}\n.rankrow.rank-leader{background:linear-gradient(105deg,#62462f,#39283b);border-color:#d6ad647f}.rankrow.rank-leader .ranknum{color:#ffdb8d;font-weight:850}.rankrow.rank-podium:not(.rank-leader){background:linear-gradient(110deg,#3b2b4d,#2c203b)}.rankrow.me{outline:1px solid #c9a6f1;outline-offset:-1px}.rankrow.me .ranknum{font-weight:850}\n@media(max-width:350px){body.game-fit #app>.competition-score{gap:5px;font-size:12px}.competition-score .score-position{padding-inline-start:5px;font-size:11px}.competition-score .score-gap{font-size:11px}}\n"
PUBLIC_BACK = '<a class="outline header-back public-header-back" href="/" aria-label="Vorige scherm"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg></a>'
PUBLIC_BACK_JS = "<script>(()=>{const back=document.querySelector('.public-header-back');if(!back)return;back.addEventListener('click',e=>{if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0)return;try{if(history.length>1&&document.referrer&&new URL(document.referrer).origin===location.origin&&new URL(document.referrer).href!==location.href){e.preventDefault();history.back()}}catch{}})})();</script>"
COMPETITION_JS = '\nfunction competitionScore(){\n  const player=me(),quiz=S.gameMode===\'quiz\';\n  if(!player||player.competing===false)return \'\';\n  const score=player.coins;\n  const unit=quiz?(score===1?\'punt\':\'punten\'):(score===1?\'munt\':\'munten\');\n  const current=`${quiz?\'\':\'🟡 \'}${score} ${unit}`;\n  if(S.practice)return `<div class="center coin">${current}</div>`;\n  const players=S.players.filter(p=>p.competing!==false),lead=Math.max(score,...players.map(p=>p.coins)),rank=1+players.filter(p=>p.coins>score).length,shared=players.filter(p=>p.coins===lead).length>1,gap=lead-score;\n  const status=gap===0?`<span class="score-lead">${shared?\'Gedeeld 1e\':\'🏆 Koploper\'}</span>`:`<span class="score-gap">${gap} ${gap===1?(quiz?\'punt\':\'munt\'):(quiz?\'punten\':\'munten\')} achter #1</span>`;\n  return `<div class="center coin competition-score"><span class="score-main">${current}</span><span class="score-position">#${rank}</span>${status}</div>`;\n}\n'

def patch_nightlife_public(s):
    s=replace(s,'<meta name="viewport" content="width=device-width,initial-scale=1">','<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#100922"><meta name="color-scheme" content="dark">')
    s=replace(s,'<header><a class="home-logo-link"','<header>'+PUBLIC_BACK+'<a class="home-logo-link"')
    s=replace(s,'</body>',PUBLIC_BACK_JS+'</body>')
    return s

def patch_nightlife_app(s):
    s=replace(s,"name:'Zing ’m mee!',icon:'🎙️',reward:'+4'","name:'Zing ’m mee!',icon:'🎙️',reward:'+2'")
    s=replace(s,'function ranking(){return S.players.filter(p=>p.competing!==false).map((p,i)=>',''+COMPETITION_JS+"function ranking(){const competitors=S.players.filter(p=>p.competing!==false);return competitors.map((p,i)=>")
    s=replace(s,'class="rankrow ${p.id===S.me?\'me\':\'\'}" style="animation-delay:${i*.04}s"><span class="ranknum">${i+1}</span>','class="rankrow ${p.id===S.me?\'me\':\'\'} ${p.coins===competitors[0]?.coins?\'rank-leader\':competitors.filter(x=>x.coins>p.coins).length<3?\'rank-podium\':\'\'}" style="animation-delay:${i*.04}s"><span class="ranknum">${1+competitors.filter(x=>x.coins>p.coins).length}</span>')
    s=replace(s,'`<div class="center coin">🟡 ${me().coins} munten</div>`','competitionScore()')
    s=replace(s,'`<div class="center coin">${me().coins} punten</div>`','competitionScore()')
    return s


def patch_arcade_app(s):
    old='''if(own){root.innerHTML=`<div class="owner-home"><div class="hero brand-hero">${logo}</div><div class="card home-actions"><h2>De kroeg is open!</h2>${button('create','▶ Start spel','gold')}${button('join','Deelnemen met spelcode')}${button('buy','♫ Muziekwinkel','outline')}</div></div>`}'''
    new='''if(own){root.innerHTML=`<div class="owner-home arcade-home"><div class="hero brand-hero">${logo}</div><div class="home-actions arcade-actions"><h2>De kroeg is open!</h2><button id="create" type="button" class="arcade-tile arcade-start gold"><span class="arcade-icon" aria-hidden="true"><svg viewBox="0 0 64 64" fill="none"><path d="M16 8 56 32 16 56Z" fill="currentColor"/><path d="M20 14 48 32 20 50" stroke="#fff8d5" stroke-opacity=".55" stroke-width="2"/><path d="M5 17v30" stroke="currentColor" stroke-width="3" stroke-linecap="round" opacity=".55"/></svg></span><span class="arcade-copy"><strong>Start spel</strong><small>Daag je vrienden uit</small></span><svg class="arcade-chevron" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="m9 5 7 7-7 7" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg></button><div class="arcade-pair"><button id="join" type="button" class="arcade-tile arcade-join"><span class="arcade-icon" aria-hidden="true"><svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"><rect x="6" y="6" width="19" height="19" rx="3"/><rect x="39" y="6" width="19" height="19" rx="3"/><rect x="6" y="39" width="19" height="19" rx="3"/><path d="M33 8v24H8M34 40h10v10h14v8H34ZM47 33h11v9M14 14h3v3h-3zM47 14h3v3h-3zM14 47h3v3h-3z"/></svg></span><span class="arcade-copy"><strong>Deelnemen</strong><small>Met spelcode</small></span></button><button id="buy" type="button" class="arcade-tile arcade-shop"><span class="arcade-icon" aria-hidden="true"><svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="2"><circle cx="32" cy="32" r="28" fill="#071b26"/><circle cx="32" cy="32" r="23" opacity=".55"/><circle cx="32" cy="32" r="18" opacity=".6"/><circle cx="32" cy="32" r="11" fill="currentColor"/><circle cx="32" cy="32" r="3" fill="#071b26"/><path d="m15 15 8 8m18 18 8 8" stroke-width="3" stroke-linecap="round"/></svg></span><span class="arcade-copy"><strong>Muziekwinkel</strong><small>Extra pakketten</small></span></button></div><div class="arcade-eq" aria-hidden="true">${Array.from({length:35},(_,i)=>`<i style="--i:${i};--h:${4+Math.round(13*Math.abs(Math.sin(i*1.72)))}px"></i>`).join('')}</div></div></div>`}'''
    return replace(s,old,new)

ARCADE_CSS=r'''
/* v1.7 – game menu and visual system; no gameplay dimension changes */
:root{--gold:#ffcf61;--pink:#ff56ce;--cyan:#59e2ed;--muted:#c8b9db}
body{background:radial-gradient(ellipse at 12% 9%,#5f156746,transparent 46%),radial-gradient(ellipse at 95% 66%,#11556b3b,transparent 47%),linear-gradient(160deg,#11091d,#0c0917 58%,#0b1321);background-attachment:fixed}
.owner-home .brand-hero,.visitor-home .brand-hero,.public-page .brand-hero{background:radial-gradient(ellipse at 50% 50%,#7f22802b,transparent 68%)!important;border:0!important;box-shadow:none!important;border-radius:0!important;padding:4px 0!important;overflow:visible}
.brand-hero .logo-heading{margin:0 auto!important;filter:none}
.owner-home .brand-hero .logo-heading img{display:block;width:auto;max-width:100%;height:auto;max-height:min(28dvh,235px)!important;margin:0 auto;object-fit:contain;filter:drop-shadow(0 6px 12px #0008)}
.visitor-home .brand-hero .logo-heading img{max-height:min(25dvh,210px)!important}
body[data-view=home] main>header{border-bottom:0;margin-bottom:3px!important;padding-bottom:0}
body[data-view=home] main>header .hamburger{border-color:#b166d3!important;background:linear-gradient(150deg,#352044,#1a1328)!important}
.arcade-home{width:100%;max-width:520px;gap:4px;position:relative;align-items:center}
.owner-home.arcade-home .arcade-actions{width:100%;padding:0!important;margin:0!important;display:grid;gap:12px;background:none;border:0;box-shadow:none}
.arcade-home .arcade-actions h2{color:#fff3e2;text-align:center;font-size:clamp(23px,6.1vw,32px);font-weight:900;letter-spacing:-.7px;margin:2px 0 3px;text-shadow:0 2px 13px #bd4eb755}
.arcade-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px}
.arcade-home .arcade-tile{--tile-edge:#e5a84c;--tile-back:#a96b24;position:relative;isolation:isolate;overflow:visible;display:flex;align-items:center;justify-content:center;gap:12px;min-width:0;min-height:0;width:100%;margin:0!important;padding:14px 15px!important;border:0!important;border-radius:0!important;background:none!important;box-shadow:none!important;text-decoration:none!important;filter:drop-shadow(0 4px 0 var(--tile-back)) drop-shadow(0 4px 9px #0007);text-align:left;color:#fff;transition:transform .12s,filter .15s}
.arcade-tile::before,.arcade-tile::after{content:'';position:absolute;inset:0;z-index:-1;pointer-events:none;clip-path:polygon(15px 0,100% 0,100% calc(100% - 17px),calc(100% - 17px) 100%,0 100%,0 15px)}
.arcade-tile::before{background:var(--tile-edge)}
.arcade-tile::after{inset:1.5px;background:var(--tile-face);clip-path:polygon(14px 0,100% 0,100% calc(100% - 16px),calc(100% - 16px) 100%,0 100%,0 14px)}
.arcade-home .arcade-start{--tile-edge:#ffe7a0;--tile-back:#89531a;--tile-face:repeating-linear-gradient(124deg,transparent 0 22px,#fff6c329 23px 34px,transparent 35px 48px) right center/46% 100% no-repeat,linear-gradient(122deg,#fff1ad 0%,#ffce57 47%,#eca22d 100%);min-height:94px;color:#33200c!important;justify-content:flex-start;padding:15px 18px!important;filter:drop-shadow(0 5px 0 #89531a) drop-shadow(0 0 14px #f4b33436)}
.arcade-tile .arcade-icon{display:grid;place-items:center;flex:0 0 auto;width:46px;height:46px;filter:drop-shadow(0 2px 2px #0005)}
.arcade-start .arcade-icon{width:56px;height:56px;color:#4b2a0a;filter:drop-shadow(0 1px 0 #fff8cc)}
.arcade-icon svg{display:block;width:100%;height:100%}
.arcade-copy{display:grid;gap:3px;min-width:0;text-align:inherit}
.arcade-copy strong{font-size:clamp(14px,4.2vw,20px);line-height:1.1;font-weight:950;letter-spacing:-.5px;font-style:italic;text-transform:uppercase;white-space:nowrap}
.arcade-start .arcade-copy{flex:1}.arcade-start .arcade-copy strong{font-size:clamp(23px,6.1vw,33px);letter-spacing:-1px}
.arcade-copy small{color:inherit;opacity:.9;font-size:11px;line-height:1.2;font-weight:600;white-space:normal}.arcade-start .arcade-copy small{color:#6b461b;opacity:1;font-size:12px}
.arcade-chevron{width:23px;height:23px;flex-shrink:0}
.arcade-home .arcade-pair .arcade-tile{flex-direction:column;text-align:center;gap:8px;min-height:120px;padding:12px 5px!important}
.arcade-home .arcade-join{--tile-edge:#cb76ff;--tile-back:#32124e;--tile-face:linear-gradient(135deg,transparent 36%,#ce60ff17 36% 44%,transparent 44% 64%,#ce60ff0c 64% 72%,transparent 72%),linear-gradient(145deg,#672897,#2b1646 85%);color:#f7dfff}
.arcade-home .arcade-shop{--tile-edge:#55dae5;--tile-back:#103c47;--tile-face:linear-gradient(135deg,transparent 36%,#61e4f014 36% 44%,transparent 44% 64%,#61e4f009 64% 72%,transparent 72%),linear-gradient(145deg,#185569,#142437 85%);color:#d2faff}
.arcade-join .arcade-icon{color:#e6b8ff}.arcade-shop .arcade-icon{color:#83e8f1}
.arcade-home .arcade-tile:not(:disabled):active{transform:translateY(3px) scale(.99);filter:drop-shadow(0 1px 0 var(--tile-back)) brightness(.96)}
.arcade-home .arcade-tile:focus-visible{outline:2px solid #fff;outline-offset:4px}
@media(hover:hover){.arcade-home .arcade-tile:not(:disabled):hover{filter:drop-shadow(0 5px 0 var(--tile-back)) brightness(1.13)}}
.arcade-eq{display:flex;align-items:center;justify-content:center;height:20px;gap:4px;margin:0;overflow:hidden;opacity:.58;pointer-events:none}
.arcade-eq i{flex:0 1 4px;height:var(--h);border-radius:3px;background:linear-gradient(#c950f2,#46d9ef);animation:arcade-wave 1.65s ease-in-out infinite alternate;animation-delay:calc(var(--i)*-83ms)}
@keyframes arcade-wave{from{transform:scaleY(.5)}to{transform:scaleY(1)}}
.card{background:linear-gradient(145deg,#241a38,#151224 88%);border-color:#8861ac70;box-shadow:inset 0 1px #ffffff0f,0 8px 26px #05030d66}
button:not(.arcade-tile,.bell,.hamburger,.header-back,.mini),a.btn{border-radius:9px 9px 17px 9px;letter-spacing:.05px}
button.gold:not(.arcade-tile,.bell),a.btn.gold{background:linear-gradient(125deg,#fff2b0,#ffcf61 56%,#e9a43c)!important;border-color:#ffe8a5!important;box-shadow:0 3px 0 #976324,0 5px 14px #f4b93820,inset 0 1px #fff8!important}
button:not(.gold,.outline,.good,.danger,.bell,.arcade-tile,.hamburger,.header-back,.mini),a.btn:not(.gold,.outline,.good,.danger){background:linear-gradient(135deg,#673296,#3d205e);border-color:#be7ded}
.shop-tile{background:linear-gradient(135deg,#302040,#181425);border-color:#916cb5;box-shadow:inset 0 1px #fff1,0 5px 18px #0005}
.shop-tile.ultimate{border-color:#e8bc66;background:linear-gradient(145deg,#392c37,#1a1529)}
body.game-fit #app>.card{background:linear-gradient(145deg,#281b3e,#151325 90%);border-color:#8e65b47a}
body.game-fit #app>.card:has(.bell){background:radial-gradient(ellipse at 50% 45%,#6e25804a,transparent 70%),#151124}
body.game-fit #app .bell:not(:disabled){box-shadow:0 0 12px #46e8ff99,0 0 24px #d959f866,inset 0 0 22px #edc17666!important}
body[data-view=home][data-customer=owner] footer{padding-top:6px;margin-top:auto}
body[data-view=home][data-customer=owner] footer .legal-nav{padding:0 0 2px;gap:0 12px!important}
body[data-view=home][data-customer=owner] footer .legal-nav a{min-height:36px!important;font-size:11px!important}
@media(max-width:350px){.arcade-home .arcade-actions{gap:9px}.arcade-home .arcade-start{min-height:79px;padding:10px 12px!important;gap:8px}.arcade-start .arcade-icon{width:44px;height:44px}.arcade-home .arcade-pair .arcade-tile{min-height:100px;gap:5px;padding:9px 4px!important}.arcade-pair .arcade-icon{width:36px;height:36px}.arcade-pair .arcade-copy strong{font-size:14px}.arcade-eq{height:15px}.arcade-copy small{font-size:10px}}
@media(max-height:650px) and (orientation:portrait){.arcade-home .brand-hero .logo-heading img{max-height:24dvh!important}.arcade-home .arcade-actions{gap:9px}.arcade-home .arcade-start{min-height:80px}.arcade-home .arcade-pair .arcade-tile{min-height:100px}.arcade-eq{height:14px}}
@media(max-height:520px) and (orientation:landscape){.arcade-home{grid-template-columns:minmax(0,.8fr) minmax(0,1.2fr);max-width:800px;gap:14px;align-items:center}.arcade-home .brand-hero .logo-heading img{max-height:43dvh!important}.arcade-home .arcade-actions{gap:7px}.arcade-home .arcade-start{min-height:62px;padding:8px 12px!important}.arcade-start .arcade-icon{width:39px;height:39px}.arcade-home .arcade-pair .arcade-tile{min-height:80px;padding:6px 4px!important;gap:3px}.arcade-pair .arcade-icon{width:29px;height:29px}.arcade-home .arcade-actions h2{font-size:21px;margin:0}.arcade-eq{height:12px}}
@media(prefers-reduced-motion:reduce){.arcade-eq i{animation:none!important}.arcade-tile{transition:none!important}}
'''

def main():
    patches={'web/app.js':patch_app,'web/index.html':patch_index,'web/hulp.html':patch_help,'web/informatie.html':patch_information,'web/herroepen.html':patch_withdraw,'web/style.css':patch_css,'web/sw.js':patch_sw,'admin.py':patch_admin,'web/beheer.html':patch_beheer,'payments.py':patch_payments,'server.py':patch_server}
    # Read and validate all sources before writing any file.
    result={name:fn((ROOT/name).read_text(encoding='utf-8')) for name,fn in patches.items()}
    for name,fn in {'web/app.js':patch_game_app,'web/index.html':patch_game_index,'web/style.css':patch_game_css,'server.py':patch_game_server}.items():
        result[name]=fn(result[name])
    for name,fn in {'web/app.js':patch_party_app,'web/informatie.html':patch_party_info,'web/hulp.html':patch_party_help,'web/style.css':patch_party_css}.items():
        result[name]=fn(result[name])
    result['web/app.js']=patch_dj_steps(result['web/app.js'])
    result['web/style.css']=patch_dj_css(result['web/style.css'])
    for name,fn in {'web/app.js':patch_optional_dj_app,'server.py':patch_optional_dj_server,'web/informatie.html':patch_optional_dj_info,'web/hulp.html':patch_optional_dj_help,'web/style.css':patch_optional_dj_css}.items():
        result[name]=fn(result[name])
    for name,fn in {'web/app.js':patch_dj_setup_app,'server.py':patch_dj_setup_server,'web/style.css':patch_dj_setup_css}.items():
        result[name]=fn(result[name])
    result['web/index.html']=result['web/index.html'].replace('v=1.0-game1','v=1.0-game6')
    for name in ('web/informatie.html','web/hulp.html'):
        result[name]=result[name].replace('v=1.0-game4','v=1.0-game6')
    result['web/sw.js']=replace(result['web/sw.js'],'kroegbaas-static-v1.0','kroegbaas-static-v1.0-game6')
    result['catalog.json']=patch_music_catalog((ROOT/'catalog.json').read_text(encoding='utf-8'))
    for name,fn in {'web/app.js':patch_ux_app,'web/index.html':patch_ux_index,'web/style.css':patch_ux_css}.items():
        result[name]=fn(result[name])
    for name in ('web/index.html','web/app.js','web/sw.js','web/hulp.html','web/informatie.html','web/herroepen.html','web/beheer.html'):
        if name in result: result[name]=result[name].replace('1.0-game6','1.1-ux1')
    for name,fn in {'server.py':patch_gameplay_server,'web/app.js':patch_gameplay_app,'web/style.css':patch_gameplay_css,'admin.py':patch_gameplay_admin,'web/beheer.html':patch_gameplay_adminhtml}.items():
        result[name]=fn(result[name])
    result['web/hulp.html']=result['web/hulp.html'].replace('De DJ activeert de bellen op zijn eigen telefoon.','De DJ activeert de bellen en beoordeelt antwoorden op het gekoppelde station of zijn eigen telefoon.')
    result['web/beheer.js']=patch_gameplay_adminjs((ROOT/'web/beheer.js').read_text(encoding='utf-8'))
    for name in ('web/index.html','web/app.js','web/sw.js','web/hulp.html','web/informatie.html','web/herroepen.html','web/beheer.html'):
        if name in result:result[name]=result[name].replace('1.1-ux1','1.2-play1')
    result['web/beheer.html']=result['web/beheer.html'].replace('/beheer.js?v=18','/beheer.js?v=1.2')
    for name,fn in {'registry.py':patch_commercial_registry,'SUPABASE.sql':patch_commercial_sql}.items():
        result[name]=fn((ROOT/name).read_text(encoding='utf-8'))
    for name,fn in {'server.py':patch_commercial_server,'payments.py':patch_commercial_payments,'admin.py':patch_commercial_admin,'web/beheer.html':patch_commercial_adminhtml,'web/beheer.js':patch_commercial_adminjs,'web/index.html':patch_commercial_index,'web/app.js':patch_commercial_app,'web/style.css':patch_commercial_css,'web/informatie.html':patch_commercial_info}.items():
        result[name]=fn(result[name])
    for name in ('web/index.html','web/app.js','web/sw.js','web/hulp.html','web/informatie.html','web/herroepen.html','web/beheer.html'):
        if name in result:result[name]=result[name].replace('1.2-play1','1.3-commercial1').replace('/beheer.js?v=1.2','/beheer.js?v=1.3').replace('/style.css?v=1.0','/style.css?v=1.3-commercial1')
    result['web/app.js']=patch_design_app(result['web/app.js'])
    result['web/index.html']=patch_design_index(result['web/index.html'])
    for name in ('web/hulp.html','web/informatie.html','web/herroepen.html'):
        result[name]=patch_design_public(result[name])
    result['web/beheer.html']=patch_design_admin(result['web/beheer.html'])
    result['web/style.css']+=DESIGN_CSS
    import re
    for name in ('web/index.html','web/hulp.html','web/informatie.html','web/herroepen.html','web/beheer.html'):
        result[name]=re.sub(r'style\.css\?v=[^"\s]+','style.css?v=1.4-design1',result[name])
    for name in ('web/index.html','web/app.js','web/sw.js'):
        result[name]=result[name].replace('1.3-commercial1','1.4-design1')
    result['web/app.js']=patch_fit_game(result['web/app.js'])
    result['web/style.css']+=FIT_GAME_CSS
    for name in ('web/index.html','web/app.js','web/sw.js','web/hulp.html','web/informatie.html','web/herroepen.html','web/beheer.html'):
        result[name]=result[name].replace('1.4-design1','1.5-fit1')
    for name in ('web/hulp.html','web/informatie.html','web/herroepen.html'):
        result[name]=patch_nightlife_public(result[name])
    result['web/beheer.html']=replace(result['web/beheer.html'],'<meta name="viewport" content="width=device-width,initial-scale=1">','<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#100922"><meta name="color-scheme" content="dark">')
    result['web/index.html']=replace(result['web/index.html'],'<meta name="theme-color" content="#100922">','<meta name="theme-color" content="#100922"><meta name="color-scheme" content="dark">')
    result['web/app.js']=patch_nightlife_app(result['web/app.js'])
    result['server.py']=replace(result['server.py'],"'sing':('Zing ’m mee!','Maak de volgende tekstregel af: zing of zeg deze hardop.',4)","'sing':('Zing ’m mee!','Maak de volgende tekstregel af: zing of zeg deze hardop.',2)")
    result['web/style.css']+=NIGHTLIFE_CSS
    for name in ('web/index.html','web/app.js','web/sw.js','web/hulp.html','web/informatie.html','web/herroepen.html','web/beheer.html'):
        result[name]=result[name].replace('1.5-fit1','1.6-night1')
    result['web/app.js']=patch_arcade_app(result['web/app.js'])
    result['web/style.css']+=ARCADE_CSS
    for name in ('web/index.html','web/app.js','web/sw.js','web/hulp.html','web/informatie.html','web/herroepen.html','web/beheer.html'):
        result[name]=result[name].replace('1.6-night1','1.7-arcade1')
    for name,s in result.items():
        (ROOT/name).write_text(s,encoding='utf-8')
        print('Updated:',name)
    print('Kroegbaas v1.7 cumulative arcade update applied.')

if __name__=='__main__':main()
