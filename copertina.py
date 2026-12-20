# -*- coding: utf-8 -*-
"""Crea una copertina (stile etichetta/borderò) e la inserisce dentro il file audio."""
import base64
import colorsys
import hashlib
import io
import os

import mutagen
from mutagen.id3 import ID3, APIC, ID3NoHeaderError
from mutagen.flac import FLAC, Picture
from mutagen.mp4 import MP4, MP4Cover
from mutagen.asf import ASF, ASFByteArrayAttribute

LATO = 1000

_FONT_WIN = {"bold": ["segoeuib.ttf", "arialbd.ttf"], "normal": ["segoeui.ttf", "arial.ttf"]}
_FONT_LINUX = {"bold": ["DejaVuSans-Bold.ttf", "Arial Bold.ttf", "Helvetica.ttc"],
               "normal": ["DejaVuSans.ttf", "Arial.ttf", "Helvetica.ttc"]}


def _font(dim, tipo="normal"):
    from PIL import ImageFont
    cartelle = [os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"),
                "/usr/share/fonts/truetype/dejavu", "/System/Library/Fonts/Supplemental",
                "/System/Library/Fonts", "/Library/Fonts"]
    for c in cartelle:
        for n in _FONT_WIN[tipo] + _FONT_LINUX[tipo]:
            p = os.path.join(c, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, dim)
    return ImageFont.load_default(dim)


def _colore(genere):
    """Ogni genere ha sempre lo stesso colore."""
    h = int(hashlib.md5((genere or "?").lower().encode("utf-8")).hexdigest()[:6], 16) / 0xFFFFFF
    r, g, b = colorsys.hls_to_rgb(h, 0.45, 0.65)
    return int(r * 255), int(g * 255), int(b * 255)


def _a_capo(draw, testo, font, larg, max_righe):
    parole, righe, cur = (testo or "").split(), [], ""
    for p in parole:
        prova = (cur + " " + p).strip()
        if draw.textlength(prova, font=font) <= larg:
            cur = prova
        else:
            if cur:
                righe.append(cur)
            cur = p
    if cur:
        righe.append(cur)
    if len(righe) > max_righe:
        righe = righe[:max_righe]
        while righe[-1] and draw.textlength(righe[-1] + "…", font=font) > larg:
            righe[-1] = righe[-1][:-1]
        righe[-1] += "…"
    return righe


def genera(titolo, artista, bpm="", genere="", extra=""):
    """Ritorna i byte JPEG di una copertina 1000x1000."""
    from PIL import Image, ImageDraw
    base = _colore(genere)
    img = Image.new("RGB", (LATO, LATO), base)
    d = ImageDraw.Draw(img)
    # sfumatura verso il basso
    for y in range(LATO):
        k = y / LATO * 0.55
        d.line([(0, y), (LATO, y)], fill=tuple(int(c * (1 - k)) for c in base))
    # cerchi decorativi tipo vinile
    chiaro = tuple(int(c + (255 - c) * 0.3) for c in base)
    for r in range(520, 180, -28):
        d.ellipse([LATO - r * 0.9, -r * 0.4, LATO + r * 1.1, r * 1.6], outline=chiaro, width=2)
    img = img.convert("RGBA")
    velo = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dv = ImageDraw.Draw(velo)
    dv.rounded_rectangle([60, 560, LATO - 60, LATO - 60], radius=36, fill=(10, 10, 16, 170))
    img = Image.alpha_composite(img, velo).convert("RGB")
    d = ImageDraw.Draw(img)

    m = 60
    # BPM grande in alto
    if bpm:
        d.text((m, 70), str(bpm), font=_font(230, "bold"), fill="white")
        d.text((m + 8, 320), "BPM", font=_font(52, "bold"), fill=(255, 255, 255))
    if genere:
        fg = _font(44, "bold")
        w = d.textlength(genere.upper(), font=fg)
        d.rounded_rectangle([m, 410, m + w + 48, 480], radius=35, fill="white")
        d.text((m + 24, 445), genere.upper(), font=fg, fill=base, anchor="lm")

    # riquadro testi
    x, y, larg = m + 40, 600, LATO - 2 * m - 80
    ft = _font(64, "bold")
    for riga in _a_capo(d, titolo or "Senza titolo", ft, larg, 2):
        d.text((x, y), riga, font=ft, fill="white")
        y += 76
    fa = _font(44)
    for riga in _a_capo(d, artista, fa, larg, 2):
        d.text((x, y + 8), riga, font=fa, fill=(205, 208, 220))
        y += 54
    if extra:
        d.text((x, LATO - 120), extra, font=_font(30), fill=(160, 165, 180))

    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()


def da_immagine(percorso_img):
    """Prepara un'immagine dell'utente (ridimensiona, JPEG)."""
    from PIL import Image
    im = Image.open(percorso_img).convert("RGB")
    im.thumbnail((LATO, LATO))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=90)
    return out.getvalue()


def inserisci(percorso, jpeg):
    """Inserisce la copertina nel file (sostituisce quella esistente)."""
    ext = os.path.splitext(percorso)[1].lower()
    mime = "image/jpeg"
    if ext == ".mp3":
        try:
            t = ID3(percorso)
        except ID3NoHeaderError:
            t = ID3()
        t.delall("APIC")
        t.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=jpeg))
        t.save(percorso, v2_version=3)
    elif ext in (".wav", ".aif", ".aiff"):
        f = mutagen.File(percorso)
        if f.tags is None:
            f.add_tags()
        f.tags.delall("APIC")
        f.tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=jpeg))
        f.save()
    elif ext in (".m4a", ".mp4", ".aac"):
        f = MP4(percorso)
        if f.tags is None:
            f.add_tags()
        f.tags["covr"] = [MP4Cover(jpeg, imageformat=MP4Cover.FORMAT_JPEG)]
        f.save()
    elif ext == ".flac":
        f = FLAC(percorso)
        f.clear_pictures()
        f.add_picture(_picture(jpeg))
        f.save()
    elif ext in (".ogg", ".oga", ".opus"):
        f = mutagen.File(percorso)
        if f.tags is None:
            f.add_tags()
        f.tags["METADATA_BLOCK_PICTURE"] = [base64.b64encode(_picture(jpeg).write()).decode("ascii")]
        f.save()
    elif ext == ".wma":
        import struct
        f = ASF(percorso)
        mime_u = (mime + "\0").encode("utf-16-le")
        desc_u = "\0".encode("utf-16-le")
        dato = struct.pack("<bi", 3, len(jpeg)) + mime_u + desc_u + jpeg
        f["WM/Picture"] = [ASFByteArrayAttribute(dato)]
        f.save()
    else:
        raise ValueError("formato non supportato per la copertina")


def _picture(jpeg):
    from PIL import Image
    w, h = Image.open(io.BytesIO(jpeg)).size
    p = Picture()
    p.type, p.mime, p.desc, p.width, p.height, p.depth, p.data = 3, "image/jpeg", "Cover", w, h, 24, jpeg
    return p


def da_bytes(dati):
    """Converte un'immagine scaricata (qualsiasi formato) in JPEG 1000px max."""
    from PIL import Image
    im = Image.open(io.BytesIO(dati)).convert("RGB")
    im.thumbnail((LATO, LATO))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=92)
    return out.getvalue()
