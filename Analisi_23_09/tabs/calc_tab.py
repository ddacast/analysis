# tabs/calc_tab.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from .. import settings_store as st

from ..constants import (
    PANEL_BG, TEXT_MAIN, MID_GREY, MID_GREY_HOVER, ACCENT_RED, TARGET_BG
)
from ..widgets import RoundedButton
from ..curves import interp_dod_from_vpc
from ..dbio import db_insert_many


class CalcTab(ttk.Frame):
    def __init__(self, master, db_conn, status_label):
        super().__init__(master, style="Panel.TFrame")
        self.conn = db_conn
        self.status = status_label
        self._build_ui()
    def _set_status(self, text: str):
        try:
            if getattr(self, "status", None):
                self.status.config(text=text)
        except Exception:
            pass

    # ---------- UI ----------
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        inputs = ttk.Frame(self, style="Panel.TFrame")
        inputs.grid(row=0, column=0, sticky="ew", padx=2, pady=(10, 4))
        for i in range(12):
            inputs.columnconfigure(i, weight=0)
        inputs.columnconfigure(11, weight=1)

        ttk.Label(inputs, text="Tipo").grid(row=0, column=0, sticky="w")
        self.var_tipo = tk.StringVar(value="PB")
        rb_opts = dict(
            variable=self.var_tipo,
            bg=PANEL_BG, fg=TEXT_MAIN,
            activebackground=PANEL_BG, activeforeground=TEXT_MAIN,
            selectcolor=PANEL_BG, highlightthickness=0, bd=0,
            font=("Segoe UI", 10), anchor="w", padx=4
        )
        tk.Radiobutton(inputs, text="Pacco batteria", value="PB",
                       command=self._refresh_id_field, **rb_opts)\
            .grid(row=1, column=0, sticky="w", padx=(0, 12))
        tk.Radiobutton(inputs, text="Monoblocco", value="MB",
                       command=self._refresh_id_field, **rb_opts)\
            .grid(row=1, column=1, sticky="w", padx=(0, 18))

        self.lbl_id = ttk.Label(inputs, text="Pacco batteria (PB)")
        self.lbl_id.grid(row=0, column=2, sticky="w")
        self.var_id = tk.StringVar(value="PB01")
        self.entry_id = ttk.Entry(inputs, textvariable=self.var_id, width=14)
        self.entry_id.grid(row=1, column=2, sticky="w", padx=(0, 18))

        ttk.Label(inputs, text="Voltaggio totale (V)").grid(row=0, column=3, sticky="w")
        self.var_vtot = tk.StringVar(value="24")
        ttk.Entry(inputs, textvariable=self.var_vtot, width=10)\
            .grid(row=1, column=3, sticky="w", padx=(0, 18))

        RoundedButton(inputs, text="Calcola", command=self.calculate)\
            .grid(row=1, column=5, sticky="w", padx=(0, 8))
        RoundedButton(inputs, text="Pulisci log", bg_color=MID_GREY, hover_color=MID_GREY_HOVER, fg_color=TEXT_MAIN,
                      command=self.clear_log)\
            .grid(row=1, column=6, sticky="w", padx=(0, 8))
        self.export_btn = RoundedButton(inputs, text="Esporta ", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                                        fg_color=TEXT_MAIN, command=self._show_export_menu)
        self.export_btn.grid(row=1, column=7, sticky="w")
        RoundedButton(inputs, text="Salva nel DB", command=self.save_log_to_db)\
            .grid(row=1, column=8, sticky="w", padx=(12, 0))

        # Card KPI
        card = ttk.Frame(self, style="Card.TFrame")
        card.grid(row=1, column=0, sticky="ew", pady=(12, 8), padx=2)
        for c in range(3):
            card.columnconfigure(c, weight=1)
        self.lbl_vpc_val = ttk.Label(card, text="—", style="CardBig.TLabel")
        self.lbl_dod_val = ttk.Label(card, text="—", style="CardBig.TLabel")
        self.lbl_soc_val = ttk.Label(card, text="—", style="CardBig.TLabel")
        ttk.Label(card, text="Vpc (V/cell)", style="CardUnit.TLabel").grid(row=1, column=0, pady=(0, 10))
        ttk.Label(card, text="DOD (%)", style="CardUnit.TLabel").grid(row=1, column=1, pady=(0, 10))
        ttk.Label(card, text="SoC (%)", style="CardUnit.TLabel").grid(row=1, column=2, pady=(0, 10))
        self.lbl_vpc_val.grid(row=0, column=0, padx=12, pady=12)
        self.lbl_dod_val.grid(row=0, column=1, padx=12, pady=12)
        self.lbl_soc_val.grid(row=0, column=2, padx=12, pady=12)

        # Tabella log volatile
        table_frame = ttk.Frame(self, style="Panel.TFrame")
        table_frame.grid(row=2, column=0, sticky="nsew")
        self.calc_columns = ("time", "tipo", "id", "vtot", "vpc", "dod", "soc")
        self.tree = ttk.Treeview(table_frame, columns=self.calc_columns, show="headings", height=12)
        heads = {
            "time": "Data/Ora", "tipo": "Tipo", "id": "ID",
            "vtot": "Voltaggio (V)", "vpc": "Vpc (V/cell)",
            "dod": "DOD (%)", "soc": "SoC (%)"
        }
        for col in self.calc_columns:
            self.tree.heading(col, text=heads[col], anchor="center")
        self.tree.column("time", width=190, minwidth=180, anchor="center", stretch=True)
        self.tree.column("tipo", width=70, minwidth=60, anchor="center", stretch=False)
        self.tree.column("id", width=140, minwidth=120, anchor="center", stretch=True)
        self.tree.column("vtot", width=120, minwidth=110, anchor="center", stretch=True)
        self.tree.column("vpc", width=120, minwidth=110, anchor="center", stretch=True)
        self.tree.column("dod", width=120, minwidth=110, anchor="center", stretch=True)
        self.tree.column("soc", width=120, minwidth=110, anchor="center", stretch=True)
        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        self.tree.tag_configure("drop-target", background=TARGET_BG)

        # Context menu
        self._build_tree_context_menu()
        self.tree.bind("<Button-3>", self._on_tree_right_click)

    # ---------- Logica ----------
    def _refresh_id_field(self):
        if self.var_tipo.get() == "PB":
            self.lbl_id.config(text="Pacco batteria (PB)")
            if not self.var_id.get().upper().startswith("PB"):
                self.var_id.set("PB01")
            try:
                if not self.var_vtot.get().strip() or float(self.var_vtot.get().replace(",", ".") or 0) <= 12:
                    self.var_vtot.set("24")
            except Exception:
                self.var_vtot.set("24")
        else:
            self.lbl_id.config(text="Matricola (MB)")
            if self.var_id.get().upper().startswith("PB"):
                self.var_id.set("")
            try:
                if not self.var_vtot.get().strip() or float(self.var_vtot.get().replace(",", ".") or 0) > 12:
                    self.var_vtot.set("12")
            except Exception:
                self.var_vtot.set("12")

    def _parse_inputs(self):
        tipo = self.var_tipo.get()
        ident = self.var_id.get().strip().upper()
        if tipo == "PB":
            if not ident:
                raise ValueError("Inserisci l'identificativo del pacco (es. PB01).")
            if not ident.startswith("PB"):
                ident = "PB" + ident
            cells = 12
        else:
            if not ident:
                raise ValueError("Inserisci la matricola del monoblocco.")
            cells = 6
        vtot_s = self.var_vtot.get().strip().replace(",", ".")
        try:
            vtot = float(vtot_s)
        except Exception:
            raise ValueError("Voltaggio non valido.")
        if vtot <= 0:
            raise ValueError("Il voltaggio deve essere > 0.")
        return tipo, ident, vtot, cells

    def calculate(self):
        try:
            tipo, ident, vtot, cells = self._parse_inputs()
            vpc = vtot / cells
            dod = interp_dod_from_vpc(vpc)
            soc = max(0.0, min(100.0, 100.0 - dod))

            self.lbl_vpc_val.config(text=f"{vpc:.2f}")
            self.lbl_dod_val.config(text=f"{dod:.2f}")
            self.lbl_soc_val.config(text=f"{soc:.2f}")

            # Timestamp che rispetta l'impostazione "include_time" se disponibile
            ts = None
            try:
                st_mod = globals().get("st", None)  # se in alto hai "from .. import settings_store as st"
                if st_mod and hasattr(st_mod, "now_string"):
                    ts = st_mod.now_string()
            except Exception:
                ts = None
            if not ts:
                from datetime import datetime as _dt
                ts = _dt.now().strftime("%Y-%m-%d %H:%M:%S")

            self.tree.insert("", "end", values=(
                ts, tipo, ident, f"{vtot:.2f}", f"{vpc:.2f}", f"{dod:.2f}", f"{soc:.2f}"
            ))

            self._set_status(f"Calcolo completato ✔  ({ident}) — non salvato (log volatile)")
        except Exception as e:
            messagebox.showerror("Errore", str(e))
            self._set_status("Errore")


    def _gather_rows_calc(self):
        return [self.tree.item(i, "values") for i in self.tree.get_children()]

    def save_log_to_db(self):
        rows = self._gather_rows_calc()
        if not rows:
            messagebox.showinfo("Salva nel DB", "Il log è vuoto.")
            return
        parsed = []
        for ts, tipo, ident, vt, vc, dd, sc in rows:
            try:
                vtot = float(str(vt).replace(",", "."))
                vpc = float(str(vc).replace(",", "."))
                dod = float(str(dd).replace(",", "."))
                soc = float(str(sc).replace(",", "."))
                datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
                if tipo not in ("PB", "MB"):
                    raise ValueError("Tipo non valido")
                parsed.append((ident, tipo, ts, vtot, vpc, dod, soc))
            except Exception as ex:
                messagebox.showerror("Errore", f"Riga non valida: {ts} {ident}\n{ex}")
                return
        n = db_insert_many(self.conn, parsed)
        self.status.config(text=f"Salvate {n} misure nel DB")

    def clear_log(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        self.status.config(text="Log pulito (volatile)")

    # ---------- Export ----------
    def _show_export_menu(self):
        if not hasattr(self, "_export_menu"):
            self._export_menu = tk.Menu(self, tearoff=0, bg=PANEL_BG, fg=TEXT_MAIN,
                                        activebackground=ACCENT_RED, activeforeground="white")
            self._export_menu.add_command(label="Esporta in Excel (.xlsx)", command=self.export_xlsx)
            self._export_menu.add_command(label="Esporta in PDF (.pdf)", command=self.export_pdf)
        bx = self.export_btn.winfo_rootx()
        by = self.export_btn.winfo_rooty() + self.export_btn.winfo_height()
        self._export_menu.tk_popup(bx, by)

    def export_xlsx(self):
        rows = self._gather_rows_calc()
        if not rows:
            messagebox.showinfo("Esporta Excel", "Il log è vuoto.")
            return
        try:
            from openpyxl import Workbook
            from openpyxl.utils import get_column_letter
        except Exception:
            messagebox.showwarning("Dipendenza mancante", "Serve 'openpyxl'.\npip install openpyxl")
            return
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")],
                                            title="Esporta in Excel")
        if not path:
            return
        wb = Workbook()
        ws = wb.active
        ws.title = "SOC Log (volatile)"
        headers = ["Data/Ora", "Tipo", "ID", "Voltaggio (V)", "Vpc (V/cell)", "DOD (%)", "SoC (%)"]
        ws.append(headers)
        for r in rows:
            ws.append(list(r))
        for c, _ in enumerate(headers, start=1):
            maxlen = max(len(str(ws.cell(row=i, column=c).value or "")) for i in range(1, ws.max_row + 1))
            ws.column_dimensions[get_column_letter(c)].width = min(40, max(12, maxlen + 2))
        wb.save(path)
        self.status.config(text=f"Esportato Excel: {path}")

    def export_pdf(self):
        rows = self._gather_rows_calc()
        if not rows:
            messagebox.showinfo("Esporta PDF", "Il log è vuoto.")
            return
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet
        except Exception:
            messagebox.showwarning("Dipendenza mancante", "Serve 'reportlab'.\npip install reportlab")
            return
        path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                                            title="Esporta in PDF")
        if not path:
            return
        doc = SimpleDocTemplate(path, pagesize=landscape(A4), rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20)
        styles = getSampleStyleSheet()
        story = [Paragraph("Analisi Batterie — Log misure (volatile)", styles["Title"]), Spacer(1, 12)]
        data = [["Data/Ora", "Tipo", "ID", "Voltaggio (V)", "Vpc (V/cell)", "DOD (%)", "SoC (%)"]] + [list(r) for r in rows]
        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(PANEL_BG)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#2B2F36"), colors.HexColor("#1F2229")]),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.white),
        ]))
        story.append(table)
        doc.build(story)
        self.status.config(text=f"Esportato PDF: {path}")

    # ---------- Context menu ----------
    def _build_tree_context_menu(self):
        self.tree_menu = tk.Menu(self, tearoff=0, bg=PANEL_BG, fg=TEXT_MAIN,
                                 activebackground=ACCENT_RED, activeforeground="white")
        self.tree_menu.add_command(label="Elimina riga (log)", command=self._delete_selected_calc)

    def _on_tree_right_click(self, event):
        iid = self.tree.identify_row(event.y)
        if iid:
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.tree_menu.tk_popup(event.x_root, event.y_root)

    def _delete_selected_calc(self):
        for iid in self.tree.selection():
            self.tree.delete(iid)
        self.status.config(text="Riga/e eliminata/e dal log")
