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

## Aanvullende tests v0.18.1

- `node --check web/app.js`: geslaagd.
- `tests/test_navigation.py`: geslaagd op 320×640, 390×844 en 1440×900. Echte Chromium History API met gesimuleerde transportlaag: menu en footer, terugpijl, terug/vooruit, behoud naam/spelcode en winkelinvoer, cadeaucode-snelkoppeling, verificatie, wizard en annuleren van lobbyverlaten.
- `tests/test_responsive.py`: opnieuw geslaagd op alle zes schermformaten.
- `tests/test_support.py`: opnieuw geslaagd op alle vijf schermformaten.
- Server- en betaalcode niet gewijzigd; eerdere v0.18 serverresultaten hierboven zijn niet opnieuw uitgevoerd voor deze UI-update. Geen fysieke Android/iPhone-test en geen productie-deploy uitgevoerd.

## Aanvullende tests v0.18.2 — Supabase
- Python compile: geslaagd.
- `test_registry_adapter.py`: geslaagd met gesimuleerde PostgreSQL-driver; parametervertaling, afgeschermde schema-initialisatie, advisory lock, rollback, verbindingshergebruik en foutmelding zonder geheim.
- `test_v18.py`: opnieuw geslaagd met echte SQLite, gesimuleerde Mollie en Resend.
- `test_v16.py`, `test_v12.py`: opnieuw geslaagd.
- `test_100_ws.py`: opnieuw geslaagd: 100 echte lokale WebSockets (zonder externe Supabase).
- `test_supabase.py`: niet uitgevoerd tegen PostgreSQL; geen testproject/driver beschikbaar in de ontwikkelomgeving. Opt-in test meegeleverd voor een afzonderlijk Supabase-testproject.
- /health/registry toegevoegd om de werkelijk aangesloten database te controleren.
- Nog nodig: echte Supabase-verbinding, restart- en concurrentietests via de externe database, netwerkvertraging en belastingtest op Render, echte Mollie/Resend-tests. Geen livebetalingen geactiveerd.
