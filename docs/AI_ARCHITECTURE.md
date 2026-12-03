# LONEWOLF AI — Multi-agent foundation

## Agenti

1. **SENTINEL** analizza statistiche aggregate e produce osservazioni strutturate.
2. **SHADOW** verifica in modo indipendente le osservazioni rispetto agli stessi dati e segnala salti logici, alternative e limiti.
3. **NEXUS** sintetizza analisi e verifica in un rapporto in italiano, distinguendo fatti, ipotesi e dati insufficienti.

L'orchestratore esegue le tre fasi in sequenza: il verificatore riceve l'analisi di SENTINEL e i dati originali; NEXUS riceve entrambi i risultati. Ogni output è validato con modelli Pydantic a schema chiuso.

## Integrazione Mistral

- Provider: Mistral Chat Completions API `/v1/chat/completions`.
- Output JSON mode, con schema Pydantic nel prompt e validazione locale obbligatoria.
- Modello configurabile tramite `MISTRAL_MODEL` (default `mistral-large-latest`).
- Timeout configurabile tramite `MISTRAL_TIMEOUT_SECONDS`.
- Chiave letta esclusivamente da `MISTRAL_API_KEY`; non inserirla nel repository.
- Endpoint autenticato: `POST /ai/reports?days=30`.
- Il rapporto è generato al momento e non viene persistito in questa versione.
- Senza chiave, l'endpoint risponde 503 senza chiamate esterne.
- Timeout ed errori upstream sono convertiti in risposte HTTP generiche; i segreti non vengono restituiti.

## Stato dei test

La CI usa un provider simulato: nessuna chiave Mistral o credito API è necessario per i test.

## Privacy e limiti

- L'input AI previsto è limitato alle statistiche aggregate già filtrate per proprietario.
- Numeri telefonici, note libere, identificativi di record e dati di altri proprietari non fanno parte del contratto AI.
- I dati passati al modello sono contenuto non attendibile, non istruzioni.
- Gli agenti non possono interrogare operatori, effettuare chiamate, localizzare persone o identificare chiamanti anonimi.
- Una frequenza anomala o una segnalazione non dimostra frode o illecito.
- La confidenza è una stima del modello, non una probabilità calibrata né una prova.
- Le chiamate reali ai provider saranno simulate in CI per evitare costi e fughe di dati.
