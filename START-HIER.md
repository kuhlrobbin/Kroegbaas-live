# KROEGBAAS LIVE — webapp proefversie 0.1

Een mobiele browsergame van De Tapkar. De frontend en realtime server gebruiken geen permanente database. De app is ook optioneel te installeren als PWA op een HTTPS-adres. Een internetverbinding (of tijdens lokaal testen een gezamenlijk netwerk) blijft nodig.

## 1. Snel lokaal testen

Installeer Python 3.12 of nieuwer. Open een terminal in deze map:

```sh
python -m pip install -r requirements.txt
# macOS/Linux
KB_DEMO=1 python server.py
# Windows PowerShell (in plaats van de vorige regel)
$env:KB_DEMO='1'; python server.py
```

Open `http://localhost:8080` op de computer. Voor andere apparaten op hetzelfde lokale netwerk: open `http://<lokaal-ip-van-computer>:8080` (gebruik bijvoorbeeld ipconfig op Windows). Gebruik dit netwerkadres ook op de organiserende telefoon, zodat de QR-code naar het bereikbare adres verwijst. Mogelijk moet de lokale firewall TCP 8080 toelaten. Niet rechtstreeks op internet blootstellen. Voor een test met 3 spelers kun je ook drie afzonderlijke browserprofielen of tabbladen openen. Voor PWA-installatie op telefoons is HTTPS vereist.

## 2. Online test (Netlify + realtime server)

**Alleen de webmap naar Netlify uploaden is onvoldoende**: een losse statische website kan de live spelstatus niet zelfstandig synchroniseren. Gebruik één langlopende serverinstantie die WebSockets ondersteunt (Dockerfile inbegrepen). Voor een test is `KB_DEMO=1` nodig. De Dockerfile staat standaard op `KB_DEMO=0` (beperkt proefspel).

Makkelijkste: host de hele applicatie via de Dockerfile; deze server serveert óók de webapp, dus Netlify is dan niet nodig. Geef deze host een publiek HTTPS-adres. De standaardinstelling `web/config.js` werkt op hetzelfde domein.

Wil je Netlify behouden voor de frontend:
1. Deploy deze map als één serverinstantie met de Dockerfile op een geschikte WebSocket-host.
2. Zet de HTTPS-server-URL en de publieke HTTPS-website in `web/config.js`, zonder afsluitende slash. Voorbeeld (vervang beide voorbeeldadressen): `window.KB_CONFIG={server:"https://live.example.com",publicUrl:"https://spel.example.com"};`
3. Stel `KB_ORIGINS=https://spel.example.com` op de server in (kommagelijst indien nodig). De WebSocket accepteert dan alleen die browser-origin; dit is geen vervanging van serverautorisatie.
4. Publiceer `web/` op Netlify. `netlify.toml` geeft dezelfde publish-map aan voor een Git-deploy.
5. Test drie tot twaalf echte telefoons op wifi én mobiel internet, QR-link, terugkeer na muziek-app, vergrendeld scherm en reconnect. Gebruik HTTPS/WSS.

Gebruik voor een online demo geen productiebetalingen. Stel een tijdslimiet en beperk wie toegang tot de demo heeft. De server is een prototype, niet gehard tegen grootschalig misbruik.

## 3. Wat is gebouwd?

- 3–12 spelers, individuele bijnamen, QR en zescijferige spelcode, gastdeelname zonder account.
- Tijdelijke lobby, servergestuurde bel (eerste bericht dat de server ontvangt), verborgen antwoord op de DJ-telefoon, goed/fout en herkansing voor anderen.
- Elke ronde een andere DJ, iedereen even vaak; automatisch gekozen rondeaantal, afhankelijk van spelers, speelduur en beschikbare tracks.
- 100 munten in totaal (5 startmunten per speler), winst, verlies, diefstal, duels, finale en gedeelde winst bij gelijkstand.
- 8 seconden tussenstand, daarna automatisch de volgende DJ. De DJ opent en bedient de muziek handmatig. Een speler hoeft niet te zingen.
- Catalogus met 204 titel/artiest-combinaties; links naar zoekresultaten in Spotify en YouTube. Deze links zijn geen geverifieerde specifieke opnames en bevatten geen audio.
- Reconnect zolang de tijdelijke lobby bestaat; sessietoken in sessionStorage. Geen permanente opslag van spelers, scores, spelgeschiedenis of e-mail in de app. Werkgeheugen is vluchtig; lege/eindlobby's verlopen na ca. 15 minuten (plus maximaal een minuut opruiminterval), overige inactieve lobby's na ca. 2 uur. Bij het afsluiten van een spel door de host wordt de lobby direct verwijderd. Bij serverherstart zijn alle lobby's weg. Hostingpartijen kunnen technische gegevens verwerken.
- Origineel Tapkar-logo en neon-UI, geïnspireerd op de render; niet pixel-identiek aan de conceptafbeelding.
- Optioneel PWA-manifest en statische cache (geen offline multiplayer, geen speldata in cache).

## 4. Aankopen: nog NIET live

De prijs €9,95 is een voorstel. De koopknop is een demonstratiescherm; er wordt geen betaling gestart of geaccepteerd. Geen Mollie- of SMTP-sleutels meegeleverd. `KB_TEST_SECRET` is uitsluitend een testhaak voor serverlicenties en mag niet voor openbare productie gebruikt worden. Bij `KB_DEMO=0` zonder licentie krijgt iedere host alleen één DJ-beurt per persoon. De client bevat geen manier om een productielicentie te activeren.

Beoogde vervolgstap: Mollie als externe aankoopregistratie (betaalmetadata bevat aankoopkenmerk), e-mailverificatie en herstel via de betaalreferentie, servercontrole op betaalstatus, terugbetalingen en chargebacks. Eén actieve hostsessie en lobby per aankoop in RAM. Na herstart vervallen sessies; opnieuw verifiëren. Voor een herstelprocedure uitsluitend op basis van e-mail moet eerst een betrouwbare zoekmethode bij de betaalprovider worden vastgesteld. Geen eigen database. Zonder permanente apparaatregistratie kan bewust om beurten delen niet volledig worden verhinderd. Aankoopdata bij de betaalprovider en administratie blijven wel noodzakelijk. Voor productie zijn ook rate limits, privacytekst, voorwaarden, foutafhandeling en wettelijke aankoopvereisten nodig.

## 5. Muziek en commercialisering

De testapp opent handmatig externe zoeklinks. Automatisch starten, pauzeren, volume en terugkeer vanuit de muziekapp zijn niet geïntegreerd. Het gebruik van Spotify/YouTube voor een commercieel muziekspel moet vóór verkoop worden getoetst aan de actuele dienstvoorwaarden, muziekrechten en eventuele licentievereisten. Geen claim dat dit commercieel is toegestaan. Betaalde verkoop blijft uitgeschakeld.

## 6. Tests

`KB_DEMO=1 python tests/test_live.py` test servergestuurde multiplayer. `python tests/test_browser.py` vereist Playwright en Chromium (pas het executable_path zo nodig aan). De serverproef met 12 WebSockets is geslaagd. JavaScript-syntaxcontrole is geslaagd. De browsertest kon in de bouwomgeving niet draaien doordat de browser lokaal verkeer blokkeerde (ERR_BLOCKED_BY_ADMINISTRATOR). De daadwerkelijke mobiele layout, PWA-installatie en verbinding op verschillende netwerken moeten nog op echte apparaten worden gecontroleerd. De app is nog niet online gepubliceerd en niet gereed voor commerciële lancering.
