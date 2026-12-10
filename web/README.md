# De Kroegbaas Live v0.18.2 — De Tapkar

Realtime muziekspel voor 2–12 personen en Grote Kroegquiz (tot 100 verbindingen). Eén koper organiseert, anderen doen gratis mee via browser. Muziek handmatig via externe bron. Compact hoofdmenu, proefspel, persoonlijke aankopen, e-mailactivatie, beheer en eenmalige cadeaus.

**Lees [START-HIER.md](START-HIER.md) en [LIVEGANG.md](LIVEGANG.md).** Test eerst; livebetalingen hebben een expliciete technische beveiliging en externe voorwaarden. Supabase PostgreSQL als permanent register, geen betaalde Render-schijf nodig. Eén Docker-instance. SQLite blijft beschikbaar voor lokale tests.

Lokaal: Python 3.12+, `pip install -r requirements.txt`, `python server.py`. Gebruik testgegevens; bewaar secrets buiten GitHub. De server serveert uitsluitend `web/`. Tests: [TESTRESULTATEN.md](TESTRESULTATEN.md). Wijzigingen: [UPDATE-v0.18.md](UPDATE-v0.18.md).

Navigatie-update: [UPDATE-v0.18.1.md](UPDATE-v0.18.1.md). Voor Supabase: zie [SUPABASE-INSTELLEN.md](SUPABASE-INSTELLEN.md). Mollie en Resend blijven behouden.
