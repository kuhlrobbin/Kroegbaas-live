# Livegang — technische en externe checklist

## Render (één Docker-instance)
Maak een permanente schijf aan op `/var/data` (betaald Render-abonnement vereist). Houd de bestaande domeinkoppeling en HTTPS. Gebruik geen meerdere replicas met dit lokale register. Bewaar alle secrets in Render Environment, niet in GitHub, screenshots of chat.

| Variabele | Testwaarde / instructie |
|---|---|
| `KB_DEMO` | `0` |
| `KB_LIVE_READY` | `0` |
| `MOLLIE_API_KEY` | bestaande `test_…` |
| `RESEND_API_KEY` | bestaande Resend-sleutel |
| `KB_MAIL_FROM` | `Kroegbaas <info@kroegbaas.de-tapkar.nl>` |
| `KB_SUPPORT_EMAIL` | `info@de-tapkar.nl` |
| `KB_LICENSE_SECRET` | bestaande stabiele geheime waarde behouden |
| `KB_ADMIN_SECRET` | nieuwe onafhankelijke geheime waarde, minimaal 32 tekens |
| `KB_ORDER_SECRET` | nieuwe onafhankelijke stabiele geheime waarde, minimaal 32 tekens |
| `KB_REGISTRY_PATH` | `/var/data/kroegbaas.sqlite3` |
| `KB_PUBLIC_URL` | `https://kroegbaas.de-tapkar.nl` |

Genereer beide nieuwe sleutels afzonderlijk, bijvoorbeeld lokaal met `python -c "import secrets; print(secrets.token_hex(32))"`. Bewaar ze veilig; gebruik voor beheer een wachtwoordmanager. `KB_GIFT_SECRET` is uitsluitend voor de oude compatibiliteitsroute zonder register; nieuwe beheercodes gebruiken dit niet. Verander de licentie- of ordersleutel niet zomaar.

## Eerst de werkelijke omgeving testen
- Mollie-profiel goedgekeurd, juiste website, uitbetalingen en betaalmethoden actief.
- Resend afzender en domein geverifieerd; echte ontvangst en HTML-weergave controleren.
- Testbetalingen Basis/Ultimate, uitbreiding, upgrade, annulering, herroeping en terugbetaling; webhook en terugkeer naar website. Automatische code bij terugkeer, handmatige herstelroute als de klant het tabblad sloot.
- Twee browsers registreren, derde weigeren; uitloggen maakt geen plek vrij; adminreset; herstart en herhaal. Dit zijn browserprofielen met een willekeurige lokale identificatie, geen hardware-ID's. Bewust kopiëren van browsergegevens kan nooit volledig worden uitgesloten.
- Maak een cadeaucode en test verkeerde e-mail, dubbel gebruik en herstart; controleer cadeaumail en A6-afdruk.
- Test met echte spelers, iOS/Android/tablet/desktop, vaste en wisselende DJ, muziekbron, quiz, presentatiescherm, verbinding en herstel. Belast de werkelijke Render-instance met beoogde capaciteit.
- Controleer de 800 catalogusnummers afzonderlijk op beschikbaarheid en correcte artiest/titel; geen Spotify-integratie voor de live quiz. Controleer de commerciële gebruiksrechten van muziekbron en locatie (BumaStemra/Sena waar relevant), ook voor privégebruikvoorwaarden van de bron.
- Laat voorwaarden, herroepingsroute, privacy, prijzen, aankoopknop en factuur-/btw-verplichtingen juridisch/administratief controleren. Er is een aankoopbevestiging, geen gegarandeerd volledige fiscale factuur.
- Maak een versleutelde back-up van het register via SQLite backup API (niet zomaar kopiëren tijdens schrijven), stel bewaartermijnen en hersteltest vast. Schakel monitoring/alerts in. Test ook foutieve en verlopen admincredentials.

## Live inschakelen (uitsluitend na bovenstaande)
1. Behoud schijf, domein en vaste secrets. Zet `KB_DEMO=0`. Vervang de Mollie-sleutel door de goedgekeurde `live_…`-sleutel.
2. Zet `KB_LIVE_READY=1` en deploy. De code weigert livebetalingen zonder deze expliciete instelling, HTTPS, register, werkende configuratie voor e-mail en voldoende lange aparte admin- en ordersleutels. De code kan niet controleren of een schijf daadwerkelijk permanent is; dat moet jij in Render vaststellen.
3. Doe een gecontroleerde echte aankoop en terugbetaling met eigen betaalmiddel, controleer webhook, licentie, mail en register. Pas daarna openbaar promoten. Testgegevens zijn gescheiden van livegegevens.
4. Bij probleem: zet `KB_LIVE_READY=0` om nieuwe livebetalingen te blokkeren; onderzoek de fout. Bewaar register en secrets. Wissel niet zomaar van live- naar testmodus wanneer klanten spelen.

## Bekende grenzen
Geen eigen DB-server, maar SQLite is technisch een databasebestand. Hosting en rechten zijn nog niet extern goedgekeurd. Eén instance betekent onderhoudsonderbrekingen; recente spellen zijn herstelbaar, niet onbeperkt. Geen garantie op 100 gelijktijdige verbindingen op jouw specifieke host tot de echte belastingtest. Geen hardwarebinding of absolute bescherming tegen bewuste licentiedeling. De app is technisch voorbereid voor livebetalingen, niet onafhankelijk gecertificeerd of reeds livegezet.
