"""Shared plotting layer for both app modes. Pure matplotlib (no Tk), so it runs
headless in tests with the Agg backend.

Everything is drawn on one quantity, the margin M(d) = P_r(d) - ref (see
linkcore.LinkBudget), plus a constant offset:
  - "margin" view: y = M. Simple mode is always this view (M = P_r - S);
    Advanced mode gives M = SNR - SNR_req, so both modes share one axis.
  - "snr" view (Advanced only): y = M + SNR_req = SNR = P_r - N, with the margin
    bands shifted up by SNR_req.
The bands therefore sit at the same margin values in every view:
red M < 0 (link does not close), amber 0 <= M < design margin, green M >= design margin.
"""
from __future__ import annotations

import math
import textwrap
from dataclasses import dataclass

import numpy as np

import linkcore as lc

VIEWS = ("margin", "snr")
BAND_ALPHA = 0.12
READOUT_GID = "snr-readout"    # tags the readout artists so a reopened figure can replace them
SUMMARY_WIDTH = 40          # info-panel width in characters; summary lines fit in it
BAND_COLORS = {"red": "#d62728", "amber": "#ff9f1c", "green": "#2ca02c"}


def nmi_to_km(x):
    return x * lc.KM_PER_NMI


def km_to_nmi(x):
    return x / lc.KM_PER_NMI


@dataclass
class ViewSpec:
    offset_db: float      # y = margin + offset
    curve_label: str
    value_name: str       # short name used in the readout
    ylabel: str


def view_spec(b: lc.LinkBudget, view: str) -> ViewSpec:
    if view not in VIEWS:
        raise ValueError(f"Unknown view: {view}")
    if b.mode == "simple":
        return ViewSpec(0.0, "Margin M = Pr − S", "M", "Margin over sensitivity (dB)")
    if view == "margin":
        return ViewSpec(0.0, "Margin M = SNR − SNR_req", "M", "Margin over required SNR (dB)")
    return ViewSpec(b.params.snr_req_db, "SNR = Pr − N", "SNR", "SNR (dB)")


def fmt_readout(spec: ViewSpec, x_nmi: float, y_db: float) -> str:
    sign = "+" if spec.value_name == "M" else ""
    return f"{spec.value_name} {y_db:{sign}.1f} dB\n{x_nmi:.2f} nmi"


class DraggableReadout:
    """The value label itself is the handle: grab the number (or its dot) and drag
    it along the curve. The x position follows the mouse and the y position snaps
    to the curve, so the number always matches the trace."""

    def __init__(self, ax, x_arr, y_arr, x0, formatter, on_move=None):
        self.ax = ax
        self.canvas = ax.figure.canvas
        self.x_arr = np.asarray(x_arr, dtype=float)
        self.y_arr = np.asarray(y_arr, dtype=float)
        self.formatter = formatter
        self.on_move = on_move
        self.dragging = False
        self._grab_dx = 0.0

        x0 = float(np.clip(x0, self.x_arr[0], self.x_arr[-1]))
        y0 = float(np.interp(x0, self.x_arr, self.y_arr))
        # clip_on=False: at the first/last sample the dot sits on the axes edge and
        # would otherwise be cut in half
        (self.dot,) = ax.plot([x0], [y0], marker="o", markersize=7, color="C1",
                              markeredgecolor="white", zorder=6, label="_readout",
                              clip_on=False, gid=READOUT_GID)
        self.label = ax.annotate(
            formatter(x0, y0), xy=(x0, y0), xytext=(9, 9), textcoords="offset points",
            fontsize=9, fontfamily="monospace", zorder=7,
            bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="C1", lw=1.2, alpha=0.95),
            gid=READOUT_GID,
        )
        self.x, self.y = x0, y0
        self._place_label()
        self.cids = [
            self.canvas.mpl_connect("button_press_event", self.on_press),
            self.canvas.mpl_connect("motion_notify_event", self.on_motion),
            self.canvas.mpl_connect("button_release_event", self.on_release),
        ]

    def disconnect(self):
        for cid in self.cids:
            self.canvas.mpl_disconnect(cid)
        self.cids = []

    def _place_label(self):
        # Keep the label inside the axes: flip it left of the dot in the right 30 %
        # of the plot, and below the dot in the top 25 %.
        (ax_x, ax_y) = self.ax.transAxes.inverted().transform(
            self.ax.transData.transform((self.x, self.y)))
        right = ax_x > 0.7
        top = ax_y > 0.75
        self.label.set_position((-9 if right else 9, -9 if top else 9))
        self.label.set_horizontalalignment("right" if right else "left")
        self.label.set_verticalalignment("top" if top else "bottom")

    def hit(self, event) -> bool:
        if event.inaxes != self.ax:
            return False
        if self.label.contains(event)[0]:
            return True
        px, py = self.ax.transData.transform((self.x, self.y))
        return math.hypot(event.x - px, event.y - py) <= 10

    def move_to(self, x_nmi: float):
        x = float(np.clip(x_nmi, self.x_arr[0], self.x_arr[-1]))
        y = float(np.interp(x, self.x_arr, self.y_arr))
        self.x, self.y = x, y
        self.dot.set_data([x], [y])
        self.label.xy = (x, y)
        self.label.set_text(self.formatter(x, y))
        self._place_label()
        if self.on_move is not None:
            self.on_move(x, y)

    def on_press(self, event):
        toolbar = getattr(self.canvas, "toolbar", None)
        if toolbar is not None and toolbar.mode:
            return   # zoom or pan is active in the toolbar; leave the press to it
        if event.button == 1 and self.hit(event):
            self.dragging = True
            # Keep the grab point under the cursor instead of jumping the dot to it
            px, _ = self.ax.transData.transform((self.x, self.y))
            self._grab_dx = event.x - px

    def on_motion(self, event):
        if not self.dragging or event.x is None:
            return
        x_disp = event.x - self._grab_dx
        x_data, _ = self.ax.transData.inverted().transform((x_disp, event.y))
        self.move_to(x_data)
        self.canvas.draw_idle()

    def on_release(self, event):
        self.dragging = False


