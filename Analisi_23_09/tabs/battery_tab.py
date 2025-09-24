# tabs/battery_tab.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime as _dt
from tkinter import simpledialog
from .. import settings_store as st

from ..constants import *
from ..widgets import RoundedButton
from ..dbio import db_fetch_ids, db_fetch_series
from ..plotting import ensure_matplotlib, plot_curve_smooth, style_axes

META_DDL = """
CREATE TABLE IF NOT EXISTS battery_cards(
    id            TEXT PRIMARY KEY,
    tipo          TEXT NOT NULL,
    brand         TEXT, model TEXT, serial TEXT,
    capacity_ah   REAL, v_nominal REAL, n_cells INTEGER,
    install_date  TEXT, location TEXT, notes TEXT,
    soc_low       REAL, soc_high REAL
);
"""
LOG_DDL = """
CREATE TABLE IF NOT EXISTS battery_logs(
    id    TEXT NOT NULL,
    ts    TEXT NOT NULL,      -- 'YYYY-MM-DD HH:MM:SS'
    tipo  TEXT NOT NULL,
    descr TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_battery_logs_id_ts ON battery_logs(id, ts);
"""
def _ensure_meta_table(conn):
    try:
        conn.execute(META_DDL)
        conn.executescript(LOG_DDL)
        conn.commit()
    except Exception:
        pass


