# -*- coding: utf-8 -*-
"""
Tag Brani - aggiunge BPM e Genere ai file audio.

Formati: mp3, flac, wav, aiff, m4a/mp4/aac, ogg, opus, wma
Uso:
    python tag_brani.py "C:\\Musica"            -> analizza e scrive i tag
    python tag_brani.py "C:\\Musica" --prova    -> solo report, non modifica nulla
    python tag_brani.py "C:\\Musica" --sovrascrivi   -> ricalcola anche se il tag c'e' gia'
    python tag_brani.py "C:\\Musica" --genere-online  -> cerca il genere su MusicBrainz
Alla fine crea "report_tag.csv" nella cartella analizzata.
"""
import argparse
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import mutagen
from mutagen.id3 import ID3, TBPM, TCON, ID3NoHeaderError
from mutagen.mp4 import MP4
from mutagen.asf import ASF

ESTENSIONI = {".mp3", ".flac", ".wav", ".aif", ".aiff", ".m4a", ".mp4", ".aac",
              ".ogg", ".oga", ".opus", ".wma"}


# ---------------------------------------------------------------- BPM
def _ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def carica_audio(percorso, sr=22050, max_sec=120):
    """Decodifica qualsiasi formato con ffmpeg (mono, 22 kHz), prendendo
    fino a max_sec secondi dalla parte centrale del brano."""
    import subprocess
    import numpy as np
    durata = 0.0
    try:
        durata = float(mutagen.File(percorso).info.length)
    except Exception:
        pass
    inizio = max(0.0, durata / 2 - max_sec / 2) if durata > max_sec + 30 else 0.0
    cmd = [_ffmpeg(), "-v", "error", "-nostdin", "-ss", "%.2f" % inizio, "-t", str(max_sec),
           "-i", percorso, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000  # niente finestra nera su Windows
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
    y = np.frombuffer(r.stdout, dtype=np.float32)
    if y.size < sr * 3:
        raise RuntimeError("audio non leggibile " + r.stderr.decode("utf-8", "ignore")[:120])
    return y, sr


def calcola_bpm(percorso):
    """Stima il BPM analizzando fino a 120 s dal centro del brano."""
    import numpy as np
    import librosa
    y, sr = carica_audio(percorso)
    hop = 256
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    tempo = librosa.feature.tempo(onset_envelope=onset, sr=sr, hop_length=hop, aggregate=np.median)
    bpm = float(np.atleast_1d(tempo)[0])
    # affina con l'autocorrelazione dell'inviluppo, vicino alla stima iniziale
    try:
        fps = sr / hop
        ac = librosa.autocorrelate(onset - onset.mean())
        centro = fps * 60.0 / bpm
        lo, hi = int(centro * 0.92), int(centro * 1.08) + 1
        lag = lo + int(np.argmax(ac[lo:hi]))
        a_, b_, c_ = ac[lag - 1], ac[lag], ac[lag + 1]
        den = a_ - 2 * b_ + c_
        delta = 0.5 * (a_ - c_) / den if den else 0.0
        bpm = 60.0 * fps / (lag + delta)
    except Exception:
        pass
    # riporta in un intervallo "da DJ" (70-180) per evitare meta'/doppio
    while bpm and bpm < 70:
        bpm *= 2
    while bpm > 180:
        bpm /= 2
    return int(round(bpm))


# ---------------------------------------------------------------- lettura/scrittura tag
def leggi_tag(percorso):
    """Ritorna (artista, titolo, bpm, genere) gia' presenti nel file."""
    f = mutagen.File(percorso)
    if f is None or f.tags is None:
        return "", "", "", ""
    t = f.tags
    def val(*chiavi):
        for k in chiavi:
            try:
                v = t.get(k) if hasattr(t, "get") else None
            except Exception:
                v = None
            if v is None:
                continue
            if hasattr(v, "text"):          # frame ID3
                v = v.text
            if not isinstance(v, (list, tuple)):
                v = [v]
            if v and str(v[0]).strip():
                return str(v[0]).strip()
        return ""
    if isinstance(t, ID3) or hasattr(t, "getall"):          # mp3, wav, aiff
        return val("TPE1"), val("TIT2"), val("TBPM"), val("TCON")
    if isinstance(f, MP4):
        return val("\xa9ART"), val("\xa9nam"), val("tmpo"), val("\xa9gen")
    if isinstance(f, ASF):
        return val("Author"), val("Title"), val("WM/BeatsPerMinute"), val("WM/Genre")
    return (val("artist", "ARTIST"), val("title", "TITLE"),
            val("bpm", "BPM"), val("genre", "GENRE"))


def _disco_nei_tag(percorso):
    """Ritorna (album, numero del disco) letti dai tag; numero 0 se manca."""
    import re
    try:
        t = mutagen.File(percorso).tags
    except Exception:
        return "", 0
    def val(*chiavi):
        for k in chiavi:
            try:
                v = t.get(k)
            except Exception:
                v = None
            v = getattr(v, "text", v)
            while isinstance(v, (list, tuple)):     # MP4: [(disco, totale)]
                v = v[0] if v else None
            if v is not None and str(v).strip():
                return str(v).strip()
        return ""
    if t is None:
        return "", 0
    m = re.match(r"\d+", val("TPOS", "disk", "WM/PartOfSet", "discnumber"))
    return val("TALB", "\xa9alb", "WM/AlbumTitle", "album").lower(), int(m.group()) if m else 0


def numeri_disco(percorsi):
    """Numero del disco di ogni brano se e' un album in piu' CD, altrimenti None.
    Guarda le sottocartelle (CD1, CD 2, Disco 2...) e poi i tag. I tag valgono solo se
    l'album e' lo stesso per tutti: in una compilation i numeri vengono da dischi diversi."""
    import re
    def valido(numeri):
        return numeri if all(numeri) and len(set(numeri)) > 1 else None
    cartelle = [os.path.split(os.path.dirname(p)) for p in percorsi]
    if len({c[0] for c in cartelle}) == 1:
        trovati = [re.search(r"(?:^|[\W_])(?:cd|dis[ck]o?)[\s._-]*0*(\d{1,2})(?!\d)", c[1], re.I) for c in cartelle]
        numeri = valido([int(m.group(1)) if m else 0 for m in trovati])
        if numeri:
            return numeri
    tag = [_disco_nei_tag(p) for p in percorsi]
    if len({album for album, _ in tag}) == 1 and tag[0][0]:
        return valido([n for _, n in tag])
    return None


def scrivi_tag(percorso, bpm, genere, artista=None, titolo=None):
    """Scrive solo i campi passati (vuoto/None = non toccare)."""
    from mutagen.id3 import TPE1, TIT2
    ext = os.path.splitext(percorso)[1].lower()
    if ext in (".mp3", ".wav", ".aif", ".aiff"):
        if ext == ".mp3":
            try:
                tags = ID3(percorso)
            except ID3NoHeaderError:
                tags = ID3()
            f = None
        else:
            f = mutagen.File(percorso)
            if f.tags is None:
                f.add_tags()
            tags = f.tags
        if bpm:
            tags.setall("TBPM", [TBPM(encoding=3, text=str(bpm))])
        if genere:
            tags.setall("TCON", [TCON(encoding=3, text=genere)])
        if artista:
            tags.setall("TPE1", [TPE1(encoding=3, text=artista)])
        if titolo:
            tags.setall("TIT2", [TIT2(encoding=3, text=titolo)])
        if f is None:
            tags.save(percorso, v2_version=3)  # v2.3: massima compatibilita' (Windows, Serato, Rekordbox)
        else:
            f.save()
    elif ext in (".m4a", ".mp4", ".aac"):
        f = MP4(percorso)
        if f.tags is None:
            f.add_tags()
        if bpm:
            f.tags["tmpo"] = [int(bpm)]
        if genere:
            f.tags["\xa9gen"] = [genere]
        if artista:
            f.tags["\xa9ART"] = [artista]
        if titolo:
            f.tags["\xa9nam"] = [titolo]
        f.save()
    elif ext == ".wma":
        f = ASF(percorso)
        if bpm:
            f["WM/BeatsPerMinute"] = [str(bpm)]
        if genere:
            f["WM/Genre"] = [genere]
        if artista:
            f["Author"] = [artista]
        if titolo:
            f["Title"] = [titolo]
        f.save()
    else:  # flac, ogg, opus: commenti Vorbis
        f = mutagen.File(percorso)
        if f.tags is None:
            f.add_tags()
        if bpm:
            f.tags["BPM"] = [str(bpm)]
        if genere:
            f.tags["GENRE"] = [genere]
        if artista:
            f.tags["ARTIST"] = [artista]
        if titolo:
            f.tags["TITLE"] = [titolo]
        f.save()


def leggi_copertina(percorso):
    """Ritorna i byte dell'immagine di copertina inserita nel file, o None."""
    import base64
    try:
        f = mutagen.File(percorso)
    except Exception:
        return None
    if f is None:
        return None
    try:
        pics = getattr(f, "pictures", None)
        if pics:
            return pics[0].data
        t = f.tags
        if t is None:
            return None
        if hasattr(t, "getall"):
            ap = t.getall("APIC")
            return ap[0].data if ap else None
        if isinstance(f, MP4):
            c = t.get("covr")
            return bytes(c[0]) if c else None
        if isinstance(f, ASF):
            v = t.get("WM/Picture")
            if not v:
                return None
            raw = v[0].value
            i = 5
            for _ in range(2):  # salta mime e descrizione (UTF-16, fine = \0\0)
                while raw[i:i + 2] != b"\x00\x00":
                    i += 2
                i += 2
            return raw[i:]
        v = t.get("METADATA_BLOCK_PICTURE")
        if v:
            from mutagen.flac import Picture
            return Picture(base64.b64decode(v[0])).data
    except Exception:
        return None
    return None


# ---------------------------------------------------------------- genere online
_ultima_richiesta = [0.0]

def genere_musicbrainz(artista, titolo):
    """Cerca il brano su MusicBrainz e usa il tag piu' votato come genere."""
    if not artista:
        return ""
    def get(url):
        attesa = 1.1 - (time.time() - _ultima_richiesta[0])  # limite: 1 richiesta/s
        if attesa > 0:
            time.sleep(attesa)
        _ultima_richiesta[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": "TagBrani/1.0 ( locale )"})
        try:
            from cerca_copertine import contesto_ssl
            ctx = contesto_ssl()
        except Exception:
            ctx = None
        with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
            return json.loads(r.read().decode("utf-8"))
    def migliore(entita):
        voci = entita.get("genres") or entita.get("tags") or []
        voci = sorted(voci, key=lambda t: t.get("count", 0), reverse=True)
        return voci[0]["name"].title() if voci else ""
    try:
        if titolo:
            q = 'recording:"%s" AND artist:"%s"' % (titolo, artista)
            dati = get("https://musicbrainz.org/ws/2/recording?fmt=json&limit=1&query=" + urllib.parse.quote(q))
            rec = (dati.get("recordings") or [None])[0]
            if rec and int(rec.get("score", 0)) >= 85:
                d = get("https://musicbrainz.org/ws/2/recording/%s?fmt=json&inc=genres+tags" % rec["id"])
                g = migliore(d)
                if g:
                    return g
        dati = get("https://musicbrainz.org/ws/2/artist?fmt=json&limit=1&query=" + urllib.parse.quote('artist:"%s"' % artista))
        art = (dati.get("artists") or [None])[0]
        if art and int(art.get("score", 0)) >= 90:
            d = get("https://musicbrainz.org/ws/2/artist/%s?fmt=json&inc=genres+tags" % art["id"])
            return migliore(d)
    except Exception:
        pass
    return ""


def artista_titolo_da_nome(percorso):
    """Ricava artista e titolo dal nome del file.
    Accetta "Artista - Titolo", "Artista-Titolo", "Artista – Titolo"
    e toglie un eventuale numero di traccia iniziale ("01 - ", "01. ")."""
    import re
    nome = os.path.splitext(os.path.basename(percorso))[0].replace("_", " ").strip()
    nome = re.sub(r"^\s*\d{1,3}\s*[.\-)]\s*(?=\D)", "", nome)   # numero traccia
    for sep in (" - ", " – ", " — ", "–", "—", "-"):
        if sep in nome:
            a, t = nome.split(sep, 1)
            a, t = a.strip(), t.strip()
            if a and t:
                return a, t
    return "", nome.strip()


def artista_titolo(percorso, artista="", titolo=""):
    """Usa i tag se c'e' l'artista, altrimenti il nome del file."""
    if artista:
        return artista, titolo or artista_titolo_da_nome(percorso)[1]
    a2, t2 = artista_titolo_da_nome(percorso)
    if a2:
        return a2, t2
    return "", titolo or t2


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Aggiunge BPM e Genere ai file audio.")
    ap.add_argument("cartella", help="cartella con i brani (anche sottocartelle)")
    ap.add_argument("--prova", action="store_true", help="non modifica i file, crea solo il report")
    ap.add_argument("--sovrascrivi", action="store_true", help="ricalcola BPM e genere anche se gia' presenti")
    ap.add_argument("--genere-online", action="store_true", help="cerca il genere su MusicBrainz se manca")
    ap.add_argument("--genere", default="", help="imposta questo genere a tutti i brani senza genere")
    ap.add_argument("--solo-bpm", action="store_true", help="non toccare il genere")
    args = ap.parse_args()

    file_audio = []
    for radice, _, nomi in os.walk(args.cartella):
        for n in sorted(nomi):
            if os.path.splitext(n)[1].lower() in ESTENSIONI:
                file_audio.append(os.path.join(radice, n))
    if not file_audio:
        print("Nessun file audio trovato in", args.cartella)
        return 1
    print("Trovati %d file audio.%s\n" % (len(file_audio), " (modalita' prova: nessuna modifica)" if args.prova else ""))

    righe = []
    for i, p in enumerate(file_audio, 1):
        nome = os.path.relpath(p, args.cartella)
        riga = {"file": nome, "artista": "", "titolo": "", "bpm": "", "genere": "", "esito": ""}
        try:
            artista, titolo, bpm_old, gen_old = leggi_tag(p)
            artista, titolo = artista_titolo(p, artista, titolo)
            bpm = bpm_old
            if not bpm_old or args.sovrascrivi:
                bpm = calcola_bpm(p)
            genere = gen_old
            if not args.solo_bpm and (not gen_old or args.sovrascrivi):
                genere = ""
                if args.genere_online:
                    genere = genere_musicbrainz(artista, titolo)
                if not genere and args.genere:
                    genere = args.genere
                if not genere:
                    genere = gen_old
            cambia_bpm = str(bpm) != str(bpm_old)
            cambia_gen = genere != gen_old
            if args.prova:
                esito = "prova"
            elif cambia_bpm or cambia_gen:
                scrivi_tag(p, bpm if cambia_bpm else "", genere if cambia_gen else "")
                esito = "aggiornato"
            else:
                esito = "gia' a posto"
            riga.update(artista=artista, titolo=titolo, bpm=bpm, genere=genere, esito=esito)
        except Exception as e:
            riga["esito"] = "ERRORE: %s" % e
        righe.append(riga)
        print("[%d/%d] %-50s BPM %-4s %-18s %s" % (i, len(file_audio), nome[:50], riga["bpm"], riga["genere"][:18], riga["esito"]))

    report = os.path.join(args.cartella, "report_tag.csv")
    try:
        with open(report, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=list(righe[0].keys()), delimiter=";")
            w.writeheader()
            w.writerows(righe)
        print("\nReport salvato in:", report)
    except OSError as e:
        print("\nImpossibile salvare il report:", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
