"""SNR and link margin over distance for a free-space RF link (Tk GUI).

All equations live in linkcore.py, with their sources; this file is the UI only.
"""
import math
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import tkinter.font as tkfont
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

import export
import linkcore as lc
import plotting

SAVE_DPI = 300              # 10 x 4.8 in figure -> 3000 x 1440 px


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
    ("Polarization", ["pol_mode", "pol_angle_deg", "xpd_db"]),
    ("Pointing", ["tx_point_err_deg", "tx_bw3_deg", "rx_point_err_deg", "rx_bw3_deg"]),
]
INPUT_PADX = 4         # px left and right of each input group
INPUT_PADY = 2         # px between rows of input groups
ENTRY_CHARS = 8        # number entry width; 8 keeps Advanced at two rows at 1100 px
EXPORT_TYPES = [
    ("PNG image", "*.png"),
    ("JPEG image", "*.jpg *.jpeg"),
    ("PDF", "*.pdf"),
    ("SVG", "*.svg"),
    ("CSV data (inputs, budget, curve)", "*.csv"),
    ("Interactive plot, browser (HTML)", "*.html"),
    ("Interactive plot, matplotlib (open_plot.py)", "*" + export.INTERACTIVE_EXT),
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
        self.vars = {name: tk.StringVar(value=self._fmt_default(defaults, name))
                     for name in lc.FIELD_LABELS}
        self.vars["cable_total"] = tk.StringVar(value=f"{defaults.cable_loss_total_db:g}")
        self.mode = tk.StringVar(value="simple")   # Simple on first run
        self._shown_mode = "simple"
        self.view = tk.StringVar(value="margin")    # Advanced y axis: margin or SNR
        self.log_x = tk.BooleanVar(value=False)
        self.sweep = tk.BooleanVar(value=False)
        self.panel_open = True

        self._plot = None     # plotting.PlotState of the current plot
        self._budget = None   # linkcore.LinkBudget of the current plot
        self._build_ui()
        self._init_plot()

    @staticmethod
    def _fmt_default(defaults, name):
        value = getattr(defaults, name)
        if name in lc.CHOICE_FIELDS:
            return lc.CHOICE_FIELDS[name][value]   # the combobox shows the label
        return f"{value:g}"

    # --- UI ---------------------------------------------------------------
    def _build_ui(self):
        # Named monospace font (Courier New on Windows) so the budget columns line up.
        # A tuple like ("TkFixedFont", 9) would be read as a family name and fall back
        # to a proportional font.
        self.mono = tkfont.nametofont("TkFixedFont").copy()
        self.mono.configure(size=9)
        bar = ttk.Frame(self)
        bar.pack(side=tk.TOP, fill=tk.X, padx=10, pady=(8, 0))
        ttk.Label(bar, text="Mode:").pack(side=tk.LEFT)
        for value, text in (("simple", "Simple"), ("advanced", "Advanced")):
            ttk.Radiobutton(bar, text=text, value=value, variable=self.mode,
                            command=self.on_mode).pack(side=tk.LEFT, padx=4)
        ttk.Button(bar, text="Quit", command=self.destroy).pack(side=tk.RIGHT, padx=4)
        self.panel_btn = ttk.Button(bar, text="Hide info ▸", command=self.toggle_panel)
        self.panel_btn.pack(side=tk.RIGHT, padx=4)
        ttk.Button(bar, text="Export…", command=self.on_save).pack(side=tk.RIGHT, padx=4)
        ttk.Button(bar, text="Plot", command=self.on_plot).pack(side=tk.RIGHT, padx=4)

        # Plot options on their own row, so nothing is squeezed at the default width
        opts = ttk.Frame(self)
        opts.pack(side=tk.TOP, fill=tk.X, padx=10, pady=(4, 0))
        ttk.Label(opts, text="Plot:").pack(side=tk.LEFT)
        ttk.Checkbutton(opts, text="Log distance", variable=self.log_x,
                        command=self._replot).pack(side=tk.LEFT, padx=4)
        ttk.Checkbutton(opts, text=f"±{lc.SWEEP_DB:g} dB sweep", variable=self.sweep,
                        command=self._replot).pack(side=tk.LEFT, padx=4)
        # Advanced-only y-axis choice; packed/unpacked by _build_inputs
        self.view_frame = ttk.Frame(opts)
        ttk.Label(self.view_frame, text="Y axis:").pack(side=tk.LEFT, padx=(8, 2))
        for value, text in (("margin", "Margin (SNR − SNR_req)"), ("snr", "SNR")):
            ttk.Radiobutton(self.view_frame, text=text, value=value, variable=self.view,
                            command=self._replot).pack(side=tk.LEFT, padx=3)

        # Input groups are placed by _reflow, which wraps them onto as many rows as
        # their requested widths need, and re-flows when the window is resized
        self.inputs_frame = ttk.Frame(self)
        self.inputs_frame.pack(side=tk.TOP, fill=tk.X, padx=10, pady=6)
        self._input_boxes = []
        self._flow_key = None
        self.inputs_frame.bind("<Configure>", self._reflow)

        self.banner = ttk.Label(self, text="", foreground="#9a5b00")
        self.banner.pack(side=tk.TOP, fill=tk.X, padx=14)

        self.status = ttk.Label(self, text=plotting.hover_text(None, None), anchor="w",
                                font=self.mono)
        self.status.pack(side=tk.BOTTOM, fill=tk.X, padx=14, pady=(0, 6))

        body = ttk.Frame(self)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=4)
        # Collapsible info panel on the right; packed before the canvas so the
        # canvas takes the remaining width and grows when the panel is hidden.
        self.panel = ttk.Frame(body)
        self.panel.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
        ttk.Label(self.panel, text="Link budget", font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
        # Scrollable text: the full Advanced budget is taller than the panel at the
        # default window size. height=1 keeps the Text from forcing the window taller.
        self.info = tk.Text(self.panel, width=plotting.SUMMARY_WIDTH, height=1, wrap=tk.NONE,
                            font=self.mono, relief=tk.FLAT, borderwidth=0)
        self.info_scroll = ttk.Scrollbar(self.panel, orient="vertical", command=self.info.yview)
        self.info.configure(yscrollcommand=self.info_scroll.set)
        self.info_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.info.configure(state=tk.DISABLED)

        # Constrained layout re-fits title, labels and the legend below the axes on
        # every draw, so nothing is clipped when the window is resized
        self.fig = plt.Figure(figsize=(9, 4.8), dpi=100, layout="constrained")
        plot_frame = ttk.Frame(body)
        self.plot_frame = plot_frame
        plot_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_frame)
        # Standard matplotlib zoom/pan toolbar; the readout ignores clicks while
        # zoom or pan is active
        self.toolbar = NavigationToolbar2Tk(self.canvas, plot_frame, pack_toolbar=False)
        self.toolbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.bind("<Return>", lambda _e: self.on_plot())
        self._build_inputs()

    def toggle_panel(self):
        if self.panel_open:
            self.panel.pack_forget()
            self.panel_btn.configure(text="Show info ◂")
        else:
            # Re-pack ahead of the plot frame, as at startup: pack gives space in
            # packing order, so packed last the panel would get only the leftover width
            self.panel.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0), before=self.plot_frame)
            self.panel_btn.configure(text="Hide info ▸")
        self.panel_open = not self.panel_open

    def _set_info(self, text):
        top = self.info.yview()[0]   # keep the scroll position while dragging
        self.info.configure(state=tk.NORMAL)
        self.info.delete("1.0", tk.END)
        self.info.insert("1.0", text)
        self.info.configure(state=tk.DISABLED)
        self.info.yview_moveto(top)

    def _build_inputs(self):
        for child in self.inputs_frame.winfo_children():
            child.destroy()
        simple = self.mode.get() == "simple"
        if simple:
            self.view_frame.pack_forget()
        else:
            self.view_frame.pack(side=tk.LEFT)
        groups = SIMPLE_GROUPS if simple else ADVANCED_GROUPS
        self._input_boxes = []
        for title, names in groups:
            box = ttk.LabelFrame(self.inputs_frame, text=title)
            self._input_boxes.append(box)
            if title == "Pointing":
                self._build_pointing_table(box)
                continue
            for row, name in enumerate(names):
                label = (SIMPLE_LABELS.get(name) if simple else None) or lc.FIELD_LABELS[name]
                ttk.Label(box, text=label).grid(row=row, column=0, padx=(6, 4), pady=1, sticky="w")
                if name in lc.CHOICE_FIELDS:
                    widget = ttk.Combobox(box, textvariable=self.vars[name], state="readonly",
                                          values=list(lc.CHOICE_FIELDS[name].values()), width=22)
                    widget.bind("<<ComboboxSelected>>", lambda _e: self._replot())
                else:
                    widget = ttk.Entry(box, textvariable=self.vars[name], width=ENTRY_CHARS)
                widget.grid(row=row, column=1, padx=(0, 6), pady=1, sticky="w")
        self._flow_key = None
        self.update_idletasks()   # compute the groups' requested sizes
        self._reflow()

    def _reflow(self, _event=None):
        """Flow the input groups left to right, starting a new row whenever the next
        group's requested width would not fit, so no group is ever squeezed or hidden.
        Row count follows the window width, font size and display scaling."""
        boxes = [b for b in self._input_boxes if b.winfo_exists()]
        if not boxes:
            return
        avail = self.inputs_frame.winfo_width()
        if avail <= 1:  # not mapped yet: estimate from the toplevel width
            avail = max(self.winfo_width(), self.winfo_reqwidth()) - 20
        sizes = [(b.winfo_reqwidth(), b.winfo_reqheight()) for b in boxes]
        key = (avail, tuple(sizes))
        if key == self._flow_key:
            return  # nothing changed; also stops the height update re-triggering us
        self._flow_key = key
        x = y = row_h = 0
        for box, (w, h) in zip(boxes, sizes):
            if x > 0 and x + w + 2 * INPUT_PADX > avail:
                x, y, row_h = 0, y + row_h + INPUT_PADY, 0
            box.place(x=x + INPUT_PADX, y=y, width=w, height=h)
            x += w + 2 * INPUT_PADX
            row_h = max(row_h, h)
        # place() does not propagate size, so set the frame height to the rows used
        self.inputs_frame.configure(height=y + row_h)

    def _build_pointing_table(self, box):
        """Compact Tx/Rx x (error, beamwidth) table for the pointing loss inputs."""
        ttk.Label(box, text="Error (deg)").grid(row=0, column=1, padx=2)
        ttk.Label(box, text="3 dB BW (deg)").grid(row=0, column=2, padx=(2, 6))
        for row, end in enumerate(("tx", "rx"), start=1):
            ttk.Label(box, text=end.capitalize()).grid(row=row, column=0, padx=(6, 4), sticky="w")
            ttk.Entry(box, textvariable=self.vars[f"{end}_point_err_deg"], width=ENTRY_CHARS).grid(
                row=row, column=1, padx=2, pady=1)
            ttk.Entry(box, textvariable=self.vars[f"{end}_bw3_deg"], width=ENTRY_CHARS).grid(
                row=row, column=2, padx=(2, 6), pady=1)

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
        self._replot()

    def _replot(self):
        """Redraw after a toggle; keeps the readout where the user left it."""
        marker = self._plot.readout.x if self._plot is not None else None
        self.on_plot(quiet=True, marker_nmi=marker)

    def _init_plot(self):
        ax = self.fig.add_subplot(111)
        ax.set_title("Link Margin over Distance — Free-Space Path Loss")
        ax.set_xlabel("Distance (nmi)")
        ax.set_ylabel("dB")
        ax.grid(True, which="both")
        self.canvas.draw()

    def _parse(self, name):
        label = SIMPLE_LABELS.get(name) or lc.FIELD_LABELS[name]
        if name in lc.CHOICE_FIELDS:
            text = self.vars[name].get()
            for key, shown in lc.CHOICE_FIELDS[name].items():
                if text in (key, shown):
                    return key
            raise ValueError(f"Invalid choice for: {label}")
        try:
            value = float(self.vars[name].get())
        except ValueError:
            raise ValueError(f"Invalid number for: {label}")
        if not math.isfinite(value):
            raise ValueError(f"Value must be finite for: {label}")
        return value

    def _parse_or_default(self, name):
        """Parse a field the current mode hides; fall back to its default if it holds
        unfinished text, so a hidden field can never block the visible mode."""
        try:
            return self._parse(name)
        except ValueError:
            return getattr(lc.LinkParams(), name)

    def read_params(self, mode):
        """Build LinkParams from the fields. In Simple mode the combined cable loss
        is split onto the Tx/Rx pair first, so both modes share one state, and only
        the fields Simple mode shows must parse."""
        if mode == "advanced":
            return lc.LinkParams(**{name: self._parse(name) for name in lc.FIELD_LABELS})
        shown = {n for _, names in SIMPLE_GROUPS for n in names}
        values = {name: (self._parse(name) if name in shown else self._parse_or_default(name))
                  for name in lc.FIELD_LABELS}
        tx, rx = lc.split_cable_loss(self._parse("cable_total"), values["rx_loss_db"])
        self.vars["tx_loss_db"].set(f"{tx:g}")
        self.vars["rx_loss_db"].set(f"{rx:g}")
        values.update(tx_loss_db=tx, rx_loss_db=rx)
        return lc.LinkParams(**values)

    def on_save(self):
        if self._plot is None:
            messagebox.showerror("Export", "Plot first, then export.")
            return
        path = filedialog.asksaveasfilename(
            title="Export plot or data", defaultextension=".png",
            filetypes=EXPORT_TYPES, initialfile="snr_plot.png")
        if not path:
            return  # user canceled
        ext = path.lower().rsplit(".", 1)[-1] if "." in path else ""
        try:
            if ext == "csv":
                export.write_csv(path, self._budget, self._plot.d_nmi,
                                 self._plot.readout.x, self._view_used())
                what = "CSV data"
            elif ext in ("html", "htm"):
                export.write_html(path, self._budget, view=self._view_used(),
                                  log_x=self.log_x.get(), sweep=self.sweep.get(),
                                  marker_nmi=self._plot.readout.x)
                what = "Interactive HTML plot (opens in any browser)"
            elif "." + ext == export.INTERACTIVE_EXT:
                export.write_interactive(path, self.fig, self._plot.d_nmi, self._plot.y_db,
                                         self._plot.spec, self._plot.readout.x)
                what = "Interactive plot (open with: py open_plot.py <file>)"
            else:
                self._save_image(path)
                what = "Image"
            messagebox.showinfo("Exported", f"{what} saved to:\n{path}")
        except Exception as e:
            messagebox.showerror("Export failed", str(e))

    def _view_used(self):
        return "margin" if self.mode.get() == "simple" else self.view.get()

    def _save_image(self, path):
        """PNG/JPEG/PDF/SVG at SAVE_DPI with the info-panel text beside the plot."""
        box = self._plot.ax.text(
            1.02, 1.0, plotting.summary_text(self._budget, self._plot.readout.x),
            transform=self._plot.ax.transAxes, va="top", ha="left",
            family="monospace", fontsize=7, clip_on=False,
            bbox=dict(boxstyle="round", fc="white", ec="0.7"))
        try:
            self.fig.savefig(path, dpi=SAVE_DPI, bbox_inches="tight", pad_inches=0.1)
        finally:
            box.remove()
            self.canvas.draw_idle()

    # --- Plot -------------------------------------------------------------
    def on_plot(self, quiet=False, marker_nmi=None):
        mode = self.mode.get()
        try:
            p = self.read_params(mode)
            b = lc.budget(p, mode)
        except Exception as e:
            if not quiet:
                messagebox.showerror("Input error", str(e))
            return

        if self._plot is not None:
            self._plot.disconnect()
            self._plot = None

        hidden = []
        if mode == "simple":
            if b.hidden_loss_db:
                hidden.append(f"{b.hidden_loss_db:.2f} dB of Advanced losses (misc, polarization, "
                              "pointing) not applied")
            hidden.append("noise model not used (margin is over the entered sensitivity)")
        self.banner.configure(text=("Simple mode: " + "; ".join(hidden)) if hidden else "")

        self._budget = b
        self._plot = plotting.draw_link_plot(
            self.fig, b, view=self.view.get(), log_x=self.log_x.get(), sweep=self.sweep.get(),
            marker_nmi=marker_nmi, on_move=self._on_marker, on_hover=self._on_hover)
        self._on_marker(self._plot.readout.x, self._plot.readout.y)
        self.canvas.draw()
        self.toolbar.update()   # new plot: reset the toolbar's zoom history ("Home")

    def _on_marker(self, x_nmi, _y):
        self._set_info(plotting.summary_text(self._budget, x_nmi))

    def _on_hover(self, x_nmi, _y):
        self.status.configure(text=plotting.hover_text(self._budget, x_nmi))


if __name__ == "__main__":
    App().mainloop()
