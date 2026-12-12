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


# Input groups per mode: (frame title, [field names]). "cable_total" is Simple
# mode's combined cable loss, mapped onto tx_loss_db / rx_loss_db on switch.
SIMPLE_GROUPS = [
    ("Transmitter", ["tx_power_w", "tx_gain_dbi"]),
    ("Path", ["freq_mhz", "user_dist_nmi", "cable_total"]),
    ("Receiver", ["rx_gain_dbi", "rx_sens_dbm"]),
]
ADVANCED_GROUPS = [
    ("Transmitter", ["tx_power_w", "tx_gain_dbi", "tx_loss_db"]),
    ("Path", ["freq_mhz", "user_dist_nmi", "misc_loss_db"]),
    ("Receiver", ["rx_gain_dbi", "rx_loss_db", "rx_sens_dbm"]),
    ("Noise", ["noise_bw_khz", "nf_db", "t_ant_k"]),
    ("Requirement", ["snr_req_db", "design_margin_db"]),
]
SIMPLE_LABELS = {
    "cable_total": "Cable loss, total (dB)",
    "rx_sens_dbm": "Rx sensitivity (dBm, datasheet)",
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SNR over Distance (FSPL)")
        self.geometry("1100x720")

        defaults = lc.LinkParams()
        # One shared state for both modes: switching modes never discards a value.
        self.vars = {name: tk.StringVar(value=f"{getattr(defaults, name):g}")
                     for name in lc.FIELD_LABELS}
        self.vars["cable_total"] = tk.StringVar(value=f"{defaults.cable_loss_total_db:g}")
        self.mode = tk.StringVar(value="simple")   # Simple on first run
        self._shown_mode = "simple"

        self._draggable = None  # will hold DraggablePoint
        self._build_ui()
        self._init_plot()

    # --- UI ---------------------------------------------------------------
    def _build_ui(self):
        bar = ttk.Frame(self)
        bar.pack(side=tk.TOP, fill=tk.X, padx=10, pady=(8, 0))
        ttk.Label(bar, text="Mode:").pack(side=tk.LEFT)
        for value, text in (("simple", "Simple"), ("advanced", "Advanced")):
            ttk.Radiobutton(bar, text=text, value=value, variable=self.mode,
                            command=self.on_mode).pack(side=tk.LEFT, padx=4)
        ttk.Button(bar, text="Quit", command=self.destroy).pack(side=tk.RIGHT, padx=6)
        ttk.Button(bar, text="Save Image", command=self.on_save).pack(side=tk.RIGHT, padx=6)
        ttk.Button(bar, text="Plot", command=self.on_plot).pack(side=tk.RIGHT, padx=6)

        self.inputs_frame = ttk.Frame(self)
        self.inputs_frame.pack(side=tk.TOP, fill=tk.X, padx=10, pady=6)
        self._build_inputs()

        self.banner = ttk.Label(self, text="", foreground="#9a5b00")
        self.banner.pack(side=tk.TOP, fill=tk.X, padx=14)

        self.fig = plt.Figure(figsize=(10, 4.8), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=8)
        self.bind("<Return>", lambda _e: self.on_plot())

    def _build_inputs(self):
        for child in self.inputs_frame.winfo_children():
            child.destroy()
        simple = self.mode.get() == "simple"
        groups = SIMPLE_GROUPS if simple else ADVANCED_GROUPS
        for col, (title, names) in enumerate(groups):
            box = ttk.LabelFrame(self.inputs_frame, text=title)
            box.grid(row=0, column=col, padx=4, sticky="nw")
            for row, name in enumerate(names):
                label = (SIMPLE_LABELS.get(name) if simple else None) or lc.FIELD_LABELS[name]
                ttk.Label(box, text=label).grid(row=row, column=0, padx=(6, 4), pady=2, sticky="w")
                ttk.Entry(box, textvariable=self.vars[name], width=10).grid(
                    row=row, column=1, padx=(0, 6), pady=2, sticky="w")

    def _sync_cable_loss(self, new_mode):
        """Carry the cable loss across a mode switch (see linkcore.split_cable_loss)."""
        try:
            if new_mode == "advanced":
                total = float(self.vars["cable_total"].get())
                tx, rx = lc.split_cable_loss(total, float(self.vars["rx_loss_db"].get()))
                self.vars["tx_loss_db"].set(f"{tx:g}")
                self.vars["rx_loss_db"].set(f"{rx:g}")
            else:
                total = float(self.vars["tx_loss_db"].get()) + float(self.vars["rx_loss_db"].get())
                self.vars["cable_total"].set(f"{total:g}")
        except ValueError:
            pass  # leave the fields as typed; on_plot reports the bad value

    def on_mode(self):
        new_mode = self.mode.get()
        if new_mode == self._shown_mode:
            return
        self._sync_cable_loss(new_mode)
        self._shown_mode = new_mode
        self._build_inputs()
        self.on_plot(quiet=True)

    def _init_plot(self):
        ax = self.fig.add_subplot(111)
        ax.set_title("Link Margin over Distance — Free-Space Path Loss")
        ax.set_xlabel("Distance (nmi)")
        ax.set_ylabel("dB")
        ax.grid(True, which="both")
        self.fig.tight_layout()
        self.canvas.draw()

    def _parse(self, name):
        label = SIMPLE_LABELS.get(name) or lc.FIELD_LABELS[name]
        try:
            value = float(self.vars[name].get())
        except ValueError:
            raise ValueError(f"Invalid number for: {label}")
        if not math.isfinite(value):
            raise ValueError(f"Value must be finite for: {label}")
        return value

    def read_params(self, mode):
        """Build LinkParams from the fields. In Simple mode the combined cable loss
        is split onto the Tx/Rx pair first, so both modes share one state."""
        if mode == "simple":
            tx, rx = lc.split_cable_loss(self._parse("cable_total"), self._parse("rx_loss_db"))
            self.vars["tx_loss_db"].set(f"{tx:g}")
            self.vars["rx_loss_db"].set(f"{rx:g}")
        return lc.LinkParams(**{name: self._parse(name) for name in lc.FIELD_LABELS})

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

    # --- Plot -------------------------------------------------------------
    def on_plot(self, quiet=False):
        # Clean up old draggable callbacks if present
        if self._draggable is not None:
            self._draggable.disconnect()
            self._draggable = None

        mode = self.mode.get()
        try:
            p = self.read_params(mode)
            b = lc.budget(p, mode)
        except Exception as e:
            if not quiet:
                messagebox.showerror("Input error", str(e))
            return

        hidden = []
        if mode == "simple":
            if b.hidden_loss_db:
                hidden.append(f"misc/fade loss {b.hidden_loss_db:g} dB not applied")
            hidden.append("noise model not used (margin is over the entered sensitivity)")
        self.banner.configure(text=("Simple mode: " + "; ".join(hidden)) if hidden else "")

        user_nmi = p.user_dist_nmi
        xmin_nmi, xmax_nmi = lc.plot_range_nmi(user_nmi, b.dm_nmi)
        d_nmi = lc.distance_grid(xmin_nmi, xmax_nmi)
        dm_in_range = xmin_nmi <= b.dm_nmi <= xmax_nmi
        dm = b.design_margin_db

        self.fig.clf()
        ax = self.fig.add_subplot(111)

        if mode == "simple":
            # Margin over the entered sensitivity, M = P_r - S
            y = b.margin_db(d_nmi)
            y_req, y_target = 0.0, dm
            ax.plot(d_nmi, y, label="Margin M = Pr − S")
            ax.fill_between(d_nmi, y, 0.0, where=(y >= 0.0), alpha=0.15, label="M ≥ 0 (link closes)")
            ylabel, readout = "Margin over sensitivity (dB)", "M"
        else:
            # SNR = P_r - N, with the margin over the entered sensitivity for comparison
            y = b.snr_db(d_nmi)
            y_req, y_target = p.snr_req_db, p.snr_req_db + dm
            ax.plot(d_nmi, y, label="SNR = Pr − N")
            ax.plot(d_nmi, b.pr_dbm(d_nmi) - p.rx_sens_dbm, linestyle="--",
                    label="Margin over sensitivity = Pr − S")
            ax.fill_between(d_nmi, y, y_req, where=(y >= y_req), alpha=0.15,
                            label=f"SNR ≥ required ({y_req:.1f} dB)")
            ylabel, readout = "dB", "SNR"

        # Guides
        ax.axhline(0, color="0.4", linestyle="--", linewidth=0.8)
        ax.axhline(y_req, color="C3", linestyle="--", linewidth=0.8)
        ax.axhline(y_target, color="C2", linestyle="--", linewidth=0.8)

        if dm_in_range:
            what = "M" if mode == "simple" else "SNR = req +"
            ax.axvline(b.dm_nmi, color="C2", linestyle=":", linewidth=1.2,
                       label=f"{what} {dm:.1f} dB @ {b.dm_nmi:.2f} nmi")
            ax.plot([b.dm_nmi], [y_target], marker="o", color="C2")

        y_user = float(np.interp(user_nmi, d_nmi, y))
        ax.axvline(user_nmi, color="C4", linestyle="-.", linewidth=1.2,
                   label=f"User dist. @ {user_nmi:.2f} nmi")
        ax.plot([user_nmi], [y_user], marker="s", color="C4")
        ax.annotate(f"{readout} {y_user:.1f} dB @ {user_nmi:.2f} nmi",
                    xy=(user_nmi, y_user), xytext=(8, 12), textcoords="offset points",
                    arrowprops=dict(arrowstyle="->", lw=1))

        self._draggable = DraggablePoint(ax, d_nmi, y, x0=user_nmi, label=f"Draggable point ({readout})")

        title = ("Link Margin over Distance — Free-Space Path Loss" if mode == "simple"
                 else "SNR and Link Margin over Distance — Free-Space Path Loss")
        ax.set_title(title)
        ax.set_xlabel("Distance (nmi)")
        ax.set_ylabel(ylabel)
        ax.grid(True, which="both")
        ax2 = ax.secondary_xaxis('top', functions=(lambda x: x * KM_PER_NMI, lambda x: x / KM_PER_NMI))
        ax2.set_xlabel("Distance (km)")

        dm_note = "" if dm_in_range else " (off plot)"
        if mode == "simple":
            textbox = (f"Pt = {b.pt_dbm:.1f} dBm   f = {p.freq_mhz:.3f} MHz\n"
                       f"G_t / G_r: {p.tx_gain_dbi:+.1f} / {p.rx_gain_dbi:+.1f} dBi\n"
                       f"Cable loss (total): {-p.cable_loss_total_db:+.1f} dB\n"
                       f"S (datasheet) = {p.rx_sens_dbm:.1f} dBm\n"
                       f"Closes (M = 0) @ {b.closure_nmi:.2f} nmi\n"
                       f"M = {dm:g} dB @ {b.dm_nmi:.2f} nmi{dm_note}\n"
                       f"At user dist.: M = {y_user:+.1f} dB")
        else:
            textbox = (f"EIRP: {b.eirp_dbm:.1f} dBm   f = {p.freq_mhz:.3f} MHz\n"
                       f"Tx G/L: {p.tx_gain_dbi:+.1f} / {0.0 - p.tx_loss_db:+.1f} dB\n"
                       f"Rx G/L: {p.rx_gain_dbi:+.1f} / {0.0 - p.rx_loss_db:+.1f} dB\n"
                       f"Misc/fade loss: {0.0 - p.misc_loss_db:+.1f} dB\n"
                       f"B = {p.noise_bw_khz:g} kHz  NF = {p.nf_db:.1f} dB  T_A = {p.t_ant_k:g} K\n"
                       f"T_in = {b.t_in_k:.0f} K  N = {b.n_dbm:.1f} dBm\n"
                       f"S (N+SNR_req) = {b.ref_dbm:.1f} dBm (entered {p.rx_sens_dbm:.1f})\n"
                       f"SNR = req @ {b.closure_nmi:.2f} nmi\n"
                       f"SNR = req+{dm:g} dB @ {b.dm_nmi:.2f} nmi{dm_note}")
        if mode == "simple" and b.closure_nmi > 100.0:
            textbox += "\nFree space only: no horizon check"
        ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0), borderaxespad=0.0,
                  title=textbox, title_fontproperties={"family": "monospace", "size": 8},
                  alignment="left", framealpha=0.8, fontsize=8)
        self.fig.tight_layout()
        self.canvas.draw()


if __name__ == "__main__":
    App().mainloop()
