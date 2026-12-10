# Kroegbaas Live v0.17 — De Tapkar

Compleet realtime webspel: 2–12 personen, vaste/wisselende DJ; Grote Kroegquiz tot 100 verbindingen; muziekwinkel, persoonlijke cadeaukaarten, e-mailverificatie, aankoopherstel en herroeping. Geen eigen database. Spellen en actieve hostsessies in tijdelijk geheugen; ondertekende inlogbewijzen maximaal 90 dagen op het apparaat; betaalrecords bij Mollie, e-mail via Resend. **Testrelease, geen live verkoop.**

**Lees eerst [START-HIER.md](START-HIER.md).** Dit is de actuele installatiehandleiding en bevat alle resterende externe voorwaarden. Alle eerdere updates zitten in deze versie. Server en frontend draaien op dezelfde Render Web Service (Docker). Eén replica vereist.

Lokaal: Python 3.12+, `pip install -r requirements.txt`, `python server.py`. Gebruik alleen testgegevens. Teststatus: [TESTRESULTATEN.md](TESTRESULTATEN.md). Geen echte credentials in de repository. De server serveert uitsluitend `web/`; muziekcatalogus en scripts staan buiten de openbare webmap.

## v0.15
Zie [UPDATE-v0.15.md](UPDATE-v0.15.md) voor de hulpcentrumupdate en installatie.

## v0.16
Basis en Ultimate direct kopen met e-mailadres en akkoord, na betaling via Mijn aankopen activeren met een eenmalige code. Alle losse uitbreidingen en Grote Kroegquiz vereisen geverifieerd Basis-bezit; een persoonlijk geactiveerd Tapkar-cadeau telt ook. Upload de complete ZIP als eerdere updates niet zijn geïnstalleerd.

## v0.17
Betaaloverzicht onder de producten, zichtbare cadeaucode, onthouden koperssessie, overzichtelijke spelregels en klikbaar headerlogo. Zie [UPDATE-v0.17.md](UPDATE-v0.17.md).
