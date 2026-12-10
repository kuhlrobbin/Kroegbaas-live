# v0.18 — aankoop, bediening, beheer en livevoorbereiding

- Compact hoofdscherm met hamburgermenu; betaald starten geblokkeerd voor niet-kopers; gratis proefspel en deelname zichtbaar.
- Persoonlijke aankopenbibliotheek na e-mailverificatie, pakketstatus, upgradebedrag en apparaatregistraties; geen zelfservice-apparaatverwijdering.
- Na geslaagde betaling automatisch verificatiemail bij terugkeer; apart activatiescherm; herstel als de klant het tabblad heeft gesloten; HTML-mails met logo en contactinformatie.
- Drie stappen bij spelopzet; meerdere gekochte genres, laatst gebruikte voorkeuren, lokaal feedback bij actie; hervatten, geluid/trilling, optioneel fullscreen, uitslag delen (afhankelijk van browser).
- Beheerportaal `/beheer`: dashboard (recente Mollie-records), klanten/registraties, giftcodes, A6-print, intrekken, terugzoeken, audit, actieve spellen en catalogus.
- Cadeaucodes: willekeurige code, geverifieerde ontvanger, één succesvolle activatie via atomair register; behoud na herstart. Hash opgeslagen, geen plaintext; bewaar de code zelf voor opnieuw sturen.
- Maximaal 2 browserregistraties, 90 dagen inlogduur, uitloggen maakt geen plaats vrij, beheerreset met audit. Eén actief betaald spel per licentie. Servercontrole bij aanmaken.
- Permanent SQLite-bestand op Render-schijf, recente kamers opgeslagen, test/live gescheiden, webhook en idempotente receipts, afzonderlijke live-gate, terugbetaalde pakketrechten worden ingetrokken.
- Geen automatische muziekstreaming; handmatige muziekbron. Alle bestaande 800 catalogusrecords behouden. Externe muziekrechten, beschikbaarheid, juridische controle, praktijk-/hosttests en live Mollie/Resend blijven open.

Migratie: zie START-HIER.md. De update-ZIP overschrijft gewijzigde bestanden; complete ZIP aanbevolen bij twijfel.
