# app.py
import sys
import tkinter as tk
from tkinter import ttk

from .widgets import RoundedButton
from .tabs.battery_tab import BatteryTab
from .constants import APP_TITLE, DARK_BG, TEXT_MUTED, MID_GREY, MID_GREY_HOVER, TEXT_MAIN
from .style import apply_style
from .dbio import db_connect
from .tabs.calc_tab import CalcTab
from .tabs.db_tab import DbTab
from .tabs.plot_tab import PlotTab
from .tabs.report_tab import ReportTab
from .splash import SplashRoot
from .tabs.settings_dialog import SettingsDialog
from . import settings_store as st


def _set_dpi_awareness():
    """High-DPI awareness su Windows (no crash se non disponibile)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes  # type: ignore
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


class SocApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1200x700")

        apply_style(self)

        # stato per debounce resize
        self._resize_job = None

        # layout base
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)   # notebook
        self.rowconfigure(1, weight=0)   # status bar

        # --- Notebook ---
        self.nb = ttk.Notebook(self, style="Tabs.TNotebook")
        self.nb.grid(row=0, column=0, sticky="nsew")

        # --- DB ---
        self.conn = db_connect()

        # --- Tab ---
        self.calc_tab    = CalcTab(self.nb, self.conn, status_label=self.status if hasattr(self, "status") else None)
        self.db_tab      = DbTab(self.nb, self.conn, status_label=self.status if hasattr(self, "status") else None)
        self.plot_tab    = PlotTab(self.nb, self.conn, status_label=self.status if hasattr(self, "status") else None)
        self.report_tab  = ReportTab(self.nb, self.conn, status_label=self.status if hasattr(self, "status") else None)
        self.battery_tab = BatteryTab(self.nb, self.conn, status_label=self.status if hasattr(self, "status") else None)

        self.nb.add(self.calc_tab,    text="Calcolo SoC")
        self.nb.add(self.db_tab,      text="Database")
        self.nb.add(self.plot_tab,    text="Grafici SoC")
        self.nb.add(self.report_tab,  text="Relazione")
        self.nb.add(self.battery_tab, text="Scheda batteria")

        # --- STATUS BAR (+ tasto Impostazioni) ---
        status_frame = ttk.Frame(self, style="Panel.TFrame")
        status_frame.grid(row=1, column=0, sticky="ew")
        status_frame.columnconfigure(0, weight=1)

        self.status_var = tk.StringVar(value="Pronto")
        self.status = ttk.Label(status_frame, textvariable=self.status_var, style="SubHeader.TLabel")
        self.status.grid(row=0, column=0, sticky="w", padx=8, pady=4)

        # Bottone Impostazioni (a destra della status bar)
        RoundedButton(
            status_frame, text="⚙️  Impostazioni",
            bg_color=MID_GREY, hover_color=MID_GREY_HOVER, fg_color=TEXT_MAIN,
            command=self._open_settings
        ).grid(row=0, column=1, sticky="e", padx=8, pady=4)

        # applica settings globali all’avvio
        self._apply_settings(st.get_all())

        # resize debounce
        self.bind("<Configure>", self._on_root_resize)

    # ----- helpers -----
    def _refresh_report_preview(self):
        try:
            # FIX: era self.rep_tab; il nome corretto è report_tab
            self.report_tab.event_generate("<<_report_refresh_preview>>")
        except Exception:
            pass

    def _on_root_resize(self, event):
        if event.widget is self:
            if self._resize_job:
                try:
                    self.after_cancel(self._resize_job)
                except Exception:
                    pass
            self._resize_job = self.after(180, self._refresh_report_preview)

    # ----- impostazioni -----
    # Sostituisci la tua _open_settings con questa
    def _open_settings(self):
        def _on_saved(new_settings: dict):
            self._apply_settings(new_settings)
        SettingsDialog(self, on_saved=_on_saved)

    def _apply_settings(self, settings: dict):
        self.settings = settings
        for tab in (getattr(self, "battery_tab", None),
                    getattr(self, "plot_tab", None),
                    getattr(self, "report_tab", None),
                    getattr(self, "db_tab", None)):
            try:
                if tab and hasattr(tab, "on_settings_changed"):
                    tab.on_settings_changed(settings)
            except Exception:
                pass

def run():
    _set_dpi_awareness()
    # Splash (non blocca se fallisce)
    try:
        splash = SplashRoot(duration_ms=1400, title_text=APP_TITLE)
        splash.mainloop()
    except Exception:
        pass
    app = SocApp()
    app.lift()
    app.focus_force()
    app.mainloop()