@dataclass
class PlotState:
    ax: object
    d_nmi: np.ndarray
    y_db: np.ndarray
    spec: ViewSpec
    readout: DraggableReadout
    hover_cid: int | None = None

    def disconnect(self):
        self.readout.disconnect()
        if self.hover_cid is not None:
            self.ax.figure.canvas.mpl_disconnect(self.hover_cid)
            self.hover_cid = None


def band_edges(b: lc.LinkBudget, spec: ViewSpec) -> tuple[float, float]:
    """y values of the red/amber and amber/green band boundaries."""
    return spec.offset_db, spec.offset_db + b.design_margin_db


def draw_link_plot(fig, b: lc.LinkBudget, *, view="margin", log_x=False, sweep=False,
                   marker_nmi=None, on_move=None, on_hover=None) -> PlotState:
    """Clear fig and draw the margin plot for budget b. Returns the live handles."""
    p = b.params
    spec = view_spec(b, view)
    off = spec.offset_db
    xmin, xmax = lc.plot_range_nmi(p.user_dist_nmi, b.dm_nmi)
    d = lc.distance_grid(xmin, xmax, log=log_x)
    y = b.margin_db(d) + off

    fig.clf()
    fig.set_layout_engine("constrained")
    ax = fig.add_subplot(111)
    if log_x:
        ax.set_xscale("log")

    # y limits first, so the bands can fill the visible range exactly
    lo_edge, hi_edge = band_edges(b, spec)
    finite = y[np.isfinite(y)]
    ylo = min(float(finite.min()), lo_edge - 10.0)
    yhi = max(float(finite.max()), hi_edge + 5.0)
    pad = 0.04 * (yhi - ylo)
    ylo, yhi = ylo - pad, yhi + pad

    if spec.value_name == "SNR":
        labels = (f"SNR < {lo_edge:g} dB (required)",
                  f"{lo_edge:g} ≤ SNR < {hi_edge:g} dB",
                  f"SNR ≥ {hi_edge:g} dB (req. + design margin)")
    else:
        labels = ("M < 0: link does not close",
                  f"0 ≤ M < {b.design_margin_db:g} dB",
                  f"M ≥ {b.design_margin_db:g} dB design margin")
    # Bands run 1000 dB past the view so they still fill it after a toolbar zoom-out
    ax.axhspan(ylo - 1e3, lo_edge, color=BAND_COLORS["red"], alpha=BAND_ALPHA, lw=0, label=labels[0])
    if hi_edge > lo_edge:
        ax.axhspan(lo_edge, hi_edge, color=BAND_COLORS["amber"], alpha=BAND_ALPHA, lw=0,
                   label=labels[1])
    ax.axhspan(max(hi_edge, lo_edge), yhi + 1e3, color=BAND_COLORS["green"], alpha=BAND_ALPHA, lw=0,
               label=labels[2])
    ax.set_ylim(ylo, yhi)
    ax.set_xlim(xmin, xmax)

    ax.plot(d, y, color="C0", lw=2.0, label=spec.curve_label, zorder=4)
    if sweep:
        # A 3 dB change in the reference (S or SNR_req) shifts M by 3 dB exactly;
        # in free space that scales range by 10^(3/20) = 1.413 [linkcore refs 1, 2].
        what = "S" if b.mode == "simple" else "SNR_req"
        ax.plot(d, y + lc.SWEEP_DB, color="C0", lw=0.9, ls="--", alpha=0.8,
                label=f"{what} ∓ {lc.SWEEP_DB:g} dB")
        ax.plot(d, y - lc.SWEEP_DB, color="C0", lw=0.9, ls="--", alpha=0.8, label="_sweep_lo")
    if b.mode == "advanced":
        # Cross-check: margin over the entered (datasheet) sensitivity
        ax.plot(d, b.pr_dbm(d) - p.rx_sens_dbm,
                color="0.45", lw=0.9, ls=":", label="Pr − S (entered S)")

    # Closure (M = 0) and design-margin distances
    if xmin <= b.closure_nmi <= xmax:
        ax.axvline(b.closure_nmi, color=BAND_COLORS["red"], ls="--", lw=1.0,
                   label=f"Closes @ {b.closure_nmi:.2f} nmi")
    if xmin <= b.dm_nmi <= xmax:
        ax.axvline(b.dm_nmi, color=BAND_COLORS["green"], ls=":", lw=1.2,
                   label=(f"SNR = req + {b.design_margin_db:g} dB" if spec.value_name == "SNR"
                          else f"M = {b.design_margin_db:g} dB") + f" @ {b.dm_nmi:.2f} nmi")
        ax.plot([b.dm_nmi], [hi_edge], marker="o", color=BAND_COLORS["green"], ms=5, zorder=5)
    ax.axvline(p.user_dist_nmi, color="C4", ls="-.", lw=1.2,
               label=f"User dist. @ {p.user_dist_nmi:.2f} nmi")

    title = {"M": "Link Margin over Distance — Free-Space Path Loss",
             "SNR": "SNR over Distance — Free-Space Path Loss"}[spec.value_name]
    ax.set_title(title)
    ax.set_xlabel("Distance (nmi)")
    ax.set_ylabel(spec.ylabel)
    ax.grid(True, which="both", alpha=0.5)
    # Module-level functions (not lambdas) so the figure can be pickled for export
    ax2 = ax.secondary_xaxis("top", functions=(nmi_to_km, km_to_nmi))
    ax2.set_xlabel("Distance (km)")
    # Figure-level legend in the constrained-layout margin below the axes: it never
    # covers the curve, markers or readout, and the layout makes room for it
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=3, fontsize=8,
               frameon=False, columnspacing=1.2, handlelength=1.8)

    x0 = p.user_dist_nmi if marker_nmi is None else marker_nmi
    readout = DraggableReadout(ax, d, y, x0, lambda x, v: fmt_readout(spec, x, v), on_move)
    state = PlotState(ax=ax, d_nmi=d, y_db=y, spec=spec, readout=readout)

    if on_hover is not None:
        def _hover(event):
            if readout.dragging:
                return
            if event.inaxes != ax or event.xdata is None:
                on_hover(None, None)
                return
            x = float(event.xdata)
            if not (d[0] <= x <= d[-1]):
                on_hover(None, None)
                return
            on_hover(x, float(np.interp(x, d, y)))
        state.hover_cid = fig.canvas.mpl_connect("motion_notify_event", _hover)
    return state


