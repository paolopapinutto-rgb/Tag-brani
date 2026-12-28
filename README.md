# Tag Brani

Programma per file audio (mp3, flac, wav, aiff, m4a, ogg, opus, wma):
BPM automatico, genere, artista/titolo, copertine nei file (anche da Discogs) e stampa di copertine CD/DVD e borderò(no autori).

## Scarica

- [Windows (setup)](https://github.com/paolopapinutto-rgb/tag-brani/releases/latest/download/TagBrani-Windows-Setup.exe)
- [Mac Apple Silicon (.dmg)](https://github.com/paolopapinutto-rgb/tag-brani/releases/latest/download/TagBrani-Mac-AppleSilicon.dmg)

Istruzioni e novità sono nella [pagina dell'ultima versione](https://github.com/paolopapinutto-rgb/tag-brani/releases/latest). Elenco completo: [NOVITA.md](NOVITA.md).

## Da sorgente

`pip install -r requirements.txt` poi `python TagBrani.pyw`.

## Pubblicare una nuova versione

1. Cambia il numero in `versione.py`.
2. Aggiungi la voce con lo stesso numero in `NOVITA.md`.
3. Porta le modifiche su `main`: gli installatori vengono compilati, provati e pubblicati da soli.
