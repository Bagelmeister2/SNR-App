"""CSV and interactive-figure export, headless."""
import csv

import matplotlib

matplotlib.use("Agg")
import numpy as np
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

import export
import linkcore as lc
import plotting


def _plot(mode, view="margin", **kw):
    fig = Figure(figsize=(9, 4.8))
    FigureCanvasAgg(fig)
    b = lc.budget(lc.LinkParams(**kw), mode)
    return fig, b, plotting.draw_link_plot(fig, b, view=view)


def _read(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.reader(fh))


def _table(rows):
    i = max(k for k, r in enumerate(rows) if r and r[0] == "distance_nmi")
    return rows[i], np.array([[float(v) for v in r] for r in rows[i + 1:]])


@pytest.mark.parametrize("mode", lc.MODES)
def test_csv_curve_table_matches_budget(tmp_path, mode):
    fig, b, st = _plot(mode)
    path = tmp_path / "out.csv"
    export.write_csv(path, b, st.d_nmi, 50.0)
    header, t = _table(_read(path))
    assert len(t) == len(st.d_nmi)
    col = {h: t[:, i] for i, h in enumerate(header)}
    assert col["distance_km"] == pytest.approx(col["distance_nmi"] * lc.KM_PER_NMI, rel=1e-5)
    assert col["margin_dB"] == pytest.approx(b.margin_db(col["distance_nmi"]), abs=1e-3)
    assert col["Pr_dBm"] == pytest.approx(b.pr_dbm(col["distance_nmi"]), abs=1e-3)
    if mode == "advanced":
        assert col["SNR_dB"] == pytest.approx(b.snr_db(col["distance_nmi"]), abs=1e-3)
    else:
        assert "SNR_dB" not in col


def test_csv_budget_section_sums_to_pr(tmp_path):
    fig, b, st = _plot("advanced", pol_mode="lin_circ", tx_point_err_deg=5, tx_bw3_deg=10)
    path = tmp_path / "out.csv"
    export.write_csv(path, b, st.d_nmi, 50.0)
    rows = _read(path)
    start = next(k for k, r in enumerate(rows) if r and r[0].startswith("Budget at"))
    items = []
    for r in rows[start + 1:]:
        if not r:
            break
        items.append((r[0], float(r[1])))
    i_pr = [n for n, _ in items].index("= P_r (dBm)")
    assert sum(v for _, v in items[:i_pr]) == pytest.approx(items[i_pr][1], abs=1e-3)
    labels = [n for n, _ in items]
    assert "- L_pol" in labels and "- L_point,t" in labels
    results = {r[0]: r[1] for r in rows if len(r) == 3}
    assert float(results["L_pol"]) == pytest.approx(3.0103, abs=1e-4)
    assert float(results["L_point,t"]) == pytest.approx(3.0)


def test_csv_simple_lists_only_simple_inputs(tmp_path):
    fig, b, st = _plot("simple")
    path = tmp_path / "out.csv"
    export.write_csv(path, b, st.d_nmi, 50.0)
    names = [r[0] for r in _read(path) if len(r) == 2]
    assert "Cable loss, total (dB)" in names
    assert "Rx noise figure (dB)" not in names


def test_interactive_round_trip(tmp_path):
    fig, b, st = _plot("advanced", view="snr")
    path = tmp_path / ("plot" + export.INTERACTIVE_EXT)
    export.write_interactive(path, fig, st.d_nmi, st.y_db, st.spec, 20.0)
    payload = export.read_interactive(path)
    fig2 = payload["figure"]
    FigureCanvasAgg(fig2)
    fig2.canvas.draw()  # renders after unpickling
    ax = fig2.axes[0]
    main = [ln for ln in ax.get_lines() if ln.get_label() == "SNR = Pr − N"][0]
    assert main.get_ydata() == pytest.approx(st.y_db)
    assert payload["y_db"] == pytest.approx(st.y_db)
    assert payload["value_name"] == "SNR" and payload["marker_nmi"] == 20.0


def test_open_plot_reattaches_one_readout(tmp_path):
    import matplotlib.pyplot as plt
    import open_plot

    fig, b, st = _plot("simple")
    path = tmp_path / ("plot" + export.INTERACTIVE_EXT)
    export.write_interactive(path, fig, st.d_nmi, st.y_db, st.spec, 12.0)
    fig2, readout = open_plot.attach(export.read_interactive(path))
    tagged = [a for a in list(fig2.axes[0].lines) + list(fig2.axes[0].texts)
              if a.get_gid() == plotting.READOUT_GID]
    assert len(tagged) == 2          # one dot + one label, the stale pair removed
    assert readout.x == pytest.approx(12.0)
    assert readout.y == pytest.approx(float(b.margin_db(12.0)), abs=1e-3)
    plt.close("all")


def test_read_interactive_rejects_other_pickles(tmp_path):
    import pickle
    path = tmp_path / "x.mplfig"
    path.write_bytes(pickle.dumps({"format": "other"}))
    with pytest.raises(ValueError):
        export.read_interactive(path)


# --- Interactive HTML --------------------------------------------------------------
def _html_data(path):
    import json
    import re
    page = path.read_text(encoding="utf-8")
    m = re.search(r"const D = (.*?);\n\(function", page, re.S)
    return page, json.loads(m.group(1).replace("<\\/", "</"))


@pytest.mark.parametrize("mode, view", [("simple", "margin"), ("advanced", "margin"),
                                        ("advanced", "snr")])
def test_html_curve_matches_budget(tmp_path, mode, view):
    b = lc.budget(lc.LinkParams(), mode)
    path = tmp_path / "plot.html"
    export.write_html(path, b, view=view)
    page, data = _html_data(path)
    d = np.array(data["d"])
    off = plotting.view_spec(b, view).offset_db
    assert data["y"] == pytest.approx(b.margin_db(d) + off, abs=1e-3)
    assert data["pr"] == pytest.approx(b.pr_dbm(d), abs=1e-3)
    assert d[data["marker_index"]] == pytest.approx(50.0, rel=0.01)
    assert page.lstrip().startswith("<!DOCTYPE html>") and "http" not in page.split("<script>")[1]


def test_html_budget_at_every_distance_sums_to_pr(tmp_path):
    b = lc.budget(lc.LinkParams(pol_mode="lin_circ"), "advanced")
    path = tmp_path / "plot.html"
    export.write_html(path, b, marker_nmi=20.0)
    _, data = _html_data(path)
    names, values = data["items"]["names"], np.array(data["items"]["values"])
    i_pr = names.index("= P_r (dBm)")
    for k in (0, data["marker_index"], len(data["d"]) - 1):
        assert values[:i_pr, k].sum() == pytest.approx(values[i_pr, k], abs=0.02)
        assert values[-1, k] == pytest.approx(float(b.margin_db(data["d"][k])), abs=0.01)


def test_html_options_and_log_axis(tmp_path):
    b = lc.budget(lc.LinkParams(), "simple")
    path = tmp_path / "plot.html"
    export.write_html(path, b, log_x=True, sweep=True)
    _, data = _html_data(path)
    assert data["log_x"] is True
    d = np.array(data["d"])
    assert d[1:] / d[:-1] == pytest.approx(np.full(len(d) - 1, d[1] / d[0]), rel=1e-4)
    sweeps = [s for s in data["series"] if s["name"] == "sweep"]
    assert len(sweeps) == 2
    assert np.array(sweeps[0]["y"]) - np.array(data["y"]) == pytest.approx(
        np.full(len(d), 3.0), abs=1e-3)
