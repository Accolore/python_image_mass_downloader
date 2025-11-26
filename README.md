# Image Downloader

Script Python per scaricare immagini da una lista di URL contenuta in un file di testo.

## Descrizione

Questo programma legge una lista di URL di immagini da un file di testo, rimuove i duplicati e scarica tutte le immagini in una cartella dedicata.
Ogni immagine viene:
- scaricata (se non già presente in locale),
- salvata in un formato coerente con l'estensione indicata nell'URL (JPG, PNG, WEBP, GIF, oppure JPG di default se l'estensione non è riconosciuta),
- opzionalmente ridimensionata in modo che il lato più lungo non superi un valore configurabile (default: 1280 pixel).

Il programma gestisce in modo robusto gli errori di rete, ritenta più volte il download in caso di problemi e registra gli URL problematici in un file di log dedicato.

## Requisiti

- Python >= 3.10
- [uv](https://github.com/astral-sh/uv) (package manager)

## Installazione

1. Assicurati di avere `uv` installato. Se non lo hai, installalo seguendo le [istruzioni ufficiali](https://github.com/astral-sh/uv).

2. Installa le dipendenze del progetto:
   ```bash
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
4. Scarica tutte le immagini nella cartella `IMAGES` (saltando quelle già presenti)
5. Determina il formato atteso in base all'estensione dell'URL (JPG/PNG/WEBP/GIF, altrimenti JPG)
6. Se il formato reale dell'immagine non corrisponde a quello atteso, converte l'immagine nel formato atteso
7. Ridimensiona ogni immagine in modo che il lato più lungo sia al massimo il valore configurato (default 1280 pixel), se necessario
8. Mostra il progresso per ogni immagine processata

Durante l'esecuzione vedrai output come:
```
[1 / 100] Downloading: https://example.com/image1.jpg
[1 / 100] ✓ Saved (JPEG, resized): image1.jpg
[2 / 100] Downloading: https://example.com/image2.png
[2 / 100] ✓ Saved (PNG, resized): image2.png
[3 / 100] ✓ Skipping existing file: image3.jpg (URL: https://example.com/image3.jpg)
...
```

## Caratteristiche

- **Rimozione duplicati**: Elimina automaticamente gli URL duplicati dalla lista
- **Download limitato**: Massimo 3 download simultanei per evitare sovraccarichi
- **Progresso in tempo reale**: Mostra l'URL corrente e il progresso (es. `[12 / 1003]`)
- **Formato coerente con l'URL**: Ogni immagine viene salvata nel formato indicato dall'estensione dell'URL (JPG/PNG/WEBP/GIF). Se il file sorgente contiene un formato diverso da quello dichiarato, i dati vengono convertiti nel formato atteso in fase di salvataggio
- **Ridimensionamento immagini**: Se il lato più lungo dell'immagine è maggiore o uguale a `MAX_IMAGE_LONGEST_SIDE`, l'immagine viene scalata mantenendo il rapporto d'aspetto; se è inferiore, non viene modificata
- **Gestione errori con retry**: In caso di errore sul download di una singola immagine, il programma ritenta automaticamente fino a 3 volte prima di considerare il download fallito
- **File di log per gli errori**: Gli URL che non è stato possibile scaricare dopo i ritenti vengono registrati in `download_errors.log` insieme a un messaggio di errore sintetico
- **Skip file già presenti**: Se il file di destinazione corrispondente all'URL esiste già nella cartella `IMAGES`, il download viene saltato e l'immagine viene conteggiata come "skipped"

## Configurazione

Puoi modificare le costanti nel file `config.py` per personalizzare il comportamento:

- `INPUT_FILE`: Nome del file di input (default: `"img_list.txt"`)
- `OUTPUT_DIR`: Nome della cartella di output (default: `"IMAGES"`)
- `ERROR_LOG_FILE`: Nome del file di log in cui vengono registrati gli errori di download (default: `"download_errors.log"`)
- `MAX_CONCURRENT_DOWNLOADS`: Numero massimo di download simultanei (default: `3`)
- `MAX_CONSECUTIVE_ERRORS`: Numero massimo di errori consecutivi prima di fermarsi (default: `10000` o valore impostato nel codice)
- `MAX_DOWNLOAD_RETRIES`: Numero massimo di tentativi di download per la stessa immagine prima di considerarla fallita (default: `3`)
- `MAX_IMAGE_LONGEST_SIDE`: Massima dimensione (in pixel) del lato più lungo dell'immagine dopo il ridimensionamento (default: `1280`)

## Gestione Errori

### Errori su singole immagini

Se un'immagine non può essere scaricata (errore HTTP, timeout, ecc.), il programma:
- Mostra un messaggio di errore con l'URL problematico
- Ritenta il download fino a `MAX_DOWNLOAD_RETRIES` volte
- Se tutti i tentativi falliscono, registra l'URL e il messaggio di errore in `download_errors.log`
- Continua automaticamente con l'immagine successiva
- Incrementa il contatore degli errori consecutivi

### Troppi errori consecutivi

Se si verificano più errori consecutivi del valore configurato in `MAX_CONSECUTIVE_ERRORS`, il programma:
- Si interrompe automaticamente
- Mostra un messaggio di avviso con:
  - Il numero di errori consecutivi rilevati
  - Il numero di immagini rimanenti da scaricare
- Termina l'esecuzione in modo sicuro

Esempio di messaggio di interruzione:
```
================================================================================
ATTENZIONE: Rilevati N errori consecutivi!
Il programma è stato interrotto per evitare ulteriori errori.
Immagini rimanenti: 245
================================================================================
```

## Struttura del progetto

```
img_downloader/
├── main.py              # Script principale
├── config.py            # Configurazione del programma (costanti)
├── img_list.txt         # File di input con gli URL (da creare)
├── IMAGES/              # Cartella di output (creata automaticamente)
├── pyproject.toml       # Configurazione del progetto
└── README.md            # Questo file
```

## Note

- Il programma mantiene l'ordine originale degli URL dopo la rimozione dei duplicati
- I nomi dei file vengono estratti automaticamente dagli URL e la loro estensione viene normalizzata in base al formato atteso (es. `.jpeg` → `.jpg`)
- Se un URL non contiene un nome file valido, viene utilizzato un nome di default (`image` più estensione coerente con il formato atteso, ad esempio `image.jpg`)
- Le immagini già presenti in `IMAGES` non vengono riscaricate, ma vengono conteggiate come "skipped" nel riepilogo finale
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

