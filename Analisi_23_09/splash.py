# splash.py
import tkinter as tk
from .constants import PANEL_BG, TEXT_MAIN

class SplashRoot(tk.Tk):
    def __init__(self, duration_ms=1400, title_text="Analisi Batterie"):
        super().__init__()
        try:
            self.tk.call('tk', 'scaling', 1.0)
        except tk.TclError:
            pass

        self.overrideredirect(True)
        self.wm_attributes("-topmost", True)
        self.wm_attributes("-alpha", 0.0)
        self.configure(bg="#000000")

        self.W, self.H = 520, 200
        self.c = tk.Canvas(self, width=self.W, height=self.H, bg="#000000", highlightthickness=0)
        self.c.pack()

        self._rounded(6, 6, self.W - 6, self.H - 6, 18, fill="#0B0C0D")
        self._rounded(10, 10, self.W - 10, self.H - 10, 16, fill=PANEL_BG)

        t = tk.Label(self.c, text=title_text, bg=PANEL_BG, fg=TEXT_MAIN, font=("Segoe UI", 40, "bold"))
        self.c.create_window(self.W // 2, self.H // 2, window=t)

        self._center()
        self._alpha = 0.0
        self.after(0, self._fade_in)
        self.after(duration_ms - 300, self._fade_out)

    def _rounded(self, x1, y1, x2, y2, r, **kw):
        r = max(0, min(r, int(min(x2 - x1, y2 - y1) / 2)))
        pts = [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1
        ]
        return self.c.create_polygon(pts, smooth=True, **kw)

    def _center(self):
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x, y = (sw - self.W) // 2, (sh - self.H) // 2
        self.geometry(f"{self.W}x{self.H}+{x}+{y}")

    def _fade_in(self):
        self._alpha = min(1.0, self._alpha + 0.08)
        self.wm_attributes("-alpha", self._alpha)
        if self._alpha < 1.0:
            self.after(16, self._fade_in)

    def _fade_out(self):
        self._alpha = max(0.0, self._alpha - 0.08)
        self.wm_attributes("-alpha", self._alpha)
        if self._alpha <= 0.0:
            self.destroy()
        else:
            self.after(16, self._fade_out)
