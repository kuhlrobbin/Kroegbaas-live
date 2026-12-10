# Kroegbaas Live v0.13 — één complete testrelease

**Alle voorgaande spel- en winkelupdates zitten in deze versie. Niet verkoopklaar.** Echte betalingen zijn bewust geblokkeerd, ook als je per ongeluk een live Mollie-key invult. De actuele installatie-instructies staan hieronder; oudere losse updates zijn niet meer nodig.

## 1. Eén keer uploaden naar GitHub en Render

1. Pak `Kroegbaas-Live-Webapp-v0.13-COMPLEET.zip` lokaal uit. Upload de **inhoud** van de ZIP, niet het ZIP-bestand zelf, naar de hoofdmap van je bestaande privé-repository `kroegbaas-live`. Vervang bestaande bestanden. De map `web` en haar submap `assets` moeten intact blijven.
2. In de hoofdmap moeten in elk geval `Dockerfile`, `server.py`, `payments.py`, `mailauth.py`, `requirements.txt` en `catalog.json` staan. De mappen `tests` en `tools` en de Markdown-bestanden zijn documentatie/ontwikkelhulpmiddelen; ze zijn niet publiek zichtbaar via de webserver. `make_gift.py` gebruik je lokaal, niet via een publieke webpagina.
3. Commit de wijzigingen. Render: bestaande Web Service, Docker, branch `main`, root directory leeg, Dockerfile `./Dockerfile`, één serverreplica. Deploy latest commit. Gebruik hetzelfde adres: https://kroegbaas-live.onrender.com/. Netlify is niet nodig voor dit spel.
4. Open `/health`, `/`, `/informatie.html`, `/herroepen.html` en `/?shop=1`. Controleer in een privévenster of de nieuwe publieke informatie zichtbaar is. Indien een oude versie wordt getoond: herladen en zo nodig de sitegegevens wissen (bewaar eerst eigen testbewijzen). De serviceworker heeft een nieuwe cacheversie.
5. Houd `KB_DEMO=1` en jouw bestaande `MOLLIE_API_KEY=test_…` voorlopig aan. Daarmee kunnen ook gratis demo-aankopen binnen een lobby worden getest. De winkel in het hoofdmenu gebruikt de Mollie-testcheckout; dit is een ander testpad. Laat demo en test duidelijk herkenbaar.

## 2. Wat staat al in de code, maar vraagt éénmalige configuratie?

### Mollie
De huidige testkey staat al in Render. De webhook wordt per betaling automatisch ingesteld op `https://kroegbaas-live.onrender.com/api/mollie/webhook`. Er hoeft daarvoor geen aparte webhook in het Mollie-dashboard te worden aangemaakt. Mollie-accountcontrole en uitbetalingen zijn nog niet bevestigd. Controleer eerst de openbare website, de bedrijfsgegevens (met name postcode, KvK, btw-id en contactinformatie) en de conceptvoorwaarden. Pas als de aangepaste site werkelijk bereikbaar is, kan Mollie opnieuw beoordelen; hun goedkeuring is niet gegarandeerd. Antwoord dan volgens het verzoek van Mollie: `Website aangepast`.

### E-maildienst (Resend, via HTTPS)
De code is voorbereid voor Resend, maar zonder echte Resend-configuratie worden geen berichten verstuurd. De volgende instellingen zijn geheim en horen **alleen in Render Environment**, nooit in de broncode of een chatbericht.

| Naam | Waarde |
|---|---|
| `RESEND_API_KEY` | Je eigen API-key van Resend (bij voorkeur send-only) |
| `KB_MAIL_FROM` | Geverifieerd afzenderadres, bijvoorbeeld `Kroegbaas <info@de-tapkar.nl>` als dat domein bij Resend is geverifieerd |
| `KB_LICENSE_SECRET` | Eén vaste, willekeurige sleutel van minstens 32 tekens |
| `KB_GIFT_SECRET` | Een andere vaste, willekeurige sleutel van minstens 32 tekens; ook lokaal nodig voor kaarten |
| `KB_SUPPORT_EMAIL` | Optioneel: `info@de-tapkar.nl` (standaard) |
| `KB_PUBLIC_URL` | Optioneel: `https://kroegbaas-live.onrender.com` (standaard) |

