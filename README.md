# LONEWOLF CALL TRACE — Server

Backend FastAPI per l'analisi **legittima** di dati di chiamate forniti dall'utente, con architettura modulare predisposta all'integrazione con Mistral AI.

> ⚠️ **Ambito di uso consentito**: il sistema analizza esclusivamente dati che l'utente fornisce legittimamente. Non implementa, e non implementerà, tecniche per aggirare reti telefoniche, intercettare comunicazioni, identificare intestatari di numeri privati o tracciare persone senza autorizzazione.

## Requisiti

- Python 3.12+
- pip

## Installazione

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Configurazione

```bash
cp .env.example .env
# Modifica .env con i valori corretti. Non inserire credenziali reali nel repository.
```

Variabili principali:

| Variabile      | Default        | Descrizione                                        |
| -------------- | -------------- | -------------------------------------------------- |
| `ENVIRONMENT`  | `development`  | `production` disabilita `/docs` e OpenAPI pubblico |
| `LOG_LEVEL`    | `INFO`         | Livello di logging                                 |
| `CORS_ORIGINS` | *(vuoto)*      | Origini CORS ammesse, separate da virgola          |

CORS è restrittivo per default: senza configurazione esplicita non sono ammesse origini esterne.

## Avvio locale

```bash
uvicorn app.main:app --reload --port 8000
```

Endpoint:

- `GET /` — descrizione del servizio
- `GET /health` — health check
- `GET /docs` — documentazione OpenAPI (non disponibile in produzione)

## Test

```bash
pytest
```

## Architettura

Vedi [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Struttura:

```
app/
├── main.py            # Application factory FastAPI
├── core/              # Configurazione, logging, sicurezza
├── api/routes/        # Endpoint HTTP
├── schemas/           # Modelli Pydantic (fase 2)
└── services/          # Logica di business (fase 2)
```

## CI

GitHub Actions esegue su `main` e sulle PR: installazione dipendenze (Python 3.12), verifica di caricamento dell'app e `pytest`. Nessun segreto richiesto.
