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
