# -*- coding: utf-8 -*-
"""Tag Brani - interfaccia grafica per aggiungere BPM e Genere ai file audio."""
import csv
import os
import queue
import re
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tag_brani as motore  # noqa: E402
import bordero  # noqa: E402
import copertina  # noqa: E402
import cerca_copertine  # noqa: E402
import stampa  # noqa: E402
import aggiorna  # noqa: E402
from versione import VERSIONE, PAGINA_DOWNLOAD  # noqa: E402
import json
import subprocess
import webbrowser

# ------------------------------------------------------------------ stile
BG = "#12141a"
PANEL = "#1b1e27"
PANEL2 = "#232733"
LINEA = "#2c3140"
TESTO = "#e9eaf2"
MUTO = "#8a90a6"
ACCENTO = "#8b5cf6"
ACCENTO_H = "#a07bff"
VERDE = "#34d399"
VERDE_H = "#5ee3b0"
GIALLO = "#fbbf24"
ROSSO = "#f87171"

FONT = "Segoe UI" if os.name == "nt" else ("Helvetica Neue" if sys.platform == "darwin" else "DejaVu Sans")


def apri_file(p):
    """Apre un file con il programma predefinito (Windows, Mac, Linux)."""
    try:
        if os.name == "nt":
            os.startfile(p)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", p])
        else:
            subprocess.Popen(["xdg-open", p])
    except Exception:
        pass


class Memoria:
    """Ricorda i brani gia' analizzati (percorso + dimensione + data modifica)."""
    def __init__(self):
        self.file = os.path.join(cerca_copertine.cartella_config(), "analizzati.json")
        try:
            with open(self.file, encoding="utf-8") as f:
                self.dati = json.load(f)
        except Exception:
            self.dati = {}

    @staticmethod
    def _firma(p):
        st = os.stat(p)
        return "%d:%d" % (st.st_size, int(st.st_mtime))

    def get(self, p):
        v = self.dati.get(os.path.normcase(os.path.abspath(p)))
        try:
            return v if v and v.get("firma") == self._firma(p) else None
        except OSError:
            return None

    def metti(self, p, d):
        try:
            self.dati[os.path.normcase(os.path.abspath(p))] = {
                "firma": self._firma(p), "artista": d["artista"], "titolo": d["titolo"],
                "bpm": d["bpm"], "genere": d["genere"]}
        except OSError:
            pass

    def togli(self, p):
        self.dati.pop(os.path.normcase(os.path.abspath(p)), None)

    def salva(self):
        try:
            os.makedirs(os.path.dirname(self.file), exist_ok=True)
            with open(self.file, "w", encoding="utf-8") as f:
                json.dump(self.dati, f)
        except Exception:
            pass

GENERI = sorted([
    "Pop", "Rock", "Dance", "House", "Deep House", "Tech House", "Techno", "Trance",
    "Drum & Bass", "Dubstep", "EDM", "Electronic", "Hip-Hop", "Rap", "R&B", "Soul",
    "Funk", "Disco", "Jazz", "Blues", "Reggae", "Reggaeton", "Latin", "Metal",
    "Punk", "Indie", "Alternative", "Folk", "Country", "Classica", "Colonna Sonora",
    "Ambient", "Chillout", "Lounge", "Italiana", "Cantautori", "Liscio", "Anni 80",
    "Anni 90", "Afro House", "Trap", "Lo-Fi",
])

COLONNE = [("ok", "✓", 38), ("file", "File", 240), ("artista", "Artista", 150), ("titolo", "Titolo", 180),
           ("bpm", "BPM", 70), ("genere", "Genere", 140), ("stato", "Stato", 175)]


def applica_tema(root):
    st = ttk.Style(root)
    st.theme_use("clam")
    root.configure(bg=BG)
    st.configure(".", background=BG, foreground=TESTO, font=(FONT, 10),
                 bordercolor=LINEA, focuscolor=ACCENTO)
    st.configure("TFrame", background=BG)
    st.configure("Card.TFrame", background=PANEL)
    st.configure("TLabel", background=BG, foreground=TESTO)
    st.configure("Card.TLabel", background=PANEL, foreground=TESTO)
    st.configure("Muto.TLabel", background=BG, foreground=MUTO, font=(FONT, 10))
    st.configure("CardMuto.TLabel", background=PANEL, foreground=MUTO, font=(FONT, 9))
    st.configure("Titolo.TLabel", background=BG, foreground=TESTO, font=(FONT, 22, "bold"))
    st.configure("Stat.TLabel", background=PANEL, foreground=TESTO, font=(FONT, 18, "bold"))

    def bottone(nome, colore, hover, testo="#ffffff"):
        st.configure(nome, background=colore, foreground=testo, borderwidth=0,
                     focusthickness=0, padding=(16, 9), font=(FONT, 10, "bold"))
        st.map(nome, background=[("disabled", PANEL2), ("active", hover)],
               foreground=[("disabled", MUTO)])
    bottone("Accento.TButton", ACCENTO, ACCENTO_H)
    bottone("Verde.TButton", VERDE, VERDE_H, "#0b2a1f")
    bottone("TButton", PANEL2, LINEA, TESTO)
    st.configure("Piccolo.TButton", background=PANEL2, foreground=TESTO, borderwidth=0,
                 padding=(10, 5), font=(FONT, 9))
    st.map("Piccolo.TButton", background=[("active", LINEA), ("disabled", PANEL)],
           foreground=[("disabled", MUTO)])

    for w_ in ("TCheckbutton", "TRadiobutton"):
        st.configure(w_, background=PANEL, foreground=TESTO, font=(FONT, 10),
                     indicatorbackground=PANEL2, indicatorforeground="#ffffff", indicatorcolor=PANEL2,
                     upperbordercolor=LINEA, lowerbordercolor=LINEA)
        st.map(w_, background=[("active", PANEL)],
               indicatorbackground=[("selected", ACCENTO), ("!selected", PANEL2)],
               indicatorcolor=[("selected", ACCENTO), ("!selected", PANEL2)],
               foreground=[("disabled", MUTO)])
    st.configure("TEntry", fieldbackground=PANEL2, foreground=TESTO, insertcolor=TESTO,
                 bordercolor=LINEA, lightcolor=LINEA, darkcolor=LINEA, padding=6)
    st.configure("TCombobox", fieldbackground=PANEL2, background=PANEL2, foreground=TESTO,
                 arrowcolor=TESTO, bordercolor=LINEA, lightcolor=LINEA, darkcolor=LINEA, padding=5)
    st.map("TCombobox", fieldbackground=[("readonly", PANEL2)], foreground=[("readonly", TESTO)])
    root.option_add("*TCombobox*Listbox.background", PANEL2)
    root.option_add("*TCombobox*Listbox.foreground", TESTO)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENTO)

    st.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TESTO,
                 rowheight=30, borderwidth=0, font=(FONT, 10))
    st.map("Treeview", background=[("selected", ACCENTO)], foreground=[("selected", "#ffffff")])
    st.configure("Treeview.Heading", background=PANEL2, foreground=MUTO, borderwidth=0,
                 relief="flat", padding=(8, 8), font=(FONT, 9, "bold"))
    st.map("Treeview.Heading", background=[("active", LINEA)])
    st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    st.configure("Vertical.TScrollbar", background=PANEL2, troughcolor=PANEL,
                 bordercolor=PANEL, arrowcolor=MUTO, lightcolor=PANEL2, darkcolor=PANEL2)
    st.configure("Barra.Horizontal.TProgressbar", troughcolor=PANEL2, background=ACCENTO,
                 bordercolor=PANEL2, lightcolor=ACCENTO, darkcolor=ACCENTO, thickness=8)


