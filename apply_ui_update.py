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
function sourceOptions(source){return `<option value="manual" ${source==='manual'?'selected':''}>Eigen muziekbron</option><option value="spotify" ${source==='spotify'?'selected':''}>Spotify (privégebruik)</option><option value="youtube" ${source==='youtube'?'selected':''}>YouTube (privégebruik)</option>`}
function sourceSelect(source='manual'){return `<label for="source">Muziekbron</label><select id="source">${sourceOptions(source)}</select><p class="small">De DJ speelt zelf muziek af via een bron die voor de situatie is toegestaan.</p>`}
function trackQuery(t){return encodeURIComponent(t.artist+' '+t.title)}
function externalTrackURL(t,source){const q=trackQuery(t);return source==='spotify'?'https://open.spotify.com/search/'+q:source==='youtube'?'https://www.youtube.com/results?search_query='+q:''}
function ownSourceURL(t,template){try{const u=new URL(String(template).trim().replaceAll('{query}',trackQuery(t)));return u.protocol==='https:'&&!u.username&&!u.password?u.href:''}catch{return ''}}
function readOwnSource(){try{return localStorage.getItem('kb-own-music-source')||''}catch{return ''}}
function setOwnSource(){const prev=readOwnSource(),v=prompt('Webadres van je eigen muziekbron (https://). Gebruik eventueel {query} in een zoekadres om artiest en titel vooraf in te vullen. Laat leeg voor handmatig zoeken.',prev);if(v===null)return null;if(v.trim()&&!ownSourceURL(S.track,v)){notice('Gebruik een geldig https://-adres zonder gebruikersnaam of wachtwoord.');return null}saveLocal('kb-own-music-source',v.trim());return v.trim()}
function openOwnSource(){if(!gameVisible()||S.me!==S.dj||!S.track)return;let template=readOwnSource();if(!template){template=setOwnSource();if(template===null)return}const url=ownSourceURL(S.track,template);if(url){window.open(url,'_blank','noopener,noreferrer');if(template.includes('{query}'))return}const query=S.track.artist+' '+S.track.title;try{navigator.clipboard.writeText(query).then(()=>notice('Artiest en titel gekopieerd. Zoek hiermee in je eigen muziekbron.')).catch(()=>prompt('Zoek dit nummer in je eigen muziekbron:',query))}catch{prompt('Zoek dit nummer in je eigen muziekbron:',query)}}
'''
TRACK_FUNCTION = r'''function track(){let t=S.track;if(!t)return '';const url=externalTrackURL(t,S.source);return `<div class="record"></div><p class="eyebrow">Alleen de DJ ziet dit</p><h3>${esc(t.title)}</h3><p>${esc(t.artist)}</p>${url?`<a class="btn gold music-source-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer">♫ Open ${S.source==='spotify'?'Spotify':'YouTube'}</a>`:button('openOwnSource','♫ Open je muziekbron','gold')+button('editOwnSource','Eigen muziekbron instellen','outline')}<p class="small">${url?'De zoekopdracht staat klaar. Kies het juiste nummer en speel het zelf af.':'Gebruik je eigen muziekbron. Stel indien gewenst een webadres in.'} Gebruik alleen een bron die voor jouw situatie is toegestaan.</p>`}'''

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
    s=replace(s,"let wizardStep=0,wizardState={gameMode:'classic',", "let wizardStep=0,wizardState={source:'manual',gameMode:'classic',")
    s=replace(s,"<h2>Kies jouw muziek</h2><p class=\"small\">Selecteer één of meer pakketten", "<h2>Kies jouw muziek</h2>${sourceSelect(wizardState.source)}<p class=\"small\">Selecteer één of meer pakketten")
    s=replace(s,"else wizardState.genres=Array.from(root.querySelectorAll('input[name=genre]:checked'),x=>x.value)","else{wizardState.source=$('source').value;wizardState.genres=Array.from(root.querySelectorAll('input[name=genre]:checked'),x=>x.value)}")
    s=replace(s,"trial?'<p class=\"small\">Maximaal 12 nummers, geen aankoop of account nodig.</p>'", "trial?'<p class=\"small\">Maximaal 12 nummers, geen aankoop of account nodig.</p>'+sourceSelect(wizardState.source)")
    s=replace(s,"extra.trial=true;extra.gameMode='classic'", "extra.trial=true;extra.gameMode='classic';extra.settings={source:$('source').value}")
    s=replace(s,"<label for=\"source\">Muziekbron (zelf afspelen)</label><select id=\"source\"><option value=\"manual\" ${S.source==='manual'?'selected':''}>Eigen toegestane muziekbron</option>${S.demo?`<option value=\"youtube\" ${S.source==='youtube'?'selected':''}>YouTube (privégebruik)</option><option value=\"spotify\" ${S.source==='spotify'?'selected':''}>Spotify (privégebruik)</option>`:''}</select>", "${sourceSelect(S.source)}")
    s=replace(s,"JSON.stringify({gameMode:S.gameMode,djMode:S.djMode,minutes:S.minutes,", "JSON.stringify({source:S.source,gameMode:S.gameMode,djMode:S.djMode,minutes:S.minutes,")
    # The catalog has titles and artists only: links are external search URLs.
    start=s.index('function track(){');end=s.index('\nlet drafts={};',start)
    s=s[:start]+TRACK_FUNCTION+s[end:]
    s=replace(s,"bind('copyTrack',async()=>{try{await navigator.clipboard.writeText(S.track.artist+' '+S.track.title);notice('Artiest en titel gekopieerd.')}catch{notice('Kopiëren niet beschikbaar; zoek handmatig.')}});", "bind('openOwnSource',openOwnSource);bind('editOwnSource',()=>{if(gameVisible()&&S.me===S.dj&&S.track)setOwnSource()});")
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
.open-lobby-tile[hidden]{display:none!important}.open-lobby-tile small{font-size:11px;letter-spacing:1px;color:#f5eaff}.open-lobby-tile:focus-visible{outline:2px solid #ffce55;outline-offset:2px}.music-source-link{display:block;width:100%;text-align:center;box-sizing:border-box}.music-source-link:focus-visible{outline:2px solid #ffce55;outline-offset:2px}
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
    return s.replace('style.css?v=1.0"','style.css?v=1.0-game2"')


def patch_party_help(s):
    s=replace(s,'<summary>Wat heb ik nodig?</summary><p>Iedere speler', '<summary>Wat heb ik nodig?</summary><p>Alle deelnemers zijn bij elkaar op dezelfde locatie en moeten dezelfde muziek kunnen horen. Het is een gezelschapsspel, geen spel voor deelname op afstand. Iedere speler')
    return s.replace('style.css?v=1.0"','style.css?v=1.0-game2"')


def patch_party_css(s):
    return s+"\n/* Samen op locatie */\n.party-intro{font-size:.95rem;line-height:1.45;margin:8px auto 10px;max-width:36rem}.party-intro strong{color:inherit}.party-note{font-size:.9rem;line-height:1.45;margin:8px 0 14px}\n"


def main():
    patches={'web/app.js':patch_app,'web/index.html':patch_index,'web/hulp.html':patch_help,'web/informatie.html':patch_information,'web/herroepen.html':patch_withdraw,'web/style.css':patch_css,'web/sw.js':patch_sw,'admin.py':patch_admin,'web/beheer.html':patch_beheer,'payments.py':patch_payments,'server.py':patch_server}
    # Read and validate all sources before writing any file.
    result={name:fn((ROOT/name).read_text(encoding='utf-8')) for name,fn in patches.items()}
    for name,fn in {'web/app.js':patch_game_app,'web/index.html':patch_game_index,'web/style.css':patch_game_css,'server.py':patch_game_server}.items():
        result[name]=fn(result[name])
    for name,fn in {'web/app.js':patch_party_app,'web/informatie.html':patch_party_info,'web/hulp.html':patch_party_help,'web/style.css':patch_party_css}.items():
        result[name]=fn(result[name])
    result['web/index.html']=result['web/index.html'].replace('v=1.0-game1','v=1.0-game2')
    result['web/sw.js']=replace(result['web/sw.js'],'kroegbaas-static-v1.0','kroegbaas-static-v1.0-game2')
    for name,s in result.items():
        (ROOT/name).write_text(s,encoding='utf-8')
        print('Updated:',name)
    print('Kroegbaas v1.0 gameplay update applied. Payment and database logic unchanged.')

if __name__=='__main__':main()
