# Update v0.15 – Hulpcentrum en klantenservice

Op basis van complete v0.14. Vervang onderstaande bestanden wanneer v0.14 al is geïnstalleerd; anders gebruik de complete ZIP.

- mailauth.py
- web/app.js
- web/index.html
- web/style.css
- web/sw.js
- web/informatie.html
- web/herroepen.html
- web/hulp.html (nieuw)

Render: deploy latest commit. Geen nieuwe Environment Variables nodig. Reply-To gebruikt KB_SUPPORT_EMAIL, standaard info@de-tapkar.nl. Geen extra mailbox, geen database.

Hulpcentrum: 18 uitklapbare vragen, links naar aankoopherstel, cadeaucode, verbinding en herroeping, e-mailknoppen met onderwerp. Telefonische klantenservice Kroegbaas: maandag t/m vrijdag 16.00–17.00 (Nederlandse tijd), alleen nummer op contactpagina. Deze tijden moeten in de praktijk worden nagekomen; de app configureert geen telefooncentrale of voicemail. Bestaande zakelijke nummer en mailbox blijven behouden. De e-mailknoppen openen het eigen mailprogramma; geen automatische verzending van supportvragen. Online herroepingsfunctie blijft behouden.

Tests uitgevoerd: statische links/ankers, 18 FAQ, Reply-To met nagebootste Resend, responsive hulp/contact (5 formaten), regressie responsive hoofdmenu/winkel/lobby/bel/tussenstand/quiz (6 formaten), v0.12 server/licentie/betaaltests met nagebootste diensten. Live e-mail en betalingen nog testen. Spelregels, catalogus en betaalcode ongewijzigd.
