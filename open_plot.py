"""Open an interactive plot exported from SNR-App (.mplfig).

Usage:  py open_plot.py snr_plot.mplfig

Opens a matplotlib window with the standard zoom/pan/save toolbar and the
draggable readout re-attached. Only open files you or a trusted colleague made:
.mplfig files are Python pickles, which can run code when loaded.
"""
import sys

import matplotlib.pyplot as plt

import export
import plotting


def attach(payload):
    """Put a pickled figure into a new pyplot window and re-attach the readout.
    Returns (figure, readout)."""
    fig = payload["figure"]
    dummy = plt.figure()                 # borrow a window manager from pyplot
    manager = dummy.canvas.manager
    manager.canvas.figure = fig
    fig.set_canvas(manager.canvas)
    ax = fig.axes[0]
    for artist in list(ax.lines) + list(ax.texts):
        if artist.get_gid() == plotting.READOUT_GID:
            artist.remove()               # the stored readout is static; replace it
    spec = plotting.ViewSpec(0.0, "", payload["value_name"], "")
    readout = plotting.DraggableReadout(
        ax, payload["d_nmi"], payload["y_db"], payload["marker_nmi"],
        lambda x, y: plotting.fmt_readout(spec, x, y))
    return fig, readout


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    _fig, _readout = attach(export.read_interactive(argv[1]))  # keep the readout alive
    plt.show()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
