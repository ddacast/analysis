import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime as _dt
from statistics import mean

from ..constants import *
from ..widgets import RoundedButton
from ..dbio import db_fetch_ids, db_fetch_series
from ..plotting import (
    ensure_matplotlib,
    make_figure_from_series,
    figure_to_png_bytes,
    style_axes,
    plot_curve_smooth,
)

# numpy per il trend (opzionale)
try:
    import numpy as _np
except Exception:
    _np = None


class ReportTab(ttk.Frame):
    def __init__(self, master, db_conn, status_label):
        super().__init__(master, style="Panel.TFrame")
        self.conn = db_conn
        self.status = status_label
        self._build_ui()
        # trigger di refresh dall’app
        self.bind("<<_report_refresh_preview>>", lambda e: self._update_report_preview())

    # ---------------- UI ----------------
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)                 # area testo cresce
        self.rowconfigure(4, weight=0, minsize=PREVIEW_H)

        controls = ttk.Frame(self, style="Panel.TFrame")
        controls.grid(row=0, column=0, sticky="ew", padx=4, pady=(10, 6))
        for i in range(9): controls.columnconfigure(i, weight=0)
        controls.columnconfigure(8, weight=1)

        ttk.Label(controls, text="Tipo").grid(row=0, column=0, sticky="w")
        self.var_rep_tipo = tk.StringVar(value="ALL")
        self.cb_rep_tipo = ttk.Combobox(
            controls, textvariable=self.var_rep_tipo,
            values=["ALL", "PB", "MB"], width=6, state="readonly"
        )
        self.cb_rep_tipo.grid(row=1, column=0, sticky="w", padx=(0, 12))
        self.cb_rep_tipo.bind("<<ComboboxSelected>>", lambda e: self._refresh_report_ids())

        ttk.Label(controls, text="ID").grid(row=0, column=1, sticky="w")
        self.var_rep_id = tk.StringVar(value="(tutti)")
        self.cb_rep_id = ttk.Combobox(
            controls, textvariable=self.var_rep_id,
            values=["(tutti)"], width=16, state="readonly"
        )
        self.cb_rep_id.grid(row=1, column=1, sticky="w", padx=(0, 12))

        ttk.Label(controls, text="Da (YYYY-MM-DD)").grid(row=0, column=2, sticky="w")
        self.var_rep_from = tk.StringVar(value="")
        ttk.Entry(controls, textvariable=self.var_rep_from, width=14).grid(row=1, column=2, sticky="w", padx=(0, 12))

        ttk.Label(controls, text="A (YYYY-MM-DD)").grid(row=0, column=3, sticky="w")
        self.var_rep_to = tk.StringVar(value="")
        ttk.Entry(controls, textvariable=self.var_rep_to, width=14).grid(row=1, column=3, sticky="w", padx=(0, 12))

        ttk.Label(controls, text="Stile").grid(row=0, column=4, sticky="w")
        self.var_rep_style = tk.StringVar(value="Sintetica")
        self.cb_rep_style = ttk.Combobox(
            controls, textvariable=self.var_rep_style,
            values=["Sintetica", "Dettagliata"], width=12, state="readonly"
        )
        self.cb_rep_style.grid(row=1, column=4, sticky="w", padx=(0, 12))

        # Opzione grafico
        self.var_rep_graph = tk.BooleanVar(value=True)
        tk.Checkbutton(
            controls, text="Includi grafico nella relazione",
            variable=self.var_rep_graph, bg=PANEL_BG, fg=TEXT_MAIN,
            activebackground=PANEL_BG, activeforeground=TEXT_MAIN,
            selectcolor=PANEL_BG, highlightthickness=0, bd=0
        ).grid(row=1, column=5, sticky="w", padx=(12, 18))

        ttk.Label(controls, text="Modalità grafico").grid(row=0, column=6, sticky="w")
        self.var_rep_graph_mode = tk.StringVar(value="combined")
        ttk.Radiobutton(controls, text="Combinato", value="combined",
                        variable=self.var_rep_graph_mode).grid(row=1, column=6, sticky="w")
        ttk.Radiobutton(controls, text="Uno per ID", value="per_id",
                        variable=self.var_rep_graph_mode).grid(row=1, column=7, sticky="w", padx=(12, 0))

        RoundedButton(controls, text="Genera relazione", command=self.generate_report)\
            .grid(row=1, column=8, sticky="e", padx=(10, 8))

        actions = ttk.Frame(controls, style="Panel.TFrame")
        actions.grid(row=1, column=9, sticky="e")
        RoundedButton(actions, text="Copia testo", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                      fg_color=TEXT_MAIN, command=self.copy_report_to_clip).pack(side="left", padx=(0, 8))
        RoundedButton(actions, text="Esporta PDF", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                      fg_color=TEXT_MAIN, command=self.export_report_pdf).pack(side="left", padx=(0, 8))
        RoundedButton(actions, text="Esporta DOCX", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                      fg_color=TEXT_MAIN, command=self.export_report_docx).pack(side="left", padx=(0, 8))
        RoundedButton(actions, text="Esporta TXT", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                      fg_color=TEXT_MAIN, command=self.export_report_txt).pack(side="left")

        # Area testo
        self.report_box = tk.Text(self, bg=CARD_BG, fg=TEXT_MAIN, insertbackground=TEXT_MAIN,
                                  relief="flat", wrap="word")
        self.report_box.grid(row=2, column=0, sticky="nsew", padx=8, pady=8)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.report_box.yview)
        self.report_box.configure(yscrollcommand=sb.set)
        sb.grid(row=2, column=1, sticky="ns")

        # Barra anteprima
        preview_bar = ttk.Frame(self, style="Panel.TFrame")
        preview_bar.grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 4))
        self.var_preview = tk.BooleanVar(value=True)
        ttk.Checkbutton(preview_bar, text="Mostra anteprima grafico",
                        variable=self.var_preview, command=self._toggle_preview).pack(side="left")
        RoundedButton(preview_bar, text="Aggiorna anteprima", bg_color=MID_GREY,
                      hover_color=MID_GREY_HOVER, fg_color=TEXT_MAIN,
                      command=self._update_report_preview).pack(side="left", padx=(8, 0))

        # Contenitore anteprima (altezza fissa)
        self.rep_preview = tk.Frame(self, bg=CARD_BG, height=PREVIEW_H, highlightthickness=0, bd=0)
        self.rep_preview.grid(row=4, column=0, sticky="ew", padx=8, pady=(0, 8))
        self.rep_preview.grid_propagate(False)

        self._refresh_report_ids()
        self._update_report_preview()

    # ------------- Helpers dati -------------
    def _refresh_report_ids(self):
        t = self.var_rep_tipo.get()
        t = None if t == "ALL" else t
        ids = db_fetch_ids(self.conn, t)
        self.cb_rep_id["values"] = ["(tutti)"] + ids
        self.var_rep_id.set("(tutti)")

    def _rep_filters(self):
        t = self.var_rep_tipo.get()
        tipo = None if t == "ALL" else t
        sel = self.var_rep_id.get()
        id_filter = None if (not sel or sel == "(tutti)") else sel
        df = self.var_rep_from.get().strip() or None
        dt = self.var_rep_to.get().strip() or None
        if df and len(df) == 10: df += " 00:00:00"
        if dt and len(dt) == 10: dt += " 23:59:59"
        return tipo, id_filter, df, dt

    def _build_series_for_report(self):
        tipo, id_filter, df, dt = self._rep_filters()
        ids = [id_filter] if id_filter else db_fetch_ids(self.conn, tipo)
        if not ids: return {}, []
        return db_fetch_series(self.conn, ids, df, dt), ids

    def _select_series_by_mode(self, series: dict, ids: list, mode: str):
        mode = (mode or "combined").lower()
        if mode == "per_id":
            chosen = None
            sel = self.var_rep_id.get().strip() if hasattr(self, "var_rep_id") else ""
            if sel and sel != "(tutti)" and series.get(sel):
                chosen = sel
            if chosen is None:
                for bid in ids:
                    if series.get(bid):
                        chosen = bid; break
            if chosen:
                return {chosen: series[chosen]}, f"Andamento SoC — {chosen}"
            return {}, ""
        return series, "Andamento SoC nel tempo — combinato"

    # ------------- Generazione testo -------------
    def _render_report_text(self, series_dict, tipo, df, dt, detailed=False):
        righe = []
        righe.append("RELAZIONE STATO BATTERIE")
        if tipo in ("PB", "MB"): righe.append(f"Tipologia: {tipo}")
        else: righe.append("Tipologia: PB/MB (tutte)")
        righe.append(f"Periodo analizzato: {df} → {dt}")
        righe.append("")

        for bid, points in sorted(series_dict.items()):
            if not points: continue
            pts = sorted(points, key=lambda x: x[0])
            ts = [p[0] for p in pts]
            ys = [float(p[1]) for p in pts]
            n = len(ys)
            soc_min, soc_max = min(ys), max(ys)
            soc_avg = round(mean(ys), 2) if ys else 0.0
            first, last = ys[0], ys[-1]
            delta = round(last - first, 2)

            trend = "stabile"
            if _np is not None and len(ys) >= 3:
                try:
                    x = _np.arange(len(ys), dtype=float)
                    k, _ = _np.polyfit(x, _np.array(ys, dtype=float), 1)
                    if k > 0.1: trend = "crescente"
                    elif k < -0.1: trend = "decrescente"
                except Exception:
                    trend = "crescente" if delta > 1 else ("decrescente" if delta < -1 else "stabile")
            else:
                trend = "crescente" if delta > 1 else ("decrescente" if delta < -1 else "stabile")

            deep_discharges = sum(1 for v in ys if v < 20.0)
            full_charges = sum(1 for v in ys if v > 95.0)

            gaps = 0
            try:
                tdt = [_dt.strptime(t, "%Y-%m-%d %H:%M:%S") for t in ts]
                for a, b in zip(tdt, tdt[1:]): 
                    if (b - a).days > 90: gaps += 1
            except Exception:
                pass

            righe.append(f"ID: {bid}")
            if detailed:
                righe.append(f"- Misure: {n}")
                righe.append(f"- SoC medio: {soc_avg:.1f}%, min: {soc_min:.1f}%, max: {soc_max:.1f}%")
                righe.append(f"- Ultimo SoC: {last:.1f}%  (Δ vs prima misura: {delta:+.1f} p.p., trend {trend})")
                righe.append(f"- Eventi critici (SoC < 20%): {deep_discharges}")
                righe.append(f"- Pieni (SoC > 95%): {full_charges}")
                if gaps > 0:
                    righe.append(f"- Attenzione: rilevati {gaps} intervallo/i > 90 giorni tra misure.")
                sugg = []
                if deep_discharges > 0:
                    sugg.append("introdurre limiter di scarica o allarmi per evitare scariche profonde")
                if trend == "decrescente":
                    sugg.append("verificare turnazione/carica e stato salute batteria")
                if full_charges == 0:
                    sugg.append("valutare cicli completi periodici per equalizzazione (se previsto)")
                if not sugg:
                    sugg.append("proseguire con monitoraggio bimestrale e mantenere le buone pratiche attuali")
                righe.append("  Suggerimenti: " + "; ".join(sugg) + ".")
            else:
                righe.append(
                    f"  SoC medio {soc_avg:.1f}% (min {soc_min:.1f}%, max {soc_max:.1f}%), "
                    f"ultimo {last:.1f}% — trend {trend}, Δ {delta:+.1f} p.p.; "
                    f"eventi <20%: {deep_discharges}, >95%: {full_charges}" + (f"; gap>90g: {gaps}" if gaps else "")
                )
            righe.append("")

        righe.append("Nota: relazione generata automaticamente dai dati registrati in archivio.")
        return "\n".join(righe)

    # ------------- Azioni -------------
    def generate_report(self):
        self.report_box.delete("1.0", "end")
        tipo, id_filter, df, dt = self._rep_filters()
        ids = [id_filter] if id_filter else db_fetch_ids(self.conn, tipo)
        if not ids:
            messagebox.showinfo("Relazione", "Nessun ID disponibile per i filtri selezionati."); return
        series = db_fetch_series(self.conn, ids, df, dt)
        if not series:
            messagebox.showinfo("Relazione", "Nessun dato per i filtri selezionati."); return

        text = self._render_report_text(series, tipo, (df or "inizio"), (dt or "oggi"),
                                        detailed=(self.var_rep_style.get() == "Dettagliata"))
        self.report_box.insert("1.0", text)
        if self.status: self.status.config(text=f"Relazione generata per {len(series)} ID")
        if getattr(self, "var_preview", None) and self.var_preview.get():
            self._update_report_preview()

    def copy_report_to_clip(self):
        txt = self.report_box.get("1.0", "end").strip()
        if not txt:
            messagebox.showinfo("Copia", "Nessun testo da copiare."); return
        self.clipboard_clear(); self.clipboard_append(txt)
        if self.status: self.status.config(text="Relazione copiata negli appunti")

    def export_report_pdf(self):
        txt = self.report_box.get("1.0", "end").strip()
        if not txt:
            messagebox.showinfo("Esporta PDF", "Genera prima la relazione."); return
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
            from reportlab.lib.styles import getSampleStyleSheet
        except Exception:
            messagebox.showwarning("Dipendenza mancante", "Serve 'reportlab'.\npip install reportlab"); return

        path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF","*.pdf")],
                                            title="Esporta relazione in PDF")
        if not path: return

        styles = getSampleStyleSheet()
        doc = SimpleDocTemplate(path, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        story = []
        for para in txt.split("\n\n"):
            story.append(Paragraph(para.replace("\n", "<br/>"), styles["Normal"]))
            story.append(Spacer(1, 8))

        if getattr(self, "var_rep_graph", None) and self.var_rep_graph.get():
            # Costruisco il grafico con lo stesso tema
            raw_series, ids = self._build_series_for_report()
            if raw_series:
                mode = self.var_rep_graph_mode.get() if hasattr(self, "var_rep_graph_mode") else "combined"
                series, title = self._select_series_by_mode(raw_series, ids, mode)
                if series:
                    fig = make_figure_from_series(series, title=title, size_px=(1100, 460), dpi=100)
                    png = figure_to_png_bytes(fig, dpi=130); fig.clf()
                    story.append(Spacer(1, 6))
                    story.append(RLImage(png, width=500, height=210))

        doc.build(story)
        if self.status: self.status.config(text=f"Relazione esportata in PDF: {path}")

    def export_report_docx(self):
        txt = self.report_box.get("1.0", "end").strip()
        if not txt:
            messagebox.showinfo("Esporta DOCX", "Genera prima la relazione."); return
        try:
            from docx import Document
            from docx.shared import Inches
        except Exception:
            messagebox.showwarning("Dipendenza mancante", "Serve 'python-docx'.\npip install python-docx"); return

        path = filedialog.asksaveasfilename(defaultextension=".docx", filetypes=[("Word", "*.docx")],
                                            title="Esporta relazione in DOCX")
        if not path: return

        doc = Document()
        for block in txt.split("\n\n"):
            p = doc.add_paragraph()
            for line in block.split("\n"):
                p.add_run(line); p.add_run("\n")

        if getattr(self, "var_rep_graph", None) and self.var_rep_graph.get():
            raw_series, ids = self._build_series_for_report()
            if raw_series:
                mode = self.var_rep_graph_mode.get() if hasattr(self, "var_rep_graph_mode") else "combined"
                series, title = self._select_series_by_mode(raw_series, ids, mode)
                if series:
                    fig = make_figure_from_series(series, title=title, size_px=(1100, 460), dpi=100)
                    bio = figure_to_png_bytes(fig, dpi=130); fig.clf()
                    doc.add_paragraph()
                    doc.add_picture(bio, width=Inches(6.3))
        doc.save(path)
        if self.status: self.status.config(text=f"Relazione esportata in DOCX: {path}")

    def export_report_txt(self):
        txt = self.report_box.get("1.0", "end").strip()
        if not txt:
            messagebox.showinfo("Esporta TXT", "Genera prima la relazione."); return
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("TXT", "*.txt")],
                                            title="Esporta relazione in TXT")
        if not path: return
        with open(path, "w", encoding="utf-8") as f:
            f.write(txt + "\n")
        if self.status: self.status.config(text=f"Relazione esportata in TXT: {path}")

    # ------------- Preview -------------
    def _toggle_preview(self):
        if self.var_preview.get():
            self.rep_preview.grid(); self._update_report_preview()
        else:
            self.rep_preview.grid_remove()

    def _format_time_axis(self, ax):
        """Forza asse X a date/ora e disattiva COMPLETAMENTE i minor ticks/labels."""
        import matplotlib.dates as mdates
        import matplotlib.ticker as mticker

        ax.xaxis_date()
        # formatter esplicito => niente etichette numeriche tipo 48/49
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=7))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))

        # disattiva i minor
        ax.xaxis.set_minor_locator(mticker.NullLocator())
        ax.xaxis.set_minor_formatter(mticker.NullFormatter())
        ax.minorticks_off()
        for lbl in ax.get_xminorticklabels():
            lbl.set_visible(False)

    def _update_report_preview(self):
        plt, FigureCanvasTkAgg = ensure_matplotlib()
        if not plt or not hasattr(self, "rep_preview"):
            return

        # pulizia contenitore
        self.rep_preview.configure(height=PREVIEW_H, bg=CARD_BG)
        try:
            self.rep_preview.grid_propagate(False)
        except Exception:
            pass
        for child in list(self.rep_preview.winfo_children()):
            try:
                child.destroy()
            except Exception:
                pass

        self.rep_preview.update_idletasks()
        W = max(self.rep_preview.winfo_width(), 800)
        H = PREVIEW_H

        # figura con tema scuro e layout che evita tagli
        fig = plt.Figure(figsize=(W/100.0, H/100.0), dpi=100, constrained_layout=True)
        fig.patch.set_facecolor(CARD_BG)
        ax  = fig.add_subplot(111)

        # dati
        tipo, id_filter, df, dt = self._rep_filters()
        ids = [id_filter] if id_filter else db_fetch_ids(self.conn, (None if tipo is None else tipo))
        raw_series = db_fetch_series(self.conn, ids, df, dt) if ids else {}
        mode = self.var_rep_graph_mode.get() if hasattr(self, "var_rep_graph_mode") else "combined"
        series, title = self._select_series_by_mode(raw_series, ids, mode)

        if series:
            for bid, points in series.items():
                xs = [_dt.strptime(ts, "%Y-%m-%d %H:%M:%S") for ts, _ in points]
                ys = [float(soc) for _, soc in points]
                plot_curve_smooth(ax, xs, ys, bid)

            self._format_time_axis(ax)
            ax.set_title(title or "Andamento SoC nel tempo")
            ax.set_xlabel("Data/Ora"); ax.set_ylabel("SoC (%)")
            style_axes(ax, fig)
            fig.autofmt_xdate()
        else:
            ax.set_title("Nessun dato da mostrare")
            ax.set_facecolor(CARD_BG)

        canvas = FigureCanvasTkAgg(fig, master=self.rep_preview)
        tk_w = canvas.get_tk_widget()
        try:
            tk_w.configure(bg=CARD_BG, highlightthickness=0, borderwidth=0)
        except Exception:
            pass
        # altezza fissa, riempie solo in orizzontale
        tk_w.pack(fill="x", expand=False)
        canvas.draw()
