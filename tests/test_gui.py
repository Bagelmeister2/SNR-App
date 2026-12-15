"""Live Tk layout checks at the default window size. Skipped when tkinter or a
display is unavailable (CI runs them under Xvfb)."""
import os

import pytest

tk = pytest.importorskip("tkinter")
if not os.environ.get("DISPLAY") and os.name != "nt":
    pytest.skip("no display", allow_module_level=True)

import SNRvsDistance  # noqa: E402


def _walk(w):
    for c in w.winfo_children():
        yield c
        yield from _walk(c)


@pytest.fixture
def app():
    try:
        a = SNRvsDistance.App()
    except tk.TclError as e:
        pytest.skip(f"Tk unavailable: {e}")
    a.geometry("1100x720")
    yield a
    a.destroy()


@pytest.mark.parametrize("mode", ["simple", "advanced"])
def test_no_control_is_squeezed_at_default_size(app, mode):
    app.mode.set(mode)
    app.on_mode()
    app.on_plot()
    app.update()
    squeezed = [(c.winfo_class(), c.cget("text"), c.winfo_width(), c.winfo_reqwidth())
                for c in _walk(app)
                if c.winfo_class() in ("TButton", "TRadiobutton", "TCheckbutton")
                and c.winfo_ismapped() and c.winfo_width() < c.winfo_reqwidth()]
    assert squeezed == []


def test_snr_view_button_is_clickable_in_advanced_mode(app):
    app.mode.set("advanced")
    app.on_mode()
    app.update()
    snr = [c for c in _walk(app) if c.winfo_class() == "TRadiobutton" and c.cget("text") == "SNR"]
    assert len(snr) == 1 and snr[0].winfo_ismapped()
    assert snr[0].winfo_width() >= snr[0].winfo_reqwidth()


def test_info_panel_scrolls_to_last_budget_line(app):
    app.mode.set("advanced")
    app.on_mode()
    app.on_plot()
    app.update()
    assert app.info_scroll.winfo_ismapped()
    assert app.info.yview()[1] < 1.0          # content is taller than the panel ...
    app.info.see("end")
    app.update()
    assert app.info.get("end-1c linestart", "end-1c").strip().startswith("= Margin")
    assert app.info.dlineinfo("end-1c linestart") is not None  # ... and the last line is reachable


def _input_frames(app):
    return [c for c in _walk(app.inputs_frame) if c.winfo_class() == "TLabelframe"]


def _assert_inputs_fit(app):
    """Every input group is shown at its full requested width and inside the window."""
    width = app.winfo_width()
    frames = _input_frames(app)
    assert frames
    bad = []
    for f in frames:
        right = f.winfo_rootx() - app.winfo_rootx() + f.winfo_width()
        if not f.winfo_ismapped() or f.winfo_width() < f.winfo_reqwidth() or right > width:
            bad.append((f.cget("text"), f.winfo_ismapped(), f.winfo_width(), f.winfo_reqwidth(), right))
    assert bad == [], f"at {width} px: (group, mapped, width, reqwidth, right edge) {bad}"


@pytest.mark.parametrize("width", [1100, 800])
@pytest.mark.parametrize("mode", ["simple", "advanced"])
def test_every_input_group_fits_at_full_width(app, mode, width):
    app.geometry(f"{width}x720")
    app.mode.set(mode)
    app.on_mode()
    app.update()
    assert app.winfo_width() == width
    _assert_inputs_fit(app)


def test_inputs_reflow_when_the_window_is_resized(app):
    app.mode.set("advanced")
    app.on_mode()
    app.update()
    rows_wide = len({f.winfo_y() for f in _input_frames(app)})
    app.geometry("800x720")
    app.update()
    _assert_inputs_fit(app)
    assert len({f.winfo_y() for f in _input_frames(app)}) > rows_wide
    app.geometry("1100x720")
    app.update()
    _assert_inputs_fit(app)
    assert len({f.winfo_y() for f in _input_frames(app)}) == rows_wide


def test_advanced_inputs_use_two_rows_at_default_width(app):
    app.mode.set("advanced")
    app.on_mode()
    app.update()
    assert len({f.winfo_y() for f in _input_frames(app)}) == 2


def test_polarization_choice_changes_the_budget(app):
    app.mode.set("advanced")
    app.on_mode()
    app.vars["pol_mode"].set(SNRvsDistance.lc.POL_MODES["lin_circ"])
    app.on_plot()
    assert app._budget.losses["pol"] == pytest.approx(3.0103, abs=1e-4)


@pytest.mark.parametrize("ext", ["csv", "mplfig", "html", "png", "pdf"])
def test_export_writes_each_format(app, tmp_path, monkeypatch, ext):
    app.on_plot()
    path = tmp_path / f"out.{ext}"
    monkeypatch.setattr(SNRvsDistance.filedialog, "asksaveasfilename", lambda **k: str(path))
    shown = []
    monkeypatch.setattr(SNRvsDistance.messagebox, "showinfo", lambda *a: shown.append(a))
    monkeypatch.setattr(SNRvsDistance.messagebox, "showerror",
                        lambda *a: pytest.fail(f"export error: {a}"))
    app.on_save()
    assert path.stat().st_size > 0 and shown


@pytest.mark.parametrize("mode", ["simple", "advanced"])
def test_info_panel_keeps_its_width_after_hide_and_show(app, mode):
    app.mode.set(mode)
    app.on_mode()
    app.on_plot()
    app.update()
    width = app.panel.winfo_width()
    app.toggle_panel()
    app.update()
    assert not app.panel.winfo_ismapped()
    app.toggle_panel()
    app.update()
    assert app.panel.winfo_ismapped()
    assert app.panel.winfo_width() == width
    assert app.panel.winfo_width() >= app.panel.winfo_reqwidth()
