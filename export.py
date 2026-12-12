"""Exports that are not plain images: CSV (inputs, results, budget, curve data)
and an interactive matplotlib figure file. No Tk; testable headless.

Image formats (PNG, JPEG, PDF, SVG) are written by Figure.savefig in the app.
"""
from __future__ import annotations

import csv
import html
import json
import datetime as _dt
import pickle
from dataclasses import fields
from pathlib import Path

import numpy as np

import linkcore as lc

INTERACTIVE_EXT = ".mplfig"
INTERACTIVE_FORMAT = "snr-app-mplfig-1"


def _input_rows(p: lc.LinkParams, mode: str):
    simple_names = {"tx_power_w", "tx_gain_dbi", "freq_mhz", "user_dist_nmi",
                    "rx_gain_dbi", "rx_sens_dbm"}
    for f in fields(p):
        name = f.name
        if mode == "simple" and name not in simple_names:
            continue
        value = getattr(p, name)
        if name in lc.CHOICE_FIELDS:
            value = lc.CHOICE_FIELDS[name][value]
        yield [lc.FIELD_LABELS[name], value]
    if mode == "simple":
        yield ["Cable loss, total (dB)", p.cable_loss_total_db]


def csv_rows(b: lc.LinkBudget, d_nmi, marker_nmi: float, view: str = "margin"):
    """All CSV rows as lists. Sections are separated by an empty row so the file
    opens cleanly in Excel or MATLAB readcell; the curve table is last."""
    p = b.params
    km = lc.KM_PER_NMI
    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    rows = [["SNR-App export", now], ["Mode", b.mode], ["Y axis view", view], [],
            ["Input", "Value"]]
    rows += list(_input_rows(p, b.mode))
    rows += [[], ["Result", "Value", "Unit"],
             ["P_t", round(b.pt_dbm, 4), "dBm"],
             ["EIRP (boresight)", round(b.eirp_dbm, 4), "dBm"]]
    if b.mode == "advanced":
        rows += [["L_pol", round(b.losses["pol"], 4), "dB"],
                 ["L_point,t", round(b.losses["point_tx"], 4), "dB"],
                 ["L_point,r", round(b.losses["point_rx"], 4), "dB"],
                 ["T_in", round(b.t_in_k, 3), "K"],
                 ["N", round(b.n_dbm, 4), "dBm"]]
    rows += [["Margin reference (S or N+SNR_req)", round(b.ref_dbm, 4), "dBm"],
             ["Design margin", b.design_margin_db, "dB"],
             ["Closure distance (M = 0)", round(b.closure_nmi, 4), "nmi"],
             ["Closure distance (M = 0)", round(b.closure_nmi * km, 4), "km"],
             ["Design-margin distance", round(b.dm_nmi, 4), "nmi"],
             ["Design-margin distance", round(b.dm_nmi * km, 4), "km"]]
    for note in b.notes:
        rows.append(["Note", note, ""])
    rows += [[], [f"Budget at {marker_nmi:.4f} nmi", "dB or dBm"]]
    rows += [[name, round(val, 4)] for name, val in b.line_items(marker_nmi)]

    d = np.asarray(d_nmi, dtype=float)
    pr = b.pr_dbm(d)
    lbf = lc.fspl_db(p.freq_mhz, d * km)
    header = ["distance_nmi", "distance_km", "L_bf_dB", "Pr_dBm", "margin_dB"]
    cols = [d, d * km, lbf, pr, pr - b.ref_dbm]
    if b.mode == "advanced":
        header += ["SNR_dB", "Pr_minus_entered_S_dB"]
        cols += [pr - b.n_dbm, pr - p.rx_sens_dbm]
    rows += [[], header]
    rows += [[f"{v:.6g}" for v in row] for row in np.column_stack(cols)]
    return rows


def write_csv(path, b: lc.LinkBudget, d_nmi, marker_nmi: float, view: str = "margin"):
    # utf-8-sig: Excel then reads the non-ASCII labels (ψ, –) correctly
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        csv.writer(fh).writerows(csv_rows(b, d_nmi, marker_nmi, view))


def write_interactive(path, fig, d_nmi, y_db, readout_spec, marker_nmi: float):
    """Save the figure as a pickled matplotlib Figure (like a MATLAB .fig file).

    open_plot.py reopens it in a matplotlib window with zoom/pan and re-attaches
    the draggable readout from the stored curve data. Pickle files can run code
    when loaded: only open files you or a trusted colleague made.
    """
    payload = {
        "format": INTERACTIVE_FORMAT,
        "figure": fig,
        "d_nmi": np.asarray(d_nmi),
        "y_db": np.asarray(y_db),
        "value_name": readout_spec.value_name,
        "marker_nmi": float(marker_nmi),
    }
    with open(path, "wb") as fh:
        pickle.dump(payload, fh)


def read_interactive(path) -> dict:
    with open(path, "rb") as fh:
        payload = pickle.load(fh)  # noqa: S301  (trusted local file, see docstring)
    if not isinstance(payload, dict) or payload.get("format") != INTERACTIVE_FORMAT:
        raise ValueError("Not an SNR-App interactive plot file.")
    return payload


# --- Interactive HTML -----------------------------------------------------------
HTML_TEMPLATE = Path(__file__).with_name("html_template.html")
_MPL = {"C0": "#1f77b4", "C4": "#9467bd"}


