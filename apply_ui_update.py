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
    s=replace(s,"${button('mainmenu','⌂  Hoofdmenu','outline')}</nav>","${!S.host&&S.phase!=='end'?button('leaveGame','Spel verlaten','outline'):''}${button('mainmenu','⌂  Hoofdmenu','outline')}</nav>")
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
    for name,s in result.items():
        (ROOT/name).write_text(s,encoding='utf-8')
        print('Updated:',name)
    print('Kroegbaas v1.0 DJ setup, station and music catalog update applied. Payment and database logic unchanged.')

if __name__=='__main__':main()
