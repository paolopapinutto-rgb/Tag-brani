# -*- coding: utf-8 -*-
"""Cerca copertine online: Discogs (serve un token gratuito) e Cover Art Archive."""
import json
import os
import time
import urllib.parse
import urllib.request

UA = "TagBrani/1.0 +https://claude.ai"
def cartella_config():
    import sys
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "TagBrani")


CONFIG = os.path.join(cartella_config(), "config.json")


def carica_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def salva_config(cfg):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def _get(url, accetta="application/json"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accetta})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def scarica(url):
    return _get(url, "image/*")


def discogs(artista, titolo, token, massimo=24):
    """Ritorna una lista di {thumb, url, descr} dalle uscite Discogs del brano."""
    if not token:
        return []
    risultati, visti = [], set()
    ricerche = []
    if artista and titolo:
        ricerche.append({"artist": artista, "track": titolo})
        ricerche.append({"q": "%s %s" % (artista, titolo)})
    elif titolo:
        ricerche.append({"q": titolo})
    for par in ricerche:
        par.update(type="release", per_page=50, token=token)
        try:
            dati = json.loads(_get("https://api.discogs.com/database/search?" + urllib.parse.urlencode(par)))
        except Exception as e:
            if "401" in str(e):
                raise RuntimeError("Token Discogs non valido")
            continue
        for r in dati.get("results", []):
            img = r.get("cover_image") or ""
            if not img or "spacer.gif" in img or img in visti:
                continue
            visti.add(img)
            info = [r.get("title", "")]
            if r.get("year"):
                info.append(str(r["year"]))
            if r.get("country"):
                info.append(r["country"])
            fmt = ", ".join((r.get("format") or [])[:2])
            if fmt:
                info.append(fmt)
            risultati.append({"thumb": r.get("thumb") or img, "url": img,
                              "descr": " · ".join(info), "fonte": "Discogs"})
            if len(risultati) >= massimo:
                return risultati
        if risultati:
            break
        time.sleep(1)
    return risultati


def cover_art_archive(artista, titolo, massimo=8):
    """Copertine gratuite via MusicBrainz + Cover Art Archive (nessun token)."""
    if not titolo:
        return []
    q = 'recording:"%s"' % titolo + (' AND artist:"%s"' % artista if artista else "")
    try:
        dati = json.loads(_get("https://musicbrainz.org/ws/2/recording?fmt=json&limit=5&query=" +
                               urllib.parse.quote(q)))
    except Exception:
        return []
    out, visti = [], set()
    for rec in dati.get("recordings", []):
        if int(rec.get("score", 0)) < 80:
            continue
        for rel in rec.get("releases", []):
            gid = (rel.get("release-group") or {}).get("id")
            if not gid or gid in visti:
                continue
            visti.add(gid)
            base = "https://coverartarchive.org/release-group/%s/front" % gid
            out.append({"thumb": base + "-250", "url": base + "-500",
                        "descr": "%s · %s" % (rel.get("title", ""), (rel.get("date") or "")[:4]),
                        "fonte": "CoverArt"})
            if len(out) >= massimo:
                return out
    return out
