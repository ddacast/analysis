import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from ..constants import *
from ..widgets import RoundedButton
from ..dbio import (
    db_fetch_ids, db_fetch_rows, db_update_row, db_delete_rows,
    db_insert_many, db_rename_id, db_delete_id
)

class DbTab(ttk.Frame):
    def __init__(self, master, db_conn, status_label):
        super().__init__(master, style="Panel.TFrame")
        self.conn = db_conn
        self.status = status_label
        self._build_ui()
        self._refresh_db_ids()
        self.refresh_db_table()

    # ---------- UI ----------
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        controls = ttk.Frame(self, style="Panel.TFrame")
        controls.grid(row=0, column=0, sticky="ew", padx=4, pady=(10, 6))
        controls.columnconfigure(0, weight=1)

        # FILTRI
        filters = ttk.Frame(controls, style="Panel.TFrame")
        filters.grid(row=0, column=0, sticky="ew")
        for i in range(7): filters.columnconfigure(i, weight=0)
        filters.columnconfigure(6, weight=1)

        ttk.Label(filters, text="Tipo").grid(row=0, column=0, sticky="w")
        self.var_db_tipo = tk.StringVar(value="ALL")
        self.cb_db_tipo  = ttk.Combobox(filters, textvariable=self.var_db_tipo,
                                        values=["ALL","PB","MB"], width=6, state="readonly")
        self.cb_db_tipo.grid(row=1, column=0, sticky="w", padx=(0,12))
        self.cb_db_tipo.bind("<<ComboboxSelected>>", lambda e: self._refresh_db_ids())

        ttk.Label(filters, text="ID").grid(row=0, column=1, sticky="w")
        self.var_db_id = tk.StringVar(value="(tutti)")
        self.cb_db_id  = ttk.Combobox(filters, textvariable=self.var_db_id,
                                      values=["(tutti)"], width=16, state="readonly")
        self.cb_db_id.grid(row=1, column=1, sticky="w", padx=(0,12))

        ttk.Label(filters, text="Da (YYYY-MM-DD)").grid(row=0, column=2, sticky="w")
        self.var_db_from = tk.StringVar(value="")
        e_from = ttk.Entry(filters, textvariable=self.var_db_from, width=14)
        e_from.grid(row=1, column=2, sticky="w", padx=(0,12))
        e_from.bind("<Return>", lambda e: self.refresh_db_table())

        ttk.Label(filters, text="A (YYYY-MM-DD)").grid(row=0, column=3, sticky="w")
        self.var_db_to = tk.StringVar(value="")
        e_to = ttk.Entry(filters, textvariable=self.var_db_to, width=14)
        e_to.grid(row=1, column=3, sticky="w", padx=(0,12))
        e_to.bind("<Return>", lambda e: self.refresh_db_table())

        # AZIONI
        actions = ttk.Frame(controls, style="Panel.TFrame")
        actions.grid(row=1, column=0, sticky="w", pady=(8,0))

        def _btn(parent, text, cmd, main=False, danger=False):
            bg = ACCENT_RED if main else (MID_GREY if not danger else "#8B0000")
            hov = ACCENT_RED_HOVER if main else (MID_GREY_HOVER if not danger else "#a30d0d")
            return RoundedButton(parent, text=text, command=cmd,
                                 bg_color=bg, hover_color=hov, fg_color=TEXT_MAIN)

        _btn(actions, "Aggiorna", self.refresh_db_table, main=True).pack(side="left", padx=(0,10))
        _btn(actions, "Modifica riga…", self.edit_selected_row).pack(side="left", padx=(0,10))
        _btn(actions, "Elimina riga/e", self.delete_selected_rows).pack(side="left", padx=(0,10))
        _btn(actions, "Nuova riga…", self.create_row_dialog).pack(side="left", padx=(0,10))
        _btn(actions, "Rinomina ID/Tipo…", self.rename_id_dialog).pack(side="left", padx=(0,10))
        _btn(actions, "Elimina ID", self.delete_id, danger=True).pack(side="left", padx=(0,10))
        _btn(actions, "Esporta XLSX", self.export_xlsx).pack(side="left", padx=(0,10))

        # TABELLA
        table = ttk.Frame(self, style="Panel.TFrame")
        table.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self.db_columns = ("rid","ts","tipo","id","vtot","vpc","dod","soc")
        self.db_tree = ttk.Treeview(table, columns=self.db_columns, show="headings", height=16)

        HEADS_DB = {"rid":"Numero","ts":"Data/Ora","tipo":"Tipo","id":"ID",
                    "vtot":"Voltaggio (V)","vpc":"Vpc","dod":"DOD (%)","soc":"SoC (%)"}
        for c in self.db_columns:
            self.db_tree.heading(c, text=HEADS_DB[c], anchor="center")

        self.db_tree.column("rid",  width=70, minwidth=60, anchor="center", stretch=False)
        self.db_tree.column("ts",   width=180, minwidth=160, anchor="center", stretch=True)
        self.db_tree.column("tipo", width=60,  minwidth=60,  anchor="center", stretch=False)
        self.db_tree.column("id",   width=140, minwidth=120, anchor="center", stretch=True)
        self.db_tree.column("vtot", width=110, minwidth=100, anchor="center", stretch=True)
        self.db_tree.column("vpc",  width=100, minwidth=90,  anchor="center", stretch=True)
        self.db_tree.column("dod",  width=100, minwidth=90,  anchor="center", stretch=True)
        self.db_tree.column("soc",  width=100, minwidth=90,  anchor="center", stretch=True)

        vsb2 = ttk.Scrollbar(table, orient="vertical", command=self.db_tree.yview)
        self.db_tree.configure(yscrollcommand=vsb2.set)
        self.db_tree.grid(row=0, column=0, sticky="nsew"); vsb2.grid(row=0, column=1, sticky="ns")
        table.rowconfigure(0, weight=1); table.columnconfigure(0, weight=1)
        self.db_tree.bind("<Double-1>", lambda e: self.edit_selected_row())

    # ---------- Helpers ----------
    def _refresh_db_ids(self):
        tipo = self.var_db_tipo.get()
        t = None if tipo == "ALL" else tipo
        ids = db_fetch_ids(self.conn, t)
        self.cb_db_id["values"] = ["(tutti)"] + ids
        self.var_db_id.set("(tutti)")

    def _filters(self):
        tipo = self.var_db_tipo.get()
        tipo = None if tipo == "ALL" else tipo
        sel_id = self.var_db_id.get()
        id_filter = None if (not sel_id or sel_id == "(tutti)") else sel_id

        df = self.var_db_from.get().strip() or None
        dt = self.var_db_to.get().strip() or None

        # validazione semplice del formato YYYY-MM-DD
        def _norm(d, end=False):
            if not d: return None
            d = d.strip()
            if len(d) == 10:
                return d + (" 23:59:59" if end else " 00:00:00")
            # se l'utente ha già inserito anche l'ora, accetta com'è
            try:
                datetime.strptime(d, "%Y-%m-%d %H:%M:%S")
                return d
            except Exception:
                messagebox.showwarning("Filtro data",
                    "Usa il formato YYYY-MM-DD (es. 2025-09-23).")
                return None

        df = _norm(df, end=False)
        dt = _norm(dt, end=True)

        return tipo, id_filter, df, dt

    def _get_current_rows(self):
        """Ritorna le righe attualmente mostrate (così l'export rispecchia la vista)."""
        out = []
        for iid in self.db_tree.get_children():
            out.append(self.db_tree.item(iid, "values"))
        return out

    # ---------- Azioni ----------
    def refresh_db_table(self):
        for i in self.db_tree.get_children(): self.db_tree.delete(i)
        tipo, id_filter, df, dt = self._filters()
        rows = db_fetch_rows(self.conn, tipo, id_filter, df, dt, limit=100000)
        for rid, id_, tipo_, ts, vtot, vpc, dod, soc in rows:
            self.db_tree.insert("", "end", values=(
                rid, ts, tipo_, id_, f"{vtot:.2f}", f"{vpc:.2f}", f"{dod:.2f}", f"{soc:.2f}"
            ))
        if self.status:
            range_txt = ""
            if df or dt:
                range_txt = f" — periodo: {df or 'inizio'} → {dt or 'oggi'}"
            self.status.config(text=f"Database: {len(rows)} righe mostrate{range_txt}")

    def edit_selected_row(self):
        sel = self.db_tree.selection()
        if not sel:
            messagebox.showinfo("Modifica", "Seleziona una riga.")
            return
        rid, ts, tipo, ident, vtot, vpc, dod, soc = self.db_tree.item(sel[0], "values")
        dlg = tk.Toplevel(self); dlg.title(f"Modifica riga {rid}"); dlg.configure(bg=PANEL_BG)

        labels = ["Data/Ora (YYYY-MM-DD HH:MM:SS)", "Tipo (PB/MB)", "ID",
                  "Voltaggio (V)", "Vpc", "DOD (%)", "SoC (%)"]
        values = [ts, tipo, ident, vtot, vpc, dod, soc]
        vars_ = []
        for i,(lab,val) in enumerate(zip(labels, values)):
            ttk.Label(dlg, text=lab).grid(row=i, column=0, sticky="w", padx=8, pady=6)
            sv = tk.StringVar(value=str(val)); vars_.append(sv)
            ttk.Entry(dlg, textvariable=sv, width=28).grid(row=i, column=1, sticky="w", padx=8, pady=6)

        def save():
            try:
                new = {
                    "ts":  datetime.strptime(vars_[0].get().strip(), "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S"),
                    "tipo": vars_[1].get().strip().upper(),
                    "id":   vars_[2].get().strip().upper(),
                    "vtot": float(vars_[3].get().replace(",", ".")),
                    "vpc":  float(vars_[4].get().replace(",", ".")),
                    "dod":  float(vars_[5].get().replace(",", ".")),
                    "soc":  float(vars_[6].get().replace(",", ".")),
                }
                if new["tipo"] not in ("PB","MB"): raise ValueError("Tipo deve essere PB o MB.")
                db_update_row(self.conn, int(rid), new)
                dlg.destroy()
                self.refresh_db_table()
                if self.status: self.status.config(text=f"Riga {rid} aggiornata")
            except Exception as e:
                messagebox.showerror("Errore", str(e))

        btns = ttk.Frame(dlg, style="Panel.TFrame"); btns.grid(row=len(labels), column=0, columnspan=2, sticky="e", padx=8, pady=8)
        RoundedButton(btns, text="Annulla", bg_color=MID_GREY, hover_color=MID_GREY_HOVER, fg_color=TEXT_MAIN,
                      command=dlg.destroy).grid(row=0, column=0, padx=6)
        RoundedButton(btns, text="Salva", command=save).grid(row=0, column=1, padx=6)
        dlg.grab_set(); dlg.focus_force()

    def delete_selected_rows(self):
        sel = self.db_tree.selection()
        if not sel:
            messagebox.showinfo("Elimina", "Seleziona una o più righe."); return
        if not messagebox.askyesno("Conferma", f"Eliminare {len(sel)} righe selezionate?"): return
        rowids = [int(self.db_tree.item(i,"values")[0]) for i in sel]
        n = db_delete_rows(self.conn, rowids)
        self.refresh_db_table()
        if self.status: self.status.config(text=f"Eliminate {n} righe")

    def create_row_dialog(self):
        dlg = tk.Toplevel(self); dlg.title("Nuova riga"); dlg.configure(bg=PANEL_BG)
        defaults = {
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "tipo":"PB", "id":"PB01",
            "vtot":"24.00", "vpc":"2.00", "dod":"50.00", "soc":"50.00"
        }
        labels = ["Data/Ora (YYYY-MM-DD HH:MM:SS)","Tipo (PB/MB)","ID","Voltaggio (V)","Vpc","DOD (%)","SoC (%)"]
        keys   = ["ts","tipo","id","vtot","vpc","dod","soc"]
        vars_ = {}
        for i,(lab,k) in enumerate(zip(labels,keys)):
            ttk.Label(dlg, text=lab).grid(row=i, column=0, sticky="w", padx=8, pady=6)
            sv = tk.StringVar(value=defaults[k]); vars_[k]=sv
            ttk.Entry(dlg, textvariable=sv, width=28).grid(row=i, column=1, sticky="w", padx=8, pady=6)

        def create():
            try:
                row = (
                    vars_["id"].get().strip().upper(),
                    vars_["tipo"].get().strip().upper(),
                    datetime.strptime(vars_["ts"].get().strip(), "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S"),
                    float(vars_["vtot"].get().replace(",", ".")),
                    float(vars_["vpc"].get().replace(",", ".")),
                    float(vars_["dod"].get().replace(",", ".")),
                    float(vars_["soc"].get().replace(",", "."))
                )
                if row[1] not in ("PB","MB"): raise ValueError("Tipo deve essere PB o MB.")
                db_insert_many(self.conn, [row])
                dlg.destroy()
                self.refresh_db_table()
                if self.status: self.status.config(text="Nuova riga inserita")
            except Exception as e:
                messagebox.showerror("Errore", str(e))

        btns = ttk.Frame(dlg, style="Panel.TFrame"); btns.grid(row=len(labels), column=0, columnspan=2, sticky="e", padx=8, pady=8)
        RoundedButton(btns, text="Annulla", bg_color=MID_GREY, hover_color=MID_GREY_HOVER, fg_color=TEXT_MAIN,
                      command=dlg.destroy).grid(row=0, column=0, padx=6)
        RoundedButton(btns, text="Crea", command=create).grid(row=0, column=1, padx=6)
        dlg.grab_set(); dlg.focus_force()

    def rename_id_dialog(self):
        dlg = tk.Toplevel(self); dlg.title("Rinomina ID / Tipo"); dlg.configure(bg=PANEL_BG)
        ttk.Label(dlg, text="ID attuale").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Label(dlg, text="Nuovo ID").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        ttk.Label(dlg, text="Nuovo Tipo (PB/MB, opz.)").grid(row=2, column=0, sticky="w", padx=8, pady=6)
        var_old = tk.StringVar(value=self.var_db_id.get() if self.var_db_id.get()!="(tutti)" else "")
        var_new = tk.StringVar(value="")
        var_tipo= tk.StringVar(value="")
        ttk.Entry(dlg, textvariable=var_old, width=24).grid(row=0, column=1, padx=8, pady=6, sticky="w")
        ttk.Entry(dlg, textvariable=var_new, width=24).grid(row=1, column=1, padx=8, pady=6, sticky="w")
        ttk.Entry(dlg, textvariable=var_tipo, width=24).grid(row=2, column=1, padx=8, pady=6, sticky="w")

        def do():
            try:
                n = db_rename_id(self.conn, var_old.get().strip().upper(), var_new.get().strip().upper(),
                                 (var_tipo.get().strip().upper() or None))
                dlg.destroy()
                self._refresh_db_ids(); self.refresh_db_table()
                if self.status: self.status.config(text=f"Rinominate {n} righe")
            except Exception as e:
                messagebox.showerror("Errore", str(e))

        btns = ttk.Frame(dlg, style="Panel.TFrame"); btns.grid(row=3, column=0, columnspan=2, sticky="e", padx=8, pady=8)
        RoundedButton(btns, text="Annulla", bg_color=MID_GREY, hover_color=MID_GREY_HOVER, fg_color=TEXT_MAIN,
                      command=dlg.destroy).grid(row=0, column=0, padx=6)
        RoundedButton(btns, text="Applica", command=do).grid(row=0, column=1, padx=6)
        dlg.grab_set(); dlg.focus_force()

    def delete_id(self):
        ident = self.var_db_id.get()
        if not ident or ident=="(tutti)":
            messagebox.showinfo("Elimina ID", "Seleziona un ID specifico dal filtro."); return
        if not messagebox.askyesno("Conferma", f"Eliminare tutte le righe con ID {ident}?"): return
        n = db_delete_id(self.conn, ident)
        self._refresh_db_ids(); self.refresh_db_table()
        if self.status: self.status.config(text=f"Eliminate {n} righe con ID {ident}")

    # ---------- Export ----------
    def export_xlsx(self):
        rows = self._get_current_rows()
        if not rows:
            messagebox.showinfo("Esporta XLSX", "Nessuna riga da esportare (applica i filtri e premi Aggiorna).")
            return
        try:
            from openpyxl import Workbook
            from openpyxl.utils import get_column_letter
        except Exception:
            messagebox.showwarning("Dipendenza mancante", "Serve 'openpyxl'.\npip install openpyxl")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
            title="Esporta righe in Excel"
        )
        if not path: return

        wb = Workbook(); ws = wb.active; ws.title = "Misure filtrate"
        headers = ["Numero","Data/Ora","Tipo","ID","Voltaggio (V)","Vpc","DOD (%)","SoC (%)"]
        ws.append(headers)
        for r in rows:
            ws.append(list(r))

        # auto-larghezza colonne
        for c in range(1, len(headers)+1):
            col = get_column_letter(c)
            maxlen = max(
                len(str(ws.cell(row=i, column=c).value or ""))
                for i in range(1, ws.max_row+1)
            )
            ws.column_dimensions[col].width = min(42, max(12, maxlen + 2))

        wb.save(path)
        if self.status: self.status.config(text=f"Esportato Excel: {path}")
        messagebox.showinfo("Esporta XLSX", f"File salvato:\n{path}")
