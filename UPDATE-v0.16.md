# v0.16 – aankoop zonder vooraf inloggen
- Basis en Ultimate: direct afrekenen, e-mail invoeren en voorwaarden accepteren; geen inlogcode vooraf.
- Na geslaagde betaling: bevestiging per e-mail met link naar winkel, vervolgens eenmalige e-mailcode om aankoop te activeren/herstellen. Geen licentie vrijgegeven op basis van alleen betaalredirect.
- Alle losse genres en Grote Kroegquiz vereisen Basis en geverifieerd e-mailadres, ook bij directe API-aanroepen. Geactiveerd persoonlijk cadeau telt als Basis.
- Upgradeverrekening blijft behouden. Logo-bestand is ook in de update opgenomen.
- Vervang payments.py, web/app.js, web/index.html, web/sw.js, web/informatie.html, web/herroepen.html, web/hulp.html en web/assets/kroegbaas-logo-v14.webp. Als eerdere versies ontbreken, gebruik de complete ZIP. Geen wijzigingen in Render variabelen.
- Mollie blijft test-only. Echte Mollie/Resend en Render moeten nog getest worden. Geen eigen database.
