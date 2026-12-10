# Kroegbaas Live v0.18.2 — installeren

Deze release vervangt v0.18.1. **Begin in testmodus.** Er is een technisch beveiligde livebetaalroute, maar de externe go-live-controles in LIVEGANG.md zijn nog nodig.

1. Maak een back-up van je bestaande GitHub-versie en bewaar de bestaande Render-omgevingsvariabelen privé.
2. Pak de complete ZIP uit en upload de inhoud naar de hoofdmap van `kuhlrobbin/Kroegbaas-live` (of gebruik de update-ZIP als v0.18.1 volledig aanwezig is). Overschrijf gelijknamige bestanden, behoud de mappenstructuur. Dockerfile en Python-bestanden staan in de hoofdmap; webbestanden in `web/`.
3. Open de bestaande Render Web Service `kroegbaas-live`. Gebruik één instance en het Supabase-project. Geen Render-schijf nodig. Volg SUPABASE-INSTELLEN.md voor `KB_DATABASE_URL`.
4. Houd `MOLLIE_API_KEY=test_…`, zet `KB_DEMO=0` en `KB_LIVE_READY=0`. Behoud `KB_LICENSE_SECRET`, `RESEND_API_KEY`, `KB_MAIL_FROM`; stel de nieuwe admin- en ordersleutel in. Zie LIVEGANG.md.
5. Deploy de GitHub-versie. Controleer `/health/registry`, `/health`, de startpagina, de aankooproute en `/beheer` op `https://kroegbaas.de-tapkar.nl`. Herhaal een testbetaling en verifieer de activatiecode. Test twee apparaten en een derde geweigerd apparaat, een cadeaucode, herstart en aankoopherstel.
6. Pas na alle externe controles mag de live-instelling worden ingeschakeld. Zie LIVEGANG.md.

## Beheer
Open `https://kroegbaas.de-tapkar.nl/beheer`. Gebruik de geheime waarde van `KB_ADMIN_SECRET`; deel deze niet en zet deze nooit in GitHub. Maak cadeaucodes aan, kies het pakket, e-mailadres en eventuele vervaldatum; verstuur of print de A6-kaart. Kopieer de code direct: het register bewaart alleen de hash en een herkenningssuffix. Voor opnieuw mailen is de originele code nodig. Alleen beheer kan een ongebruikte code intrekken of een apparaatregistratie resetten. Test- en livegegevens zijn gescheiden.

## Spelers
Eenmalige betaling door één organisator; vrienden spelen zonder account via QR/spelcode. Inloggen via e-mailcode; maximaal twee herkenbare browserregistraties, 90 dagen sessieduur, geen zelfservice-reset. Wis browsergegevens niet onnodig. Bij een ander browserprofiel kan een nieuwe registratie ontstaan. Eén actieve kamer per betaalde licentie. Proefspel maximaal 12 nummers. De muziek wordt handmatig afgespeeld via een rechtmatig beschikbare externe bron.

## Migratie en opslag
Supabase bewaart apparaten, cadeaus, orderindex, audit en recente spelsnapshots in een afgeschermd PostgreSQL-schema. SQLite is alleen een alternatief voor lokaal testen of bestaande installaties met een permanente schijf. Deze update importeert geen oude SQLite-gegevens. Houd de Supabase-gegevens en sleutels intact; maak beveiligde back-ups. Oude sessies uit v0.17 vereisen een nieuwe verificatie; oude handmatig gesigneerde cadeaucodes moeten worden vervangen door een nieuwe beheercode. Testaankopen uit v0.18/0.18.1 kunnen bij dezelfde testsleutel worden hersteld; oudere aankopen moeten apart worden gecontroleerd; testbetalingen zijn geen liveaankopen. Stop niet midden in een feest voor een deployment. Spellen zijn niet onbeperkt bewaard.

## Eerdere navigatie-update v0.18.1
Heb je v0.18 al draaien? Upload het updatepakket met behoud van de mapstructuur, commit naar GitHub en laat Render deployen. Voor v0.18.2 zijn de Supabase-instellingen wel nodig. Sluit en heropen de PWA of vernieuw de browser na de deploy. Controleer op de echte telefoon de systeem-terugknop en op iOS de browser-terugbeweging waar ondersteund.