class BatteryTab(ttk.Frame):
    def __init__(self, master, db_conn, status_label=None):
        super().__init__(master, style="Panel.TFrame")
        self.conn = db_conn
        self.status = status_label
        _ensure_meta_table(self.conn)
        self._build_ui()
        self._load_ids_into_combo()
        self.conn.commit()

    # ------------------------------- UI ---------------------------------
    def _build_ui(self):
        

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # Toolbar
        bar = ttk.Frame(self, style="Panel.TFrame")
        bar.grid(row=0, column=0, sticky="ew", padx=8, pady=(10, 6))
        for i in range(10): bar.columnconfigure(i, weight=(1 if i==9 else 0))

        ttk.Label(bar, text="Tipo").grid(row=0, column=0, sticky="w")
        self.var_tipo = tk.StringVar(value="PB")
        try:
            self.var_tipo.set(st.get(self.conn, "default_tipo", "PB"))
        except Exception:
            pass

        self.cb_tipo = ttk.Combobox(bar, textvariable=self.var_tipo,
                                    values=["PB","MB"], width=4, state="readonly")
        self.cb_tipo.grid(row=1, column=0, sticky="w", padx=(0,12))
        self.cb_tipo.bind("<<ComboboxSelected>>", lambda e: self._load_ids_into_combo())

        ttk.Label(bar, text="ID").grid(row=0, column=1, sticky="w")
        self.var_id = tk.StringVar(value="")
        self.cb_id = ttk.Combobox(bar, textvariable=self.var_id, values=[],
                                  width=16, state="readonly")
        self.cb_id.grid(row=1, column=1, sticky="w", padx=(0,12))
        self.cb_id.bind("<<ComboboxSelected>>", lambda e: self._load_card())

        RoundedButton(bar, text="Nuova", command=self._new_battery)\
            .grid(row=1, column=2, sticky="w", padx=(0,12))

        RoundedButton(bar, text="Salva", command=self._save_card)\
            .grid(row=1, column=3, sticky="w", padx=(0,8))
        RoundedButton(bar, text="Elimina", bg_color="#8B0000", hover_color="#a30d0d",
                      fg_color="white", command=self._delete_card)\
            .grid(row=1, column=4, sticky="w", padx=(0,8))
        RoundedButton(bar, text="Esporta scheda (PDF)", bg_color=MID_GREY,
                      hover_color=MID_GREY_HOVER, fg_color=TEXT_MAIN,
                      command=self._export_pdf)\
            .grid(row=1, column=5, sticky="w")

        # Body a 2 colonne
        body = ttk.Frame(self, style="Panel.TFrame")
        body.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)

        # -------- LEFT: anagrafica (campi più corti) --------
        left = ttk.Frame(body, style="Card.TFrame", padding=10)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,6))
        for r in range(12): left.rowconfigure(r, weight=0)
        left.columnconfigure(1, weight=0)

        ENTRY_W = 46  # <- larghezza fissa dei campi (meno lunghi)

        def _row(r, label, varname):
            ttk.Label(left, text=label).grid(row=r, column=0, sticky="w", pady=3)
            sv = tk.StringVar()
            e  = ttk.Entry(left, textvariable=sv, width=ENTRY_W)
            
            if varname == "v_brand":
                self.entry_brand = e

            e.grid(row=r, column=1, sticky="w", pady=3)     # <-- niente 'ew' => non si allarga
            setattr(self, varname, sv)

        ttk.Label(left, text="Anagrafica", style="Header.TLabel")\
            .grid(row=0, column=0, columnspan=2, sticky="w", pady=(0,6))

        _row(1, "Marca",               "v_brand")
        _row(2, "Modello",             "v_model")
        _row(3, "Seriale",             "v_serial")
        _row(4, "Capacità (Ah)",       "v_capacity")
        _row(5, "Tensione nominale (V)","v_vnom")
        _row(6, "N. celle",            "v_cells")
        _row(7, "Data installazione (YYYY-MM-DD)", "v_install")
        _row(8, "Ubicazione/Veicolo",  "v_location")

        ttk.Label(left, text="Note").grid(row=9, column=0, sticky="nw", pady=(6,0))
        self.txt_notes = tk.Text(left, height=6, width=ENTRY_W,  # <- larghezza coerente
                                 bg=CARD_BG, fg=TEXT_MAIN,
                                 insertbackground=TEXT_MAIN, relief="flat")
        self.txt_notes.grid(row=9, column=1, sticky="w", pady=(6,0))

        # -------- RIGHT: soglie + grafico --------
        right = ttk.Frame(body, style="Card.TFrame", padding=10)
        right.grid(row=0, column=1, sticky="nsew", padx=(6,0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)

        ttk.Label(right, text="Soglie/Allarmi", style="Header.TLabel")\
            .grid(row=0, column=0, sticky="w")

        thbox = ttk.Frame(right, style="Panel.TFrame")
        thbox.grid(row=1, column=0, sticky="w", pady=(6,6))
        ttk.Label(thbox, text="SoC basso %").grid(row=0, column=0, sticky="w")
        ttk.Label(thbox, text="SoC alto %").grid(row=0, column=2, sticky="w", padx=(12,0))
        self.v_soc_low  = tk.StringVar(value="20")
        self.v_soc_high = tk.StringVar(value="95")
        ttk.Entry(thbox, textvariable=self.v_soc_low,  width=6).grid(row=1, column=0, sticky="w")
        ttk.Label(thbox, text=" ").grid(row=1, column=1, padx=8)
        ttk.Entry(thbox, textvariable=self.v_soc_high, width=6).grid(row=1, column=2, sticky="w")
        self.apply_global_defaults()
        self.stats = ttk.Label(right, text="", style="SubHeader.TLabel",
                               anchor="w", justify="left")
        self.stats.grid(row=2, column=0, sticky="ew", pady=(6,4))

        self.plot_holder = tk.Frame(right, bg=CARD_BG, highlightthickness=0, bd=0, height=240)
        self.plot_holder.grid(row=3, column=0, sticky="nsew")
        self.plot_holder.grid_propagate(False)

                # -------- Diario manutenzioni (persistente) --------
        logbox = ttk.Frame(self, style="Panel.TFrame")
        logbox.grid(row=2, column=0, sticky="nsew", padx=8, pady=(6,8))
        logbox.rowconfigure(1, weight=1); logbox.columnconfigure(0, weight=1)
        ttk.Label(logbox, text="Diario manutenzioni", style="Header.TLabel")\
            .grid(row=0, column=0, sticky="w")

        # colonna nascosta 'rid' per cancellare/modificare dal DB
        cols = ("rid","ts","tipo","descr")
        self.tree = ttk.Treeview(logbox, columns=cols, show="headings", height=7)
        self.tree.heading("ts",   text="Data/Ora")
        self.tree.heading("tipo", text="Tipo")
        self.tree.heading("descr",text="Descrizione")
        # 'rid' nascosta
        self.tree.column("rid", width=0, stretch=False, anchor="w")
        self.tree.column("ts",   width=200, anchor="center")
        self.tree.column("tipo", width=140, anchor="center")
        self.tree.column("descr", anchor="w")
        self.tree.grid(row=1, column=0, sticky="nsew")
        ttk.Scrollbar(logbox, orient="vertical", command=self.tree.yview)\
            .grid(row=1, column=1, sticky="ns")

        btns = ttk.Frame(logbox, style="Panel.TFrame")
        btns.grid(row=2, column=0, sticky="w", pady=(6,0))
        RoundedButton(btns, text="Aggiungi nota…", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                      fg_color=TEXT_MAIN, command=self._add_log_dialog).pack(side="left", padx=(0,8))
        
        RoundedButton(btns, text="Elimina selezione", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                      fg_color=TEXT_MAIN, command=self._del_log).pack(side="left")

        # doppio click per modifica
        self.tree.bind("<Double-1>", lambda e: self._edit_selected_log())
        self.apply_global_defaults()

    # --------------------------- data helpers ---------------------------
    # aggiungi dentro la classe BatteryTab (sopra ai metodi che lo usano)
    from .. import settings_store as st  # assicurati che l'import ci sia in alto

    from .. import settings_store as st  # in cima al file

    def apply_global_defaults(self):
        """Applica i default globali ai campi vuoti."""
        try:
            tipo = (self.var_tipo.get() or "PB").upper()

            if not self.v_brand.get().strip():
                self.v_brand.set(st.get("default_brand", ""))
            if not self.v_model.get().strip():
                self.v_model.set(st.get("default_model", ""))
            if not self.v_location.get().strip():
                self.v_location.set(st.get("default_location", ""))

            if not self.v_soc_low.get().strip():
                self.v_soc_low.set(str(st.get("default_soc_low", 20)))
            if not self.v_soc_high.get().strip():
                self.v_soc_high.set(str(st.get("default_soc_high", 95)))

            if tipo == "PB":
                dc = st.get("default_cells_pb", 12)
                vn = st.get("default_vnom_pb", 24.0)
            else:
                dc = st.get("default_cells_mb", 6)
                vn = st.get("default_vnom_mb", 12.0)

            if not self.v_cells.get().strip() and dc is not None:
                self.v_cells.set(str(dc))
            if not self.v_vnom.get().strip() and vn is not None:
                self.v_vnom.set(str(vn))
        except Exception:
            pass

    def _new_card(self):
        ...
        self.v_soc_low.set("")
        self.v_soc_high.set("")
        self.apply_global_defaults()
        ...

    def _notify(self, msg: str, popup: bool = True):
        """Aggiorna la status-bar e (opz.) mostra un popup informativo."""
        try:
            if self.status:
                self.status.config(text=msg)
            if popup:
                # mostralo in idle per non bloccare ridisegno UI
                self.after_idle(lambda: messagebox.showinfo("Scheda batteria", msg, parent=self))
        except Exception:
            pass

    def _load_ids_into_combo(self):
        cur = self.conn.execute(
            "SELECT id FROM battery_cards WHERE tipo=? ORDER BY id",
            (self.var_tipo.get(),)
        )
        ids = [r[0] for r in cur.fetchall()]
        self.cb_id["values"] = ids
        if ids:
            self.var_id.set(ids[0]); self._load_card()
        else:
            self.var_id.set(""); self._new_card(); self._refresh_plot()

    def _load_card(self):
        if not self.var_id.get(): return
        try:
            cur = self.conn.execute("SELECT * FROM battery_cards WHERE id=?", (self.var_id.get(),))
            row = cur.fetchone()
        except Exception:
            row = None
        if row:
            (_, tipo, brand, model, serial, cap, vnom, nc, inst, loc, notes, slo, shi) = row
            self.var_tipo.set(tipo or "PB")
            self.v_brand.set(brand or ""); self.v_model.set(model or ""); self.v_serial.set(serial or "")
            self.v_capacity.set("" if cap  is None else str(cap))
            self.v_vnom.set(""     if vnom is None else str(vnom))
            self.v_cells.set(""    if nc   is None else str(nc))
            self.v_install.set(inst or ""); self.v_location.set(loc or "")
            self.v_soc_low.set(""  if slo  is None else str(slo))
            self.v_soc_high.set("" if shi  is None else str(shi))
            self.txt_notes.delete("1.0","end"); self.txt_notes.insert("1.0", notes or "")
        self._refresh_plot()
        self._load_logs()
    def _new_card(self):
        self.tree.delete(*self.tree.get_children())
        for sv in ( "v_brand","v_model","v_serial","v_capacity","v_vnom","v_cells","v_install","v_location"):
            getattr(self, sv).set("")
        self.v_soc_low.set("20"); self.v_soc_high.set("95")
        self.txt_notes.delete("1.0","end")
        self.stats.config(text="")

    def _save_card(self):
        bid = self.var_id.get().strip()
        if not bid:
            messagebox.showinfo("Scheda batteria","Seleziona o inserisci un ID."); return
        try:
            vals = (
                bid, self.var_tipo.get().strip() or "PB",
                self.v_brand.get().strip() or None,
                self.v_model.get().strip() or None,
                self.v_serial.get().strip() or None,
                float(self.v_capacity.get().replace(",",".")) if self.v_capacity.get().strip() else None,
                float(self.v_vnom.get().replace(",","."))     if self.v_vnom.get().strip() else None,
                int(self.v_cells.get()) if self.v_cells.get().strip() else None,
                self.v_install.get().strip() or None,
                self.v_location.get().strip() or None,
                self.txt_notes.get("1.0","end").strip() or None,
                float(self.v_soc_low.get().replace(",","."))  if self.v_soc_low.get().strip() else None,
                float(self.v_soc_high.get().replace(",",".")) if self.v_soc_high.get().strip() else None,
            )
            self.conn.execute(
                """INSERT INTO battery_cards(id,tipo,brand,model,serial,capacity_ah,v_nominal,n_cells,
                                             install_date,location,notes,soc_low,soc_high)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET
                     tipo=excluded.tipo, brand=excluded.brand, model=excluded.model, serial=excluded.serial,
                     capacity_ah=excluded.capacity_ah, v_nominal=excluded.v_nominal, n_cells=excluded.n_cells,
                     install_date=excluded.install_date, location=excluded.location,
                     notes=excluded.notes, soc_low=excluded.soc_low, soc_high=excluded.soc_high"""
            , vals)
            self.conn.commit()
            if self.status: self.status.config(text=f"Scheda '{bid}' salvata")
        except Exception as e:
            messagebox.showerror("Errore salvataggio", str(e))
        self._refresh_plot()

    def _delete_card(self):
        bid = self.var_id.get().strip()
        if not bid: return
        if not messagebox.askyesno("Conferma", f"Eliminare la scheda '{bid}'?"): return
        try:
            self.conn.execute("DELETE FROM battery_cards WHERE id=?", (bid,)); self.conn.commit()
        except Exception as e:
            messagebox.showerror("Errore", str(e))
        self._load_ids_into_combo()

    def _add_log(self):
        ts = st.now_string()

        self.tree.insert("", "end", values=(ts, "Manutenzione", "Nota rapida…"))
    def _del_log(self):
        for iid in self.tree.selection(): self.tree.delete(iid)

        # ---------- Diario: helper & CRUD ----------
    def _gather_params_text(self):
        notes = (self.txt_notes.get("1.0","end").strip() or "—")
        parts = [
            f"Marca: {self.v_brand.get() or '—'}",
            f"Modello: {self.v_model.get() or '—'}",
            f"Seriale: {self.v_serial.get() or '—'}",
            f"Capacità(Ah): {self.v_capacity.get() or '—'}",
            f"V nominale(V): {self.v_vnom.get() or '—'}",
            f"N celle: {self.v_cells.get() or '—'}",
            f"Installazione: {self.v_install.get() or '—'}",
            f"Ubicazione/Veicolo: {self.v_location.get() or '—'}",
            f"SoC basso(%): {self.v_soc_low.get() or '—'}",
            f"SoC alto(%): {self.v_soc_high.get() or '—'}",
            f"Note: {notes}",
        ]
        # riga multi-line ordinata
        return "\n".join(parts)

    def _load_logs(self):
        self.tree.delete(*self.tree.get_children())
        rows = self.conn.execute(
        "SELECT rowid, ts, tipo, descr FROM battery_logs WHERE id=? ORDER BY ts DESC",
        (self.var_id.get().strip(),)
        ).fetchall()
        for rid, ts, tipo, descr in rows:
            self.tree.insert("", "end", iid=str(rid), values=(rid, ts, tipo, descr))

    def _add_log_dialog(self):
        dlg = tk.Toplevel(self); dlg.title("Aggiungi nota"); dlg.configure(bg=PANEL_BG)
        ttk.Label(dlg, text="Data/Ora (YYYY-MM-DD HH:MM:SS)").grid(row=0, column=0, sticky="w", padx=8, pady=(8,4))
        v_ts = tk.StringVar(value=st.now_string())
        ttk.Entry(dlg, textvariable=v_ts, width=24).grid(row=0, column=1, sticky="w", padx=8, pady=(8,4))

        ttk.Label(dlg, text="Tipo").grid(row=1, column=0, sticky="w", padx=8, pady=4)
        v_tipo = tk.StringVar(value="Manutenzione")
        ttk.Combobox(dlg, textvariable=v_tipo, values=[
            "Manutenzione","Ispezione","Anomalia","Sostituzione","Nota"
        ], state="readonly", width=18).grid(row=1, column=1, sticky="w", padx=8, pady=4)

        ttk.Label(dlg, text="Descrizione").grid(row=2, column=0, sticky="nw", padx=8, pady=4)
        txt = tk.Text(dlg, width=60, height=8, bg=CARD_BG, fg=TEXT_MAIN,
                    insertbackground=TEXT_MAIN, relief="flat")
        txt.grid(row=2, column=1, sticky="w", padx=8, pady=4)

        btns = ttk.Frame(dlg, style="Panel.TFrame")
        btns.grid(row=3, column=0, columnspan=2, sticky="e", padx=8, pady=8)
        RoundedButton(btns, text="Annulla", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                    fg_color=TEXT_MAIN, command=dlg.destroy).pack(side="left", padx=6)

        def _ok():
            try:
                ts = st.parse_input_datetime(v_ts.get().strip())
            except Exception as e:
                messagebox.showerror("Errore", str(e)); return
            tipo = v_tipo.get().strip() or "Nota"
            descr = txt.get("1.0","end").strip() or "(vuoto)"
            rid = self._insert_log(ts, tipo, descr)
            if rid:
                self.tree.insert("", 0, iid=str(rid), values=(rid, ts, tipo, descr))
                if self.status: self.status.config(text="Nota aggiunta")
            dlg.destroy()

        RoundedButton(btns, text="Salva", command=_ok).pack(side="left", padx=6)
        dlg.grab_set(); dlg.focus_force()

    
    def _insert_log(self, ts, tipo, descr):
        bid = self.var_id.get().strip()
        if not bid: 
            messagebox.showinfo("Diario", "Imposta un ID batteria prima di registrare."); 
            return None
        try:
            self.conn.execute("INSERT INTO battery_logs(id, ts, tipo, descr) VALUES(?,?,?,?)",
                              (bid, ts, tipo, descr))
            self.conn.commit()
            rid = self.conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            return rid
        except Exception as e:
            messagebox.showerror("Errore", str(e))
            return None

    def _edit_selected_log(self):
        sel = self.tree.selection()
        if not sel: return
        rid = int(sel[0])
        r = self.conn.execute("SELECT ts,tipo,descr FROM battery_logs WHERE rowid=?", (rid,)).fetchone()
        if not r: return
        ts0, tipo0, descr0 = r

        dlg = tk.Toplevel(self); dlg.title("Modifica riga"); dlg.configure(bg=PANEL_BG)
        ttk.Label(dlg, text="Data/Ora (YYYY-MM-DD HH:MM:SS)").grid(row=0, column=0, sticky="w", padx=8, pady=(8,4))
        v_ts = tk.StringVar(value=ts0)
        ttk.Entry(dlg, textvariable=v_ts, width=24).grid(row=0, column=1, sticky="w", padx=8, pady=(8,4))

        ttk.Label(dlg, text="Tipo").grid(row=1, column=0, sticky="w", padx=8, pady=4)
        v_tipo = tk.StringVar(value=tipo0)
        ttk.Combobox(dlg, textvariable=v_tipo, values=[
            "Manutenzione","Ispezione","Anomalia","Sostituzione","Nota","Parametri"
        ], state="readonly", width=18).grid(row=1, column=1, sticky="w", padx=8, pady=4)

        ttk.Label(dlg, text="Descrizione").grid(row=2, column=0, sticky="nw", padx=8, pady=4)
        txt = tk.Text(dlg, width=60, height=8, bg=CARD_BG, fg=TEXT_MAIN,
                    insertbackground=TEXT_MAIN, relief="flat")
        txt.insert("1.0", descr0 or "")
        txt.grid(row=2, column=1, sticky="w", padx=8, pady=4)

        btns = ttk.Frame(dlg, style="Panel.TFrame")
        btns.grid(row=3, column=0, columnspan=2, sticky="e", padx=8, pady=8)
        RoundedButton(btns, text="Annulla", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                    fg_color=TEXT_MAIN, command=dlg.destroy).pack(side="left", padx=6)

        def _ok():
            try:
                ts = st.parse_input_datetime(v_ts.get().strip())
            except Exception as e:
                messagebox.showerror("Errore", str(e)); return
            tipo = v_tipo.get().strip() or "Nota"
            descr = txt.get("1.0","end").strip() or "(vuoto)"
            self.conn.execute("UPDATE battery_logs SET ts=?, tipo=?, descr=? WHERE rowid=?",
                            (ts, tipo, descr, rid))
            self.conn.commit()
            self.tree.item(str(rid), values=(rid, ts, tipo, descr))
            dlg.destroy()

        RoundedButton(btns, text="Salva", command=_ok).pack(side="left", padx=6)
        dlg.grab_set(); dlg.focus_force()

    def _del_log(self):
        sel = self.tree.selection()
        if not sel: return
        if not messagebox.askyesno("Conferma", f"Eliminare {len(sel)} riga/e selezionata/e?"):
            return
        rids = [int(i) for i in sel]
        q = "DELETE FROM battery_logs WHERE rowid IN ({})".format(",".join("?"*len(rids)))
        self.conn.execute(q, rids); self.conn.commit()
        for i in sel: 
            try: self.tree.delete(i)
            except: pass

    # --------------------------- grafico & export ------------------------
    def _setup_date_xaxis(self, ax):
        """Configura asse X come date, eliminando *qualsiasi* minor tick/label."""
        import matplotlib.dates as mdates
        import matplotlib.ticker as mticker
        ax.xaxis_date()
        loc = mdates.AutoDateLocator(minticks=3, maxticks=6)
        ax.xaxis.set_major_locator(loc)
        ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
        # stop minor ticks & labels (evita '48, 48.5…')
        ax.xaxis.set_minor_locator(mticker.NullLocator())
        ax.xaxis.set_minor_formatter(mticker.NullFormatter())
        ax.minorticks_off()
        # niente griglia minor (style_axes abilita 'both')
        try:
            ax.grid(False, which="minor")
        except Exception:
            pass

    def _refresh_plot(self):
        plt, FigureCanvasTkAgg = ensure_matplotlib()
        if not plt: return
        for w in self.plot_holder.winfo_children():
            try: w.destroy()
            except: pass

        bid = self.var_id.get().strip()
        series = db_fetch_series(self.conn, [bid], None, None) if bid else {}
        self.plot_holder.update_idletasks()
        W = max(self.plot_holder.winfo_width(), 520)
        H = max(self.plot_holder.winfo_height(), 240)

        fig = plt.Figure(figsize=(W/100.0, H/100.0), dpi=100, constrained_layout=True)
        fig.patch.set_facecolor(CARD_BG)
        ax  = fig.add_subplot(111)

        if series.get(bid):
            xs = [_dt.strptime(ts, "%Y-%m-%d %H:%M:%S") for ts,_ in series[bid]]
            ys = [float(soc) for _, soc in series[bid]]
            plot_curve_smooth(ax, xs, ys, bid)
            self._setup_date_xaxis(ax)
            style_axes(ax, fig)
            fig.autofmt_xdate()

            last = ys[-1]; avg = sum(ys)/len(ys); mn = min(ys); mx = max(ys)
            lt20 = sum(1 for v in ys if v < 20.0)
            gt95 = sum(1 for v in ys if v > 95.0)
            self.stats.config(
                text=f"Ultimo: {last:.1f}%   •   Medio: {avg:.1f}%   •   Min: {mn:.1f}%   •   Max: {mx:.1f}%   "
                     f"•   <20%: {lt20}   •   >95%: {gt95}"
            )
        else:
            ax.set_title("Nessun dato disponibile")
            ax.set_facecolor(CARD_BG)
            fig.patch.set_facecolor(CARD_BG)
            self.stats.config(text="")

        canvas = FigureCanvasTkAgg(fig, master=self.plot_holder)
        tk_w = canvas.get_tk_widget()
        try: tk_w.configure(bg=CARD_BG, highlightthickness=0, borderwidth=0)
        except Exception: pass
        tk_w.pack(fill="both", expand=True)
        canvas.draw()

    def _export_pdf(self):
        txt_id = self.var_id.get().strip() or "(senza ID)"
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
            from reportlab.lib.styles import getSampleStyleSheet
        except Exception:
            messagebox.showwarning("Dipendenza mancante", "Serve 'reportlab'.\npip install reportlab"); return

        path = filedialog.asksaveasfilename(
            defaultextension=".pdf", filetypes=[("PDF","*.pdf")],
            title="Esporta scheda batteria in PDF",
            initialfile=f"scheda_{txt_id}.pdf"
        )
        if not path: return

        # genera chart PNG “headless”
        plt, _ = ensure_matplotlib()
        from io import BytesIO
        png = BytesIO()
        series = db_fetch_series(self.conn, [txt_id], None, None)
        fig = plt.Figure(figsize=(7.4, 3.0), dpi=110)
        ax  = fig.add_subplot(111)
        if series.get(txt_id):
            xs = [_dt.strptime(ts, "%Y-%m-%d %H:%M:%S") for ts,_ in series[txt_id]]
            ys = [float(soc) for _, soc in series[txt_id]]
            plot_curve_smooth(ax, xs, ys, txt_id)
            self._setup_date_xaxis(ax)
            style_axes(ax, fig)
        fig.tight_layout(); fig.savefig(png, format="png", dpi=110); png.seek(0)

        styles = getSampleStyleSheet()
        doc = SimpleDocTemplate(path, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        story = []
        def line(lbl, val): story.append(Paragraph(f"<b>{lbl}:</b> {val}", styles["Normal"]))

        story.append(Paragraph(f"<b>Scheda batteria</b> — ID: {txt_id} ({self.var_tipo.get()})", styles["Title"]))
        story.append(Spacer(1, 10))
        line("Marca", self.v_brand.get() or "—")
        line("Modello", self.v_model.get() or "—")
        line("Seriale", self.v_serial.get() or "—")
        line("Capacità (Ah)", self.v_capacity.get() or "—")
        line("Tensione nominale (V)", self.v_vnom.get() or "—")
        line("N. celle", self.v_cells.get() or "—")
        line("Installazione", self.v_install.get() or "—")
        line("Ubicazione/Veicolo", self.v_location.get() or "—")
        line("Soglie SoC", f"basso {self.v_soc_low.get() or '—'}% / alto {self.v_soc_high.get() or '—'}%")
        notes = self.txt_notes.get("1.0","end").strip()
        if notes:
            story.append(Spacer(1, 6))
            story.append(Paragraph("<b>Note</b>", styles["Heading3"]))
            story.append(Paragraph(notes.replace("\n","<br/>"), styles["Normal"]))
        story.append(Spacer(1, 8)); story.append(RLImage(png, width=480, height=200))
        doc.build(story)
        if self.status: self.status.config(text=f"PDF generato: {path}")
    def _next_id_for_tipo(self, tipo: str) -> str:
        prefix = "PB" if tipo == "PB" else "MB"
        cur = self.conn.execute("SELECT id FROM battery_cards WHERE tipo=?", (tipo,))
        ids = {r[0] for r in cur.fetchall()}

        try:
            cur2 = self.conn.execute("SELECT DISTINCT id FROM misure WHERE tipo=?", (tipo,))
            ids |= {r[0] for r in cur2.fetchall()}
        except Exception:
            pass

        max_n = 0
        for s in ids:
            if s and s.upper().startswith(prefix):
                tail = s.upper()[len(prefix):]
                try:
                    n = int(tail)
                    if n > max_n: max_n = n
                except Exception:
                    continue
        return f"{prefix}{max_n+1:02d}"


    def _clear_form(self):
        # svuota i campi anagrafica
        for name in ("v_brand","v_model","v_serial","v_capacity","v_vnom","v_cells","v_install","v_location"):
            getattr(self, name).set("")
        # soglie e note
        self.v_soc_low.set("20")
        self.v_soc_high.set("95")
        self.txt_notes.delete("1.0","end")
        # pulisci eventuali statistiche
        self.stats.config(text="")

    def _refresh_id_combo(self, keep: str | None = None):
        """Ricarica la tendina ID dal DB."""
        tipo = self.var_tipo.get()
        cur = self.conn.execute("SELECT id FROM battery_cards WHERE tipo=? ORDER BY id", (tipo,))

        ids = [r[0] for r in cur.fetchall()]
        self.cb_id["values"] = ids  # adatta: self.cb_id deve essere la tua Combobox ID
        if keep and keep in ids:
            self.var_id.set(keep)
        elif ids:
            self.var_id.set(ids[0])
        else:
            self.var_id.set("")


    def _new_battery(self):
        """
        Crea una nuova batteria:
        - propone un ID (es. PB07) che puoi confermare/editare
        - inserisce un record iniziale in battery_cards
        - aggiorna UI e seleziona la nuova batteria
        """
        tipo = self.var_tipo.get().strip().upper()
        if tipo not in ("PB", "MB"):
            messagebox.showerror("Nuova batteria", "Seleziona il tipo (PB/MB).")
            return

        suggested = self._next_id_for_tipo(tipo)
        new_id = simpledialog.askstring(
            "Nuova batteria",
            f"Inserisci ID (prefisso {tipo}):",
            initialvalue=suggested,
            parent=self
        )
        if not new_id:
            return
        new_id = new_id.strip().upper()
        if not new_id.startswith(("PB", "MB")):
            new_id = f"{tipo}{new_id}"
        if not new_id.startswith(tipo):
            messagebox.showerror("Nuova batteria", f"L'ID deve iniziare con {tipo}.")
            return

        # esiste già?
        cur = self.conn.execute("SELECT 1 FROM battery_cards WHERE id=?", (new_id,))
        if cur.fetchone():
            messagebox.showerror("Nuova batteria", f"L'ID '{new_id}' esiste già.")
            return

        # soglie correnti (se presenti)
        try:
            low = float(str(self.v_soc_low.get()).replace(",", ".")) if self.v_soc_low.get() else 20.0
        except Exception:
            low = 20.0
        try:
            high = float(str(self.v_soc_high.get()).replace(",", ".")) if self.v_soc_high.get() else 95.0
        except Exception:
            high = 95.0

        # inserisci record iniziale in battery_cards
        self.conn.execute(
            "INSERT INTO battery_cards(id, tipo, brand, model, serial, capacity_ah, v_nominal, n_cells, "
            "install_date, location, notes, soc_low, soc_high) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (new_id, tipo, "", "", "", None, None, None, "", "", "", low, high)
        )

        self.conn.commit()

        # aggiorna UI
        self._refresh_id_combo(keep=new_id)
        self._clear_form()
        self.var_id.set(new_id)
        try:
            self.entry_brand.focus_set()
        except Exception:
            pass
        if self.status:
            self.status.config(text=f"Creata nuova batteria: {new_id}")
    def _save_card(self):
        bid = self.var_id.get().strip()
        if not bid:
            messagebox.showinfo("Scheda batteria","Seleziona o inserisci un ID.")
            return
        try:
            # esiste già?
            exists = self.conn.execute(
                "SELECT 1 FROM battery_cards WHERE id=?", (bid,)
            ).fetchone() is not None

            vals = (
                bid, self.var_tipo.get().strip() or "PB",
                self.v_brand.get().strip() or None,
                self.v_model.get().strip() or None,
                self.v_serial.get().strip() or None,
                float(self.v_capacity.get().replace(",",".")) if self.v_capacity.get().strip() else None,
                float(self.v_vnom.get().replace(",","."))     if self.v_vnom.get().strip() else None,
                int(self.v_cells.get()) if self.v_cells.get().strip() else None,
                self.v_install.get().strip() or None,
                self.v_location.get().strip() or None,
                self.txt_notes.get("1.0","end").strip() or None,
                float(self.v_soc_low.get().replace(",","."))  if self.v_soc_low.get().strip() else None,
                float(self.v_soc_high.get().replace(",",".")) if self.v_soc_high.get().strip() else None,
            )
            self.conn.execute(
                """INSERT INTO battery_cards(id,tipo,brand,model,serial,capacity_ah,v_nominal,n_cells,
                                            install_date,location,notes,soc_low,soc_high)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    tipo=excluded.tipo, brand=excluded.brand, model=excluded.model, serial=excluded.serial,
                    capacity_ah=excluded.capacity_ah, v_nominal=excluded.v_nominal, n_cells=excluded.n_cells,
                    install_date=excluded.install_date, location=excluded.location,
                    notes=excluded.notes, soc_low=excluded.soc_low, soc_high=excluded.soc_high"""
            , vals)
            self.conn.commit()

            # messaggio chiaro
            if exists:
                self._notify(f"Scheda '{bid}' aggiornata con successo.")
            else:
                self._notify(f"Nuova scheda '{bid}' creata con successo.")
        except Exception as e:
            messagebox.showerror("Errore salvataggio", str(e))
        self._refresh_plot()
