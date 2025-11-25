# Image Downloader

Script Python per scaricare immagini da una lista di URL contenuta in un file di testo.

## Descrizione

Questo programma legge una lista di URL di immagini da un file di testo, rimuove i duplicati e scarica tutte le immagini in una cartella dedicata. Il programma gestisce automaticamente gli errori e si interrompe se si verificano troppi errori consecutivi.

## Requisiti

- Python >= 3.10
- [uv](https://github.com/astral-sh/uv) (package manager)

## Installazione

1. Assicurati di avere `uv` installato. Se non lo hai, installalo seguendo le [istruzioni ufficiali](https://github.com/astral-sh/uv).

2. Installa le dipendenze del progetto:
   ```bash
   uv init
   uv sync
   ```

## Utilizzo

### Preparazione del file di input

Crea un file denominato `img_list.txt` nella directory principale del progetto. Il file deve contenere un URL per riga, ad esempio:

```
https://example.com/image1.jpg
https://example.com/image2.png
https://example.com/image3.jpg
```

### Esecuzione del programma

Esegui lo script con il comando:

```bash
uv run python main.py
```

### Output

Il programma:
1. Carica gli URL dal file `img_list.txt`
2. Rimuove eventuali URL duplicati
3. Crea la cartella `IMAGES` (se non esiste già)
4. Scarica tutte le immagini nella cartella `IMAGES`
5. Mostra il progresso per ogni immagine scaricata

Durante l'esecuzione vedrai output come:
```
[1 / 100] Downloading: https://example.com/image1.jpg
[1 / 100] ✓ Saved: image1.jpg
[2 / 100] Downloading: https://example.com/image2.png
[2 / 100] ✓ Saved: image2.png
...
```

## Caratteristiche

- **Rimozione duplicati**: Elimina automaticamente gli URL duplicati dalla lista
- **Download limitato**: Massimo 3 download simultanei per evitare sovraccarichi
- **Progresso in tempo reale**: Mostra l'URL corrente e il progresso (es. `[12 / 1003]`)
- **Gestione errori**: Continua con l'immagine successiva in caso di errore su una singola immagine
- **Protezione da errori consecutivi**: Si interrompe automaticamente se si verificano più di 5 errori consecutivi, avvisando l'utente
- **Gestione conflitti**: Se un file esiste già, viene salvato con un suffisso numerico (es. `image_1.jpg`)

## Configurazione

Puoi modificare le costanti nel file `main.py` per personalizzare il comportamento:

- `INPUT_FILE`: Nome del file di input (default: `"img_list.txt"`)
- `OUTPUT_DIR`: Nome della cartella di output (default: `"IMAGES"`)
- `MAX_CONCURRENT_DOWNLOADS`: Numero massimo di download simultanei (default: `3`)
- `MAX_CONSECUTIVE_ERRORS`: Numero massimo di errori consecutivi prima di fermarsi (default: `5`)

## Gestione Errori

### Errori su singole immagini

Se un'immagine non può essere scaricata (errore HTTP, timeout, ecc.), il programma:
- Mostra un messaggio di errore con l'URL problematico
- Continua automaticamente con l'immagine successiva
- Incrementa il contatore degli errori consecutivi

### Troppi errori consecutivi

Se si verificano più di 5 errori consecutivi, il programma:
- Si interrompe automaticamente
- Mostra un messaggio di avviso con:
  - Il numero di errori consecutivi rilevati
  - Il numero di immagini rimanenti da scaricare
- Termina l'esecuzione in modo sicuro

Esempio di messaggio di interruzione:
```
================================================================================
ATTENZIONE: Rilevati 5 errori consecutivi!
Il programma è stato interrotto per evitare ulteriori errori.
Immagini rimanenti: 245
================================================================================
```

## Struttura del progetto

```
img_downloader/
├── main.py              # Script principale
├── img_list.txt         # File di input con gli URL (da creare)
├── IMAGES/              # Cartella di output (creata automaticamente)
├── pyproject.toml       # Configurazione del progetto
└── README.md            # Questo file
```

## Note

- Il programma mantiene l'ordine originale degli URL dopo la rimozione dei duplicati
- I nomi dei file vengono estratti automaticamente dagli URL
- Se un URL non contiene un nome file valido, viene utilizzato `image.jpg` come default
- Il programma è progettato per essere robusto e gestire vari tipi di errori di rete

## Risoluzione problemi

### Il file `img_list.txt` non viene trovato

Assicurati che il file `img_list.txt` esista nella stessa directory del file `main.py`.

### Errori di connessione

Se riscontri molti errori di connessione:
- Verifica la tua connessione internet
- Controlla che gli URL nel file siano validi e accessibili
- Considera di aumentare il valore di `MAX_CONSECUTIVE_ERRORS` se necessario

### Dipendenze mancanti

Se ricevi errori relativi a moduli mancanti, esegui:
```bash
uv sync
```

## Licenza

Questo progetto è fornito così com'è, senza garanzie.


