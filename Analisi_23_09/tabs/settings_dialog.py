# tabs/settings_dialog.py
import tkinter as tk
from tkinter import ttk, messagebox

from ..constants import PANEL_BG, TEXT_MAIN, MID_GREY, MID_GREY_HOVER
from ..widgets import RoundedButton
from .. import settings_store as st


class SettingsDialog(tk.Toplevel):
    def __init__(self, master, on_saved=None):
        super().__init__(master)
        self.title("Impostazioni")
        try:
            self.configure(bg=PANEL_BG)
        except Exception:
            pass
        self.resizable(False, False)
        self.on_saved = on_saved

        frm = ttk.Frame(self, style="Panel.TFrame", padding=10)
        frm.grid(row=0, column=0, sticky="nsew")

        # carica impostazioni correnti
        s = st.get_all()
        self.v_brand    = tk.StringVar(value=s.get("default_brand", ""))
        self.v_model    = tk.StringVar(value=s.get("default_model", ""))
        self.v_loc      = tk.StringVar(value=s.get("default_location", ""))
        self.v_soc_lo   = tk.StringVar(value=str(s.get("default_soc_low", 20)))
        self.v_soc_hi   = tk.StringVar(value=str(s.get("default_soc_high", 95)))
        self.v_cells_pb = tk.StringVar(value=str(s.get("default_cells_pb", 12)))
        self.v_vnom_pb  = tk.StringVar(value=str(s.get("default_vnom_pb", 24.0)))
        self.v_cells_mb = tk.StringVar(value=str(s.get("default_cells_mb", 6)))
        self.v_vnom_mb  = tk.StringVar(value=str(s.get("default_vnom_mb", 12.0)))
        self.v_time     = tk.BooleanVar(value=bool(s.get("include_time", True)))

        r = 0
        ttk.Label(frm, text="Default anagrafica", style="Header.TLabel").grid(row=r, column=0, columnspan=2, sticky="w"); r+=1
        ttk.Label(frm, text="Marca").grid(row=r, column=0, sticky="w"); ttk.Entry(frm, textvariable=self.v_brand, width=28).grid(row=r, column=1, sticky="w"); r+=1
        ttk.Label(frm, text="Modello").grid(row=r, column=0, sticky="w"); ttk.Entry(frm, textvariable=self.v_model, width=28).grid(row=r, column=1, sticky="w"); r+=1
        ttk.Label(frm, text="Ubicazione").grid(row=r, column=0, sticky="w"); ttk.Entry(frm, textvariable=self.v_loc, width=28).grid(row=r, column=1, sticky="w"); r+=1

        r += 1
        ttk.Label(frm, text="Soglie SoC").grid(row=r, column=0, sticky="w"); r+=1
        ttk.Label(frm, text="Bassa %").grid(row=r, column=0, sticky="w"); ttk.Entry(frm, textvariable=self.v_soc_lo, width=8).grid(row=r, column=1, sticky="w"); r+=1
        ttk.Label(frm, text="Alta %").grid(row=r, column=0, sticky="w"); ttk.Entry(frm, textvariable=self.v_soc_hi, width=8).grid(row=r, column=1, sticky="w"); r+=1

        r += 1
        ttk.Label(frm, text="Valori predefiniti per tipo").grid(row=r, column=0, sticky="w"); r+=1
        ttk.Label(frm, text="PB: celle").grid(row=r, column=0, sticky="w"); ttk.Entry(frm, textvariable=self.v_cells_pb, width=8).grid(row=r, column=1, sticky="w"); r+=1
        ttk.Label(frm, text="PB: V nominale").grid(row=r, column=0, sticky="w"); ttk.Entry(frm, textvariable=self.v_vnom_pb, width=8).grid(row=r, column=1, sticky="w"); r+=1
        ttk.Label(frm, text="MB: celle").grid(row=r, column=0, sticky="w"); ttk.Entry(frm, textvariable=self.v_cells_mb, width=8).grid(row=r, column=1, sticky="w"); r+=1
        ttk.Label(frm, text="MB: V nominale").grid(row=r, column=0, sticky="w"); ttk.Entry(frm, textvariable=self.v_vnom_mb, width=8).grid(row=r, column=1, sticky="w"); r+=1

        r += 1
        ttk.Checkbutton(frm, text="Includi l'ora nelle date", variable=self.v_time).grid(row=r, column=0, columnspan=2, sticky="w"); r+=1

        # pulsanti
        btns = ttk.Frame(frm, style="Panel.TFrame")
        btns.grid(row=r, column=0, columnspan=2, sticky="e", pady=(8, 0))
        RoundedButton(btns, text="Annulla", bg_color=MID_GREY, hover_color=MID_GREY_HOVER,
                      fg_color=TEXT_MAIN, command=self.destroy).pack(side="left", padx=6)
        RoundedButton(btns, text="Salva", command=self.on_ok).pack(side="left", padx=6)

        self.grab_set()
        self.transient(master)
        self.focus_force()

    def on_ok(self):
        def _to_int(s, d):
            try:
                return int(str(s).replace(",", ".").strip())
            except Exception:
                return d

        def _to_float(s, d):
            try:
                return float(str(s).replace(",", ".").strip())
            except Exception:
                return d

        data = {
            "default_brand": self.v_brand.get().strip(),
            "default_model": self.v_model.get().strip(),
            "default_location": self.v_loc.get().strip(),
            "default_soc_low": _to_float(self.v_soc_lo.get(), 20),
            "default_soc_high": _to_float(self.v_soc_hi.get(), 95),
            "default_cells_pb": _to_int(self.v_cells_pb.get(), 12),
            "default_vnom_pb": _to_float(self.v_vnom_pb.get(), 24.0),
            "default_cells_mb": _to_int(self.v_cells_mb.get(), 6),
            "default_vnom_mb": _to_float(self.v_vnom_mb.get(), 12.0),
            "include_time": bool(self.v_time.get()),
        }
        try:
            st.set_many(data)
            if callable(self.on_saved):
                self.on_saved(st.get_all())
            messagebox.showinfo("Impostazioni", "Impostazioni salvate.")
            self.destroy()
        except Exception as e:
            messagebox.showerror("Errore", str(e))
