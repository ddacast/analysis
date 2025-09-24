import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime as _dt

from ..constants import *
from ..widgets import RoundedButton
from ..dbio import db_fetch_ids, db_fetch_series
from ..plotting import ensure_matplotlib, style_axes, plot_curve_smooth


class PlotTab(ttk.Frame):
    def __init__(self, master, db_conn, status_label):
        super().__init__(master, style="Panel.TFrame")
        self.conn = db_conn
        self.status = status_label
        self._build_ui()
        self._refresh_ids_list()
    def _refresh_ids_list(self, *_):
        """Popola la listbox degli ID in base al tipo selezionato."""
        tipo = self.var_plot_tipo.get()
        tipo = None if tipo == "ALL" else tipo
        ids = db_fetch_ids(self.conn, tipo)

        self.list_ids.delete(0, tk.END)
        for i in ids:
            self.list_ids.insert(tk.END, i)

        if ids:
            self.list_ids.select_set(0)
    # ---------------- UI ----------------
    def _build_ui(self):
        # layout principale
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # --------------- BANNER FILTRI (card) ---------------
        banner = ttk.Frame(self, style="Card.TFrame", padding=(12, 10))
        banner.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 8))

        # griglia banner
        for c in range(12):
            banner.columnconfigure(c, weight=0)
        banner.columnconfigure(8, weight=1)  # spazio elastico prima dei pulsanti

        # riga etichette
        ttk.Label(banner, text="Tipo").grid(row=0, column=0, sticky="w")
        ttk.Label(banner, text="Da (YYYY-MM-DD)").grid(row=0, column=2, sticky="w")
        ttk.Label(banner, text="A (YYYY-MM-DD)").grid(row=0, column=4, sticky="w")

        # riga campi
        self.var_plot_tipo = tk.StringVar(value="ALL")
        ttk.Combobox(
            banner, textvariable=self.var_plot_tipo,
            values=["ALL", "PB", "MB"], width=10, state="readonly"
        ).grid(row=1, column=0, sticky="w")

        RoundedButton(
            banner, text="Aggiorna lista ID",
            bg_color=MID_GREY, hover_color=MID_GREY_HOVER, fg_color=TEXT_MAIN,
            command=self._refresh_ids_list
        ).grid(row=1, column=1, sticky="w", padx=(8, 22))

        self.var_from = tk.StringVar(value="")
        ttk.Entry(banner, textvariable=self.var_from, width=18)\
            .grid(row=1, column=2, sticky="w", padx=(0, 12))

        self.var_to = tk.StringVar(value="")
        ttk.Entry(banner, textvariable=self.var_to, width=18)\
            .grid(row=1, column=4, sticky="w")

        # spazio elastico
        ttk.Frame(banner, style="Card.TFrame").grid(row=1, column=8, sticky="ew")

        # pulsanti azione (destra)
        btns = ttk.Frame(banner, style="Card.TFrame")
        btns.grid(row=0, column=9, rowspan=2, sticky="e")
        RoundedButton(btns, text="Disegna grafico", command=self.plot_graph)\
            .pack(side="left", padx=(0, 10))
        RoundedButton(
            btns, text="Esporta PNG",
            bg_color=MID_GREY, hover_color=MID_GREY_HOVER, fg_color=TEXT_MAIN,
            command=self.export_plot_png
        ).pack(side="left")

        # --------------- SELEZIONE ID (card) ---------------
        ids_card = ttk.Frame(self, style="Card.TFrame", padding=(12, 10))
        ids_card.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 8))
        ids_card.columnconfigure(0, weight=0)
        ids_card.columnconfigure(1, weight=1)

        ttk.Label(ids_card, text="Seleziona ID (Ctrl per multipli)")\
            .grid(row=0, column=0, sticky="w")

        wrap = ttk.Frame(ids_card, style="Card.TFrame")
        wrap.grid(row=1, column=0, sticky="w", pady=(6, 0))

        self.list_ids = tk.Listbox(
            wrap, height=7, width=24, selectmode="extended",
            bg=MID_GREY, fg=TEXT_MAIN, highlightbackground=BORDER, relief="flat"
        )
        vs = ttk.Scrollbar(wrap, orient="vertical", command=self.list_ids.yview)
        self.list_ids.configure(yscrollcommand=vs.set)
        self.list_ids.grid(row=0, column=0, sticky="nsw")
        vs.grid(row=0, column=1, sticky="ns")

        # --------------- CONTENITORE GRAFICO ---------------
        self.plot_holder = tk.Frame(self, bg=CARD_BG, highlightthickness=0, bd=0)
        self.plot_holder.grid(row=2, column=0, sticky="nsew", padx=10, pady=10)


    def _gather_filters(self):
        dt_from = self.var_from.get().strip() or None
        dt_to = self.var_to.get().strip() or None
        if dt_from and len(dt_from) == 10:
            dt_from += " 00:00:00"
        if dt_to and len(dt_to) == 10:
            dt_to += " 23:59:59"

        ids = [self.list_ids.get(i) for i in self.list_ids.curselection()]
        tipo = self.var_plot_tipo.get()
        tipo = None if tipo == "ALL" else tipo
        if not ids:
            ids = db_fetch_ids(self.conn, tipo)
        ids = list(dict.fromkeys(ids))  # dedup
        return ids, dt_from, dt_to

    def _format_time_axis(self, ax):
        """Forza asse X a date e disattiva completamente i minor ticks/labels."""
        import matplotlib.dates as mdates
        import matplotlib.ticker as mticker

        ax.xaxis_date()
        loc = mdates.AutoDateLocator(minticks=3, maxticks=7)
        ax.xaxis.set_major_locator(loc)
        # formato esplicito per evitare numeri tipo 48.2
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))

        ax.xaxis.set_minor_locator(mticker.NullLocator())
        ax.xaxis.set_minor_formatter(mticker.NullFormatter())
        ax.minorticks_off()
        for lbl in ax.get_xminorticklabels():
            lbl.set_visible(False)

    # --------------- Actions ---------------
    def plot_graph(self):
        plt, FigureCanvasTkAgg = ensure_matplotlib()
        if not plt:
            return

        # Pulizia area grafico
        for w in self.plot_holder.winfo_children():
            w.destroy()

        ids, dt_from, dt_to = self._gather_filters()
        if not ids:
            messagebox.showinfo("Grafici SoC", "Nessun ID disponibile per il grafico.")
            return

        series = db_fetch_series(self.conn, ids, dt_from, dt_to)
        if not series:
            messagebox.showinfo("Grafici SoC", "Nessun dato per i filtri selezionati.")
            return

        # Dimensioni coerenti con contenitore
        self.plot_holder.update_idletasks()
        w = max(self.plot_holder.winfo_width(), 1000)
        h = max(self.plot_holder.winfo_height(), 460)

        fig = plt.Figure(figsize=(w / 100.0, h / 100.0), dpi=100)
        ax = fig.add_subplot(111)

        # Disegna le serie
        for bid, points in series.items():
            xs = [_dt.strptime(ts, "%Y-%m-%d %H:%M:%S") for ts, _ in points]
            ys = [float(soc) for _, soc in points]
            plot_curve_smooth(ax, xs, ys, bid)

        # Asse X come data + no minor ticks
        self._format_time_axis(ax)

        # Stile scuro coerente
        style_axes(ax, fig)
        fig.autofmt_xdate()

        # Embed
        canvas = FigureCanvasTkAgg(fig, master=self.plot_holder)
        tk_widget = canvas.get_tk_widget()
        try:
            tk_widget.configure(bg=CARD_BG, highlightthickness=0, borderwidth=0)
        except Exception:
            pass
        tk_widget.pack(expand=True)  # no fill => resta centrato
        canvas.draw()

        if self.status:
            self.status.config(text=f"Grafico aggiornato ({len(series)} serie)")

    def export_plot_png(self):
        plt, _ = ensure_matplotlib()
        if not plt:
            return

        ids, dt_from, dt_to = self._gather_filters()
        if not ids:
            messagebox.showinfo("Esporta PNG", "Nessun ID disponibile per il grafico.")
            return

        series = db_fetch_series(self.conn, ids, dt_from, dt_to)
        if not series:
            messagebox.showinfo("Esporta PNG", "Nessun dato per i filtri selezionati.")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG", "*.png")],
            title="Esporta grafico PNG",
        )
        if not path:
            return

        # Dimensioni di export proporzionate
        self.plot_holder.update_idletasks()
        w = max(self.plot_holder.winfo_width(), 1200)
        h = max(self.plot_holder.winfo_height(), 520)

        fig = plt.figure(figsize=(w / 100.0, h / 100.0), dpi=100)
        ax = fig.add_subplot(111)

        # Disegna le serie
        for bid, points in series.items():
            xs = [_dt.strptime(ts, "%Y-%m-%d %H:%M:%S") for ts, _ in points]
            ys = [float(soc) for _, soc in points]
            plot_curve_smooth(ax, xs, ys, bid)

        # Asse X come data + no minor ticks
        self._format_time_axis(ax)

        ax.set_xlabel("Data/Ora")
        ax.set_ylabel("SoC (%)")
        ax.set_title("Andamento SoC nel tempo")
        style_axes(ax, fig)

        fig.tight_layout()
        fig.savefig(path, dpi=100)
        plt.close(fig)

        if self.status:
            self.status.config(text=f"Grafico esportato: {path}")
