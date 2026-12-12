"""SNR and link margin over distance for a free-space RF link.

Equations and sources (see README.md, "Equations and sources"):

[1] ITU-R P.525-5 (11/2024), "Calculation of free-space attenuation",
    Sec. 2.3 eq. (6): L_bf = 32.4 + 20 log10 f(MHz) + 20 log10 d(km) dB.
    https://www.itu.int/rec/R-REC-P.525
[2] H. T. Friis, "A Note on a Simple Transmission Formula," Proc. IRE,
    vol. 34, no. 5, pp. 254-256, May 1946, doi:10.1109/JRPROC.1946.234568.
[3] H. T. Friis, "Noise Figures of Radio Receivers," Proc. IRE, vol. 32,
    no. 7, pp. 419-422, Jul. 1944, doi:10.1109/JRPROC.1944.232049.
[4] D. M. Pozar, Microwave Engineering, 4th ed., Wiley, 2012, Ch. 10
    (noise temperature, noise figure, lossy line, cascades) and Ch. 14
    (Friis formula, link budget, system noise temperature).
[5] BIPM, The International System of Units (SI Brochure), 9th ed., 2019:
    k = 1.380649e-23 J/K exactly. https://physics.nist.gov/cgi-bin/cuu/Value?k
[6] ITU-R P.372-18 (09/2026), "Radio noise" (external/antenna noise
    temperature). https://www.itu.int/rec/R-REC-P.372
"""
import math
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import numpy as np
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

KM_PER_NMI = 1.852          # exact, international nautical mile
SAVE_DPI = 300              # 10 x 4.8 in figure -> 3000 x 1440 px
DM_MAX_FACTOR = 10.0        # show the design-margin point only if within 10x the user distance

# --- Physical constants -----------------------------------------------------
K_BOLTZMANN = 1.380649e-23  # J/K, exact by definition [5]
T0_K = 290.0                # K, standard reference temperature for noise figure [3], [4]
C_M_PER_S = 299_792_458.0   # m/s, exact by definition [5]

# FSPL constant for f in MHz and d in km: 20*log10(4*pi*1e6*1e3 / c) = 32.4478 dB.
# Derived from the Friis free-space loss (4*pi*d/lambda)^2 [2]; ITU-R P.525
# eq. (6) rounds it to 32.4 [1]. The unrounded value is used here.
FSPL_CONST_DB = 20.0 * math.log10(4.0 * math.pi * 1e6 * 1e3 / C_M_PER_S)


def w_to_dbm(watts: float) -> float:
    if watts <= 0:
        raise ValueError("Transmit power (W) must be > 0.")
    return 10 * math.log10(watts * 1000.0)


def fspl_db(f_mhz, d_km):
    """Free-space basic transmission loss (dB) between isotropic antennas [1] eq. (6), [2]."""
    return FSPL_CONST_DB + 20.0 * np.log10(f_mhz) + 20.0 * np.log10(d_km)


def rx_input_noise_temp_k(t_ant_k: float, rx_loss_db: float, nf_db: float) -> float:
    """System noise temperature (K) referred to the receiver input.

    Chain: antenna (T_A) -> Rx cable (loss L, physical temperature T0) -> receiver (F).
      - A matched lossy line at physical temperature T has gain 1/L and
        equivalent input noise temperature T_e = (L - 1) T            [4] Ch. 10
      - Receiver equivalent input noise temperature T_e = (F - 1) T0  [3], [4] Ch. 10
    Referring the antenna and line noise through the line (x 1/L) to the receiver input:
      T_in = T_A / L + T0 (1 - 1/L) + T0 (F - 1)
    With T_A = T0 this reduces to F*T0: the cable then lowers only the signal, not the
    noise at the receiver input.
    """
    L = 10.0 ** (rx_loss_db / 10.0)
    F = 10.0 ** (nf_db / 10.0)
    return t_ant_k / L + T0_K * (1.0 - 1.0 / L) + T0_K * (F - 1.0)


def noise_power_dbm(t_sys_k: float, bw_hz: float) -> float:
    """Thermal noise power N = k T B (dBm) [3], [4]. At T = 290 K, kT = -173.98 dBm/Hz."""
    return 10.0 * math.log10(K_BOLTZMANN * t_sys_k * bw_hz * 1e3)


