# -*- coding: utf-8 -*-
"""Stampa le note di rilascio della versione corrente (voce di NOVITA.md + istruzioni)."""
import os
import re
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from versione import VERSIONE  # noqa: E402

ISTRUZIONI = """
## Come si installa

- **Windows**: scarica `TagBrani-Windows-Setup.exe` e aprilo. Se appare "PC protetto da Windows", premi *Ulteriori informazioni* e poi *Esegui comunque*.
- **Mac (Apple Silicon: M1 e successivi)**: scarica `TagBrani-Mac-AppleSilicon.dmg`, aprilo e trascina TagBrani in Applicazioni. Alla prima apertura macOS lo blocca: vai in *Impostazioni di Sistema > Privacy e sicurezza* e premi *Apri comunque*.

Gli avvisi compaiono solo la prima volta, perché il programma non ha una firma a pagamento.
"""


def note():
    with open(os.path.join(RADICE, "NOVITA.md"), encoding="utf-8") as f:
        testo = f.read()
    m = re.search(r"^## %s\s*\n(.*?)(?=^## |\Z)" % re.escape(VERSIONE), testo, re.M | re.S)
    if not m or not m.group(1).strip():
        sys.exit("In NOVITA.md manca la voce per la versione " + VERSIONE)
    return "## Novità\n\n" + m.group(1).strip() + "\n" + ISTRUZIONI


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(note())
