# LONEWOLF CALL TRACE — Architettura (FASE 1–3)

FASE 1 (base FastAPI, health, CORS, logging, error handling) resta invariata. Questa fase aggiunge la persistenza.

## Livello dati

### Sessioni (`app/db/session.py`)

- `DATABASE_URL` da ambiente: SQLite (dev/test) o PostgreSQL (produzione, `pool_pre_ping=True`);
- `get_db` come dipendenza FastAPI: commit alla fine, rollback su errore, chiusura sempre garantita;
- `init_db` (create_all) solo come comodità dev/test su SQLite.

### Modelli (`app/models/`)

| Modello | Tabella | Note |
| --- | --- | --- |
| `CallRecord` | `call_records` | numero (opzionale), data/ora, durata, direzione (incoming/outgoing/missed), flag numero privato, flag spam, note |
| `SpamReport` | `spam_reports` | FK a `call_records` con CASCADE, categoria, descrizione |
| `BlockedNumber` | `blocked_numbers` | lista di blocco lato utente, univoco per (owner_id, phone_number) |

Tutti i modelli estendono `TimestampMixin` (created_at/updated_at) e hanno `owner_id` indicizzato: ogni query del service layer filtra per owner, garantendo l'isolamento tra utenti. `__repr__` senza numero di telefono.

### Migrazioni (Alembic)

- `alembic/env.py` legge `DATABASE_URL` e punta a `Base.metadata`;
- revisione `0001` crea le tre tabelle.

## Autenticazione (`app/core/auth.py`)

- `OWNER_TOKENS`: coppie `token:owner_id`; il bearer token risolve l'owner;
- token mancante/errato → 401; `OWNER_TOKENS` vuoto → endpoint dati disabilitati (503);
- i token non vengono mai loggati.

## Privacy e sicurezza

- validazione rigorosa input (schema Pydantic: regex numero, limiti durata, note ≤ 1000 char, numero privato senza numero);
- `phone_number` opzionale per design (numero privato/non disponibile);
- nessun numero di telefono nei log né nei messaggi di errore;
- diritto all'oblio: `DELETE /call-records` cancella tutti i dati dell'owner;
- retention configurabile: `RETENTION_DAYS` e `POST /call-records/maintenance/purge`;
- minimizzazione: nessun campo identità dell'altro chiamante, mai.

## Endpoint protetti

`/call-records` (CRUD, spam report, purge), `/blocked-numbers` (CRUD). Tutti richiedono `Depends(require_owner)`.

## CI

La pipeline verifica Ruff, import dell'applicazione, migrazioni Alembic su SQLite e PostgreSQL (upgrade/downgrade/upgrade), e l'intera suite Pytest FASE 1–3.


## FASE 3 — Segnalazioni e analytics owner-scoped

La FASE 3 aggiunge consultazione e analisi senza condividere dati tra proprietari:

- `GET /call-records/{id}/spam-reports`: elenco paginato delle segnalazioni
  associate a un record dell'owner autenticato; record altrui o inesistente = 404.
- `GET /analytics/summary?days=30`: statistiche aggregate su una finestra
  di 1–3650 giorni: chiamate per direzione, chiamate marcate spam,
  segnalazioni per categoria e numeri nella lista di blocco.
- Ogni query applica `owner_id` nel database; l'output analytics non contiene
  numeri telefonici né dati identificativi di terzi.
- Nessun dato viene inviato a servizi AI esterni: l'analisi è deterministica e locale.
- Nessuna migrazione è richiesta: sono utilizzate le tabelle esistenti.


## FASE AI — Fondazione multi-agente

La struttura iniziale dei tre agenti, i contratti tipizzati e l'orchestratore provider-neutral sono descritti in [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md). In questa fase non vengono ancora inviate richieste a modelli esterni: l'integrazione reale richiede la scelta del provider e la configurazione sicura della relativa chiave API.
