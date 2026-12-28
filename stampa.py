# -*- coding: utf-8 -*-
"""Stampa: copertine CD/DVD in vari formati e borderò, in PDF a grandezza reale.

Stampare sempre a "Dimensioni effettive" / scala 100% e ritagliare sui segni.
"""
import datetime
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as rl_canvas

import bordero

# nome visibile -> funzione
FORMATI = [
    ("CD jewel case normale (libretto 240×120 + retro 151×118)", "jewel"),
    ("CD slim case (copertina pieghevole 240×120)", "slim"),
    ("CD solo fronte 120×120", "fronte"),
    ("Bustina di carta/cartoncino 125×125 (fronte + retro)", "bustina"),
    ("Custodia DVD 273×183", "dvd"),
    ("Etichetta disco Ø117 mm", "disco"),
    ("Borderò A4 (elenco brani)", "bordero"),
]


# ------------------------------------------------------------------ utilità
def _colore_medio(jpeg):
    from PIL import Image
    im = Image.open(io.BytesIO(jpeg)).convert("RGB").resize((1, 1))
    r, g, b = im.getpixel((0, 0))
    k = 0.35  # scurisce per avere testo bianco leggibile
    return colors.Color(r / 255 * k, g / 255 * k, b / 255 * k)


def _img_riempi(c, jpeg, x, y, w, h):
    """Disegna l'immagine riempiendo il riquadro (ritaglio centrale)."""
    from PIL import Image
    im = Image.open(io.BytesIO(jpeg)).convert("RGB")
    iw, ih = im.size
    r_box, r_img = w / h, iw / ih
    if r_img > r_box:
        nw = int(ih * r_box)
        im = im.crop(((iw - nw) // 2, 0, (iw - nw) // 2 + nw, ih))
    else:
        nh = int(iw / r_box)
        im = im.crop((0, (ih - nh) // 2, iw, (ih - nh) // 2 + nh))
    c.drawImage(ImageReader(im), x, y, w, h)


def _segni(c, x, y, w, h, pieghe=()):
    """Segni di taglio agli angoli + tratteggio sulle pieghe (posizioni x)."""
    c.saveState()
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.3)
    L, g = 5 * mm, 1.5 * mm
    for px in (x, x + w):
        c.line(px, y - g, px, y - g - L)
        c.line(px, y + h + g, px, y + h + g + L)
    for py in (y, y + h):
        c.line(x - g, py, x - g - L, py)
        c.line(x + w + g, py, x + w + g + L, py)
    c.setDash(2, 2)
    c.setStrokeColor(colors.grey)
    for px in pieghe:
        c.line(px, y - g - L, px, y - g)
        c.line(px, y + h + g, px, y + h + g + L)
    c.restoreState()


def _testo_adatta(c, testo, font, dim_max, larg):
    dim = dim_max
    while dim > 4 and c.stringWidth(testo, font, dim) > larg:
        dim -= 0.25
    return dim


def _taglia(c, testo, font, dim, larg):
    if c.stringWidth(testo, font, dim) <= larg:
        return testo
    while testo and c.stringWidth(testo + "…", font, dim) > larg:
        testo = testo[:-1]
    return testo + "…"


def _per_disco(brani, dischi):
    """[(numero disco, brani)]. dischi: quanti brani ha ogni disco, es. [11, 11]; None = uno solo."""
    if not dischi:
        return [(1, brani)]
    gruppi, inizio = [], 0
    for num, quanti in enumerate(dischi, 1):
        gruppi.append((num, brani[inizio:inizio + quanti]))
        inizio += quanti
    return gruppi


def _durata(brani):
    return bordero.mmss(sum(b.get("durata") or 0 for b in brani))


def _testa_disco(c, disco, brani, x, y, larg, dim):
    """Intestazione di un disco nella scaletta: CD1 ... 11 brani · durata, con filetto sotto."""
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", dim * 1.2)
    c.drawString(x, y, "CD%d" % disco)
    c.setFillColor(colors.Color(1, 1, 1, 0.7))
    c.setFont("Helvetica", dim)
    c.drawRightString(x + larg, y, "%d brani · %s" % (len(brani), _durata(brani)))
    c.setStrokeColor(colors.Color(1, 1, 1, 0.4))
    c.setLineWidth(0.4)
    c.line(x, y - dim * 0.35, x + larg, y - dim * 0.35)


def _riga_brano(c, num, b, x, y, larg, dim):
    """Una riga della scaletta: numero, titolo – artista, BPM e durata."""
    dur = bordero.mmss(b.get("durata") or 0)
    bpm = ("%s BPM" % b["bpm"]) if b.get("bpm") else ""
    destra = "  ".join(v for v in (bpm, dur) if v)
    c.setFillColor(colors.Color(1, 1, 1, 0.55))
    c.setFont("Helvetica", dim)
    c.drawString(x, y, "%02d" % num)
    c.drawRightString(x + larg, y, destra)
    x_t = x + c.stringWidth("00  ", "Helvetica", dim)
    spazio = larg - (x_t - x) - c.stringWidth(destra, "Helvetica", dim) - 3
    tit = b.get("titolo") or ""
    art = "  –  " + b["artista"] if b.get("artista") else ""
    # il titolo usa anche lo spazio che un artista corto lascia libero
    t1 = _taglia(c, tit, "Helvetica-Bold", dim,
                 max(spazio * 0.65, spazio - c.stringWidth(art, "Helvetica", dim)))
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", dim)
    c.drawString(x_t, y, t1)
    if art:
        x_a = x_t + c.stringWidth(t1, "Helvetica-Bold", dim)
        c.setFillColor(colors.Color(1, 1, 1, 0.7))
        c.setFont("Helvetica", dim)
        c.drawString(x_a, y, _taglia(c, art, "Helvetica", dim, spazio - (x_a - x_t)))


def _scaletta(c, brani, x, y, w, h, titolo, sotto, sfondo, dischi=None):
    """Riquadro con titolo e scaletta, adattando la dimensione del testo."""
    c.saveState()
    c.setFillColor(sfondo)
    c.rect(x, y, w, h, stroke=0, fill=1)
    pad = 6 * mm
    xi, wi = x + pad, w - 2 * pad
    top = y + h - pad
    c.setFillColor(colors.white)
    dt = _testo_adatta(c, titolo, "Helvetica-Bold", 16, wi)
    c.setFont("Helvetica-Bold", dt)
    c.drawString(xi, top - dt, titolo)
    top -= dt + 2
    if sotto:
        c.setFillColor(colors.Color(1, 1, 1, 0.7))
        c.setFont("Helvetica", 8)
        c.drawString(xi, top - 9, _taglia(c, sotto, "Helvetica", 8, wi))
        top -= 11
    top -= 4 * mm
    disp = top - (y + pad + 4 * mm)

    # ogni disco e' un blocco: intestazione "CD1" (solo se i dischi sono piu' d'uno) + brani numerati da 1
    gruppi = _per_disco(brani, dischi)
    piu_cd = len(gruppi) > 1
    testa = 1.35 if piu_cd else 0     # altezza dell'intestazione, in righe
    stacco = 0.6                      # spazio tra un disco e l'altro, in righe
    n = len(brani)
    if (n <= 22 and len(gruppi) <= 2) or w < 119 * mm:
        colonne = [gruppi]
    elif piu_cd:                      # dischi interi, divisi tra le due colonne nel modo piu' equilibrato
        def alta(gg):
            return sum(len(g[1]) + testa + stacco for g in gg)
        k = min(range(1, len(gruppi)), key=lambda k: max(alta(gruppi[:k]), alta(gruppi[k:])))
        colonne = [gruppi[:k], gruppi[k:]]
    else:
        meta = (n + 1) // 2
        colonne = [[(1, brani[:meta])], [(1, brani[meta:])]]
    righe = max(sum(len(g) + testa for _, g in col) + stacco * (len(col) - 1) for col in colonne)
    riga = min(11.5, disp / max(righe, 1))
    dim = min(max(4.2, riga * 0.72), riga * 0.95)
    lc = (wi - (len(colonne) - 1) * 4 * mm) / len(colonne)
    for nc, col in enumerate(colonne):
        xx = xi + nc * (lc + 4 * mm)
        yy = top
        for ng, (disco, gruppo) in enumerate(col):
            if ng:
                yy -= stacco * riga
            if piu_cd:
                _testa_disco(c, disco, gruppo, xx, yy - riga, lc, dim)
                yy -= testa * riga
            primo = 1 if piu_cd or nc == 0 else len(colonne[0][0][1]) + 1
            for num, b in enumerate(gruppo, primo):
                yy -= riga
                _riga_brano(c, num, b, xx, yy, lc, dim)
    c.setFillColor(colors.Color(1, 1, 1, 0.55))
    c.setFont("Helvetica", 6.5)
    quanti = "%d CD" % len(gruppi) if piu_cd else "%d brani" % n
    c.drawString(xi, y + pad - 2, "%s · %s" % (quanti, _durata(brani)))
    c.restoreState()


def _costa(c, testo, x, y, w, h, sfondo, verso=90):
    """Costa (dorso) con testo ruotato."""
    c.saveState()
    c.setFillColor(sfondo)
    c.rect(x, y, w, h, stroke=0, fill=1)
    c.translate(x + w / 2, y + h / 2)
    c.rotate(verso)
    dim = min(w * 0.55, 9)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", dim)
    t = _taglia(c, testo, "Helvetica-Bold", dim, h - 6 * mm)
    c.drawCentredString(0, -dim * 0.35, t)
    c.restoreState()


def _nota(c, pag, testo):
    c.saveState()
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.grey)
    c.drawString(12 * mm, 7 * mm, testo + "  ·  Stampa a DIMENSIONI EFFETTIVE (scala 100%), poi ritaglia sui segni.")
    c.restoreState()


# ------------------------------------------------------------------ formati
def _libretto(c, pag, brani, fronte, titolo, sotto, sfondo, nome, dischi):
    w, h = 240 * mm, 120 * mm
    x, y = (pag[0] - w) / 2, (pag[1] - h) / 2
    _scaletta(c, brani, x, y, w / 2, h, titolo, sotto, sfondo, dischi)
    _img_riempi(c, fronte, x + w / 2, y, w / 2, h)
    _segni(c, x, y, w, h, pieghe=[x + w / 2])
    _nota(c, pag, nome + " – piega al centro: a destra il fronte")


def _jewel(c, brani, fronte, titolo, sotto, sfondo, dischi=None):
    pag = landscape(A4)
    c.setPageSize(pag)
    _libretto(c, pag, brani, fronte, titolo, sotto, sfondo, "CD jewel case – libretto 240×120 mm", dischi)
    c.showPage()
    pag = A4
    c.setPageSize(pag)
    w, h, s = 151 * mm, 118 * mm, 6.5 * mm
    x, y = (pag[0] - w) / 2, (pag[1] - h) / 2
    _costa(c, titolo, x, y, s, h, sfondo, 90)
    _scaletta(c, brani, x + s, y, w - 2 * s, h, titolo, sotto, sfondo, dischi)
    _costa(c, titolo, x + w - s, y, s, h, sfondo, -90)
    c.setStrokeColor(colors.Color(1, 1, 1, 0.25))
    c.setLineWidth(0.3)
    c.line(x + s, y, x + s, y + h)
    c.line(x + w - s, y, x + w - s, y + h)
    _segni(c, x, y, w, h, pieghe=[x + s, x + w - s])
    _nota(c, pag, "CD jewel case – retro 151×118 mm, coste 6,5 mm")
    c.showPage()


def _slim(c, brani, fronte, titolo, sotto, sfondo, dischi=None):
    pag = landscape(A4)
    c.setPageSize(pag)
    _libretto(c, pag, brani, fronte, titolo, sotto, sfondo, "CD slim case – copertina 240×120 mm", dischi)
    c.showPage()


def _solo_fronte(c, brani, fronte, titolo, sotto, sfondo, dischi=None):
    pag = A4
    c.setPageSize(pag)
    w = 120 * mm
    x, y = (pag[0] - w) / 2, pag[1] - w - 25 * mm
    _img_riempi(c, fronte, x, y, w, w)
    _segni(c, x, y, w, w)
    y2 = y - w - 20 * mm  # seconda copia: scaletta (facoltativa, per l'interno)
    _scaletta(c, brani, x, y2, w, w, titolo, sotto, sfondo, dischi)
    _segni(c, x, y2, w, w)
    _nota(c, pag, "CD fronte 120×120 mm (sotto: scaletta per l'interno)")
    c.showPage()


def _bustina(c, brani, fronte, titolo, sotto, sfondo, dischi=None):
    pag = A4
    c.setPageSize(pag)
    w = 125 * mm
    x, y = (pag[0] - w) / 2, pag[1] - w - 15 * mm
    _img_riempi(c, fronte, x, y, w, w)
    _segni(c, x, y, w, w)
    y2 = y - w - 12 * mm
    _scaletta(c, brani, x, y2, w, w, titolo, sotto, sfondo, dischi)
    _segni(c, x, y2, w, w)
    _nota(c, pag, "Bustina 125×125 mm – fronte e retro")
    c.showPage()


def _dvd(c, brani, fronte, titolo, sotto, sfondo, dischi=None):
    pag = landscape(A4)
    c.setPageSize(pag)
    w, h, s = 273 * mm, 183 * mm, 14 * mm
    x, y = (pag[0] - w) / 2, (pag[1] - h) / 2
    lato = (w - s) / 2
    _scaletta(c, brani, x, y, lato, h, titolo, sotto, sfondo, dischi)
    _costa(c, titolo, x + lato, y, s, h, sfondo, 90)
    _img_riempi(c, fronte, x + lato + s, y, lato, h)
    _segni(c, x, y, w, h, pieghe=[x + lato, x + lato + s])
    _nota(c, pag, "Custodia DVD 273×183 mm, dorso 14 mm")
    c.showPage()


def _disco(c, brani, fronte, titolo, sotto, sfondo, testo=True, dischi=None):
    pag = A4
    R, r = 58.5 * mm, 20.5 * mm
    cx = pag[0] / 2
    posti = (pag[1] - R - 20 * mm, R + 25 * mm)   # due etichette per foglio
    # un disco solo: due copie uguali; piu' dischi: un'etichetta per ognuno, col suo numero
    etichette = ["CD%d" % (i + 1) for i in range(len(dischi))] if dischi and len(dischi) > 1 else ["", ""]
    for i, cd in enumerate(etichette):
        if i % 2 == 0:
            c.setPageSize(pag)
        cy = posti[i % 2]
        c.saveState()
        p = c.beginPath()
        p.circle(cx, cy, R)
        p.circle(cx, cy, r)
        c.clipPath(p, stroke=0, fill=0, fillMode=1)  # pari-dispari: buco centrale
        _img_riempi(c, fronte, cx - R, cy - R, 2 * R, 2 * R)
        if testo:
            c.setFillColor(colors.Color(0, 0, 0, 0.55))
            c.rect(cx - R, cy - R, 2 * R, R * 0.55, stroke=0, fill=1)
            c.setFillColor(colors.white)
            dt = _testo_adatta(c, titolo, "Helvetica-Bold", 13, R * 1.2)
            c.setFont("Helvetica-Bold", dt)
            c.drawCentredString(cx, cy - R * 0.68, titolo)
            if sotto:
                c.setFont("Helvetica", 7)
                c.drawCentredString(cx, cy - R * 0.68 - 10, _taglia(c, sotto, "Helvetica", 7, R * 1.1))
        if cd:   # targhetta a destra del foro
            xc = cx + (R + r) / 2
            c.setFillColor(colors.Color(0, 0, 0, 0.75))
            c.roundRect(xc - 11 * mm, cy - 5.5 * mm, 22 * mm, 11 * mm, 3 * mm, stroke=0, fill=1)
            c.setFillColor(colors.white)
            c.setFont("Helvetica-Bold", 18)
            c.drawCentredString(xc, cy - 6.3, cd)
        c.restoreState()
        c.setStrokeColor(colors.grey)
        c.setLineWidth(0.3)
        c.circle(cx, cy, R, stroke=1, fill=0)
        c.circle(cx, cy, r, stroke=1, fill=0)
        if i % 2 == 1 or i == len(etichette) - 1:
            _nota(c, pag, "Etichetta disco Ø117 mm, foro 41 mm (2 per foglio)")
            c.showPage()


_FUNZIONI = {"jewel": _jewel, "slim": _slim, "fronte": _solo_fronte, "bustina": _bustina,
             "dvd": _dvd, "disco": _disco}


def crea(formato, brani, pdf, fronte_jpeg, titolo, sotto="", testo_disco=True, dischi=None):
    """formato: chiave di FORMATI. brani: dict con titolo, artista, bpm, percorso.
    dischi: quanti brani ha ogni CD, nell'ordine (es. [11, 11]); None = un solo disco."""
    if dischi and sum(dischi) != len(brani):
        raise ValueError("i brani sono %d, ma i CD ne contano %d" % (len(brani), sum(dischi)))
    for b in brani:
        if b.get("durata") is None:
            b["autore"], b["durata"] = bordero.info_extra(b["percorso"])
    if formato == "bordero":
        return bordero.crea_bordero(brani, pdf, titolo=titolo, sottotitolo=sotto, dischi=dischi)
    c = rl_canvas.Canvas(pdf, pagesize=A4)
    c.setTitle(titolo)
    if formato == "disco":
        _disco(c, brani, fronte_jpeg, titolo, sotto, _colore_medio(fronte_jpeg), testo_disco, dischi)
    else:
        _FUNZIONI[formato](c, brani, fronte_jpeg, titolo, sotto, _colore_medio(fronte_jpeg), dischi)
    c.save()
    return pdf


def fronte_automatico(titolo, sotto="", genere=""):
    """Grafica di copertina per la compilation (senza BPM)."""
    import copertina
    from PIL import Image, ImageDraw
    base = copertina._colore(genere or titolo)
    L = copertina.LATO
    img = Image.new("RGB", (L, L), base)
    d = ImageDraw.Draw(img)
    for y in range(L):
        k = y / L * 0.6
        d.line([(0, y), (L, y)], fill=tuple(int(v * (1 - k)) for v in base))
    chiaro = tuple(int(v + (255 - v) * 0.3) for v in base)
    for r in range(620, 120, -26):
        d.ellipse([L / 2 - r, L * 0.42 - r, L / 2 + r, L * 0.42 + r], outline=chiaro, width=2)
    d.ellipse([L / 2 - 70, L * 0.42 - 70, L / 2 + 70, L * 0.42 + 70], fill=(255, 255, 255))
    ft = copertina._font(96, "bold")
    y = int(L * 0.72)
    for riga in copertina._a_capo(d, titolo, ft, L - 140, 2):
        w = d.textlength(riga, font=ft)
        d.text(((L - w) / 2, y), riga, font=ft, fill="white")
        y += 108
    if sotto:
        fs = copertina._font(40)
        w = d.textlength(sotto, font=fs)
        d.text(((L - w) / 2, y + 10), sotto, font=fs, fill=(230, 230, 240))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=92)
    return out.getvalue()


if __name__ == "__main__":
    import sys
    brani = bordero.brani_da_cartella(sys.argv[1])
    fr = fronte_automatico("Prova", datetime.date.today().strftime("%d/%m/%Y"))
    for _, k in FORMATI:
        print(crea(k, [dict(b) for b in brani], "/tmp/stampa_%s.pdf" % k, fr, "Serata Revival", "DJ Paolo · 31/12"))
