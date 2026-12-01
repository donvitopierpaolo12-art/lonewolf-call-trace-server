# LONEWOLF CALL TRACE — Architettura (FASE 1)

## Obiettivo della fase

Base backend professionale, pulita e verificabile: applicazione FastAPI minimale con configurazione centralizzata, logging strutturato, gestione sicura degli errori, endpoint di health e pipeline CI.

## Componenti

### Applicazione (`app/main.py`)

Application factory `create_app()`:

- registra il router di health;
- configura CORS **restrittivo** (nessuna origine di default; consentite solo via `CORS_ORIGINS`);
- registra handler centralizzati per `HTTPException`, errori di validazione ed eccezioni non gestite;
- in `ENVIRONMENT=production` disabilita `/docs` e `/openapi.json`.

### Configurazione (`app/core/config.py`)

`pydantic-settings` con `Settings` caricato da variabili d'ambiente e file `.env` (mai committato). Nessun segreto nel codice.

### Logging (`app/core/logging.py`)

- output JSON strutturato su stdout;
- filtro `SensitiveFilter` che scarta record contenenti marker sensibili (password, token, secret, api_key, authorization, cookie, credentials);
- nei log di eccezione viene registrato solo il tipo di eccezione, mai lo stack trace completo.

### Sicurezza (`app/core/security.py`)

- risposte di errore JSON coerenti senza dettagli interni;
- `validation_exception_handler` restituisce errori di campo senza riecheggiare l'input grezzo;
- `unhandled_exception_handler` restituisce un generico 500, mai stack trace al client;
- `validate_identifier` per la validazione degli input.

### API (`app/api/routes/health.py`)

| Endpoint     | Descrizione                    |
| ------------ | ------------------------------ |
| `GET /health`| Stato del servizio + versione  |
| `GET /`      | Descrizione minima del servizio|

## Predisposizioni per le fasi successive

- `app/schemas/` per i modelli Pydantic dei dati di chiamata forniti dall'utente;
- `app/services/` per la logica di analisi e classificazione;
- integrazione Mistral AI tramite chiave in variabile d'ambiente (vedi `.env.example`, non ancora implementata).

## CI (`.github/workflows/tests.yml`)

Python 3.12 → installazione dipendenze → verifica import dell'app → `pytest`. Fallisce e interrompe la pipeline a ogni errore. Nessun segreto GitHub necessario.
