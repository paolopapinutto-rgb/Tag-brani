@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Python non e' installato.
  echo  Scaricalo da https://www.python.org/downloads/
  echo  e durante l'installazione spunta "Add python.exe to PATH".
  echo.
  start https://www.python.org/downloads/
  pause
  exit /b
)
python -c "import mutagen, librosa, imageio_ffmpeg, reportlab, PIL, certifi" 2>nul
if errorlevel 1 (
  echo  Prima volta: installo i componenti necessari, attendi un paio di minuti...
  python -m pip install --upgrade mutagen librosa soundfile imageio-ffmpeg reportlab pillow certifi
)
start "" pythonw "%~dp0TagBrani.pyw" %1
