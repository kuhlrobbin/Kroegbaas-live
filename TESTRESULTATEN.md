# Testresultaten v0.12

Uitgevoerd in lokale ontwikkelomgeving; geen externe accounts of echte betalingen gebruikt.

| Test | Resultaat |
|---|---|
| `tests/test_v12.py` | Geslaagd: e-mailcodes eenmalig, eigenaarbinding, wissel apparaat, hostslot, herstel na gesimuleerde herstart, giftbinding en upgrade, Mollie-webhook en ontvangstmail (providers nagebootst), herroepingsaanvraag, vaste DJ-overname en beslissingsrondes |
| `tests/test_100_ws.py` | Geslaagd: echte lokale 100 WebSocket-verbindingen, 99 antwoorden, 198 punten totaal, limiet, geheimhouding en gelijke feedback. De ronde is in deze test handmatig door de testserver afgesloten; automatische timer afzonderlijk getest. Niet op Render uitgevoerd. |
| `tests/test_v10.py` | Geslaagd: prijsberekening, aankoop, upgrades, gesimuleerde refund, licentie, pauze, correctie, rematch, ranglijst |
| `tests/test_v10_extra.py` | Geslaagd: oefenronde, hostovername, laat aansluiten |
| `tests/test_v09.py` | Geslaagd: 18 configuraties, muntbeloningen, Kroegendief, muntbehoud |
| `tests/test_dj_modes.py` | Geslaagd: 3, 8 en 12 verbindingen in beide DJ-modi |
| `tests/test_genre.py` | Geslaagd: 48 unieke piratenhits bij 3, 8 en 12 spelers |
| `tests/test_live.py` | Geslaagd: 12 spelers, limiet, autorisatie, eerste bel, score, DJ-rotatie, reconnect, timer (verkort voor test) |
| `tests/test_presence.py` | Geslaagd: offline/reconnect, verlaten, verwijderen en beëindigen |
| `tests/test_v07.py` | Geslaagd: 2/12 klassieke spelers en 13/100 quizdeelnemers in serverlogica |
| `tests/test_v08.py` | Geslaagd: gift, afzonderlijke quizrechten, Zing ’m mee |
| `tests/test_quiz_live.py` | Geslaagd: 2 verbindingen in beide DJ-modi, 13 quizverbindingen, echte 15-seconden deadline en te laat antwoord geweigerd |
| Python compilatie en `node --check` | Geslaagd |
| Catalogus | 800 unieke IDs en artiest/titel-combinaties; acht pakketten van 100. Spotify-afspeelbaarheid niet gecontroleerd. |
| Chromium/Playwright echte browserflow | Geblokkeerd door ontwikkelomgeving (`ERR_BLOCKED_BY_ADMINISTRATOR` bij lokale HTTP-navigatie). Mobiele visuele en fysieke tests nog open. |
| Echte Mollie / Resend / Render-belasting | Niet uitgevoerd; eerst configureren en end-to-end testen. |

Bij de grote-quiztest was een eerdere poging verlopen door ontbrekende testbroadcast en ongecoördineerde updates. Gebundelde quizbroadcasts en de gecorrigeerde test hebben daarna een geslaagde 100-verbindingenproef opgeleverd. Er is geen garantie op productiebelasting of latency.


# Update v0.14 — Responsive en nieuwe winkel

Vervang uitsluitend de bestanden in de onderstaande lijst als v0.13 al volledig is geïnstalleerd. Anders gebruik de complete ZIP. Upload het bestand in web/assets op de juiste plek. Render: Manual Deploy → Deploy latest commit. Geen wijzigingen in Environment nodig.

- web/app.js
- web/index.html
- web/style.css
- web/sw.js
- web/informatie.html
- web/herroepen.html
- web/assets/kroegbaas-logo-v14.webp (nieuw)

Desktop: breed hoofdmenu en twee kolommen in hostlobby; tablet: aangepaste indeling; telefoon: verticale layout; liggende telefoon: compacte ronde. Winkel: Basis/Ultimate bovenaan, genreillustraties, prijzen ook bij slot, aparte quiz, cadeaucodepaneel, akkoordtekst naast checkbox. Bedrijfsgegevens blijven publiek op informatie.html#contact; prijzen op informatie.html#prijzen. Logo met nieuwe bestandsnaam om oude cache te omzeilen. Cache v14.

Test: Chromium met inline assets en nagebootste servergegevens. Zes viewportformaten (320×640, 390×844, 768×1024, 1024×768, 1440×900, 844×390) voor hoofdmenu, winkel, lobby, bel, tussenstand en quiz; geen horizontale overflow of JavaScript-fouten. Informatie en herroepen op vier maten. Geen echte live browserverbinding, betalingen of e-mails getest (localhost-navigatie geblokkeerd). Backend, betaalcode, muziekcatalogus ongewijzigd. Safari/iOS en fysieke apparaten nog testen.

## v0.15
PASS: test_support.py (18 FAQ, links, Reply-To mock, 5 schermformaten); test_responsive.py (6 formaten); test_v12.py (server, licentie, betaling en mail met mocks). Geen echte Resend- of Mollie-transactie.

## v0.16
- `test_v16.py`: geslaagd, gastcheckout Basis/Ultimate, geen licentie vóór e-mailverificatie, alle acht uitbreidingen zonder geverifieerd Basis geblokkeerd, bewijs van ander e-mailadres geweigerd, geverifieerde uitbreidingsaankoop, dubbele aankoop geblokkeerd.
- `test_v12.py`: geslaagd (regressie, nagemaakte Mollie/Resend).
- `test_responsive.py`: geslaagd op zes schermformaten, inclusief gastcheckout en vergrendelde genres (nagebootste transportlaag).
- Echte betaal-/mailtest op Render niet uitgevoerd.

## v0.17 — opnieuw uitgevoerd
- `test_responsive.py`: geslaagd op zes schermformaten (320×640, 390×844, 768×1024, 1024×768, 1440×900, 844×390). Hoofdmenu, zes regelkaarten en navigatie via headerlogo, winkel, betaaloverzicht, cadeaucode zichtbaar, pakketwisseling met behoud van invoer, lobby, bel, ranglijst en quiz. Chromium met inline assets en nagebootste transportlaag.
- `test_support.py`: geslaagd op vijf schermformaten, FAQ, contactlinks, Reply-To met mock.
- `test_v16.py`: geslaagd: gastcheckout, alle acht uitbreidingen zonder Basis geblokkeerd, aankopen herstellen, directe lobby na simulatie van herstart met bestaand inlogbewijs, ongeldige/vervangen/uitgelogde tokens geweigerd in hetzelfde serverproces.
- `test_v12.py`: geslaagd: bestaande aankoop-, licentie-, mail-, gift-, tiebreak- en hostovernameproeven met nagebootste diensten.
- Geen echte Mollie/Resend-transacties of live Render-tests. Een serverherstart wist actieve spellen en de tijdelijke intrekkingslijst van inlogbewijzen. Spotify-catalogus en muziekrechten blijven niet geverifieerd.
