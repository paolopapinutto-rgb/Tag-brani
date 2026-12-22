#!/bin/bash
# Crea TagBrani.app per Mac (Apple Silicon M1/M2/M3/M4, anche Intel).
cd "$(dirname "$0")" || exit 1
echo
echo " ===== Creazione di TagBrani.app ====="
echo

# Serve il Python di python.org (quello di Apple non ha una grafica Tk funzionante)
PY=""
for c in /Library/Frameworks/Python.framework/Versions/3.1[0-9]/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
         /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if [ -x "$c" ] && "$c" -c "import tkinter; tkinter.Tcl().eval('info patchlevel')" >/dev/null 2>&1; then
    v=$("$c" -c "import tkinter; print(tkinter.TkVersion)")
    if [ "$v" != "8.5" ]; then PY="$c"; break; fi
  fi
done
if [ -z "$PY" ]; then
  echo " Manca Python. Scarica e installa 'macOS 64-bit universal2 installer'"
  echo " da https://www.python.org/downloads/macos/ e poi rilancia questo file."
  open "https://www.python.org/downloads/macos/"
  read -r -p " Premi Invio per chiudere..."
  exit 1
fi
echo " Uso Python: $PY"

echo " 1/3  Preparo l'ambiente e installo i componenti (qualche minuto)..."
"$PY" -m venv .venv-build || exit 1
source .venv-build/bin/activate
python -m pip install --upgrade pip >/dev/null
python -m pip install --upgrade mutagen librosa soundfile imageio-ffmpeg reportlab pillow certifi pyinstaller || { echo " Errore nell'installazione."; read -r; exit 1; }

echo
echo " 2/3  Creo l'app (5-10 minuti)..."
python -m PyInstaller --noconfirm --clean --windowed --onedir --name TagBrani \
  --icon icona.ico --add-data "icona.ico:." \
  --osx-bundle-identifier it.tagbrani.app \
  --collect-all librosa --collect-all imageio_ffmpeg --collect-data reportlab --collect-data certifi \
  --hidden-import sklearn.utils._typedefs --hidden-import sklearn.neighbors._partition_nodes \
  TagBrani.pyw || { echo " Errore: manda uno screenshot di questa finestra."; read -r; exit 1; }

# firma locale e sblocco, altrimenti macOS la blocca
codesign --force --deep -s - dist/TagBrani.app >/dev/null 2>&1
xattr -cr dist/TagBrani.app

echo
echo " 3/3  Fatto! L'app e' in: $(pwd)/dist/TagBrani.app"
echo " Trascinala nella cartella Applicazioni."
echo " La prima volta: clic destro sull'app > Apri > Apri."
open dist
read -r -p " Premi Invio per chiudere..."
