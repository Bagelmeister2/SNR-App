"""Headless checks of the shared plotting layer (Agg backend, no Tk)."""
import matplotlib

matplotlib.use("Agg")
import numpy as np
import pytest
from matplotlib.backend_bases import MouseEvent
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg

import linkcore as lc
import plotting


def _fig():
    fig = Figure(figsize=(9, 4.8), dpi=100)
    FigureCanvasAgg(fig)
    return fig


@pytest.mark.parametrize("mode, view, offset", [
    ("simple", "margin", 0.0),
    ("simple", "snr", 0.0),        # Simple has no SNR; always the margin axis
    ("advanced", "margin", 0.0),
    ("advanced", "snr", 10.0),     # bands shift up by SNR_req
])
def test_band_edges_at_zero_and_design_margin(mode, view, offset):
    b = lc.budget(lc.LinkParams(), mode)
    spec = plotting.view_spec(b, view)
    assert plotting.band_edges(b, spec) == pytest.approx((offset, offset + 20.0))


def test_curve_matches_budget_in_each_view():
    b = lc.budget(lc.LinkParams(), "advanced")
    for view, fn in (("margin", b.margin_db), ("snr", b.snr_db)):
        st = plotting.draw_link_plot(_fig(), b, view=view)
        assert st.y_db == pytest.approx(fn(st.d_nmi))


def test_log_axis_uses_geometric_grid():
    b = lc.budget(lc.LinkParams(), "simple")
    st = plotting.draw_link_plot(_fig(), b, log_x=True)
    assert st.ax.get_xscale() == "log"
    r = st.d_nmi[1:] / st.d_nmi[:-1]
    assert r == pytest.approx(np.full_like(r, r[0]))


def test_sweep_adds_two_curves_shifted_3_db():
    b = lc.budget(lc.LinkParams(), "simple")
    st = plotting.draw_link_plot(_fig(), b, sweep=True)
    ys = [ln.get_ydata() for ln in st.ax.get_lines() if ln.get_linestyle() == "--"
          and len(ln.get_ydata()) == len(st.d_nmi)]
    assert len(ys) == 2
    assert ys[0] - st.y_db == pytest.approx(np.full(len(st.d_nmi), 3.0))
    assert ys[1] - st.y_db == pytest.approx(np.full(len(st.d_nmi), -3.0))


def test_readout_starts_at_user_distance_and_snaps_to_curve():
    b = lc.budget(lc.LinkParams(), "simple")
    moves = []
    st = plotting.draw_link_plot(_fig(), b, on_move=lambda x, y: moves.append((x, y)))
    r = st.readout
    assert r.x == pytest.approx(50.0)
    assert r.y == pytest.approx(float(b.margin_db(50.0)))
    r.move_to(20.0)
    assert (r.x, r.y) == pytest.approx((20.0, float(b.margin_db(20.0))), abs=1e-3)
    assert "20.00 nmi" in r.label.get_text()
    assert moves[-1] == pytest.approx((r.x, r.y))
    r.move_to(1e6)  # clamps to the plotted range
    assert r.x == pytest.approx(st.d_nmi[-1])


def test_dragging_the_label_moves_the_readout():
    b = lc.budget(lc.LinkParams(), "simple")
    fig = _fig()
    st = plotting.draw_link_plot(fig, b)
    fig.canvas.draw()
    r, ax, c = st.readout, st.ax, fig.canvas
    bb = r.label.get_window_extent()
    cx, cy = (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2
    grab_dx = cx - ax.transData.transform((r.x, r.y))[0]
    MouseEvent("button_press_event", c, cx, cy, button=1)._process()
    assert r.dragging
    tx = ax.transData.transform((20.0, 0.0))[0]
    MouseEvent("motion_notify_event", c, tx + grab_dx, cy - 30)._process()
    MouseEvent("button_release_event", c, tx + grab_dx, cy - 30, button=1)._process()
    assert not r.dragging
    assert r.x == pytest.approx(20.0, abs=0.1)  # within one pixel
    assert r.y == pytest.approx(float(b.margin_db(r.x)))


def test_marker_position_is_kept_on_redraw():
    b = lc.budget(lc.LinkParams(), "advanced")
    st = plotting.draw_link_plot(_fig(), b, marker_nmi=12.5)
    assert st.readout.x == pytest.approx(12.5)


def test_summary_and_hover_text():
    b = lc.budget(lc.LinkParams(), "advanced")
    txt = plotting.summary_text(b, 50.0)
    assert "792.23" in txt and "-117.0 dBm" in txt and "+24.0" in txt
    assert "-0.0" not in txt
    assert "SNR = 34.0 dB" in plotting.hover_text(b, 50.0)
    s = lc.budget(lc.LinkParams(), "simple")
    assert "353.63" in plotting.summary_text(s, 50.0)
    assert "SNR" not in plotting.hover_text(s, 50.0)


def test_summary_lines_fit_panel_width():
    # Worst-case widths: long numbers in every field
    p = lc.LinkParams(tx_power_w=1000.0, freq_mhz=12345.678, user_dist_nmi=5000.0,
                      rx_sens_dbm=-140.0, noise_bw_khz=20000.0, t_ant_k=15000.0)
    for mode in lc.MODES:
        b = lc.budget(p, mode)
        width = max(len(line) for line in plotting.summary_text(b, 1234.5).splitlines())
        assert width <= plotting.SUMMARY_WIDTH


def test_readout_dot_is_not_clipped_at_plot_edge():
    b = lc.budget(lc.LinkParams(), "simple")
    st = plotting.draw_link_plot(_fig(), b, marker_nmi=0.0)
    assert st.readout.x == pytest.approx(st.d_nmi[0])
    assert st.readout.dot.get_clip_on() is False
