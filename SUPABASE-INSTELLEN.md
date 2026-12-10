# Supabase koppelen — v0.18.2

Je hoeft geen Render-schijf te kopen. Gebruik het bestaande Kroegbaas-project in Supabase en de bestaande Render-service. Supabase is een beheerde PostgreSQL-database.

## 1. Supabase
1. Open je project in het Supabase-dashboard en klik bovenaan op **Connect**.
2. Selecteer de **Session pooler**, poort **5432** (IPv4-compatibel). Kies de connection string in URI-formaat. Gebruik niet de Project URL, publishable key of anon key.
3. Vervang `[YOUR-PASSWORD]` in de URI door je databasewachtwoord. Bij speciale tekens in het wachtwoord moet het wachtwoord URL-gecodeerd zijn (bijv. @ wordt %40); gebruik een wachtwoordmanager of lokale encoder, niet een openbare website. Bewaar de volledige URI uitsluitend als geheim in Render.

De app maakt bij de eerste start de zeven tabellen in `kroegbaas_private` zelf aan. Je hoeft geen SQL handmatig uit te voeren. Indien gewenst kan `SUPABASE.sql` ook via SQL Editor worden uitgevoerd: de instructies zijn herhaalbaar en verwijderen geen gegevens. De tabellen zijn niet toegankelijk voor anon/authenticated/service_role via de Data API; RLS is ingeschakeld. De server gebruikt een versleutelde PostgreSQL-verbinding (sslmode=require). Er zijn geen Supabase-sleutels in de frontend nodig.

## 2. Render → kroegbaas-live → Environment
- `KB_DATABASE_URL` = volledige geheime Session pooler URI
- `KB_DEMO` = `0`
- `KB_LIVE_READY` = `0`
- `KB_PUBLIC_URL` = `https://kroegbaas.de-tapkar.nl`
- `KB_ADMIN_SECRET` = nieuwe unieke willekeurige waarde (min. 32 tekens)
- `KB_ORDER_SECRET` = andere nieuwe unieke willekeurige waarde (min. 32 tekens)
- Behoud de bestaande `KB_LICENSE_SECRET`, `MOLLIE_API_KEY` (test_), `RESEND_API_KEY`, `KB_MAIL_FROM`.
- `KB_REGISTRY_PATH` is niet nodig; verwijder die instelling als die er al staat. Supabase krijgt voorrang wanneer beide zijn ingesteld.

Genereer de twee nieuwe secrets apart, bijv. via een wachtwoordmanager of lokaal tweemaal `python -c "import secrets; print(secrets.token_hex(32))"`. Deel nooit het databasewachtwoord, URI of API-sleutels in chat, screenshots of GitHub. Upload de update naar GitHub en laat Render deployen. Voorkom deployment tijdens een spel. De oude v0.18.1 draait nog niet op Supabase; configureer en deploy beide onderdelen kort na elkaar.

## 3. Controleren
Open `https://kroegbaas.de-tapkar.nl/health/registry`. Bij succes: `{"ok":true,"registry":"supabase","version":"0.18.2"}`. Bij een mislukte start: kijk in Render Logs. Controleer wachtwoord, URI, IPv4 session pooler en projectstatus; deel uitsluitend foutmeldingen zonder geheimen. Er is geen stille fallback naar tijdelijke opslag.

Open vervolgens `/beheer` en de muziekwinkel. Test Mollie en Resend, koop in testmodus, verifieer op twee browsers, probeer een derde, maak een eenmalige cadeaucode en test een Render-restart. Test een echt multiplayer-spel. De gratis hosting kan slapen en Supabase kent gratis quota/pauzering. Maak een back-up en controleer de externe voorwaarden uit LIVEGANG.md voordat je livebetalingen activeert.

## Migratie
Deze update gaat uit van een nieuw, leeg Supabase-project en geen bestaande permanente SQLite-schijf. Er is geen automatische import van oude SQLite-registers. De Mollie-testbetalingen zelf blijven bij Mollie staan; oudere aankoopmetadata kan afwijken en moet afzonderlijk worden getest. Apparaten en codes uit een eventueel oud SQLite-register worden niet meegenomen. Houd test- en livegegevens gescheiden.
