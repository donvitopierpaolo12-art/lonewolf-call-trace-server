# LONEWOLF CALL TRACE — Server

Backend FastAPI per l'analisi **legittima** di dati di chiamate forniti volontariamente dall'utente, con architettura multi-agente AI tramite Mistral.

> ⚠️ **Ambito di uso consentito**: il sistema archivia e analizza esclusivamente dati che l'utente fornisce legittimamente. Non implementa, e non implementerà, intercettazioni, accesso a reti degli operatori, tracciamento occulto, deanonymizzazione di numeri privati o raccolta di dati di terzi.

## Requisiti

- Python 3.12+
- pip

## Installazione

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Per utilizzare PostgreSQL in produzione, installa anche il driver dedicato:

```bash
pip install -e ".[postgres]"
```

## Configurazione

```bash
cp .env.example .env
# Modifica .env con i valori corretti. Non inserire credenziali reali nel repository.
```

| Variabile | Default | Descrizione |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./lonewolf.db` | SQLite (dev/test) o PostgreSQL (produzione) |
| `OWNER_TOKENS` | *(vuoto)* | Coppie `token:owner_id`; vuoto = endpoint dati disabilitati |\n| `AUTH_FAILURE_LIMIT` | `5` | Tentativi di autenticazione falliti prima del blocco temporaneo |\n| `AUTH_LOCKOUT_SECONDS` | `300` | Durata del blocco temporaneo in secondi (limitatore per processo) |
| `RETENTION_DAYS` | `0` | Politica di conservazione: cancella record più vecchi di N giorni |
| `ENVIRONMENT` | `development` | `production` disabilita `/docs` |
| `CORS_ORIGINS` | *(vuoto)* | Origini CORS ammesse |
| `MISTRAL_API_KEY` | *(vuoto)* | Chiave segreta Mistral, solo nell'ambiente di esecuzione |
| `MISTRAL_MODEL` | `mistral-large-latest` | Modello Mistral |
| `MISTRAL_TIMEOUT_SECONDS` | `45` | Timeout AI (5–120 secondi) |

## Migrazioni (Alembic)

```bash
DATABASE_URL="sqlite:///./lonewolf.db" alembic upgrade head   # applica lo schema
DATABASE_URL="sqlite:///./lonewolf.db" alembic revision --autogenerate -m "..."  # nuova migrazione
```

In sviluppo le tabelle vengono create automaticamente all'avvio; in produzione usare **solo** Alembic.

## Avvio locale

```bash
uvicorn app.main:app --reload --port 8000
```

Endpoint:

- `GET /`, `GET /health` — servizio e health check
- `/call-records` — CRUD dei record di chiamata (autenticazione Bearer obbligatoria)
- `/call-records` DELETE — cancellazione di tutti i dati dell'owner (diritto all'oblio)
- `/call-records/{id}/spam-reports` — creazione e consultazione paginata delle segnalazioni spam
- `/analytics/summary?days=30` — statistiche aggregate dell'owner autenticato
- `POST /ai/reports?days=30` — rapporto multi-agente SENTINEL → SHADOW → NEXUS (richiede Mistral API key)
- `GET /security/status` — controlli di configurazione di sicurezza, autenticazione obbligatoria e nessun segreto esposto
- `GET /system/monitor` — stato database e configurazione AI, senza chiamate esterne\n- `GET /audit/events` — registro paginato delle azioni dell’owner, senza numeri o payload personali
- `/call-records/maintenance/purge` — applicazione della retention policy
- `/blocked-numbers` — lista di blocco lato utente

## Test

```bash
pytest
```

I test usano database SQLite temporanei e un provider AI simulato: non consumano credito Mistral e non richiedono una chiave API.

## Architettura

Vedi [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) e [docs/AI_ARCHITECTURE.md](docs/AI_ARCHITECTURE.md) per la fondazione multi-agente AI (SENTINEL, SHADOW e NEXUS).

## CI

GitHub Actions (Python 3.12): installazione dipendenze, lint Ruff, verifica import, ciclo migrazioni Alembic (upgrade/downgrade/upgrade) verifica del driver e delle migrazioni PostgreSQL, e `pytest` completo (FASE 1 + FASE 2 + FASE 3).
