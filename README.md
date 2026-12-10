# Kroegbaas Live v0.13 — De Tapkar

Compleet realtime webspel: 2–12 personen, vaste/wisselende DJ; Grote Kroegquiz tot 100 verbindingen; muziekwinkel, persoonlijke cadeaukaarten, e-mailverificatie, aankoopherstel en herroeping. Geen eigen database. Spellen en hostsessies in tijdelijk geheugen; betaalrecords bij Mollie, e-mail via Resend. **Testrelease, geen live verkoop.**

**Lees eerst [START-HIER.md](START-HIER.md).** Dit is de actuele installatiehandleiding en bevat alle resterende externe voorwaarden. Alle eerdere updates zitten in deze versie. Server en frontend draaien op dezelfde Render Web Service (Docker). Eén replica vereist.

Lokaal: Python 3.12+, `pip install -r requirements.txt`, `python server.py`. Gebruik alleen testgegevens. Teststatus: [TESTRESULTATEN.md](TESTRESULTATEN.md). Geen echte credentials in de repository. De server serveert uitsluitend `web/`; muziekcatalogus en scripts staan buiten de openbare webmap.
