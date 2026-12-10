# Update v0.18.2
- Supabase PostgreSQL-register, zonder permanente Render-schijf.
- Automatische, idempotente schema-initialisatie en optioneel SUPABASE.sql.
- Privéschema, RLS en ingetrokken rechten voor publieke API-rollen.
- Transacties met advisory lock voor atomaire apparaatslots en cadeaucode-inwisseling; SQLite-testcompatibiliteit behouden.
- /health/registry controleert de werkelijk aangesloten opslag.
- Spelsnapshots via een achtergrondthread en geordend per kamer; geen extra browserfuncties gewijzigd.
- Verlopen spelsnapshots worden alleen binnen de huidige test-/livemodus opgeruimd.
- Nieuwe installatiehandleiding SUPABASE-INSTELLEN.md en opt-in PostgreSQL-test.
- Werkelijke Supabase-verbinding en livegang nog niet geverifieerd; echte betalingen uit laten.
