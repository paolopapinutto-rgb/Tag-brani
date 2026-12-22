#!/bin/bash
# Avvia Tag Brani su Mac senza creare l'app.
cd "$(dirname "$0")" || exit 1
PY=""
for c in /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if [ -x "$c" ] && "$c" -c "import tkinter" >/dev/null 2>&1; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo " Installa Python da https://www.python.org/downloads/macos/ e rilancia."
  open "https://www.python.org/downloads/macos/"; read -r; exit 1
fi
if [ ! -d .venv ]; then
  echo " Prima volta: installo i componenti..."
  "$PY" -m venv .venv && .venv/bin/python -m pip install --upgrade mutagen librosa soundfile imageio-ffmpeg reportlab pillow certifi
fi
.venv/bin/python TagBrani.pyw "$@"
