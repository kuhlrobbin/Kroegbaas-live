/* Kroegbaas GA4 — optional first-party consent; no advertising features.
 * No Google code or network requests until consent is granted.
 * Only public, allowlisted URLs are measured. Never add emails, codes,
 * payment proofs, device IDs or other user data to analytics events.
 */
(() => {
  'use strict';
  const ID = 'G-EB4VPS5C63';
  const KEY = 'kb-analytics-consent-v1';
  const HOST = 'kroegbaas.de-tapkar.nl';
  const pages = new Set(['/', '/index.html', '/informatie.html', '/hulp.html']);
  const campaignKeys = new Set(['utm_source','utm_medium','utm_campaign','utm_content','utm_term','utm_id']);
  const clickKeys = new Set(['fbclid','ttclid','gclid','msclkid','igshid']);
  const publicFlags = new Set(['shop','checkout','daily','rules','preferences']);
  const infoAnchors = new Set(['#privacy','#prijzen','#contact','#voorwaarden','#herroepen','#start','#verbinding','#aankopen']);
  const origin = 'https://' + HOST;
  const initial = new URL(location.href);
  if (initial.origin !== origin || !pages.has(initial.pathname)) return;

  // Unknown URL parameters/fragments may contain invitation or activation secrets.
  // Never load a third-party tag on such an entry, even with earlier consent.
  function safeURL(url) {
    if (url.origin !== origin || !pages.has(url.pathname)) return false;
    if (url.hash && (url.pathname === '/' || url.pathname === '/index.html' || !infoAnchors.has(url.hash))) return false;
    for (const [k,v] of url.searchParams) {
      if (campaignKeys.has(k)) {
        if (!/^[a-zA-Z0-9._~ -]{1,100}$/.test(v)) return false;
      } else if (clickKeys.has(k)) {
        if (!/^[a-zA-Z0-9._~-]{1,500}$/.test(v)) return false;
      } else if (!(publicFlags.has(k) && v === '1')) return false;
    }
    return true;
  }
  const eligible = safeURL(initial);
  let pref = '';
  try { pref = localStorage.getItem(KEY) || ''; } catch {}
  if (!['granted','denied'].includes(pref)) pref = '';
  let started = false, firstView = true, lastView = '', banner;
  const denied = {analytics_storage:'denied',ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied'};
  const granted = {...denied,analytics_storage:'granted'};
  function allowed() {
    try { return eligible && pref === 'granted' && safeURL(new URL(location.href)); } catch { return false; }
  }
  function cleanReferrer() {
    try {
      const url = new URL(document.referrer);
      return ['https:','http:'].includes(url.protocol) ? url.origin + '/' : '';
    } catch { return ''; }
  }
  const isReturn = initial.searchParams.get('checkout') === '1';
  function initialLocation() {
    const url = new URL(initial.pathname, origin);
    for (const [k,v] of initial.searchParams) if (campaignKeys.has(k)) url.searchParams.set(k,v);
    return url.href;
  }
  const views = {home:['/','Hoofdmenu'],buy:['/scherm/spellenwinkel','Spellenwinkel'],solo:['/scherm/kraak-de-hit','Kraak de Hit'],create:['/scherm/spel-aanmaken','Spel aanmaken'],trial:['/scherm/proberen','Proberen'],join:['/scherm/deelnemen','Deelnemen'],rules:['/scherm/spelregels','Spelregels']};
  function currentView() {
    if (initial.pathname === '/informatie.html') return ['/informatie.html','Informatie'];
    if (initial.pathname === '/hulp.html') return ['/hulp.html','Hulpcentrum'];
    const view = document.body?.dataset.view || (initial.searchParams.has('shop') || isReturn ? 'buy' : 'home');
    return Object.prototype.hasOwnProperty.call(views,view) ? views[view] : null;
  }
  function pageDetails(view) {
    const [path,title] = view || ['/','De Kroegbaas'];
    const u = new URL(path, origin);
    if (firstView) for (const [k,v] of initial.searchParams) if (campaignKeys.has(k)) u.searchParams.set(k,v);
    return {page_location:u.href,page_title:title,page_referrer:firstView?(isReturn?'':cleanReferrer()):origin+(lastView||'/'),...(isReturn?{ignore_referrer:true}:{})};
  }
  function queue() {
    window.dataLayer = window.dataLayer || [];
    if (!window.gtag) window.gtag = function(){ window.dataLayer.push(arguments); };
  }
  function sendView() {
    if (!started || !allowed()) return;
    const view = currentView();
    if (!view || view[0] === lastView) return;
    window.gtag('event','page_view',{send_to:ID,...pageDetails(view)});
    lastView = view[0];
    firstView = false;
  }
  function start() {
    if (!allowed()) return;
    window['ga-disable-'+ID] = false;
    queue();
    if (!started) {
      window.gtag('consent','default',denied);
      window.gtag('consent','update',granted);
      window.gtag('js',new Date());
      window.gtag('config',ID,{
        send_page_view:false, allow_google_signals:false, allow_ad_personalization_signals:false,
        cookie_domain:HOST,cookie_prefix:'kb',cookie_expires:15552000,
        page_location:initialLocation(),page_referrer:isReturn?'':cleanReferrer(),
        ...(isReturn?{ignore_referrer:true}:{})
      });
      const script = document.createElement('script');
      script.async = true;
      script.src = 'https://www.googletagmanager.com/gtag/js?id='+ID;
      started = true;
      document.head.append(script);
    } else {
      window.gtag('consent','update',granted);
    }
    sendView();
  }
  function removeCookies() {
    try {
      for (const entry of document.cookie.split(';')) {
        const name = entry.split('=')[0].trim();
        if (!/^(?:_?kb_ga(?:_[a-zA-Z0-9]+)?)$/.test(name)) continue;
        document.cookie = name+'=; Max-Age=0; Path=/; Secure; SameSite=Lax';
        document.cookie = name+'=; Max-Age=0; Path=/; Domain='+HOST+'; Secure; SameSite=Lax';
      }
    } catch {}
  }
  function choose(choice) {
    pref = choice;
    try { localStorage.setItem(KEY,choice); } catch {}
    if (banner) banner.hidden = true;
    if (choice === 'granted') start();
    else {
      window['ga-disable-'+ID] = true;
      if (started) window.gtag('consent','update',denied);
      removeCookies();
      lastView = '';
    }
  }

  function track(name, data) {
    // All purchase/checkout fields are constructed by the server, not from account data.
    try {
      if (!started || !allowed() || !data || data.currency !== 'EUR' || !Number.isFinite(data.value) || data.value <= 0 ||
          !Array.isArray(data.items) || data.items.length !== 1) return;
      const item = data.items[0];
      if (!item || typeof item.item_name !== 'string' || typeof item.item_id !== 'string' ||
          item.quantity !== 1 || item.price !== data.value) return;
      const payload = {
        send_to:ID, currency:'EUR', value:data.value,
        items:[{item_name:item.item_name,item_id:item.item_id,price:item.price,quantity:1}],
        page_location:new URL('/scherm/spellenwinkel',origin).href,
        page_title:'Spellenwinkel',page_referrer:isReturn?'':cleanReferrer(),
        ...(isReturn?{ignore_referrer:true}:{})
      };
      if (name === 'purchase') {
        if (typeof data.transaction_id !== 'string' || !/^kb_[a-f0-9]{64}$/.test(data.transaction_id)) return;
        payload.transaction_id = data.transaction_id;
      }
      window.gtag('event',name,payload);
    } catch {} // Analytics failures must never affect payment or gameplay.
  }
  // The funnel accepts only predefined event and product names. No room,
  // user, nickname, answer, score, purchase token or URL from gameplay is sent.
  const trialEvents = new Set(['trial_lobby','trial_start','trial_complete','trial_exit','trial_buy_click']);
  const trialGames = Object.freeze({solo:['/scherm/kraak-de-hit','Kraak de Hit'],classic:['/scherm/proberen','Het Kroegspel']});
  const productNames = new Set(['Kraak de Hit','Basis','Grote Kroegquiz','Ultimate','All-in','Hollands','Piratenhits / Geheime Zender','Feest & fout','60s–80s','90s & 00s','2010–nu','Kerst']);
  function funnel(event, product) {
    try {
      if (!started || !allowed()) return false;
      let page, detail;
      if (trialEvents.has(event) && Object.prototype.hasOwnProperty.call(trialGames,product)) {
        page = trialGames[product]; detail = {trial_game:product};
      } else if (event === 'product_selected' && productNames.has(product)) {
        page = views.buy; detail = {product_name:product};
      } else return false;
      window.gtag('event',event,{
        send_to:ID, page_location:new URL(page[0],origin).href, page_title:page[1],
        ...detail
      });
      return true;
    } catch { return false; }
  }
  window.KBAnalytics = Object.freeze({checkout:data=>track('begin_checkout',data),purchase:data=>track('purchase',data),funnel});

  function mount() {
    if (!document.body) return;
    // Keep an accessible, equally prominent yes/no choice and a permanent opt-out link.
    const style=document.createElement('style');
    style.textContent='.kb-analytics-banner{position:fixed;bottom:max(12px,env(safe-area-inset-bottom));right:12px;left:12px;margin:auto;max-width:460px;z-index:10000;background:#21182c;color:#fff;border:1px solid #9a72bd;border-radius:14px;padding:16px;box-shadow:0 6px 24px #0008;font:inherit}.kb-analytics-banner[hidden]{display:none!important}.kb-analytics-banner h2{font-size:17px;margin:0 0 7px}.kb-analytics-banner p{font-size:14px;line-height:1.45;margin:0 0 12px}.kb-analytics-actions{display:grid;grid-template-columns:1fr 1fr;gap:8px}.kb-analytics-actions button{background:#30243f;color:#fff;border:1px solid #a68bb9;font:inherit;font-weight:600;min-height:44px;padding:9px;border-radius:9px;white-space:normal}.kb-analytics-link{display:inline;padding:0!important;min-height:0!important;border:0!important;background:none!important;color:inherit!important;text-decoration:underline;font:inherit;cursor:pointer;box-shadow:none!important}';
    document.head.append(style);
    banner=document.createElement('section');
    banner.className='kb-analytics-banner';banner.hidden=true;
    banner.setAttribute('aria-label','Keuze voor statistieken');
    banner.innerHTML='<h2>Help De Kroegbaas verbeteren</h2><p>Met jouw toestemming gebruiken we Google Analytics voor bezoekersstatistieken en om te zien welke promoties werken. Je kunt ook zonder statistieken gewoon spelen. <a href="/informatie.html#privacy">Meer informatie</a>.</p><div class="kb-analytics-actions"><button type="button" data-choice="denied">Weigeren</button><button type="button" data-choice="granted">Toestaan</button></div>';
    banner.querySelectorAll('button[data-choice]').forEach(b=>b.addEventListener('click',()=>choose(b.dataset.choice)));
    document.body.append(banner);
    const footer=document.querySelector('footer .legal-nav') || document.querySelector('footer');
    if (footer) {
      const link=document.createElement('button');link.type='button';link.className='kb-analytics-link';link.textContent='Cookie-instellingen';
      link.addEventListener('click',()=>{banner.hidden=false;banner.querySelector('button').focus();});
      footer.append(link);
    }
    // Entry URLs with private data must never initialise GA on this document.
    if (!pref && eligible) banner.hidden=false;
    if (pref==='granted' && eligible) start();
    new MutationObserver(sendView).observe(document.body,{attributes:true,attributeFilter:['data-view']});
    window.addEventListener('storage',e=>{
      if(e.key!==KEY) return;
      pref=e.newValue==='granted'?'granted':'denied';
      if(pref==='granted')start();else{window['ga-disable-'+ID]=true;if(started)window.gtag('consent','update',denied);removeCookies();lastView='';}
      if(banner)banner.hidden=true;
    });
  }
  // Loaded at the end of body, before app.js. Restore consent synchronously so a
  // Mollie return can record a purchase independently of the render process.
  mount();
})();
