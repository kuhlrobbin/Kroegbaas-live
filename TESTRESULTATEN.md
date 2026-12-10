# Testresultaten v0.18

Uitgevoerd in lokale ontwikkelomgeving. Geen echte betaling, geen productie-deploy, geen onafhankelijke pentest. Mollie en Resend zijn in de nieuwe integratietest gesimuleerd; de server, HTTP, WebSockets en tijdelijke SQLite-testdatabase zijn werkelijk gebruikt.

| Test | Resultaat |
|---|---|
| `python -m py_compile *.py`; `node --check web/app.js`; `node --check web/beheer.js` | Geslaagd |
| `test_v18.py` | Geslaagd: live-gate, automatische OTP na betaling, apparaatbinding, 2 slots, geen zelfreset, duurzame intrekking, orderindex, terugbetaling, upgrade, open/geannuleerde betaling, gift-race/persistentie, beheerautorisatie/reset/intrekken, één actief spel per licentie, genres, snapshot-herstel |
| `test_v16.py`, `test_v12.py` | Geslaagd: regressie aankoop/OTP, oude testcompatibiliteit |
| `test_100_ws.py` | Geslaagd: 100 lokale WebSocket-verbindingen, 99 antwoorden |
| `test_dj_modes.py`, `test_genre.py`, `test_live.py`, `test_presence.py`, `test_quiz_live.py` | Geslaagd |
| `test_v07.py`, `test_v08.py`, `test_v09.py`, `test_v10.py`, `test_v10_extra.py` | Geslaagd |
| `test_responsive.py` | Geslaagd: Chromium met gesimuleerde transportlaag, 320×640, 390×844, 768×1024, 1024×768, 1440×900, 844×390; home, menu, regels, logo, winkel, checkout, lobby, bel, uitslag, quiz |
| `test_support.py` | Geslaagd |
| Catalogus | 800 unieke IDs, 100 per pakket, geen dubbele artiest/titel (casefold). Niet individueel geverifieerd bij externe muziekbronnen. |
| `test_browser.py` | Geblokkeerd door ontwikkelomgeving: Chromium localhost-navigatie ERR_BLOCKED_BY_ADMINISTRATOR. Volledige echte browser-to-server E2E niet geverifieerd. |

## Nog uit te voeren op de daadwerkelijke host
Zie LIVEGANG.md: permanente schijf, e-mails, testbetaling met werkelijk Mollie-account, echte terugbetaling, proefspel en spelers op diverse apparaten, beheerinterface, foutmeldingen en QR-code, 100-verbindingen belastingtest op Render, back-up/herstel, beveiligingscontrole, rechten en juridische/administratieve controle. Optionele feedbackfunctie en lichtmodus zijn niet toegevoegd. Niet alle UI-varianten en alle individuele acties zijn automatisch getest. Geen garantie op absolute foutloosheid.