Ga naar https://resend.com/, maak een account aan, voeg je afzenderdomein toe, verifieer de DNS-records volgens Resend en maak een API-key aan. Een eigen domein voor Kroegbaas is niet nodig om te testen. Een niet-geverifieerde afzender of restricted testaccount kan verzending naar klanten blokkeren. Gebruik `python make_gift.py --new-secret` **tweemaal** om twee verschillende willekeurige sleutels te maken. Bewaar deze veilig in je wachtwoordmanager. De licentie-identificatie en cadeaukaart blijven afhankelijk van dezelfde sleutels; niet zomaar roteren. Render opnieuw deployen na toevoegen.

Zonder maildienst zijn anonieme demo/testaankopen alleen mogelijk als `KB_DEMO=1`. Met de maildienst actief zijn nieuwe Mollie-testaankopen gekoppeld aan een geverifieerd e-mailadres. Oude anonieme testbewijzen zijn niet automatisch te koppelen; test opnieuw. Medespelers hoeven nooit in te loggen. De maildienst wordt ook gebruikt voor de online herroepingsfunctie en bevestigingen.

## 3. Praktijktest na installatie

- Gewone game met 2, 3 en 8 telefoons, vaste én wisselende DJ. Controleer QR, de grote bel, rondetitel, score, Kroegendief, zingen óf opzeggen, pauze/hervatten, overslaan, corrigeren, opnieuw verbinden en hoofdmenu. Gebruik een centraal DJ-apparaat als de DJ wisselt; muziek handmatig starten/stoppen. Een geluidsinstallatie is optioneel.
- Bij twee spelers is bij een wisselende DJ telkens de ander actief. Bij vaste DJ speelt één persoon voor de score. Kroegduels vereisen twee actieve spelers. Een beslissingsronde kan bij een gelijke eindstand in de volledige versie worden gestart; bij alle spelers gelijk in de wisselende modus krijgt ieder nog een gelijke DJ-beurt. Geen diefstal of strafmunten tijdens de beslissingsronde. Een gedeelde stand blijft mogelijk. Bij vaste-DJ-uitval kan na 30 seconden een speler overnemen als er nog een andere actieve speler overblijft; oude én nieuwe DJ doen vanaf dat moment niet mee aan de eindstand.
- Grote Kroegquiz: één vaste DJ, individueel of teams, aantal vragen, antwoordtimer, gedeeltelijke punten, spellingcorrectie en beamer. Maximaal 100 verbindingen inclusief DJ (één telefoon per team, presentatiescherm extra). Test op Render met een grotere groep; lokale 100-WebSockettest is geen garantie voor gratis hosting.
- Muziekwinkel: verifieer e-mail (zodra maildienst actief), koop Basis voor €9,95 (simulatie), koop Hollands voor €2,99 en upgrade naar Ultimate voor €7,01. Probeer Grote Kroegquiz apart voor €9,95. Controleer prijs, mislukte/afgebroken betaling, een tweede open bestelling, e-mailbevestiging en een terugbetaling. Sluit een browser direct na succesvolle betaling: de webhook moet een bevestiging versturen; herstel op een tweede telefoon via je e-mailadres. Nieuwe hostsessie maakt de vorige ongeldig; tijdens een lopend spel is wisselen geblokkeerd. Probeer een gekopieerd aankoopbewijs met een ander e-mailadres: dit moet worden geweigerd.
- Herroepen: open `/herroepen.html`, voer testgegevens in en bevestig. Controleer de melding aan De Tapkar en ontvangstbevestiging bij de koper. Dit is een aanvraag, geen automatische terugbetaling. Bij echte verkoop beoordeelt de ondernemer en betaalt terug binnen de wettelijke termijn. E-mail als alternatief blijft mogelijk.
- Test beide platforms, ook iPhone/Safari, screen lock, QR-camera, audio en reconnect na tabwissel. De volledige browsertest is in onze ontwikkelomgeving geblokkeerd. Alleen tests met nagebootste providers zijn uitgevoerd; er is nog geen echte Mollie- of Resend-aanroep vanuit deze omgeving getest.

## 4. Cadeaukaarten voor Tapkar-huurders

