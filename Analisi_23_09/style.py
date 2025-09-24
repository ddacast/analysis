# style.py
from tkinter import ttk
from .constants import *

def apply_style(root):
    s = ttk.Style(root)
    try:
        s.theme_use("clam")
    except Exception:
        pass

    # Base
    s.configure(".", background=DARK_BG, fieldbackground=MID_GREY, foreground=TEXT_MAIN)

    # Frame / Card
    s.configure("Panel.TFrame", background=PANEL_BG)
    s.configure("Card.TFrame",  background=CARD_BG, relief="solid", bordercolor=BORDER, borderwidth=1)

    # Label
    s.configure("Header.TLabel",    background=PANEL_BG, foreground=TEXT_MAIN, font=("Segoe UI", 18, "bold"))
    s.configure("SubHeader.TLabel", background=DARK_BG,  foreground=TEXT_MUTED, font=("Segoe UI", 10))
    s.configure("TLabel",           background=PANEL_BG, foreground=TEXT_MAIN, font=("Segoe UI", 10))
    s.configure("CardBig.TLabel",   background=CARD_BG,  foreground=TEXT_MAIN, font=("Segoe UI Semibold", 18))
    s.configure("CardUnit.TLabel",  background=CARD_BG,  foreground=TEXT_MUTED, font=("Segoe UI", 10))

    # Entry
    s.configure(
        "TEntry",
        foreground=TEXT_MAIN,
        fieldbackground=MID_GREY,
        bordercolor=BORDER,
        lightcolor=ACCENT_RED,
        darkcolor=BORDER,
        insertcolor=TEXT_MAIN,
        padding=6,
        relief="flat",
    )
    s.map("TEntry", bordercolor=[("focus", ACCENT_RED)], lightcolor=[("focus", ACCENT_RED)])

    # Combobox
    s.configure(
        "TCombobox",
        fieldbackground=MID_GREY,
        background=MID_GREY,
        foreground=TEXT_MAIN,
        arrowcolor="white",
        bordercolor=BORDER,
    )
    s.map("TCombobox", fieldbackground=[("readonly", MID_GREY)], foreground=[("readonly", TEXT_MAIN)])

    # Treeview
    s.configure("Treeview", background=MID_GREY, fieldbackground=MID_GREY, foreground=TEXT_MAIN, bordercolor=BORDER)
    s.configure("Treeview.Heading", background=PANEL_BG, foreground=TEXT_MAIN, font=("Segoe UI Semibold", 10))
    s.map(
        "Treeview.Heading",
        background=[("active", PANEL_BG), ("pressed", PANEL_BG)],
        foreground=[("active", TEXT_MAIN), ("pressed", TEXT_MAIN)],
    )
    s.map("Treeview", background=[("selected", ACCENT_RED)], foreground=[("selected", "white")])

    # Separator
    s.configure("TSeparator", background=BORDER)

    # Notebook personalizzato
    s.configure("Tabs.TNotebook", background=DARK_BG, bordercolor=BORDER, tabmargins=(8, 6, 8, 0))
    s.configure(
        "Tabs.TNotebook.Tab",
        background="#23272E",
        foreground=TEXT_MAIN,
        padding=(18, 10),
        font=("Segoe UI Semibold", 10),
    )
    s.map(
        "Tabs.TNotebook.Tab",
        background=[("selected", ACCENT_RED), ("active", MID_GREY_HOVER)],
        foreground=[("selected", "white"), ("active", "white")],
    )
    s.layout(
        "Tabs.TNotebook.Tab",
        [
            (
                "Notebook.tab",
                {
                    "sticky": "nswe",
                    "children": [
                        (
                            "Notebook.padding",
                            {"side": "top", "sticky": "nswe", "children": [("Notebook.label", {"side": "left", "sticky": ""})]},
                        )
                    ],
                },
            )
        ],
    )

    # Fallback globale
    s.configure("TNotebook", background=DARK_BG)
    s.configure("TNotebook.Tab", background="#23272E", foreground=TEXT_MAIN)
    s.map(
        "TNotebook.Tab",
        background=[("selected", ACCENT_RED), ("active", MID_GREY_HOVER)],
        foreground=[("selected", "white"), ("active", "white")],
    )