def hover_text(b: lc.LinkBudget, x_nmi) -> str:
    """One-line status readout at a cursor distance."""
    if x_nmi is None:
        return "Hover over the plot for a readout; drag the orange number along the curve."
    pr = float(b.pr_dbm(x_nmi))
    m = pr - b.ref_dbm
    s = (f"d = {x_nmi:.2f} nmi ({x_nmi * lc.KM_PER_NMI:.2f} km)   "
         f"Pr = {pr:.1f} dBm   M = {m:+.1f} dB")
    if b.n_dbm is not None:
        s += f"   SNR = {pr - b.n_dbm:.1f} dB"
    return s


def _neg(x: float) -> float:
    """-x without printing -0.0."""
    return -x if x else 0.0


def summary_text(b: lc.LinkBudget, marker_nmi: float) -> str:
    """Info-panel text: inputs, key distances and the line-item budget at the marker."""
    p = b.params
    km = lc.KM_PER_NMI
    rows = []
    if b.mode == "simple":
        rows += ["LINK (Simple mode)",
                 f"  P_t          {b.pt_dbm:9.1f} dBm ({p.tx_power_w:g} W)",
                 f"  f            {p.freq_mhz:9.3f} MHz",
                 f"  G_t / G_r    {p.tx_gain_dbi:+.1f} / {p.rx_gain_dbi:+.1f} dBi",
                 f"  Cable loss   {p.cable_loss_total_db:9.1f} dB total",
                 f"  S (datasheet){p.rx_sens_dbm:9.1f} dBm",
                 f"  Design M     {b.design_margin_db:9.1f} dB (fixed)"]
    else:
        rows += ["LINK (Advanced mode)",
                 f"  EIRP         {b.eirp_dbm:9.1f} dBm",
                 f"  f            {p.freq_mhz:9.3f} MHz",
                 f"  Tx G / L     {p.tx_gain_dbi:+.1f} / {_neg(p.tx_loss_db):+.1f} dB",
                 f"  Rx G / L     {p.rx_gain_dbi:+.1f} / {_neg(p.rx_loss_db):+.1f} dB",
                 f"  Misc/fade    {_neg(p.misc_loss_db):+9.1f} dB",
                 "ANTENNA LOSSES",
                 f"  Pol. pair    {lc.POL_MODES[p.pol_mode]}",
                 f"  L_pol        {_neg(b.losses['pol']):+9.2f} dB",
                 f"  L_point,t    {_neg(b.losses['point_tx']):+9.2f} dB",
                 f"  L_point,r    {_neg(b.losses['point_rx']):+9.2f} dB",
                 "NOISE",
                 f"  B            {p.noise_bw_khz:9g} kHz",
                 f"  NF           {p.nf_db:9.1f} dB",
                 f"  T_A          {p.t_ant_k:9g} K",
                 f"  T_in         {b.t_in_k:9.0f} K",
                 f"  N = kT_inB   {b.n_dbm:9.1f} dBm",
                 f"  SNR_req      {p.snr_req_db:9.1f} dB",
                 f"  S=N+SNR_req  {b.ref_dbm:9.1f} dBm",
                 f"  S entered    {p.rx_sens_dbm:9.1f} dBm",
                 f"  Design M     {b.design_margin_db:9.1f} dB"]
    lo, hi = b.sweep_nmi

    def dist_row(label, d):
        return f"  {label:<13}{d:10.2f}{d * km:11.1f}"

    rows += [f"DISTANCES{'nmi':>16}{'km':>11}",
             dist_row("Closes, M=0", b.closure_nmi),
             dist_row(f"M = {b.design_margin_db:g} dB", b.dm_nmi),
             dist_row(f"Ref. +{lc.SWEEP_DB:g} dB", lo),
             dist_row(f"Ref. −{lc.SWEEP_DB:g} dB", hi),
             dist_row("User dist.", p.user_dist_nmi),
             f"  {'M at user':<13}{float(b.margin_db(p.user_dist_nmi)):+10.1f} dB"]
    if b.closure_nmi > 100.0:
        rows.append("  Free space only: no horizon check")
    for note in b.notes:
        rows += textwrap.wrap("! " + note, SUMMARY_WIDTH, initial_indent="  ",
                              subsequent_indent="    ")
    rows += ["", f"BUDGET AT MARKER {marker_nmi:.2f} nmi"]
    for name, val in b.line_items(marker_nmi):
        if name.startswith("="):
            rows.append("  " + "-" * 26)
        rows.append(f"  {name:<18}{(val or 0.0):+8.1f}")
    return "\n".join(rows)
