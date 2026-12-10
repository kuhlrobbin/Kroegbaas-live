# Kroegbaas Live – ontwikkelversie 0.1

## Lokaal testen
Installeer Python 3.12+ en voer uit: `python -m pip install -r requirements.txt`, daarna `python server.py`. Open http://localhost:8080. Voor andere telefoons op hetzelfde wifi-netwerk gebruik je het LAN-IP van de computer en poort 8080. Sta de poort toe in de firewall. De standaard demo accepteert geen echte betalingen en laat volledige spellen gratis testen. Gebruik geen demo als betaalde productieversie.

## Online testen
Deploy de Dockerfile op een hostingdienst die langdurige WebSocket-verbindingen ondersteunt. Gebruik één serverproces/replica; geen database, geen gedeelde opslag. Stel PORT in indien nodig. Voor volledige demo zet KB_DEMO=1; productie standaard KB_DEMO=0 (alleen proefspel zonder geldige testlicentie). Laat KB_TEST_SECRET leeg buiten besloten integratietests. Gebruik HTTPS/WSS. De server serveert ook de webapp, dus Netlify is optioneel. Voor Netlify: vul web/config.js in met HTTPS-serveradres en publieke Netlify-URL, zet KB_ORIGINS op de toegestane oorsprongen (komma-gescheiden), deploy met netlify.toml of upload de map web. Een statische Netlify-deploy alleen is niet voldoende.

## Native voorbereiding
Installeer Node.js en npm. `npm install`, `npx cap add android`, `npx cap add ios`, `npx cap sync`. Vul vooraf web/config.js in met de publieke HTTPS-server en publieke web-URL. Android vereist Android Studio/SDK; iOS vereist macOS/Xcode. Voeg native store billing toe en controleer de daadwerkelijke WebView origins. Er zijn nog geen ondertekende APK/AAB/IPA of store-publicaties. De Capacitor-configuratie is een startpunt, geen afgeronde native app.

## Nog nodig voor commerciële release
- Apple StoreKit / Google Play Billing: niet-verbruikbare aankoop, serververificatie, aankoopherstel en terugbetalingscontrole. Webbetalingen en e-mailverificatie zijn nog niet geïmplementeerd. Geen echte betaling mogelijk. Geen eigen database: aankoopregistratie bij provider; cross-platform herstel moet apart worden ontworpen en getest. De huidige HMAC-testlicentie is geen betaalbewijs. Een actieve lobby per geldige testlicentie wordt in RAM gecontroleerd; apparaatwissel en 30-dagen-login zijn nog niet geïmplementeerd.
- Muziek: catalogus met zoeklinks, geen audio, automatische pauze of streamingintegratie. DJ opent muziek extern en bedient handmatig. Controleer commerciële rechten, beschikbaarheid van nummers en storevoorwaarden voor publicatie.
- Privacyverklaring, voorwaarden, store-assets, native aankooptests, beveiligingsreview, rate limiting, belastingsproef en fysieke Android/iPhone-tests. IP-adressen kunnen door infrastructuur verwerkt worden. Bij serverherstart verdwijnen alle lobby's. Eerste bel is eerste bericht bij server, netwerkvertraging kan verschil maken. Speelduur is indicatief.

## Tests
`python tests/test_live.py` test 12 WebSocket-clients, limiet, autorisatie, antwoordgeheimhouding, eerste bel, fout/goed, muntenbehoud, automatische tussenstand, DJ-rotatie, reconnect, diefstal, duel, einde en verwijdering. Geslaagd in deze omgeving. `node --check web/app.js` geslaagd. Browserintegratietest `python tests/test_browser.py` vereist Playwright en Chromium; in deze omgeving blokkeert Chromium localhost met ERR_BLOCKED_BY_ADMINISTRATOR, dus geen geslaagde visuele/browsercontrole. Pas eventueel het Chromium-pad aan.