# ------------------------------------------------------------------ app
class App:
    def __init__(self, root):
        self.root = root
        root.title("Tag Brani %s — BPM e Genere" % VERSIONE)
        root.geometry("1120x720")
        root.minsize(900, 560)
        applica_tema(root)

        self.cartella = tk.StringVar()
        self.opt_online = tk.BooleanVar(value=True)
        self.opt_ricalcola = tk.BooleanVar(value=False)
        self.opt_sotto = tk.BooleanVar(value=bool(cerca_copertine.carica_config().get("sottocartelle", False)))
        self.opt_sotto.trace_add("write", lambda *a: self._salva_opzione("sottocartelle", self.opt_sotto.get()))
        self.genere_sel = tk.StringVar()
        self.stato = tk.StringVar(value="Scegli una cartella con la tua musica per iniziare.")
        self.dati = {}          # iid -> dict
        self.coda = queue.Queue()
        self.stop = threading.Event()
        self.lavoro = None
        self.memoria = Memoria()
        self.cache_cov = {}
        self.tip = None
        self.tip_iid = None
        self.tip_job = None

        self._costruisci()
        self.root.after(100, self._leggi_coda)
        self.aggiornamenti = Aggiornamenti(self)

    # ---------------------------------------------------------- layout
    def _costruisci(self):
        main = ttk.Frame(self.root, padding=(24, 18, 24, 16))
        main.pack(fill="both", expand=True)

        # intestazione
        top = ttk.Frame(main)
        top.pack(fill="x")
        ttk.Label(top, text="♫  Tag Brani", style="Titolo.TLabel").pack(side="left")
        ttk.Label(top, text="Versione %s" % VERSIONE,
                  style="Muto.TLabel").pack(side="left", padx=(16, 0), pady=(10, 0))
        self.b_agg = ttk.Button(top, text="Aggiornamenti", style="Piccolo.TButton")
        self.b_agg.pack(side="right", padx=(10, 0))

        # card cartella + opzioni
        card = ttk.Frame(main, style="Card.TFrame", padding=16)
        card.pack(fill="x", pady=(16, 12))
        riga = ttk.Frame(card, style="Card.TFrame")
        riga.pack(fill="x")
        ttk.Label(riga, text="Cartella", style="CardMuto.TLabel").pack(side="left", padx=(0, 10))
        e = ttk.Entry(riga, textvariable=self.cartella)
        e.pack(side="left", fill="x", expand=True)
        ttk.Button(riga, text="Sfoglia…", command=self.scegli_cartella).pack(side="left", padx=(10, 0))

        riga2 = ttk.Frame(card, style="Card.TFrame")
        riga2.pack(fill="x", pady=(12, 0))
        ttk.Checkbutton(riga2, text="Cerca il genere online (MusicBrainz) se manca",
                        variable=self.opt_online).pack(side="left")
        ttk.Checkbutton(riga2, text="Ricalcola anche i brani che hanno già BPM/genere",
                        variable=self.opt_ricalcola).pack(side="left", padx=(24, 0))
        ttk.Checkbutton(riga2, text="Cerca anche nelle sottocartelle",
                        variable=self.opt_sotto).pack(side="left", padx=(24, 0))

        # bottoni principali + statistiche
        azioni = ttk.Frame(main)
        azioni.pack(fill="x", pady=(0, 12))
        self.b_analizza = ttk.Button(azioni, text="▶  Analizza", style="Accento.TButton",
                                     command=self.analizza)
        self.b_analizza.pack(side="left")
        self.b_scrivi = ttk.Button(azioni, text="✔  Scrivi tag sui file", style="Verde.TButton",
                                   command=self.scrivi, state="disabled")
        self.b_scrivi.pack(side="left", padx=(10, 0))
        self.b_csv = ttk.Button(azioni, text="Esporta CSV", command=self.esporta, state="disabled")
        self.b_csv.pack(side="left", padx=(10, 0))
        self.b_cov = ttk.Button(azioni, text="🖼  Copertina nei file", command=self.finestra_copertina,
                                state="disabled")
        self.b_cov.pack(side="left", padx=(10, 0))
        self.b_bord = ttk.Button(azioni, text="🖨  Stampa", command=self.finestra_stampa,
                                 state="disabled")
        self.b_bord.pack(side="left", padx=(10, 0))
        self.b_stop = ttk.Button(azioni, text="■  Ferma", command=self.ferma, state="disabled")
        self.b_stop.pack(side="left", padx=(10, 0))

        self.stat = {}
        for chiave, etichetta, colore in (("errori", "errori", ROSSO), ("modifiche", "da scrivere", GIALLO),
                                          ("totale", "brani", TESTO)):
            f = ttk.Frame(top, style="Card.TFrame", padding=(14, 4))
            f.pack(side="right", padx=(8, 0))
            lab = ttk.Label(f, text="0", style="Stat.TLabel", foreground=colore)
            lab.pack(side="left")
            ttk.Label(f, text=" " + etichetta, style="CardMuto.TLabel").pack(side="left", pady=(8, 0))
            self.stat[chiave] = lab

        # tabella
        tab = ttk.Frame(main, style="Card.TFrame", padding=1)
        tab.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tab, columns=[c[0] for c in COLONNE], show="headings",
                                 selectmode="extended", height=6)
        for cid, titolo, larg in COLONNE:
            self.tree.heading(cid, text=titolo.upper(), anchor="w",
                              command=lambda c=cid: self.ordina(c, False))
            self.tree.column(cid, width=larg, anchor="center" if cid in ("bpm", "ok") else "w",
                             stretch=cid in ("file", "titolo", "artista"))
        sb = ttk.Scrollbar(tab, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("pari", background=PANEL)
        self.tree.tag_configure("dispari", background="#1f2230")
        self.tree.tag_configure("modificato", foreground=GIALLO)
        self.tree.tag_configure("salvato", foreground=VERDE)
        self.tree.tag_configure("errore", foreground=ROSSO)
        self.tree.bind("<Double-1>", self.modifica_cella)
        self.tree.bind("<Button-1>", self.clic_spunta, add="+")
        self.tree.bind("<Motion>", self.passa_sopra)
        self.tree.bind("<Leave>", lambda e: self.nascondi_tip())
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._aggiorna_barra_sel())

        # barra modifica selezione
        sel = ttk.Frame(main, style="Card.TFrame", padding=(14, 10))
        sel.pack(fill="x", pady=(12, 0))
        self.lab_sel = ttk.Label(sel, text="Nessun brano selezionato", style="CardMuto.TLabel")
        self.lab_sel.pack(side="left")
        self.b_x2 = ttk.Button(sel, text="BPM ×2", style="Piccolo.TButton",
                               command=lambda: self.moltiplica_bpm(2))
        self.b_x2.pack(side="right")
        self.b_d2 = ttk.Button(sel, text="BPM ÷2", style="Piccolo.TButton",
                               command=lambda: self.moltiplica_bpm(0.5))
        self.b_d2.pack(side="right", padx=(0, 8))
        self.b_gen = ttk.Button(sel, text="Applica genere", style="Piccolo.TButton",
                                command=self.applica_genere)
        self.b_gen.pack(side="right", padx=(0, 20))
        self.b_inv = ttk.Button(sel, text="⇄  Inverti artista/titolo", style="Piccolo.TButton",
                                command=self.inverti)
        self.b_inv.pack(side="right", padx=(0, 20))
        cb = ttk.Combobox(sel, textvariable=self.genere_sel, values=GENERI, width=18)
        cb.pack(side="right", padx=(0, 8))
        ttk.Label(sel, text="Genere:", style="CardMuto.TLabel").pack(side="right", padx=(0, 8))

        # barra di stato
        basso = ttk.Frame(main)
        basso.pack(fill="x", pady=(12, 0))
        self.prog = ttk.Progressbar(basso, style="Barra.Horizontal.TProgressbar", mode="determinate")
        self.prog.pack(fill="x")
        ttk.Label(basso, textvariable=self.stato, style="Muto.TLabel").pack(anchor="w", pady=(6, 0))
        ttk.Label(basso, text="Suggerimento: doppio clic su BPM o Genere per modificarli a mano. "
                  "Nulla viene salvato finché non premi “Scrivi tag sui file”.",
                  style="Muto.TLabel", font=(FONT, 9)).pack(anchor="w")
        self._aggiorna_barra_sel()

    # ---------------------------------------------------------- azioni
    @staticmethod
    def _salva_opzione(chiave, valore):
        cfg = cerca_copertine.carica_config()
        cfg[chiave] = valore
        try:
            cerca_copertine.salva_config(cfg)
        except Exception:
            pass

    def scegli_cartella(self):
        d = filedialog.askdirectory(title="Scegli la cartella con i brani")
        if d:
            self.cartella.set(os.path.normpath(d))

    def _occupato(self, si):
        st = "disabled" if si else "normal"
        self.b_analizza.configure(state=st)
        self.b_scrivi.configure(state="disabled" if si or not self.dati else "normal")
        self.b_csv.configure(state="disabled" if si or not self.dati else "normal")
        self.b_bord.configure(state="disabled" if si or not self.dati else "normal")
        self.b_cov.configure(state="disabled" if si or not self.dati else "normal")
        self.b_stop.configure(state="normal" if si else "disabled")

    def ferma(self):
        self.stop.set()
        self.stato.set("Interruzione in corso…")

    def analizza(self):
        cart = self.cartella.get().strip().strip('"')
        if not cart or not os.path.isdir(cart):
            messagebox.showwarning("Tag Brani", "Scegli prima una cartella valida.")
            return
        files = []
        for radice, sottodir, nomi in os.walk(cart):
            if not self.opt_sotto.get():
                sottodir[:] = []   # resta nella cartella scelta
            for n in sorted(nomi):
                if os.path.splitext(n)[1].lower() in motore.ESTENSIONI:
                    files.append(os.path.join(radice, n))
        if not files:
            messagebox.showinfo("Tag Brani", "Nessun file audio trovato in questa cartella.")
            return
        self.tree.delete(*self.tree.get_children())
        self.dati.clear()
        self.cache_cov.clear()
        for i, p in enumerate(files):
            iid = str(i)
            self.dati[iid] = {"percorso": p, "file": os.path.relpath(p, cart), "artista": "", "titolo": "",
                              "bpm": "", "genere": "", "bpm_old": "", "gen_old": "", "art_old": "",
                              "tit_old": "", "stato": "in attesa", "ok": False}
            self._disegna(iid)
        self.prog.configure(maximum=len(files), value=0)
        self.stop.clear()
        self._occupato(True)
        online, ricalcola = self.opt_online.get(), self.opt_ricalcola.get()
        self.lavoro = threading.Thread(target=self._analizza_bg, args=(list(self.dati), online, ricalcola),
                                       daemon=True)
        self.lavoro.start()

    def _analizza_bg(self, iids, online, ricalcola):
        for n, iid in enumerate(iids, 1):
            if self.stop.is_set():
                break
            d = dict(self.dati[iid])
            p = d["percorso"]
            self.coda.put(("stato", "Analizzo %d di %d: %s" % (n, len(iids), d["file"])))
            try:
                art_old, tit_old, bpm_old, gen_old = motore.leggi_tag(p)
                mem = None if ricalcola else self.memoria.get(p)
                if mem:   # gia' analizzato: riprendo i valori salvati, niente ricalcolo
                    artista, titolo, bpm, genere = mem["artista"], mem["titolo"], mem["bpm"], mem["genere"]
                else:
                    artista, titolo = motore.artista_titolo(p, art_old, tit_old)
                    bpm = bpm_old
                    if not bpm_old or ricalcola:
                        bpm = str(motore.calcola_bpm(p))
                    genere = gen_old
                    if (not gen_old or ricalcola) and online:
                        genere = motore.genere_musicbrainz(artista, titolo) or gen_old
                d.update(artista=artista, titolo=titolo, bpm=str(bpm), genere=genere,
                         bpm_old=str(bpm_old), gen_old=gen_old, art_old=art_old, tit_old=tit_old,
                         stato="", ok=True)
                self.memoria.metti(p, d)
            except Exception as e:
                d["stato"] = "errore: %s" % str(e)[:60]
            self.coda.put(("riga", iid, d))
            self.coda.put(("prog", n))
        self.memoria.salva()
        self.coda.put(("fine", "analisi"))

    def scrivi(self):
        da_fare = [i for i, d in self.dati.items() if self._cambiato(d)]
        if not da_fare:
            messagebox.showinfo("Tag Brani", "Non ci sono modifiche da scrivere.")
            return
        if not messagebox.askyesno("Tag Brani", "Scrivere i tag in %d file?" % len(da_fare)):
            return
        self.prog.configure(maximum=len(da_fare), value=0)
        self.stop.clear()
        self._occupato(True)
        threading.Thread(target=self._scrivi_bg, args=(da_fare,), daemon=True).start()

    def _scrivi_bg(self, iids):
        for n, iid in enumerate(iids, 1):
            if self.stop.is_set():
                break
            d = dict(self.dati[iid])
            self.coda.put(("stato", "Scrivo %d di %d: %s" % (n, len(iids), d["file"])))
            try:
                bpm = d["bpm"] if d["bpm"] != d["bpm_old"] else ""
                gen = d["genere"] if d["genere"] != d["gen_old"] else ""
                art = d["artista"] if d["artista"] != d["art_old"] else None
                tit = d["titolo"] if d["titolo"] != d["tit_old"] else None
                motore.scrivi_tag(d["percorso"], bpm, gen, art, tit)
                d.update(bpm_old=d["bpm"], gen_old=d["genere"], art_old=d["artista"],
                         tit_old=d["titolo"], stato="salvato ✓")
                self.memoria.metti(d["percorso"], d)
            except Exception as e:
                d["stato"] = "errore: %s" % str(e)[:60]
            self.coda.put(("riga", iid, d))
            self.coda.put(("prog", n))
        self.memoria.salva()
        self.coda.put(("fine", "scrittura"))

    def esporta(self):
        p = filedialog.asksaveasfilename(title="Salva report", defaultextension=".csv",
                                         initialfile="report_tag.csv", filetypes=[("CSV", "*.csv")])
        if not p:
            return
        with open(p, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["File", "Artista", "Titolo", "BPM", "Genere", "Stato"])
            for iid in self.tree.get_children():
                d = self.dati[iid]
                w.writerow([d["file"], d["artista"], d["titolo"], d["bpm"], d["genere"], self._testo_stato(d)])
        self.stato.set("Report salvato in " + p)

    def finestra_copertina(self):
        sel = self._selezione()
        w = tk.Toplevel(self.root)
        w.title("Copertina nei file")
        w.configure(bg=BG)
        w.transient(self.root)
        w.resizable(False, False)
        fr = ttk.Frame(w, padding=20)
        fr.pack(fill="both", expand=True)
        modo = tk.StringVar(value="auto")
        img_utente = tk.StringVar()
        extra = tk.StringVar()
        ambito = tk.StringVar(value="sel" if sel else "tutti")

        sx = ttk.Frame(fr, style="Card.TFrame", padding=16)
        sx.grid(row=0, column=0, sticky="nsew")
        prev = tk.Label(fr, bg=PANEL, bd=0)
        prev.grid(row=0, column=1, padx=(16, 0), sticky="n")

        ttk.Label(sx, text="Che copertina vuoi?", style="Card.TLabel",
                  font=(FONT, 11, "bold")).pack(anchor="w")
        ttk.Radiobutton(sx, text="Automatica: BPM, genere, titolo e artista",
                        variable=modo, value="auto", command=lambda: aggiorna()).pack(anchor="w", pady=(10, 0))
        ttk.Radiobutton(sx, text="Un'immagine mia (uguale per tutti)",
                        variable=modo, value="img", command=lambda: aggiorna()).pack(anchor="w", pady=(6, 0))
        ttk.Radiobutton(sx, text="Cerca online (Discogs): una per tutti o brano per brano",
                        variable=modo, value="online", command=lambda: aggiorna()).pack(anchor="w", pady=(6, 0))
        rimg = ttk.Frame(sx, style="Card.TFrame")
        rimg.pack(fill="x", pady=(6, 0), padx=(24, 0))
        ttk.Entry(rimg, textvariable=img_utente, width=30).pack(side="left", fill="x", expand=True)

        def sfoglia():
            p = filedialog.askopenfilename(parent=w, title="Scegli immagine",
                                           filetypes=[("Immagini", "*.jpg *.jpeg *.png *.bmp *.webp")])
            if p:
                img_utente.set(p)
                modo.set("img")
                aggiorna()
        ttk.Button(rimg, text="Sfoglia…", style="Piccolo.TButton", command=sfoglia).pack(side="left", padx=(6, 0))

        ttk.Label(sx, text="Testo in basso (es. serata, data) – facoltativo:",
                  style="CardMuto.TLabel").pack(anchor="w", pady=(14, 4))
        e = ttk.Entry(sx, textvariable=extra)
        e.pack(fill="x")
        e.bind("<KeyRelease>", lambda ev: aggiorna())

        ttk.Label(sx, text="Su quali brani?", style="Card.TLabel",
                  font=(FONT, 11, "bold")).pack(anchor="w", pady=(16, 0))
        ttk.Radiobutton(sx, text="Solo i %d selezionati" % len(sel), variable=ambito, value="sel",
                        state="normal" if sel else "disabled").pack(anchor="w", pady=(8, 0))
        ttk.Radiobutton(sx, text="Tutti i %d brani" % len(self.dati), variable=ambito,
                        value="tutti").pack(anchor="w", pady=(6, 0))
        ttk.Label(sx, text="La copertina già presente nel file verrà sostituita.",
                  style="CardMuto.TLabel").pack(anchor="w", pady=(14, 0))

        def bersagli():
            ids = sel if ambito.get() == "sel" else list(self.tree.get_children())
            return [i for i in ids if not self.dati[i]["stato"].startswith("errore")]

        def immagine(iid):
            if modo.get() == "img":
                return copertina.da_immagine(img_utente.get())
            d = self.dati[iid]
            return copertina.genera(d["titolo"], d["artista"], d["bpm"], d["genere"], extra.get().strip())

        def aggiorna():
            try:
                from PIL import Image, ImageTk
                import io
                ids = bersagli() or list(self.dati)
                if modo.get() == "img" and not os.path.isfile(img_utente.get()):
                    prev.configure(image="", text="Scegli un'immagine", fg=MUTO, width=34, height=16)
                    return
                if modo.get() == "online":
                    prev.configure(image="", text="Scegli tra le copertine trovate:\npuoi metterne una su tutti i brani\no una diversa per ognuno",
                                   fg=MUTO, width=34, height=16)
                    return
                im = Image.open(io.BytesIO(immagine(ids[0]))).resize((300, 300))
                prev.foto = ImageTk.PhotoImage(im)
                prev.configure(image=prev.foto, text="", width=300, height=300)
            except Exception as ex:
                prev.configure(image="", text=str(ex)[:60], fg=ROSSO)

        def applica():
            ids = bersagli()
            if modo.get() == "img" and not os.path.isfile(img_utente.get()):
                messagebox.showwarning("Tag Brani", "Scegli prima un'immagine.", parent=w)
                return
            if not ids:
                return
            w.destroy()
            if modo.get() == "online":
                SceltaOnline(self, ids)
                return
            self.prog.configure(maximum=len(ids), value=0)
            self.stop.clear()
            self._occupato(True)
            threading.Thread(target=self._copertina_bg, args=(ids, immagine), daemon=True).start()

        bt = ttk.Frame(fr)
        bt.grid(row=1, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(bt, text="Annulla", command=w.destroy).pack(side="right")
        ttk.Button(bt, text="🖼  Inserisci copertina", style="Accento.TButton",
                   command=applica).pack(side="right", padx=(0, 10))
        aggiorna()
        w.grab_set()

    def _copertina_bg(self, iids, immagine):
        fatti = errori = 0
        for n, iid in enumerate(iids, 1):
            if self.stop.is_set():
                break
            d = dict(self.dati[iid])
            self.coda.put(("stato", "Copertina %d di %d: %s" % (n, len(iids), d["file"])))
            try:
                copertina.inserisci(d["percorso"], immagine(iid))
                fatti += 1
                if not self._cambiato(d):
                    d["stato"] = "copertina ✓"
            except Exception as e:
                errori += 1
                d["stato"] = "errore: %s" % str(e)[:60]
            self.cache_cov.pop(iid, None)
            self.coda.put(("riga", iid, d))
            self.coda.put(("prog", n))
        self.coda.put(("fine", "copertina", fatti, errori))

    def finestra_stampa(self):
        Stampa(self)

    # ---------------------------------------------------------- modifica
    def _selezione(self):
        return [i for i in self.tree.selection() if i in self.dati]

    def _aggiorna_barra_sel(self):
        n = len(self._selezione())
        self.lab_sel.configure(text="%d brani selezionati" % n if n else
                               "Seleziona uno o più brani (Ctrl/Shift + clic)")
        st = "normal" if n else "disabled"
        for b in (self.b_x2, self.b_d2, self.b_gen, self.b_inv):
            b.configure(state=st)

    def inverti(self):
        for iid in self._selezione():
            d = self.dati[iid]
            d["artista"], d["titolo"] = d["titolo"], d["artista"]
            self._ricorda(iid)
            self._disegna(iid)
        self._stat()

    def _ricorda(self, iid):
        d = self.dati[iid]
        if d.get("ok"):
            self.memoria.metti(d["percorso"], d)
            self.memoria.salva()

    def clic_spunta(self, ev):
        if self.tree.identify_region(ev.x, ev.y) != "cell" or self.tree.identify_column(ev.x) != "#1":
            return
        iid = self.tree.identify_row(ev.y)
        if iid not in self.dati or self.lavoro and self.lavoro.is_alive():
            return
        d = self.dati[iid]
        if d.get("ok"):
            d["ok"] = False
            self.memoria.togli(d["percorso"])
            self.stato.set("Tolta la spunta: “%s” verrà rianalizzato al prossimo Analizza." % d["file"])
        else:
            if d["stato"] in ("in attesa",) or d["stato"].startswith("errore"):
                return
            d["ok"] = True
            self.memoria.metti(d["percorso"], d)
        self.memoria.salva()
        self._disegna(iid)
        return "break"

    # ---------------------------------------------------------- anteprima copertina
    def passa_sopra(self, ev):
        iid = self.tree.identify_row(ev.y)
        if iid == self.tip_iid and self.tip is not None:
            self._sposta_tip(ev)
            return
        self.nascondi_tip()
        if iid and iid in self.dati:
            self.tip_iid = iid
            self.tip_job = self.root.after(350, lambda: self._mostra_tip(iid, ev.x_root, ev.y_root))

    def _sposta_tip(self, ev):
        if self.tip is not None:
            self.tip.geometry("+%d+%d" % self._pos_tip(ev.x_root, ev.y_root))

    def _pos_tip(self, x, y):
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x, y = x + 18, y + 12
        if x + 240 > sw:
            x -= 270
        if y + 270 > sh:
            y -= 280
        return x, y

    def _mostra_tip(self, iid, x, y):
        self.tip_job = None
        if iid not in self.dati:
            return
        if iid not in self.cache_cov:
            foto = None
            try:
                from PIL import Image, ImageTk
                import io
                dati = motore.leggi_copertina(self.dati[iid]["percorso"])
                if dati:
                    im = Image.open(io.BytesIO(dati)).convert("RGB")
                    im.thumbnail((220, 220))
                    foto = ImageTk.PhotoImage(im)
            except Exception:
                foto = None
            self.cache_cov[iid] = foto
        foto = self.cache_cov[iid]
        t = self.tip = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        t.configure(bg=LINEA)
        if foto:
            tk.Label(t, image=foto, bg=PANEL, bd=0).pack(padx=2, pady=2)
        else:
            tk.Label(t, text="Nessuna copertina\nnel file", bg=PANEL, fg=MUTO, font=(FONT, 9),
                     padx=16, pady=12).pack(padx=1, pady=1)
        t.geometry("+%d+%d" % self._pos_tip(x, y))

    def nascondi_tip(self):
        if self.tip_job:
            self.root.after_cancel(self.tip_job)
            self.tip_job = None
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None
        self.tip_iid = None

    def applica_genere(self):
        g = self.genere_sel.get().strip()
        for iid in self._selezione():
            self.dati[iid]["genere"] = g
            self._ricorda(iid)
            self._disegna(iid)
        self._stat()

    def moltiplica_bpm(self, k):
        for iid in self._selezione():
            try:
                self.dati[iid]["bpm"] = str(int(round(float(self.dati[iid]["bpm"]) * k)))
                self._ricorda(iid)
            except ValueError:
                pass
            self._disegna(iid)
        self._stat()

    def modifica_cella(self, ev):
        iid = self.tree.identify_row(ev.y)
        col = self.tree.identify_column(ev.x)
        if not iid or iid not in self.dati:
            return
        cid = COLONNE[int(col[1:]) - 1][0]
        if cid not in ("bpm", "genere", "artista", "titolo"):
            return
        x, y, w, h = self.tree.bbox(iid, col)
        var = tk.StringVar(value=self.dati[iid][cid])
        if cid == "genere":
            ed = ttk.Combobox(self.tree, textvariable=var, values=GENERI)
        else:
            ed = ttk.Entry(self.tree, textvariable=var, justify="center")
        ed.place(x=x, y=y, width=max(w, 140 if cid == "genere" else w), height=h)
        ed.focus_set()
        ed.select_range(0, "end")

        def salva(_=None):
            v = var.get().strip()
            if cid == "bpm" and v:
                try:
                    v = str(int(round(float(v.replace(",", ".")))))
                except ValueError:
                    v = self.dati[iid]["bpm"]
            self.dati[iid][cid] = v
            ed.destroy()
            self._ricorda(iid)
            self._disegna(iid)
            self._stat()
        ed.bind("<Return>", salva)
        ed.bind("<FocusOut>", lambda e: self.root.after(150, lambda: ed.winfo_exists() and
                                                          ed.focus_get() is not ed and salva()))
        ed.bind("<Escape>", lambda e: ed.destroy())

    def ordina(self, col, inverso):
        def chiave(i):
            v = self.dati[i].get(col, "") if col != "stato" else self._testo_stato(self.dati[i])
            try:
                return (0, float(v))
            except (TypeError, ValueError):
                return (1, str(v).lower())
        righe = sorted(self.tree.get_children(), key=chiave, reverse=inverso)
        for n, iid in enumerate(righe):
            self.tree.move(iid, "", n)
            self._disegna(iid)
        self.tree.heading(col, command=lambda: self.ordina(col, not inverso))

    # ---------------------------------------------------------- disegno
    @staticmethod
    def _cambiato(d):
        return not d["stato"].startswith("errore") and d["stato"] != "in attesa" and \
            (d["bpm"] != d["bpm_old"] or d["genere"] != d["gen_old"] or
             d.get("artista", "") != d.get("art_old", "") or d.get("titolo", "") != d.get("tit_old", ""))

    def _testo_stato(self, d):
        if d["stato"]:
            return d["stato"]
        if self._cambiato(d):
            parti = []
            if d["bpm"] != d["bpm_old"]:
                parti.append("BPM")
            if d["genere"] != d["gen_old"]:
                parti.append("genere")
            if d.get("artista", "") != d.get("art_old", "") or d.get("titolo", "") != d.get("tit_old", ""):
                parti.append("nome")
            return "● nuovo " + " + ".join(parti)
        return "già a posto"

    def _disegna(self, iid):
        d = self.dati[iid]
        if self._cambiato(d) and d["stato"].startswith(("salvato", "copertina")):
            d["stato"] = ""
        idx = self.tree.index(iid) if self.tree.exists(iid) else len(self.dati)
        tags = ["pari" if idx % 2 == 0 else "dispari"]
        if d["stato"].startswith("errore"):
            tags.append("errore")
        elif d["stato"].startswith(("salvato", "copertina")):
            tags.append("salvato")
        elif self._cambiato(d):
            tags.append("modificato")
        valori = ("✔" if d.get("ok") else "", d["file"], d["artista"], d["titolo"], d["bpm"], d["genere"] or "—", self._testo_stato(d))
        if self.tree.exists(iid):
            self.tree.item(iid, values=valori, tags=tags)
        else:
            self.tree.insert("", "end", iid=iid, values=valori, tags=tags)

    def _stat(self):
        tot = len(self.dati)
        err = sum(1 for d in self.dati.values() if d["stato"].startswith("errore"))
        mod = sum(1 for d in self.dati.values() if self._cambiato(d))
        self.stat["totale"].configure(text=str(tot))
        self.stat["errori"].configure(text=str(err))
        self.stat["modifiche"].configure(text=str(mod))

    def _leggi_coda(self):
        try:
            while True:
                msg = self.coda.get_nowait()
                if msg[0] == "riga":
                    self.dati[msg[1]] = msg[2]
                    self._disegna(msg[1])
                    self._stat()
                elif msg[0] == "prog":
                    self.prog.configure(value=msg[1])
                elif msg[0] == "stato":
                    self.stato.set(msg[1])
                elif msg[0] == "fine":
                    self._occupato(False)
                    self._stat()
                    mod = sum(1 for d in self.dati.values() if self._cambiato(d))
                    if msg[1] == "analisi":
                        self.stato.set("Analisi finita. %d brani con modifiche da scrivere: controllali e poi "
                                       "premi “Scrivi tag sui file”." % mod)
                    elif msg[1] == "copertina":
                        esito = "Copertina inserita in %d brani." % msg[2] if msg[2] != 1 else \
                            "Copertina inserita in 1 brano."
                        if msg[3]:
                            esito += " Non riuscita in %d: guarda la colonna Stato." % msg[3]
                        self.stato.set(esito)
                    else:
                        self.stato.set("Fatto! Tag salvati nei file.")
        except queue.Empty:
            pass
        self.root.after(100, self._leggi_coda)


class Aggiornamenti:
    """Pulsante Aggiornamenti: controlla all'avvio, poi scarica, installa e riavvia."""

    def __init__(self, app):
        self.app = app
        self.info = None
        self.coda = queue.Queue()
        app.b_agg.configure(command=self.clic)
        self._avvia(self._controlla_bg, False)
        app.root.after(200, self._leggi)

    def _avvia(self, funzione, *args):
        self.app.b_agg.configure(state="disabled")
        threading.Thread(target=funzione, args=args, daemon=True).start()

    def _controlla_bg(self, richiesto):
        if not richiesto:
            aggiorna.pulisci()
        try:
            self.coda.put(("trovato", aggiorna.controlla(), richiesto))
        except Exception as e:
            self.coda.put(("errore", cerca_copertine.spiega_errore(e), richiesto))

    def _installa_bg(self, info):
        try:
            tot = max(info["dimensione"], 1)
            file = aggiorna.scarica(info, lambda n: self.coda.put(("avanza", n * 100 // tot)))
            self.coda.put(("installa",))
            aggiorna.installa(file)
            self.coda.put(("chiudi",))
        except Exception as e:
            self.coda.put(("errore", cerca_copertine.spiega_errore(e), True))

    def clic(self):
        if not self.info:
            self.app.b_agg.configure(text="Controllo…")
            self._avvia(self._controlla_bg, True)
            return
        v = self.info["versione"]
        if not self.info["url"] or not aggiorna.installabile():
            messagebox.showinfo("Tag Brani", "La versione %s è pronta.\n\nQui non posso installarla da solo: "
                                "si apre la pagina per scaricarla." % v)
            webbrowser.open(PAGINA_DOWNLOAD)
            return
        if self.app.lavoro and self.app.lavoro.is_alive():
            messagebox.showinfo("Tag Brani", "Aspetta la fine del lavoro in corso, poi aggiorna.")
            return
        testo = "Installo la versione %s?\n\nIl programma si chiude e si riapre da solo." % v
        n = sum(1 for d in self.app.dati.values() if self.app._cambiato(d))
        if n:
            testo += "\n\nAttenzione: %d brani hanno modifiche non ancora scritte nei file, che andranno perse." % n
        if messagebox.askyesno("Tag Brani", testo):
            self.app._occupato(True)
            self.app.b_stop.configure(state="disabled")
            self._avvia(self._installa_bg, self.info)

    def _mostra(self):
        if self.info:
            self.app.b_agg.configure(text="Aggiorna alla %s" % self.info["versione"],
                                     style="Verde.TButton", state="normal")
        else:
            self.app.b_agg.configure(text="Aggiornamenti", state="normal")

    def _leggi(self):
        try:
            while True:
                m = self.coda.get_nowait()
                if m[0] == "trovato":
                    self.info = m[1]
                    self._mostra()
                    if m[2] and not self.info:
                        messagebox.showinfo("Tag Brani", "Hai già l'ultima versione (%s)." % VERSIONE)
                elif m[0] == "avanza":
                    self.app.b_agg.configure(text="Scarico… %d%%" % m[1])
                elif m[0] == "installa":
                    self.app.b_agg.configure(text="Installo…")
                elif m[0] == "chiudi":
                    self.app.root.destroy()
                    os._exit(0)
                elif m[0] == "errore":
                    self._mostra()
                    if m[2]:   # all'avvio, senza Internet, non disturba
                        self.app._occupato(bool(self.app.lavoro and self.app.lavoro.is_alive()))
                        messagebox.showerror("Tag Brani", "Aggiornamento non riuscito: " + m[1])
        except queue.Empty:
            pass
        self.app.root.after(200, self._leggi)


UN_DISCO = "Un solo CD"


def dividi(n, k):
    """Divide n brani in k CD il piu' possibile uguali."""
    return [n // k + (i < n % k) for i in range(k)]


def testo_dischi(dischi):
    return "%d CD: %s" % (len(dischi), " + ".join(map(str, dischi)))


def leggi_dischi(testo, n):
    """Da "2 CD: 11 + 11", "11+11" o "2 CD" ai brani di ogni disco. None = un solo disco."""
    testo = testo.strip()
    m = re.fullmatch(r"(\d+)\s*(?:cd|dischi)", testo, re.I)
    if m:
        k = int(m.group(1))
        dischi = dividi(n, k) if 0 < k <= n else [0]
    elif testo in ("", UN_DISCO):
        return None
    else:
        dischi = [int(v) for v in re.findall(r"\d+", testo.split(":")[-1])]
    if sum(dischi) != n or 0 in dischi:
        raise ValueError("I brani da stampare sono %d: scrivi quanti ce ne sono in ogni CD, "
                         "per esempio %s." % (n, " + ".join(map(str, dividi(n, 2)))))
    return dischi if len(dischi) > 1 else None


class Stampa:
    """Finestra Stampa: copertine CD/DVD in vari formati e borderò."""

    def __init__(self, app):
        self.app = app
        sel = app._selezione()
        self.sel = sel
        cart = app.cartella.get().strip().strip('"')
        w = self.w = tk.Toplevel(app.root)
        w.title("Stampa")
        w.configure(bg=BG)
        w.transient(app.root)
        w.resizable(False, False)
        fr = ttk.Frame(w, padding=20)
        fr.pack(fill="both", expand=True)

        self.formato = tk.StringVar(value="jewel")
        self.titolo = tk.StringVar(value=os.path.basename(os.path.normpath(cart)) or "Compilation")
        self.sotto = tk.StringVar()
        self.fonte = tk.StringVar(value="auto")
        self.img = tk.StringVar()
        self.ambito = tk.StringVar(value="sel" if len(sel) > 1 else "tutti")

        sx = ttk.Frame(fr, style="Card.TFrame", padding=16)
        sx.grid(row=0, column=0, sticky="nsew")
        ttk.Label(sx, text="Cosa vuoi stampare?", style="Card.TLabel", font=(FONT, 11, "bold")).pack(anchor="w")
        for nome, k in stampa.FORMATI:
            ttk.Radiobutton(sx, text=nome, variable=self.formato, value=k,
                            command=self.aggiorna).pack(anchor="w", pady=(6, 0))

        ttk.Label(sx, text="Titolo", style="CardMuto.TLabel").pack(anchor="w", pady=(14, 2))
        e1 = ttk.Entry(sx, textvariable=self.titolo)
        e1.pack(fill="x")
        ttk.Label(sx, text="Sottotitolo (serata, data, DJ…) – facoltativo", style="CardMuto.TLabel").pack(
            anchor="w", pady=(8, 2))
        e2 = ttk.Entry(sx, textvariable=self.sotto)
        e2.pack(fill="x")
        ttk.Label(sx, text="CD dell'album (quanti brani in ognuno, puoi scriverlo tu)",
                  style="CardMuto.TLabel").pack(anchor="w", pady=(8, 2))
        self.dischi = tk.StringVar()
        self.c_dischi = ttk.Combobox(sx, textvariable=self.dischi)
        self.c_dischi.pack(fill="x")
        for e in (e1, e2):
            e.bind("<KeyRelease>", lambda ev: self._rimanda())

        dx = ttk.Frame(fr, style="Card.TFrame", padding=16)
        dx.grid(row=0, column=1, sticky="nsew", padx=(16, 0))
        ttk.Label(dx, text="Immagine di copertina", style="Card.TLabel", font=(FONT, 11, "bold")).pack(anchor="w")
        ttk.Radiobutton(dx, text="Grafica automatica col titolo", variable=self.fonte, value="auto",
                        command=self.aggiorna).pack(anchor="w", pady=(6, 0))
        ttk.Radiobutton(dx, text="La copertina del brano selezionato", variable=self.fonte, value="brano",
                        command=self.aggiorna, state="normal" if sel else "disabled").pack(anchor="w", pady=(6, 0))
        ri = ttk.Frame(dx, style="Card.TFrame")
        ttk.Radiobutton(dx, text="Un'immagine mia", variable=self.fonte, value="img",
                        command=self.aggiorna).pack(anchor="w", pady=(6, 0))
        ri.pack(fill="x", padx=(24, 0), pady=(4, 0))
        ttk.Entry(ri, textvariable=self.img, width=22).pack(side="left", fill="x", expand=True)
        ttk.Button(ri, text="Sfoglia…", style="Piccolo.TButton", command=self.sfoglia).pack(side="left", padx=(6, 0))
        self.prev = tk.Label(dx, bg=PANEL2, bd=0, width=30, height=12)
        self.prev.pack(pady=(12, 0))

        ttk.Label(dx, text="Brani in scaletta", style="Card.TLabel", font=(FONT, 11, "bold")).pack(
            anchor="w", pady=(12, 0))
        ttk.Radiobutton(dx, text="Solo i %d selezionati" % len(sel), variable=self.ambito, value="sel",
                        command=self.proponi_dischi,
                        state="normal" if sel else "disabled").pack(anchor="w", pady=(6, 0))
        ttk.Radiobutton(dx, text="Tutti i %d brani (nell'ordine della tabella)" % len(app.dati),
                        variable=self.ambito, value="tutti",
                        command=self.proponi_dischi).pack(anchor="w", pady=(6, 0))

        bt = ttk.Frame(fr)
        bt.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        ttk.Label(bt, text="Il PDF è a grandezza reale: stampalo a “Dimensioni effettive” (100%).",
                  style="Muto.TLabel").pack(side="left")
        ttk.Button(bt, text="Annulla", command=w.destroy).pack(side="right")
        ttk.Button(bt, text="🖨  Crea PDF", style="Accento.TButton", command=self.crea).pack(
            side="right", padx=(0, 10))
        self._job = None
        self.proponi_dischi()
        self.aggiorna()
        w.grab_set()

    def _brani(self):
        """Brani da stampare; se l'album ha piu' CD riconosciuti li mette in ordine di disco."""
        app = self.app
        ids = self.sel if self.ambito.get() == "sel" else list(app.tree.get_children())
        brani = [dict(app.dati[i]) for i in ids if not app.dati[i]["stato"].startswith("errore")]
        # oltre 200 brani non e' un album: inutile rileggere tutti i file
        numeri = motore.numeri_disco([b["percorso"] for b in brani]) if 1 < len(brani) <= 200 else None
        if not numeri:
            return brani, None
        ordine = sorted(range(len(brani)), key=lambda i: numeri[i])
        return [brani[i] for i in ordine], [numeri.count(k) for k in sorted(set(numeri))]

    def proponi_dischi(self):
        brani, trovati = self._brani()
        voci = [UN_DISCO]
        for k in (2, 3, 4):
            if len(brani) >= k:
                voci.append(testo_dischi(dividi(len(brani), k)))
        if trovati and testo_dischi(trovati) not in voci:
            voci.append(testo_dischi(trovati))
        self.c_dischi.configure(values=voci)
        self.dischi.set(testo_dischi(trovati) if trovati else UN_DISCO)

    def _rimanda(self):
        if self._job:
            self.w.after_cancel(self._job)
        self._job = self.w.after(400, self.aggiorna)

    def sfoglia(self):
        p = filedialog.askopenfilename(parent=self.w, title="Scegli immagine",
                                       filetypes=[("Immagini", "*.jpg *.jpeg *.png *.bmp *.webp")])
        if p:
            self.img.set(p)
            self.fonte.set("img")
            self.aggiorna()

    def fronte(self):
        f = self.fonte.get()
        if f == "img":
            if not os.path.isfile(self.img.get()):
                raise ValueError("Scegli un'immagine")
            return copertina.da_immagine(self.img.get())
        if f == "brano":
            d = self.app.dati[self.sel[0]]
            dati = motore.leggi_copertina(d["percorso"])
            if not dati:
                raise ValueError("Il brano selezionato non ha copertina")
            return copertina.da_bytes(dati)
        generi = [self.app.dati[i]["genere"] for i in self.app.dati if self.app.dati[i]["genere"]]
        gen = max(set(generi), key=generi.count) if generi else ""
        return stampa.fronte_automatico(self.titolo.get().strip() or "Compilation", self.sotto.get().strip(), gen)

    def aggiorna(self):
        self._job = None
        try:
            from PIL import Image, ImageTk
            import io
            im = Image.open(io.BytesIO(self.fronte())).convert("RGB")
            im.thumbnail((230, 230))
            self.prev.foto = ImageTk.PhotoImage(im)
            self.prev.configure(image=self.prev.foto, text="", width=230, height=230)
        except Exception as e:
            self.prev.configure(image="", text=str(e), fg=MUTO, width=30, height=12)

    def crea(self):
        app = self.app
        brani, _ = self._brani()
        if not brani:
            messagebox.showwarning("Stampa", "Nessun brano da stampare.", parent=self.w)
            return
        try:
            dischi = leggi_dischi(self.dischi.get(), len(brani))
            fr = None if self.formato.get() == "bordero" else self.fronte()
        except Exception as e:
            messagebox.showwarning("Stampa", str(e), parent=self.w)
            return
        titolo = self.titolo.get().strip() or "Compilation"
        nome_f = dict((k, n) for n, k in stampa.FORMATI)[self.formato.get()].split(" (")[0]
        cart = app.cartella.get().strip().strip('"')
        pdf = filedialog.asksaveasfilename(parent=self.w, title="Salva PDF", defaultextension=".pdf",
                                           initialdir=cart if os.path.isdir(cart) else None,
                                           initialfile="%s - %s.pdf" % (titolo, nome_f),
                                           filetypes=[("PDF", "*.pdf")])
        if not pdf:
            return
        try:
            stampa.crea(self.formato.get(), brani, pdf, fr, titolo, self.sotto.get().strip(),
                        testo_disco=self.fonte.get() != "auto", dischi=dischi)
        except Exception as e:
            messagebox.showerror("Stampa", "Impossibile creare il PDF:\n%s" % e, parent=self.w)
            return
        self.w.destroy()
        app.stato.set("PDF salvato in " + pdf)
        apri_file(pdf)


class SceltaOnline:
    """Finestra: mostra le copertine trovate online; quella scelta va su tutti i brani o solo su uno."""
    COL = 4
    LATO_T = 170

    def __init__(self, app, ids):
        self.app, self.ids, self.pos = app, ids, 0
        self.fatti = set()   # brani che hanno gia' ricevuto una copertina scelta da soli
        self.cfg = cerca_copertine.carica_config()
        self.coda = queue.Queue()
        self.scelta = None
        self.celle = []
        self.gen = 0
        w = self.w = tk.Toplevel(app.root)
        w.title("Scegli la copertina")
        w.configure(bg=BG)
        w.geometry("860x700")
        w.transient(app.root)
        fr = ttk.Frame(w, padding=18)
        fr.pack(fill="both", expand=True)

        self.lab = ttk.Label(fr, text="", font=(FONT, 13, "bold"))
        self.lab.pack(anchor="w")
        cerca = ttk.Frame(fr, style="Card.TFrame", padding=12)
        cerca.pack(fill="x", pady=(10, 0))
        self.v_art, self.v_tit = tk.StringVar(), tk.StringVar()
        ttk.Label(cerca, text="Artista", style="CardMuto.TLabel").pack(side="left")
        ttk.Entry(cerca, textvariable=self.v_art, width=24).pack(side="left", padx=(6, 12))
        ttk.Label(cerca, text="Titolo", style="CardMuto.TLabel").pack(side="left")
        et = ttk.Entry(cerca, textvariable=self.v_tit, width=30)
        et.pack(side="left", padx=(6, 12), fill="x", expand=True)
        et.bind("<Return>", lambda e: self.cerca())
        ttk.Button(cerca, text="Cerca", style="Piccolo.TButton", command=self.cerca).pack(side="left")

        tk_fr = ttk.Frame(fr, style="Card.TFrame", padding=(12, 8))
        tk_fr.pack(fill="x", pady=(8, 0))
        self.v_tok = tk.StringVar(value=self.cfg.get("discogs_token", ""))
        ttk.Label(tk_fr, text="Token Discogs", style="CardMuto.TLabel").pack(side="left")
        ttk.Entry(tk_fr, textvariable=self.v_tok, width=36, show="•").pack(side="left", padx=(6, 8))
        ttk.Button(tk_fr, text="Salva", style="Piccolo.TButton", command=self.salva_token).pack(side="left")
        ttk.Button(tk_fr, text="Come lo ottengo? (gratis)", style="Piccolo.TButton",
                   command=lambda: webbrowser.open("https://www.discogs.com/settings/developers")
                   ).pack(side="left", padx=(8, 0))

        griglia = ttk.Frame(fr, style="Card.TFrame")
        griglia.pack(fill="both", expand=True, pady=(10, 0))
        self.canvas = tk.Canvas(griglia, bg=PANEL, highlightthickness=0)
        sb = ttk.Scrollbar(griglia, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.interno = tk.Frame(self.canvas, bg=PANEL)
        self.canvas.create_window((0, 0), window=self.interno, anchor="nw")
        self.interno.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))

        self.stato = ttk.Label(fr, text="", style="Muto.TLabel")
        self.stato.pack(anchor="w", pady=(8, 0))
        bt = ttk.Frame(fr)
        bt.pack(fill="x", pady=(8, 0))
        ttk.Button(bt, text="Chiudi", command=self.chiudi).pack(side="right")
        ttk.Button(bt, text="Salta brano", command=self.prossimo).pack(side="right", padx=(0, 10))
        self.b_usa = ttk.Button(bt, text="Solo su questo brano", command=self.usa, state="disabled")
        self.b_tutti = ttk.Button(bt, text="", style="Accento.TButton", command=self.usa_tutti, state="disabled")
        if len(ids) > 1:
            self.b_usa.pack(side="right", padx=(0, 10))
            self.b_tutti.pack(side="right", padx=(0, 10))
        else:
            self.b_usa.configure(text="✔  Usa questa copertina", style="Accento.TButton")
            self.b_usa.pack(side="right", padx=(0, 10))
        w.protocol("WM_DELETE_WINDOW", self.chiudi)
        self.mostra_brano()
        w.update_idletasks()
        w.grab_set()   # la lista dei brani non deve cambiare mentre si sceglie
        self.w.after(100, self.leggi)

    def _pulsanti(self, attivi):
        st = "normal" if attivi else "disabled"
        self.b_usa.configure(state=st)
        self.b_tutti.configure(state=st)

    def _rimasti(self):
        """Tutti i brani, anche quelli saltati, tranne quelli con una copertina scelta apposta."""
        return [i for i in self.ids if i not in self.fatti]

    def chiudi(self):
        self.canvas.unbind_all("<MouseWheel>")
        self.w.destroy()

    def salva_token(self):
        self.cfg["discogs_token"] = self.v_tok.get().strip()
        cerca_copertine.salva_config(self.cfg)
        self.cerca()

    def mostra_brano(self):
        if self.pos >= len(self.ids):
            self.app.stato.set("Scelta copertine terminata.")
            self.chiudi()
            return
        d = self.app.dati[self.ids[self.pos]]
        self.lab.configure(text="Brano %d di %d:  %s" % (self.pos + 1, len(self.ids), d["file"]))
        n = len(self._rimasti())
        self.b_tutti.configure(text=("✔  Applica a tutti i %d brani" if not self.fatti
                                     else "✔  Applica agli altri (%d)") % n)
        self.v_art.set(d["artista"])
        self.v_tit.set(d["titolo"])
        self.cerca()

    def cerca(self):
        self.gen += 1
        gen = self.gen
        for c in self.interno.winfo_children():
            c.destroy()
        self.celle, self.scelta = [], None
        self._pulsanti(False)
        self.stato.configure(text="Cerco copertine…")
        art, tit, tok = self.v_art.get().strip(), self.v_tit.get().strip(), self.v_tok.get().strip()

        def lavoro():
            trovate, avvisi = [], []
            if tok:
                try:
                    trovate += cerca_copertine.discogs(art, tit, tok)
                except Exception as e:
                    avvisi.append(str(e))
            else:
                avvisi.append("Manca il token Discogs: inseriscilo qui sopra e premi Salva.")
            try:
                trovate += cerca_copertine.cover_art_archive(art, tit)
            except Exception as e:
                avvisi.append(str(e))
            avviso = "  ".join(avvisi)
            self.coda.put(("lista", gen, trovate, avviso))
            for i, r in enumerate(trovate):
                if gen != self.gen:
                    return
                try:
                    self.coda.put(("thumb", gen, i, cerca_copertine.scarica(r["thumb"])))
                except Exception:
                    self.coda.put(("thumb", gen, i, None))
        threading.Thread(target=lavoro, daemon=True).start()

    def leggi(self):
        if not self.w.winfo_exists():
            return
        try:
            while True:
                m = self.coda.get_nowait()
                if m[1] != self.gen:
                    continue
                if m[0] == "lista":
                    self._griglia(m[2], m[3])
                elif m[0] == "thumb":
                    self._thumb(m[2], m[3])
                elif m[0] == "fatto":
                    self.app.dati[m[2]]["stato"] = "copertina ✓" if not self.app._cambiato(
                        self.app.dati[m[2]]) else self.app.dati[m[2]]["stato"]
                    self.app._disegna(m[2])
                    self.fatti.add(m[2])
                    self.pos += 1
                    self.mostra_brano()
                elif m[0] == "tutti":
                    self._applica_tutti(m[2])
                    return
                elif m[0] == "errore":
                    self.stato.configure(text="Errore: " + m[2])
                    self._pulsanti(True)
        except queue.Empty:
            pass
        self.w.after(100, self.leggi)

    def _griglia(self, trovate, avviso):
        self.trovate = trovate
        if not trovate:
            self.stato.configure(text=(avviso + "  " if avviso else "") +
                                 "Nessuna copertina trovata: prova a correggere artista o titolo e premi Cerca.")
            return
        self.stato.configure(text=("%d copertine trovate. Clicca quella che vuoi. " % len(trovate)) + avviso)
        for i, r in enumerate(trovate):
            cella = tk.Frame(self.interno, bg=PANEL, highlightthickness=3, highlightbackground=PANEL, cursor="hand2")
            cella.grid(row=i // self.COL, column=i % self.COL, padx=8, pady=8, sticky="n")
            img = tk.Label(cella, bg=PANEL2, width=22, height=10, text="…", fg=MUTO)
            img.pack()
            tk.Label(cella, text=r["descr"][:60], bg=PANEL, fg=TESTO, wraplength=self.LATO_T,
                     font=(FONT, 8), justify="left").pack(anchor="w", pady=(4, 0))
            tk.Label(cella, text=r["fonte"], bg=PANEL, fg=MUTO, font=(FONT, 7)).pack(anchor="w")
            for wd in (cella,) + tuple(cella.winfo_children()):
                wd.bind("<Button-1>", lambda e, k=i: self.seleziona(k))
                wd.bind("<Double-1>", lambda e, k=i: (self.seleziona(k), self.usa()))
            self.celle.append((cella, img))

    def _thumb(self, i, dati):
        if i >= len(self.celle):
            return
        cella, lab = self.celle[i]
        if not dati:
            lab.configure(text="non disponibile")
            return
        try:
            from PIL import Image, ImageTk
            import io
            im = Image.open(io.BytesIO(dati)).convert("RGB")
            im.thumbnail((self.LATO_T, self.LATO_T))
            lab.foto = ImageTk.PhotoImage(im)
            lab.configure(image=lab.foto, text="", width=self.LATO_T, height=self.LATO_T)
        except Exception:
            lab.configure(text="non disponibile")

    def seleziona(self, k):
        for j, (c, _) in enumerate(self.celle):
            c.configure(highlightbackground=ACCENTO if j == k else PANEL)
        self.scelta = k
        self._pulsanti(True)

    def usa(self):
        if self.scelta is None:
            return
        r, iid, gen = self.trovate[self.scelta], self.ids[self.pos], self.gen
        self._pulsanti(False)
        self.stato.configure(text="Scarico e inserisco la copertina…")

        def lavoro():
            try:
                jpeg = copertina.da_bytes(cerca_copertine.scarica(r["url"]))
                copertina.inserisci(self.app.dati[iid]["percorso"], jpeg)
                self.app.cache_cov.pop(iid, None)
                self.coda.put(("fatto", gen, iid))
            except Exception as e:
                self.coda.put(("errore", gen, str(e)[:80]))
        threading.Thread(target=lavoro, daemon=True).start()

    def usa_tutti(self):
        if self.scelta is None:
            return
        r, gen = self.trovate[self.scelta], self.gen
        self._pulsanti(False)
        self.stato.configure(text="Scarico la copertina…")

        def lavoro():
            try:
                self.coda.put(("tutti", gen, copertina.da_bytes(cerca_copertine.scarica(r["url"]))))
            except Exception as e:
                self.coda.put(("errore", gen, cerca_copertine.spiega_errore(e)))
        threading.Thread(target=lavoro, daemon=True).start()

    def _applica_tutti(self, jpeg):
        """Chiude la finestra e inserisce la stessa immagine, con avanzamento nella finestra principale."""
        app, ids = self.app, self._rimasti()
        self.chiudi()
        app.prog.configure(maximum=len(ids), value=0)
        app.stop.clear()
        app._occupato(True)
        threading.Thread(target=app._copertina_bg, args=(ids, lambda iid: jpeg), daemon=True).start()

    def prossimo(self):
        self.pos += 1
        self.mostra_brano()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--prova-bpm":   # verifica rapida dell'exe
        bpm = motore.calcola_bpm(sys.argv[2])
        if len(sys.argv) > 3:   # l'app senza console non puo' stampare: scrive in un file
            with open(sys.argv[3], "w", encoding="utf-8") as f:
                f.write(str(bpm))
        else:
            print(bpm)
        return
    if len(sys.argv) > 2 and sys.argv[1] == "--prova-aggiorna":   # installa un file gia' scaricato
        aggiorna.installa(sys.argv[2])
        return
    root = tk.Tk()
    ico = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "icona.ico")
    if os.name == "nt" and os.path.exists(ico):
        try:
            root.iconbitmap(default=ico)
        except Exception:
            pass
    if os.name == "nt":
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)  # testo nitido su schermi HD
        except Exception:
            pass
    app = App(root)
    if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):   # cartella trascinata sull'icona
        app.cartella.set(os.path.normpath(sys.argv[1]))
    root.mainloop()


if __name__ == "__main__":
    main()
