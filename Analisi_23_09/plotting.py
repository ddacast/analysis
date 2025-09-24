# plotting.py
from io import BytesIO
from datetime import datetime as _dt
from tkinter import messagebox

from .constants import CARD_BG, MID_GREY, BORDER, TEXT_MAIN, TEXT_MUTED

def ensure_matplotlib():
    """
    Ritorna (plt, FigureCanvasTkAgg) oppure (None, None) se manca matplotlib.
    Forza backend TkAgg per embed in Tkinter.
    """
    try:
        import matplotlib
        matplotlib.use("TkAgg")
        from matplotlib import pyplot as plt
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        return plt, FigureCanvasTkAgg
    except Exception:
        messagebox.showwarning("Dipendenza mancante", "Serve 'matplotlib'.\nInstalla con: pip install matplotlib")
        return None, None


def style_axes(ax, fig=None):
    """Applica il tema scuro coerente all'asse (e alla figura se passata)."""
    if fig is not None:
        try:
            fig.set_facecolor(CARD_BG)
        except Exception:
            pass

    ax.set_facecolor(CARD_BG)
    ax.grid(True, which="both", color="#3f444c", alpha=0.35)

    ax.set_title("Andamento SoC nel tempo", color=TEXT_MAIN)
    ax.set_xlabel("Data/Ora", color=TEXT_MAIN)
    ax.set_ylabel("SoC (%)",  color=TEXT_MAIN)

    ax.tick_params(axis="x", colors=TEXT_MUTED)
    ax.tick_params(axis="y", colors=TEXT_MUTED)

    for spine in ax.spines.values():
        spine.set_color(BORDER)

    leg = ax.legend(loc="best", framealpha=0.9, facecolor=MID_GREY, edgecolor=BORDER)
    for t in leg.get_texts():
        t.set_color(TEXT_MAIN)


def plot_curve_smooth(ax, xs_dt, ys, label):
    """
    Traccia curva smussata (PCHIP) se possibile; fallback linea spezzata + marker.
    Deduplica timestamp uguali mediando i valori.
    """
    try:
        import numpy as np
        from scipy.interpolate import PchipInterpolator

        t = np.array([dt.timestamp() for dt in xs_dt], dtype=float)
        y = np.array(ys, dtype=float)

        # ordina per tempo
        idx = np.argsort(t)
        t, y = t[idx], y[idx]

        # deduplica (media su stessi timestamp)
        uniq_t, uniq_y = [], []
        last_t, bucket = None, []
        for ti, yi in zip(t, y):
            if last_t is None or ti != last_t:
                if bucket:
                    uniq_t.append(last_t)
                    uniq_y.append(float(np.mean(bucket)))
                last_t, bucket = ti, [yi]
            else:
                bucket.append(yi)
        if bucket:
            uniq_t.append(last_t)
            uniq_y.append(float(np.mean(bucket)))

        t = np.array(uniq_t)
        y = np.array(uniq_y)

        if len(t) >= 3:
            x_smooth = np.linspace(t.min(), t.max(), 300)
            f = PchipInterpolator(t, y)
            y_smooth = f(x_smooth)
            x_dates = [_dt.fromtimestamp(v) for v in x_smooth]
            ax.plot(x_dates, y_smooth, linewidth=2, label=label)
        else:
            ax.plot(xs_dt, ys, marker="o", linewidth=2, markersize=4, label=label)

        # punti originali in evidenza
        ax.scatter(xs_dt, ys, s=16, zorder=3)
    except Exception:
        ax.plot(xs_dt, ys, marker="o", linewidth=2, markersize=4, label=label)


def make_figure_from_series(series, title="Andamento SoC nel tempo", size_px=(1000, 420), dpi=100):
    """
    Crea una Figure (Matplotlib) con le serie {id: [(ts, soc), ...]}.
    Ritorna la Figure pronta (non mostrata).
    """
    from matplotlib.figure import Figure
    from matplotlib.dates import AutoDateLocator, ConciseDateFormatter

    fig = Figure(figsize=(size_px[0] / dpi, size_px[1] / dpi), dpi=dpi)
    ax = fig.add_subplot(111)

    for bid, points in series.items():
        if not points:
            continue
        xs = [_dt.strptime(ts, "%Y-%m-%d %H:%M:%S") for ts, _ in points]
        ys = [float(soc) for _, soc in points]
        plot_curve_smooth(ax, xs, ys, bid)

    loc = AutoDateLocator()
    ax.xaxis.set_major_locator(loc)
    ax.xaxis.set_major_formatter(ConciseDateFormatter(loc))

    ax.set_xlabel("Data/Ora")
    ax.set_ylabel("SoC (%)")
    ax.set_title(title)

    style_axes(ax, fig)
    fig.tight_layout()
    return fig


def figure_to_png_bytes(fig, dpi=120):
    """
    Serializza una Figure in PNG dentro a un BytesIO (seek(0) già fatto).
    """
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=dpi)
    buf.seek(0)
    return buf