def html_payload(b: lc.LinkBudget, *, view="margin", log_x=False, sweep=False,
                 marker_nmi=None) -> dict:
    """Everything the HTML page draws, computed from the budget with the same rules
    as plotting.draw_link_plot (so the page matches the app's plot)."""
    import plotting  # local: plotting imports matplotlib

    p = b.params
    spec = plotting.view_spec(b, view)
    off = spec.offset_db
    xmin, xmax = lc.plot_range_nmi(p.user_dist_nmi, b.dm_nmi)
    d = lc.distance_grid(xmin, xmax, log=log_x)
    pr = b.pr_dbm(d)
    y = pr - b.ref_dbm + off
    lo_edge, hi_edge = plotting.band_edges(b, spec)
    ylo = min(float(y.min()), lo_edge - 10.0)
    yhi = max(float(y.max()), hi_edge + 5.0)
    pad = 0.04 * (yhi - ylo)
    ylo, yhi = ylo - pad, yhi + pad

    def r(a):
        return [round(float(v), 4) for v in a]

    series = [{"name": spec.curve_label, "y": r(y), "color": _MPL["C0"], "dash": [], "width": 2}]
    legend = []
    if sweep:
        what = "S" if b.mode == "simple" else "SNR_req"
        for s in (lc.SWEEP_DB, -lc.SWEEP_DB):
            series.append({"name": "sweep", "y": r(y + s), "color": _MPL["C0"],
                           "dash": [5, 4], "width": 0.9})
        legend.append({"kind": "thin", "label": f"{what} ∓ {lc.SWEEP_DB:g} dB",
                       "color": _MPL["C0"], "dashed": True})
    if b.mode == "advanced":
        series.append({"name": "Pr − S (entered S)", "y": r(pr - p.rx_sens_dbm),
                       "color": "#737373", "dash": [2, 3], "width": 0.9})
        legend.append({"kind": "thin", "label": "Pr − S (entered S)", "color": "#737373",
                       "dashed": True})
    bands = [{"y0": -1e9, "y1": lo_edge, "color": plotting.BAND_COLORS["red"]},
             {"y0": lo_edge, "y1": hi_edge, "color": plotting.BAND_COLORS["amber"]},
             {"y0": max(lo_edge, hi_edge), "y1": 1e9, "color": plotting.BAND_COLORS["green"]}]
    band_labels = (["M < 0: link does not close", f"0 ≤ M < {b.design_margin_db:g} dB",
                    f"M ≥ {b.design_margin_db:g} dB design margin"] if spec.value_name == "M" else
                   [f"SNR < {lo_edge:g} dB (required)", f"{lo_edge:g} ≤ SNR < {hi_edge:g} dB",
                    f"SNR ≥ {hi_edge:g} dB (req. + design margin)"])
    legend = ([{"kind": "band", "label": t, "color": bd["color"]}
               for t, bd in zip(band_labels, bands)]
              + [{"kind": "line", "label": spec.curve_label, "color": _MPL["C0"], "dashed": False}]
              + legend)
    vlines = []
    if xmin <= b.closure_nmi <= xmax:
        vlines.append({"x": b.closure_nmi, "color": plotting.BAND_COLORS["red"], "dash": [6, 4]})
        legend.append({"kind": "thin", "label": f"Closes @ {b.closure_nmi:.2f} nmi",
                       "color": plotting.BAND_COLORS["red"], "dashed": True})
    if xmin <= b.dm_nmi <= xmax:
        vlines.append({"x": b.dm_nmi, "color": plotting.BAND_COLORS["green"], "dash": [2, 3]})
        legend.append({"kind": "thin", "label": f"Design margin @ {b.dm_nmi:.2f} nmi",
                       "color": plotting.BAND_COLORS["green"], "dashed": True})
    vlines.append({"x": p.user_dist_nmi, "color": _MPL["C4"], "dash": [8, 3, 2, 3]})
    legend.append({"kind": "thin", "label": f"User dist. @ {p.user_dist_nmi:.2f} nmi",
                   "color": _MPL["C4"], "dashed": True})

    # Line-item budget at every grid distance, so the page can show it at the marker
    per_d = [b.line_items(float(di)) for di in d]
    names = [n for n, _ in per_d[0]]
    values = [[round(item[k][1], 3) for item in per_d] for k in range(len(names))]

    x0 = p.user_dist_nmi if marker_nmi is None else marker_nmi
    marker_index = int(np.argmin(np.abs(d - x0)))
    title = {"M": "Link Margin over Distance — Free-Space Path Loss",
             "SNR": "SNR over Distance — Free-Space Path Loss"}[spec.value_name]
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return {
        "title": title,
        "subtitle": f"SNR-App export, {b.mode} mode, {stamp}",
        "xlabel": "Distance (nmi)", "ylabel": spec.ylabel, "log_x": bool(log_x),
        "d": [float(f"{v:.6g}") for v in d], "y": r(y), "pr": r(pr),
        "ref_dbm": b.ref_dbm, "n_dbm": b.n_dbm,
        "series": series, "bands": bands, "vlines": vlines, "legend": legend,
        "xlim": [float(d[0]), float(d[-1])], "ylim": [ylo, yhi],
        "value_name": spec.value_name, "marker_index": marker_index,
        "items": {"names": names, "values": values},
        # the page shows the budget at the marker itself; keep inputs and distances
        "summary": plotting.summary_text(b, float(d[marker_index])).split("\n\nBUDGET AT MARKER")[0],
    }


def write_html(path, b: lc.LinkBudget, **kwargs):
    """Self-contained interactive HTML plot (no internet or extra packages needed):
    hover readout, draggable marker with the line-item budget, wheel zoom, pan."""
    payload = html_payload(b, **kwargs)
    # "</" is escaped so no data string can close the <script> element
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    page = HTML_TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("__TITLE__", html.escape(payload["title"])).replace("__DATA__", data)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(page)
