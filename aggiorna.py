# -*- coding: utf-8 -*-
"""Aggiornamenti di Tag Brani: controlla l'ultima release su GitHub, la scarica e la installa."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

from cerca_copertine import UA, contesto_ssl
from versione import VERSIONE

API = "https://api.github.com/repos/paolopapinutto-rgb/tag-brani/releases/latest"
CARTELLA = os.path.join(tempfile.gettempdir(), "TagBrani-aggiornamento")
FILE = {"win32": "TagBrani-Windows-Setup.exe", "darwin": "TagBrani-Mac-AppleSilicon.dmg"}


def _numeri(v):
    m = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", v or "")
    return tuple(int(x or 0) for x in m.groups()) if m else None


def _apri(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout, context=contesto_ssl())


def controlla():
    """Ritorna {versione, url, sha256, dimensione} se c'e' una versione piu' recente, altrimenti None."""
    with _apri(API, 15) as r:
        rel = json.load(r)
    nuova = _numeri(rel.get("tag_name"))
    if not nuova or nuova <= _numeri(VERSIONE):
        return None
    info = {"versione": rel["tag_name"].lstrip("v"), "url": None, "sha256": None, "dimensione": 0}
    for a in rel.get("assets", []):
        if a["name"] == FILE.get(sys.platform) and (a.get("digest") or "").startswith("sha256:"):
            info.update(url=a["browser_download_url"], sha256=a["digest"][7:], dimensione=a["size"])
    return info


def app_mac():
    """Percorso di TagBrani.app in esecuzione."""
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(sys.executable))))


def installabile():
    """Vero se il programma puo' aggiornarsi da solo (non da sorgente ne' dal .dmg aperto)."""
    if not getattr(sys, "frozen", False):
        return False
    if sys.platform == "darwin":
        app = app_mac()
        return (app.endswith(".app") and "/AppTranslocation/" not in app
                and os.access(os.path.dirname(app), os.W_OK))
    return sys.platform == "win32"


def scarica(info, avanzamento=lambda fatto: None):
    """Scarica l'installatore e ne verifica l'impronta. Ritorna il percorso."""
    pulisci()
    os.makedirs(CARTELLA, exist_ok=True)
    dest = os.path.join(CARTELLA, FILE[sys.platform])
    h, fatto = hashlib.sha256(), 0
    with _apri(info["url"], 60) as r, open(dest, "wb") as f:
        while True:
            pezzo = r.read(1 << 18)
            if not pezzo:
                break
            f.write(pezzo)
            h.update(pezzo)
            fatto += len(pezzo)
            avanzamento(fatto)
    if h.hexdigest() != info["sha256"]:
        pulisci()
        raise RuntimeError("il file scaricato è incompleto, riprova")
    return dest


def _ambiente():
    # il programma nuovo non deve ereditare le variabili interne di quello vecchio
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("_PYI", "TCL_LIBRARY", "TK_LIBRARY"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def installa(percorso):
    """Avvia l'installazione. Dopo questa chiamata il programma deve chiudersi subito:
    la versione nuova si riapre da sola."""
    if sys.platform == "win32":
        subprocess.Popen([percorso, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER",
                          "/CLOSEAPPLICATIONS", "/AGGIORNA=1"], env=_ambiente(), close_fds=True)
        return
    app = app_mac()
    nuova = os.path.join(os.path.dirname(app), ".TagBrani-nuova.app")
    vecchia = os.path.join(os.path.dirname(app), ".TagBrani-vecchia.app")
    monta = tempfile.mkdtemp(prefix="tagbrani-")
    subprocess.run(["hdiutil", "attach", percorso, "-mountpoint", monta, "-nobrowse", "-readonly"],
                   check=True, stdout=subprocess.DEVNULL)
    try:
        shutil.rmtree(nuova, ignore_errors=True)
        subprocess.run(["ditto", os.path.join(monta, "TagBrani.app"), nuova], check=True)
    finally:
        subprocess.run(["hdiutil", "detach", monta, "-force"], stdout=subprocess.DEVNULL)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", nuova], check=True)
    # aspetta la chiusura, scambia le due app (se fallisce rimette la vecchia) e riapre
    script = ('while kill -0 "$1" 2>/dev/null; do sleep 0.3; done; rm -rf "$4"; '
              'mv "$2" "$4" && { mv "$3" "$2" || mv "$4" "$2"; }; rm -rf "$4"; open "$2"')
    subprocess.Popen(["/bin/sh", "-c", script, "sh", str(os.getpid()), app, nuova, vecchia],
                     env=_ambiente(), start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def pulisci():
    """Toglie l'installatore scaricato per l'aggiornamento precedente."""
    shutil.rmtree(CARTELLA, ignore_errors=True)
