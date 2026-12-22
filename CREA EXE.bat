@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  ===== Creazione di TagBrani.exe =====
echo.
where python >nul 2>nul
if errorlevel 1 (
  echo  Python non e' installato. Scaricalo da https://www.python.org/downloads/
  echo  e durante l'installazione spunta "Add python.exe to PATH".
  start https://www.python.org/downloads/
  pause
  exit /b
)
echo  1/3  Installo i componenti (qualche minuto la prima volta)...
python -m pip install --upgrade mutagen librosa soundfile imageio-ffmpeg reportlab pillow certifi pyinstaller
if errorlevel 1 goto errore
echo.
echo  2/3  Creo l'exe (5-10 minuti, non chiudere questa finestra)...
python -m PyInstaller --noconfirm --clean --windowed --onedir --name TagBrani ^
  --icon icona.ico --add-data "icona.ico;." ^
  --collect-all librosa --collect-all imageio_ffmpeg --collect-data reportlab --collect-data certifi ^
  --hidden-import sklearn.utils._typedefs --hidden-import sklearn.neighbors._partition_nodes ^
  TagBrani.pyw
if errorlevel 1 goto errore
echo.
echo  3/3  Fatto!
echo  Il programma e' nella cartella:  %~dp0dist\TagBrani
echo  Avvia TagBrani.exe. Puoi copiare tutta la cartella TagBrani dove vuoi
echo  (anche su un altro PC, senza Python) e creare un collegamento sul desktop.
explorer "%~dp0dist\TagBrani"
pause
exit /b
:errore
echo.
echo  Qualcosa e' andato storto: fai uno screenshot di questa finestra e mandamelo.
pause