def distance_for_pr_nmi(eirp_dbm, f_mhz, rx_gain_db, rx_loss_db, misc_loss_db, pr_target_dbm):
    """Closed-form distance (nmi) at which received power equals pr_target_dbm.

    Solves Pr = EIRP - L_misc - L_bf(f, d) + G_r - L_rx for d, with L_bf from [1] eq. (6).
    """
    rhs = (eirp_dbm - misc_loss_db + rx_gain_db - rx_loss_db - pr_target_dbm
           - FSPL_CONST_DB - 20.0 * math.log10(f_mhz))
    d_km = 10.0 ** (rhs / 20.0)
    return d_km / KM_PER_NMI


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

        self.inputs = {
            "Transmit power (W)": tk.StringVar(value="1.0"),
            "Tx antenna gain (dBi)": tk.StringVar(value="10"),
            "Tx cable loss (dB)": tk.StringVar(value="1"),
            "Frequency (MHz)": tk.StringVar(value="915"),
            "Rx antenna gain (dBi)": tk.StringVar(value="10"),
            "Rx cable loss (dB)": tk.StringVar(value="1"),
            "Rx min sensitivity (dBm)": tk.StringVar(value="-100"),
            "User distance (nmi)": tk.StringVar(value="50"),
            "Noise bandwidth (kHz)": tk.StringVar(value="125"),
            "Rx noise figure (dB)": tk.StringVar(value="6"),
            "Antenna noise temp (K)": tk.StringVar(value="290"),
            "Required SNR (dB)": tk.StringVar(value="10"),
            "Misc/fade loss (dB)": tk.StringVar(value="0"),
            "Design margin (dB)": tk.StringVar(value="20"),
        }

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
            tx_w = self._parse("Transmit power (W)")
            tx_gain = self._parse("Tx antenna gain (dBi)")
            tx_loss = self._parse("Tx cable loss (dB)")
            f_mhz = self._parse("Frequency (MHz)")
            rx_gain = self._parse("Rx antenna gain (dBi)")
            rx_loss = self._parse("Rx cable loss (dB)")
            rx_sens = self._parse("Rx min sensitivity (dBm)")
            user_nmi = self._parse("User distance (nmi)")
            bw_khz = self._parse("Noise bandwidth (kHz)")
            nf_db = self._parse("Rx noise figure (dB)")
            t_ant_k = self._parse("Antenna noise temp (K)")
            snr_req = self._parse("Required SNR (dB)")
            misc_loss = self._parse("Misc/fade loss (dB)")
            design_margin = self._parse("Design margin (dB)")
            if f_mhz <= 0:
                raise ValueError("Frequency must be > 0.")
            if user_nmi <= 0:
                raise ValueError("User distance must be > 0.")
            if bw_khz <= 0:
                raise ValueError("Noise bandwidth must be > 0.")
            if nf_db < 0:
                raise ValueError("Noise figure must be >= 0 dB.")
            if t_ant_k < 0:
                raise ValueError("Antenna noise temperature must be >= 0 K.")
            if rx_loss < 0:
                raise ValueError("Rx cable loss must be >= 0 dB (passive line in the noise model).")
            pt_dbm = w_to_dbm(tx_w)
            if rx_input_noise_temp_k(t_ant_k, rx_loss, nf_db) <= 0:
                raise ValueError("Total noise temperature is 0 K (T_A = 0 K, NF = 0 dB, "
                                 "Rx loss = 0 dB): SNR is undefined. Raise at least one.")
        except Exception as e:
            messagebox.showerror("Input error", str(e))
            return

        # --- Link budget (all dB / dBm) ---------------------------------------
        # EIRP = P_t + G_t - L_t; received power at the receiver input, Friis [2]:
        #   P_r(d) = EIRP - L_misc - L_bf(f, d) + G_r - L_rx
        eirp_dbm = pt_dbm + tx_gain - tx_loss
        # Noise referred to the receiver input: N = k T_in B [3], [4]
        t_in_k = rx_input_noise_temp_k(t_ant_k, rx_loss, nf_db)
        n_dbm = noise_power_dbm(t_in_k, bw_khz * 1e3)
        # Sensitivity implied by the noise model: S = N + SNR_req
        sens_derived = n_dbm + snr_req

        # Distances: SNR = SNR_req + design margin, and SNR = SNR_req (link closure)
        dm_nmi = distance_for_pr_nmi(eirp_dbm, f_mhz, rx_gain, rx_loss, misc_loss,
                                     n_dbm + snr_req + design_margin)
        close_nmi = distance_for_pr_nmi(eirp_dbm, f_mhz, rx_gain, rx_loss, misc_loss,
                                        sens_derived)

        # X range scales with the user distance: +10 nmi of headroom for longer
        # links, 2x the user distance for short ones (< 10 nmi) so the marker is
        # not squashed against the left edge. The design-margin point is included
        # only if it is within DM_MAX_FACTOR x the user distance.
        if user_nmi >= 10.0:
            xmax_nmi = max(user_nmi + 10.0, 1.2 * user_nmi)
        else:
            xmax_nmi = 2.0 * user_nmi
        if dm_nmi <= DM_MAX_FACTOR * user_nmi:
            xmax_nmi = max(xmax_nmi, 1.05 * dm_nmi)
        # Start below every marker so np.interp never clamps to the first sample.
        # Floor at 1e-4 nmi (~0.6 ft) so log10(d) stays finite.
        xmin_nmi = max(1e-4, min(0.1, 0.5 * user_nmi, 0.5 * dm_nmi))
        d_nmi = np.linspace(xmin_nmi, xmax_nmi, 1200)
        dm_in_range = xmin_nmi <= dm_nmi <= xmax_nmi
        d_km = d_nmi * KM_PER_NMI

        Lfs = fspl_db(f_mhz, d_km)
        pr_dbm = eirp_dbm - misc_loss - Lfs + rx_gain - rx_loss
        snr_db = pr_dbm - n_dbm           # SNR at the receiver input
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
