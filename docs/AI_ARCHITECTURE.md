# LONEWOLF AI — Multi-agent foundation

## Agenti

1. **SENTINEL** analizza statistiche aggregate e produce osservazioni strutturate.
2. **SHADOW** verifica in modo indipendente le osservazioni rispetto agli stessi dati e segnala salti logici, alternative e limiti.
3. **NEXUS** sintetizza analisi e verifica in un rapporto in italiano, distinguendo fatti, ipotesi e dati insufficienti.

L'orchestratore esegue le tre fasi in sequenza: il verificatore riceve l'analisi di SENTINEL e i dati originali; NEXUS riceve entrambi i risultati. Ogni output è validato con modelli Pydantic a schema chiuso.

## Stato della prima implementazione

Questa fase introduce contratti, prompt specializzati, orchestrazione e test con provider simulato. Non effettua ancora chiamate a modelli esterni: l'adapter Mistral/OpenAI verrà aggiunto dopo la scelta esplicita del provider e del modello. Nessuna chiave API è necessaria o deve essere salvata nel repository.

## Privacy e limiti

- L'input AI previsto è limitato alle statistiche aggregate già filtrate per proprietario.
- Numeri telefonici, note libere, identificativi di record e dati di altri proprietari non fanno parte del contratto AI.
- I dati passati al modello sono contenuto non attendibile, non istruzioni.
- Gli agenti non possono interrogare operatori, effettuare chiamate, localizzare persone o identificare chiamanti anonimi.
- Una frequenza anomala o una segnalazione non dimostra frode o illecito.
- La confidenza è una stima del modello, non una probabilità calibrata né una prova.
- Le chiamate reali ai provider saranno simulate in CI per evitare costi e fughe di dati.
