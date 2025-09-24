# widgets.py
import tkinter as tk
from .constants import PANEL_BG, ACCENT_RED, ACCENT_RED_HOVER, TEXT_MAIN

class RoundedButton(tk.Canvas):
    def __init__(self, parent, text, command=None,
                 bg_color=ACCENT_RED, hover_color=ACCENT_RED_HOVER,
                 fg_color="white", radius=12, padding=(14, 10),
                 font=("Segoe UI Semibold", 11)):
        try:
            parent_bg = parent.cget("background")
        except tk.TclError:
            parent_bg = PANEL_BG

        super().__init__(parent, highlightthickness=0, bd=0, bg=parent_bg, cursor="hand2")

        self._text = text
        self._command = command
        self._bg = bg_color
        self._hover = hover_color
        self._fg = fg_color
        self._r = radius
        self._pad = padding
        self._font = font
        self._hovering = False

        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", lambda e: self._command and self._command())
        self.bind("<Configure>", lambda e: self._redraw())

        self._redraw()

    def _size(self):
        tmp = tk.Label(self, text=self._text, font=self._font)
        tmp.update_idletasks()
        w = tmp.winfo_reqwidth() + self._pad[0] * 2
        h = tmp.winfo_reqheight() + self._pad[1] * 2
        try:
            tmp.destroy()
        except Exception:
            pass
        return w, h

    def _round_rect(self, x1, y1, x2, y2, r, **kw):
        r = max(0, min(r, int(min(x2 - x1, y2 - y1) / 2)))
        pts = [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1
        ]
        return self.create_polygon(pts, smooth=True, **kw)

    def _redraw(self):
        self.delete("all")
        w, h = self._size()
        self.config(width=w, height=h)
        color = self._hover if self._hovering else self._bg
        self._round_rect(1, 1, w - 1, h - 1, self._r, fill=color, outline="")
        self.create_text(w / 2, h / 2, text=self._text, fill=self._fg, font=self._font)

    def _set_hover(self, state: bool):
        self._hovering = state
        self._redraw()
