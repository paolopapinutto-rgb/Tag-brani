# -*- coding: utf-8 -*-
"""Crea un borderò (elenco brani stampabile, A4 PDF) dai tag dei file audio."""
import datetime
import os

import mutagen

import tag_brani as motore


def info_extra(percorso):
    """Ritorna (autore/compositore, durata in secondi)."""
    autore, durata = "", 0
    try:
        f = mutagen.File(percorso)
        durata = int(round(f.info.length)) if f is not None else 0
        t = f.tags if f is not None else None
        if t is not None:
            for k in ("TCOM", "\xa9wrt", "WM/Composer", "composer", "COMPOSER"):
                try:
                    v = t.get(k)
                except Exception:
                    v = None
                if v is None:
                    continue
                v = getattr(v, "text", v)
                if not isinstance(v, (list, tuple)):
                    v = [v]
                if v and str(v[0]).strip():
                    autore = str(v[0]).strip()
                    break
    except Exception:
        pass
    return autore, durata


def mmss(sec):
    sec = int(sec or 0)
    if sec >= 3600:
        return "%d:%02d:%02d" % (sec // 3600, sec % 3600 // 60, sec % 60)
    return "%d:%02d" % (sec // 60, sec % 60)


def crea_bordero(brani, pdf, titolo="Borderò", sottotitolo="", dischi=None):
    """brani: lista di dict con chiavi percorso, titolo, artista, bpm, genere
    (autore e durata vengono letti dal file se mancano).
    dischi: quanti brani ha ogni CD, es. [11, 11]; None = un solo disco."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    viola = colors.HexColor("#6d3fe0")
    grigio = colors.HexColor("#6b7080")
    st_tit = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=colors.HexColor("#1b1e27"))
    st_sub = ParagraphStyle("s", fontName="Helvetica", fontSize=10, leading=14, textColor=grigio)
    st_cel = ParagraphStyle("c", fontName="Helvetica", fontSize=8.5, leading=10.5)
    st_cel_b = ParagraphStyle("cb", parent=st_cel, fontName="Helvetica-Bold")

    def esc(s):
        return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    righe = [["N°", "Titolo", "Artista", "Autore", "Durata", "BPM", "Genere"]]
    totale = 0
    teste = {}       # riga della tabella -> [numero disco, brani, durata]
    inizi, primo = {}, 0
    for num, quanti in enumerate(dischi if dischi and len(dischi) > 1 else [], 1):
        inizi[primo] = (num, quanti)
        primo += quanti
    n = 0
    for i, b in enumerate(brani):
        if i in inizi:       # ogni disco ha la sua intestazione e riparte da 1
            n = 0
            testa = teste[len(righe)] = [*inizi[i], 0]
            righe.append([""] * 7)
        n += 1
        autore, durata = b.get("autore"), b.get("durata")
        if autore is None or durata is None:
            a2, d2 = info_extra(b["percorso"])
            autore = a2 if autore is None else autore
            durata = d2 if durata is None else durata
        totale += durata or 0
        if teste:
            testa[2] += durata or 0
        righe.append([str(n), Paragraph(esc(b.get("titolo")), st_cel_b), Paragraph(esc(b.get("artista")), st_cel),
                      Paragraph(esc(autore), st_cel), mmss(durata), esc(b.get("bpm")), Paragraph(esc(b.get("genere")), st_cel)])

    for r, (num, quanti, sec) in teste.items():
        righe[r][0] = "CD%d  ·  %d brani  ·  %s" % (num, quanti, mmss(sec))

    larg = [9 * mm, 52 * mm, 38 * mm, 32 * mm, 14 * mm, 11 * mm, 24 * mm]
    tab = Table(righe, colWidths=larg, repeatRows=1)
    stile = [
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 0), (-1, 0), viola),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 8.5),
        ("TEXTCOLOR", (0, 1), (0, -1), grigio),
        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
        ("ALIGN", (4, 0), (5, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor("#dde0e8")),
    ]
    for i in range(2, len(righe), 2):
        stile.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f5f3fc")))
    for r in teste:
        stile += [("SPAN", (0, r), (-1, r)), ("ALIGN", (0, r), (-1, r), "LEFT"),
                  ("FONT", (0, r), (-1, r), "Helvetica-Bold", 10), ("TEXTCOLOR", (0, r), (-1, r), viola),
                  ("BACKGROUND", (0, r), (-1, r), colors.HexColor("#e6defa")), ("NOSPLIT", (0, r), (0, r + 1))]
    tab.setStyle(TableStyle(stile))

    oggi = datetime.date.today().strftime("%d/%m/%Y")
    quanti = "%d CD" % len(teste) if teste else "%d brani" % len(brani)
    info = "%s · durata totale %s · %s" % (quanti, mmss(totale), oggi)
    if sottotitolo:
        info = esc(sottotitolo) + " · " + info

    def pie(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(grigio)
        canvas.drawString(15 * mm, 10 * mm, titolo)
        canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, "Pagina %d" % doc.page)
        canvas.setStrokeColor(viola)
        canvas.setLineWidth(3)
        canvas.line(15 * mm, A4[1] - 10 * mm, A4[0] - 15 * mm, A4[1] - 10 * mm)
        canvas.restoreState()

    doc = SimpleDocTemplate(pdf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm, title=titolo)
    doc.build([Paragraph(esc(titolo), st_tit), Spacer(1, 2 * mm), Paragraph(info, st_sub),
               Spacer(1, 6 * mm), tab], onFirstPage=pie, onLaterPages=pie)
    return pdf


def brani_da_cartella(cartella):
    out = []
    for radice, _, nomi in os.walk(cartella):
        for n in sorted(nomi):
            if os.path.splitext(n)[1].lower() in motore.ESTENSIONI:
                p = os.path.join(radice, n)
                artista, titolo, bpm, genere = motore.leggi_tag(p)
                artista, titolo = motore.artista_titolo(p, artista, titolo)
                out.append({"percorso": p, "titolo": titolo, "artista": artista, "bpm": bpm, "genere": genere})
    return out


if __name__ == "__main__":
    import sys
    c = sys.argv[1]
    print(crea_bordero(brani_da_cartella(c), os.path.join(c, "bordero.pdf"),
                       titolo=sys.argv[2] if len(sys.argv) > 2 else os.path.basename(os.path.normpath(c))))
