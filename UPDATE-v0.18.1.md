# v0.18.1 — Menu en terugnavigatie

- Zes menu-items: Hoofdmenu, Mijn aankopen / inloggen, Muziekwinkel & cadeaucode, Spelregels, Instellingen en Hulp & veelgestelde vragen.
- Contact, Voorwaarden, Privacy en Aankoop herroepen staan in de compacte footer, niet in het menu. Tijdens een actief spel wordt de footer verborgen voor ruimte.
- Muziekwinkel en cadeaucode zijn één scherm; de snelknop bovenin scrolt naar de bestaande cadeaucode bij het betaaloverzicht. Geen tweede cadeaucodeformulier.
- Browser History API: terug sluit eerst het geopende menu, gaat terug naar eerdere schermen en stappen (spelwizard, pakketselectie, cadeaucode-snelkoppeling, verificatie). Invoer blijft in het actieve tabblad behouden. Geen e-mail, cadeaucodes, OTP of tokens in de browsergeschiedenis.
- Een kleine terugpijl in de header geeft dezelfde functie wanneer de browser of PWA geen zichtbare terugknop heeft. Het logo blijft een directe knop naar het hoofdmenu.
- Bij een actieve lobby of spel vraagt terug om bevestiging; annuleren behoudt het spel. Geen terugspoelen van spelrondes of automatisch afsluiten.
- Vanaf het oorspronkelijke hoofdscherm kan de normale browser-terugfunctie de site verlaten. Geen blokkering van de normale browserbediening.
- Verhoogde asset- en service-worker-versies. Server, betaalconfiguratie, licenties en permanent register zijn ongewijzigd.

## Tests
Chromium History API-tests op 320×640, 390×844 en 1440×900, responsive regressie op zes afmetingen, support-layout op vijf afmetingen, JS-syntax: geslaagd. Tests gebruiken een gesimuleerde transportlaag. De echte Android-terugknop en iOS Safari/PWA-gebaar zijn nog niet op fysieke toestellen getest. Zie TESTRESULTATEN.md.