Open `tools/Cadeaukaart-voorbeeld.html` voor een printvoorbeeld (A6 liggend, geen werkende code). Voor een echte kaart: installeer Python en `pip install -r requirements.txt` in de uitgepakte map. Zet lokaal dezelfde `KB_GIFT_SECRET` als op Render (niet in GitHub), bijvoorbeeld in PowerShell met `$env:KB_GIFT_SECRET = 'jouw geheime sleutel'`. Gebruik:

```powershell
python make_gift.py --email huurder@voorbeeld.nl --card cadeaukaart.html
```

Open de gemaakte HTML in een browser en print A6 liggend, zonder marges of browserkop/voettekst, met achtergrondafbeeldingen aan. De QR opent de muziekwinkel met de persoonlijke code in het URL-fragment (niet verzonden als HTTP-query). De klant verifieert het boekingsadres en activeert Basis. De kaart bevat de code ook als tekst. Het basisspel heeft een upgradecredit van €9,95. Een persoonlijk gebonden kaart kan niet op een ander e-mailadres geactiveerd worden. Zonder betaalrecord moet de huurder zijn code bewaren; desgewenst wordt deze als back-up per mail verstuurd. Cadeaukaarten zonder mailbinding zijn uitsluitend voor de demo. Er is geen duurzame registratie van uitgegeven of ingetrokken codes; draai de geheime sleutel niet zonder migratie. **Upload gegenereerde kaarten nooit naar GitHub.**

## 5. Nog noodzakelijke externe vrijgave vóór echte verkoop

- Alle 800 tracks zijn aanwezig (100 per pakket; Olympia Radio-top 100 intact). `tools/Spotify-controle.csv` bevat alle nummers met zoeklinks, lege verificatievelden en de status niet gecontroleerd. De app kan later werkelijk gecontroleerde directe tracklinks gebruiken. `python tools/import_verified.py tools/Spotify-controle.csv --write` importeert alleen handmatig geverifieerde links met datum. De tool controleert het formaat, niet afspeelbaarheid. Er is bewust geen Spotify-API-integratie voor de game: de Spotify Developer Policy verbiedt game-/quiztoepassingen. Controleer de muziekbron/afspeelbaarheid en de toepasselijke gebruiksrechten vóór publicatie; Spotify-abonnementen geven geen algemene toestemming voor openbaar/commercieel muziekgebruik.
- Echte Mollie en e-mail end-to-end testen. Terugbetalingen kunnen samengestelde bewijsreeksen blokkeren; handmatige afhandeling van resterende geldige pakketten is nog nodig. De herstelcode leest maximaal 10.000 betaalrecords van één profiel, geschikt als testopzet maar geen onbeperkt schaalbare productie-index. Bij een grote verkoopomvang is een geschikte provider-side licentie-index nodig, zonder eigen database als dat een harde eis blijft.
- Definitieve juridische beoordeling van voorwaarden, aankoopbevestiging, herroeping en privacy/verwerkersafspraken (Mollie, Resend, Render), fiscale gegevens en btw-afhandeling. De huidige teksten zijn concepten, gebaseerd op behoud van de 14 dagen bedenktijd. Geen garantie op wettelijke volledigheid of Mollie-goedkeuring.
- Bewuste licentiedeling (e-mailtoegang of sessietoken delen) blijft niet volledig uit te sluiten. Eén actieve serverreplica en tijdelijk geheugen zijn vereist. Bij een herstart verdwijnen spellen, verificatiecodes en hostsessies; aankopen zijn in de geteste opzet via Mollie en opnieuw geverifieerde e-mail te herstellen. Providerlogboeken en betaaladministratie zijn geen eigen database, maar bevatten wel persoonsgegevens.
- Live betaalmodus blijft geblokkeerd. Pas nadat de punten hierboven zijn afgevinkt kan een afzonderlijke gecontroleerde live-vrijgave plaatsvinden. Geen echte betaling of verkoop aankondigen op basis van deze testrelease.

## 6. Lokale tests

Zie `TESTRESULTATEN.md` voor wat in deze versie werkelijk is getest. Python 3.12+ en `pip install -r requirements.txt`. Lokaal starten met `python server.py` (standaard poort 8080). Gebruik nooit een echte Mollie-sleutel of Resend-key tijdens geautomatiseerde tests.
