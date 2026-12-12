"""SNR and link margin over distance for a free-space RF link (Tk GUI).

All equations live in linkcore.py, with their sources; this file is the UI only.
"""
import math
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import numpy as np
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import linkcore as lc
from linkcore import KM_PER_NMI

SAVE_DPI = 300              # 10 x 4.8 in figure -> 3000 x 1440 px


class DraggablePoint:
    """A point constrained to the SNR curve, draggable by mouse."""
    def __init__(self, ax, x_arr, y_arr, x0, label="Draggable point"):
        self.ax = ax
        self.canvas = ax.figure.canvas
        self.x_arr = np.asarray(x_arr)
        self.y_arr = np.asarray(y_arr)
        self.dragging = False

        y0 = float(np.interp(x0, self.x_arr, self.y_arr))
        (self.artist,) = ax.plot([x0], [y0], marker="^", markersize=8, linestyle="None",
                                color="C5", label=label)
        self.ann = ax.annotate(
            f"{y0:.1f} dB @ {x0:.2f} nmi",
            xy=(x0, y0),
            xytext=(10, -24),  # below the curve so it does not cover the user-distance label
            textcoords="offset points",
            arrowprops=dict(arrowstyle="->", lw=1),
        )

        self.cids = [
            self.canvas.mpl_connect("button_press_event", self.on_press),
            self.canvas.mpl_connect("motion_notify_event", self.on_motion),
            self.canvas.mpl_connect("button_release_event", self.on_release),
        ]

    def disconnect(self):
        for cid in self.cids:
            self.canvas.mpl_disconnect(cid)

    def _near_point(self, event, pixel_thresh=10):
        if event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            return False
        x, y = self.artist.get_data()
        px, py = self.ax.transData.transform((x[0], y[0]))
        return math.hypot(event.x - px, event.y - py) <= pixel_thresh

    def on_press(self, event):
        if self._near_point(event):
            self.dragging = True

    def on_motion(self, event):
        if not self.dragging:
            return
        if event.inaxes != self.ax or event.xdata is None:
            return
        # Constrain to curve domain and snap to curve using interpolation
        x_min, x_max = float(self.x_arr[0]), float(self.x_arr[-1])
        x_new = float(np.clip(event.xdata, x_min, x_max))
        y_new = float(np.interp(x_new, self.x_arr, self.y_arr))
        self.artist.set_data([x_new], [y_new])
        self.ann.xy = (x_new, y_new)
        self.ann.set_text(f"{y_new:.1f} dB @ {x_new:.2f} nmi")
        self.canvas.draw_idle()

    def on_release(self, event):
        self.dragging = False

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SNR over Distance (FSPL)")
        self.geometry("1100x720")

        defaults = lc.LinkParams()
        self.inputs = {label: tk.StringVar(value=f"{getattr(defaults, name):g}")
                       for name, label in lc.FIELD_LABELS.items()}

        self._draggable = None  # will hold DraggablePoint
        self._build_ui()
        self._init_plot()

    def _build_ui(self):
        frm = ttk.Frame(self)
        frm.pack(side=tk.TOP, fill=tk.X, padx=10, pady=8)

        for i, (label, var) in enumerate(self.inputs.items()):
            r, c = divmod(i, 5)
            sub = ttk.Frame(frm)
            sub.grid(row=r, column=c, padx=8, pady=4, sticky="w")
            ttk.Label(sub, text=label).pack(anchor="w")
            ttk.Entry(sub, textvariable=var, width=14).pack(anchor="w")

        btns = ttk.Frame(self)
        btns.pack(side=tk.TOP, fill=tk.X, padx=10)
        ttk.Button(btns, text="Plot", command=self.on_plot).pack(side=tk.LEFT, padx=6)
        ttk.Button(btns, text="Save Image", command=self.on_save).pack(side=tk.LEFT, padx=6)
        ttk.Button(btns, text="Quit", command=self.destroy).pack(side=tk.LEFT, padx=6)

        self.fig = plt.Figure(figsize=(10, 4.8), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=8)

    def _init_plot(self):
        ax = self.fig.add_subplot(111)
        ax.set_title("SNR and Link Margin over Distance — Free-Space Path Loss")
        ax.set_xlabel("Distance (nmi)")
        ax.set_ylabel("dB")
        ax.grid(True, which="both")
        self.fig.tight_layout()
        self.canvas.draw()

    def _parse(self, key):
        try:
            value = float(self.inputs[key].get())
        except ValueError:
            raise ValueError(f"Invalid number for: {key}")
        if not math.isfinite(value):
            raise ValueError(f"Value must be finite for: {key}")
        return value

    def on_save(self):
        path = filedialog.asksaveasfilename(
            title="Save plot",
            defaultextension=".png",
            filetypes=[
                ("PNG", "*.png"),
                ("JPEG", "*.jpg;*.jpeg"),
                ("PDF", "*.pdf"),
                ("SVG", "*.svg"),
            ],
            initialfile="snr_plot.png",
        )
        if not path:
            return  # user canceled

        try:
            # Make sure layout is tidy before saving
            self.fig.tight_layout()
            # Save at print resolution with a tight bounding box
            self.fig.savefig(path, dpi=SAVE_DPI, bbox_inches="tight", pad_inches=0.1)
            messagebox.showinfo("Saved", f"Image saved to:\n{path}")
        except Exception as e:
            messagebox.showerror("Save failed", str(e))

    def on_plot(self):
        # Clean up old draggable callbacks if present
        if self._draggable is not None:
            self._draggable.disconnect()
            self._draggable = None

        try:
            p = lc.LinkParams(**{name: self._parse(label)
                                 for name, label in lc.FIELD_LABELS.items()})
            b = lc.budget(p, "advanced")
        except Exception as e:
            messagebox.showerror("Input error", str(e))
            return

        # Unpacked for the plot and summary below; equations are in linkcore.py
        f_mhz, user_nmi = p.freq_mhz, p.user_dist_nmi
        tx_gain, tx_loss, rx_gain, rx_loss = p.tx_gain_dbi, p.tx_loss_db, p.rx_gain_dbi, p.rx_loss_db
        misc_loss, rx_sens, snr_req = p.misc_loss_db, p.rx_sens_dbm, p.snr_req_db
        bw_khz, nf_db, t_ant_k, design_margin = p.noise_bw_khz, p.nf_db, p.t_ant_k, p.design_margin_db
        eirp_dbm, t_in_k, n_dbm = b.eirp_dbm, b.t_in_k, b.n_dbm
        sens_derived, dm_nmi, close_nmi = b.ref_dbm, b.dm_nmi, b.closure_nmi

        xmin_nmi, xmax_nmi = lc.plot_range_nmi(user_nmi, dm_nmi)
        d_nmi = lc.distance_grid(xmin_nmi, xmax_nmi)
        dm_in_range = xmin_nmi <= dm_nmi <= xmax_nmi

        pr_dbm = b.pr_dbm(d_nmi)
        snr_db = b.snr_db(d_nmi)          # SNR at the receiver input
        sens_margin = pr_dbm - rx_sens    # margin over the entered sensitivity
        snr_target = snr_req + design_margin

        # Rebuild axes each time
        self.fig.clf()
        ax = self.fig.add_subplot(111)

        # Curves and shading
        ax.plot(d_nmi, snr_db, label="SNR = Pr − N")
        ax.plot(d_nmi, sens_margin, linestyle="--", label="Margin over sensitivity = Pr − S")
        ax.fill_between(d_nmi, snr_db, snr_req, where=(snr_db >= snr_req), alpha=0.15,
                        label=f"SNR ≥ required ({snr_req:.1f} dB)")

        # Guides
        ax.axhline(0, color="0.4", linestyle="--", linewidth=0.8)
        ax.axhline(snr_req, color="C3", linestyle="--", linewidth=0.8)
        ax.axhline(snr_target, color="C2", linestyle="--", linewidth=0.8)

        # Design-margin distance
        if dm_in_range:
            ax.axvline(dm_nmi, color="C2", linestyle=":", linewidth=1.2,
                       label=f"SNR = req + {design_margin:.1f} dB @ {dm_nmi:.2f} nmi")
            ax.plot([dm_nmi], [snr_target], marker="o", color="C2")
            ax.annotate(f"{snr_target:.1f} dB @ {dm_nmi:.2f} nmi",
                        xy=(dm_nmi, snr_target), xytext=(-8, -22), textcoords="offset points",
                        ha="right", va="top",  # below-left: clear of the curve and the user label
                        arrowprops=dict(arrowstyle="->", lw=1))

        # User distance vertical
        y_user = float(np.interp(user_nmi, d_nmi, snr_db))
        ax.axvline(user_nmi, color="C4", linestyle="-.", linewidth=1.2,
                   label=f"User dist. @ {user_nmi:.2f} nmi")
        ax.plot([user_nmi], [y_user], marker="s", color="C4")
        ax.annotate(f"SNR {y_user:.1f} dB @ {user_nmi:.2f} nmi",
                    xy=(user_nmi, y_user), xytext=(8, 12), textcoords="offset points",
                    arrowprops=dict(arrowstyle="->", lw=1))

        # Draggable point on the SNR curve — starts at the user distance
        self._draggable = DraggablePoint(ax, d_nmi, snr_db, x0=user_nmi, label="Draggable point (SNR)")

        # Axes and secondary x-axis
        ax.set_title("SNR and Link Margin over Distance — Free-Space Path Loss")
        ax.set_xlabel("Distance (nmi)")
        ax.set_ylabel("dB")
        ax.grid(True, which="both")

        def nmi_to_km(x): return x * KM_PER_NMI
        def km_to_nmi(x): return x / KM_PER_NMI
        ax2 = ax.secondary_xaxis('top', functions=(nmi_to_km, km_to_nmi))
        ax2.set_xlabel("Distance (km)")

        # Parameter summary, shown as the legend title so the two always form
        # one box. The box sits outside the axes, right of the plot, so it can
        # never cover the curve or the marker annotations.
        dm_note = "" if dm_in_range else " (off plot)"
        textbox = (f"EIRP: {eirp_dbm:.1f} dBm   f = {f_mhz:.3f} MHz\n"
                   f"Tx G/L: {tx_gain:+.1f} / {0.0 - tx_loss:+.1f} dB\n"
                   f"Rx G/L: {rx_gain:+.1f} / {0.0 - rx_loss:+.1f} dB\n"
                   f"Misc/fade loss: {0.0 - misc_loss:+.1f} dB\n"
                   f"B = {bw_khz:g} kHz  NF = {nf_db:.1f} dB  T_A = {t_ant_k:g} K\n"
                   f"T_in = {t_in_k:.0f} K  N = {n_dbm:.1f} dBm\n"
                   f"S (N+SNR_req) = {sens_derived:.1f} dBm (entered {rx_sens:.1f})\n"
                   f"SNR = req @ {close_nmi:.2f} nmi\n"
                   f"SNR = req+{design_margin:g} dB @ {dm_nmi:.2f} nmi{dm_note}")
        ax.legend(
            loc="upper left",
            bbox_to_anchor=(1.02, 1.0),
            borderaxespad=0.0,
            title=textbox,
            title_fontproperties={"family": "monospace", "size": 8},
            alignment="left",
            framealpha=0.8,
            fontsize=8,
        )
        self.fig.tight_layout()
        self.canvas.draw()

if __name__ == "__main__":
    App().mainloop()
