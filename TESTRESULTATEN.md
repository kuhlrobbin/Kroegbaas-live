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
