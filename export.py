"""Exports that are not plain images: CSV (inputs, results, budget, curve data)
and an interactive matplotlib figure file. No Tk; testable headless.

Image formats (PNG, JPEG, PDF, SVG) are written by Figure.savefig in the app.
"""
from __future__ import annotations

import csv
import datetime as _dt
import pickle
from dataclasses import fields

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
