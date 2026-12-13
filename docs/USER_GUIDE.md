# SNR-App User Guide

*December 12, 2026*

**Applies to:** `Bagelmeister2/SNR-App`, branch `main`, commit `d9d50f0` (PR 5 merged).
**Entry point:** `SNRvsDistance.py` (Tk window), with `linkcore.py` (equations) and `plotting.py` (plot).

> **About the screenshots.** All figures were captured from the real app window at its
> default 1100 × 720 px size (Advanced mode at 1400 × 760 px, see §11), running on Linux.
> On Windows the buttons, check boxes and the Save dialog use the native Windows look,
> and fonts are smaller; the layout, values and behaviour are the same.

## Contents

1. What the app computes
2. Install and launch (Windows)
3. Window layout
4. Quick start
5. Inputs
6. Simple and Advanced modes
7. Reading the plot
8. The draggable readout and hover line
9. The Link budget panel
10. Saving the plot
11. Messages, errors and known layout limits
12. Reference values for the defaults
13. Planned for a later version

---

## 1. What the app computes

The app plots the link margin of a one-way RF link against distance, using free-space
path loss (FSPL). Every quantity is in dB or dBm, so the budget is a sum of terms.

| Quantity | Equation (dB form) |
|---|---|
| Received power | P_r(d) = P_t + G_t − L_t − L_misc − L_bf(f, d) + G_r − L_r |
| Free-space loss | L_bf = 32.45 + 20 log₁₀ f(MHz) + 20 log₁₀ d(km) |
| Margin, Simple mode | M = P_r − S (S = datasheet sensitivity) |
| Margin, Advanced mode | M = SNR − SNR_req = P_r − (N + SNR_req), with N = k·T_in·B |

The full equation set, the noise-temperature chain and the references (ITU-R P.525,
Friis 1944/1946, Pozar) are in the repository `README.md`, sections "Equations and
sources" and "Inputs explained". This guide covers operation.

**Assumptions built into every result** (from the README):

- Free space, line of sight, far field, matched antennas. No ground reflection, terrain,
  atmospheric or rain loss. Lump those into *Misc/fade loss* (Advanced mode).
- **No radio-horizon check.** With a 4/3 effective Earth radius the horizon is about
  d ≈ 1.23 √h(ft) nmi per antenna. Two antennas at 414 ft each reach about 50 nmi. The
  panel prints "Free space only: no horizon check" whenever closure exceeds 100 nmi.
- SNR is evaluated at the receiver input; interference, implementation loss and
  processing gain belong in *Required SNR*.

---

## 2. Install and launch (Windows)

**Requirements**

| Item | Version | Notes |
|---|---|---|
| Python | 3.10 or later | CI tests 3.10 and 3.13. Keep "tcl/tk and IDLE" checked in the python.org installer; it provides `tkinter`. |
| numpy | ≥ 1.21 | from `requirements.txt` |
| matplotlib | ≥ 3.6 | from `requirements.txt` |

**Steps** (Command Prompt or PowerShell):

1. Install Python from <https://www.python.org/downloads/windows/>, then check it:

   ```
   py --version
   ```

2. Get the code: on GitHub, **Code → Download ZIP** and unzip it, or clone it:

   ```
   git clone https://github.com/Bagelmeister2/SNR-App.git
   cd SNR-App
   ```

3. Install the two libraries into the same Python:

   ```
   py -m pip install -r requirements.txt
   ```

4. Optional check:

   ```
   py -c "import numpy, matplotlib, tkinter; print('OK')"
   ```

5. Launch:

   ```
   py SNRvsDistance.py
   ```

   Double-clicking `SNRvsDistance.py` also works if `.py` files open with Python.

6. Optional: run the test suite (49 tests, no display needed):

   ```
   py -m pip install pytest
   py -m pytest
   ```

The window opens in **Simple** mode with the default inputs filled in and an empty plot
(Figure 1). Nothing is computed until you press **Plot** or **Enter**.

![Figure 1. The window at launch: Simple mode, default inputs, empty plot and panel.](images/fig01_launch.png)

---

## 3. Window layout

![Figure 2. Simple mode after pressing Plot with the default inputs. Numbers refer to the table below.](images/fig02_simple_annotated.png)

| # | Control | What it does |
|---|---|---|
| 1 | **Mode: Simple / Advanced** | Switches the input set and the margin definition (§6). Values are kept across modes. Switching replots automatically. |
| 2 | **Plot** | Reads every field, validates it and redraws. Resets the readout to the user distance. **Enter** does the same. |
| 3 | **Save Image** | Saves the current plot, with the panel text beside it (§10). |
| 4 | **Hide info ▸ / Show info ◂** | Collapses or restores the Link budget panel; the plot widens to fill the space (Figure 9). |
| 5 | **Quit** | Closes the app. Nothing is saved automatically. |
| 6 | **Plot: Log distance, ±3 dB sweep** | Display options; each one redraws immediately and keeps the readout where it was (§7). In Advanced mode a **Y axis** selector joins this row. |
| 7 | **Input groups** | Transmitter, Path, Receiver (plus Noise and Requirement in Advanced mode). See §5. |
| 8 | **Mode banner** | Simple mode only: states what Simple mode leaves out (noise model; any non-zero misc/fade loss). |
| 9 | **Plot** | Margin (or SNR) against distance, nmi on the bottom axis and km on the top axis, with red/amber/green margin bands (§7). |
| 10 | **Readout** | Orange dot and value box. Drag it along the curve (§8). |
| 11 | **Link budget panel** | Inputs, noise terms, key distances and the line-item budget at the readout (§9). Scrolls. |
| 12 | **Status line** | Live hover readout under the mouse: distance, P_r, M (and SNR in Advanced mode). |

The window can be resized or maximized; the plot takes all extra space.

---

## 4. Quick start

1. Enter the transmitter, path and receiver values in Simple mode (datasheet numbers).
2. Press **Plot** (or **Enter**).
3. Read **M at user** in the panel, and the **Closes, M=0** and **M = 20 dB** distances.
4. Drag the orange readout to any distance to see the budget there.
5. For a noise-based analysis, switch to **Advanced**, fill in the Noise and Requirement
   groups, and press **Plot**.
6. **Save Image** to export the plot with its budget.

After editing a field, press **Plot** or **Enter**; edits alone do not redraw. Mode,
y-axis, log and sweep changes redraw by themselves.

---

## 5. Inputs

Every field takes a plain number in the units shown in its label. Decimal and
exponent forms are accepted (`0.5`, `1e-3`). Defaults are the values shown at launch.

### 5.1 Simple mode (7 inputs)

| Group | Field | Symbol | Units | Default | Meaning |
|---|---|---|---|---|---|
| Transmitter | Transmit power | P_t | W | 1 | Conducted power at the Tx connector. Converted to dBm: 10 log₁₀(1000 P). 1 W = 30 dBm. Must be > 0. |
| Transmitter | Tx antenna gain | G_t | dBi | 10 | Gain toward the receiver. |
| Path | Frequency | f | MHz | 915 | Carrier frequency. Enters FSPL only. Must be > 0. |
| Path | User distance | d_user | nmi | 50 | Distance you care about: places the purple dash-dot line and the readout, and sets the x range. It does not change any curve. Must be > 0. |
| Path | Cable loss, total | L_cable | dB | 2 | Tx plus Rx cable, connector and filter loss together. Must be ≥ 0. |
| Receiver | Rx antenna gain | G_r | dBi | 10 | Gain toward the transmitter. |
| Receiver | Rx sensitivity (datasheet) | S | dBm | −100 | Minimum usable input power from the radio's datasheet, at the data rate and bandwidth you will use. This is the margin reference: M = P_r − S. |

### 5.2 Advanced mode (14 inputs)

Advanced mode shows all of the Simple inputs except *Cable loss, total*, which it splits
into Tx and Rx parts, and adds the following.

| Group | Field | Symbol | Units | Default | Meaning |
|---|---|---|---|---|---|
| Transmitter | Tx cable loss | L_t | dB | 1 | Loss between Tx and its antenna. Lowers EIRP only. |
| Path | Misc/fade loss | L_misc | dB | 0 | Everything free space omits: fading allowance, polarization, rain, foliage. dB for dB. |
| Receiver | Rx cable loss | L_r | dB | 1 | Loss between Rx antenna and receiver. Lowers the signal and also enters the noise temperature. Must be ≥ 0. |
| Receiver | Rx min sensitivity | S | dBm | −100 | Kept for comparison only: drawn as the grey dotted "Pr − S" curve. Does not enter the noise model. |
| Noise | Noise bandwidth | B | kHz | 125 | Receiver equivalent noise bandwidth (not the 3 dB or occupied bandwidth). Must be > 0. |
| Noise | Rx noise figure | NF | dB | 6 | Receiver noise figure. Must be ≥ 0. |
| Noise | Antenna noise temp | T_A | K | 290 | Noise the antenna collects. 290 K = antenna sees the warm Earth. Must be ≥ 0. |
| Requirement | Required SNR | SNR_req | dB | 10 | SNR the demodulator needs at your error rate (can be negative for spread-spectrum, e.g. LoRa). |
| Requirement | Design margin | — | dB | 20 | Margin you want above SNR_req; sets the amber/green boundary. Simple mode fixes it at 20 dB. |

### 5.3 Converting imperial cable data

Coax loss is usually quoted per 100 ft. Total loss is

  L (dB) = (loss per 100 ft) × (length in ft) / 100 + connector losses.

Example from the README: LMR-400 at 900 MHz is 3.9 dB / 100 ft, so the 1 dB Advanced
default corresponds to about 25 ft of LMR-400 with ideal connectors.

Distance is entered in nautical miles. 1 nmi = 1.852 km (exact) = 6,076.1 ft
= 1.1508 statute mi. The plot's top axis shows km.

---

## 6. Simple and Advanced modes

| | Simple | Advanced |
|---|---|---|
| Inputs | 7 | 14 |
| Margin plotted | M = P_r − S (datasheet S) | M = SNR − SNR_req, or SNR itself |
| Noise model | Not used | N = k·T_in·B, with T_in from T_A, L_r and NF |
| Cable loss | One total | Tx and Rx separate |
| Misc/fade loss | Not applied (banner says so if non-zero) | Applied |
| Design margin | Fixed 20 dB | Input |
| Extra curve | — | Grey dotted Pr − S using the entered S |

![Figure 3. Advanced mode, margin view, window widened to 1400 px. (1) Y-axis selector, (2) Noise group, (3) Requirement group, (4) grey dotted Pr − S comparison curve, (5) margin curve from the noise model.](images/fig03_advanced_annotated.png)

**Values carry across.** Both modes share one set of values; hiding a field never resets it.

**Cable loss mapping.** Going Simple → Advanced, the total is split so the Rx share is
kept (it is the share that adds noise) and the rest goes to Tx. If the new total is
smaller than the old Rx share, all of it becomes Rx loss. Going Advanced → Simple,
the total is L_t + L_r.

**Why Simple is more conservative with defaults.** The Advanced defaults imply a
sensitivity of S = N + SNR_req = −117.0 + 10 = −107.0 dBm, 7 dB better than the −100 dBm
Simple default. Closure is therefore 353.6 nmi in Simple and 792.2 nmi in Advanced
(ratio 10^(−7/20) = 0.45). Enter your radio's datasheet sensitivity in Simple mode.

**Advanced y axis.** *Margin (SNR − SNR_req)* is the default. *SNR* plots P_r − N
directly; the bands move up by SNR_req so they still mark the same margins, and the title
changes to "SNR over Distance" (Figure 4).

![Figure 4. Advanced mode, SNR view. Bands: SNR below 10 dB (red), 10–30 dB (amber), 30 dB and above (green).](images/fig04_advanced_snr.png)

---

## 7. Reading the plot

| Element | Appearance | Meaning |
|---|---|---|
| Red band | light red | M < 0: the link does not close. |
| Amber band | light orange | 0 ≤ M < design margin: closes, with less margin than you asked for. |
| Green band | light green | M ≥ design margin. |
| Margin curve | solid blue | M(d) (or SNR(d) in the SNR view). Falls 6.02 dB per doubling of distance. |
| Closure line | red dashed, "Closes @ … nmi" | Distance where M = 0. Drawn only if inside the x range. |
| Design-margin line | green dotted, with green dot | Distance where M = design margin. Drawn only if inside the x range. |
| User distance | purple dash-dot | The *User distance* input. |
| Pr − S | grey dotted (Advanced only) | Margin over the entered datasheet S, for comparison with the noise model. |
| Sweep curves | thin blue dashed (when enabled) | Margin with the reference 3 dB better and worse. |

**X range.** For a user distance of 10 nmi or more, the axis runs to the larger of
d_user + 10 nmi and 1.2 × d_user; below 10 nmi it runs to 2 × d_user. The design-margin
point is added if it lies within 10 × d_user. So the closure line is often off-scale:
with defaults in Simple mode the axis ends at 60 nmi and closure (353.6 nmi) is not drawn.
Enter a larger user distance to bring it into view (Figure 5).

![Figure 5. Simple mode with User distance = 400 nmi: closure line at 353.63 nmi, readout in the red band at −1.1 dB.](images/fig05_simple_long_link.png)

**Log distance** spaces the x axis logarithmically, which turns the margin curve into a
straight line of −20 dB per decade.

**±3 dB sweep** adds two dashed curves, the reference (S or SNR_req) 3 dB better and
3 dB worse. In free space that scales every distance by 10^(±3/20) = ×1.413 / ×0.708. The
panel lists the swept closure distances ("Ref. +3 dB", "Ref. −3 dB").

![Figure 6. Advanced mode with Log distance and ±3 dB sweep on.](images/fig06_advanced_log_sweep.png)

**Legend** sits below the plot so it never covers the curve.

---

## 8. The draggable readout and hover line

**Readout.** The orange dot and its value box start at the user distance. Press the left
mouse button on the box or the dot and drag left or right. The x position follows the mouse
and the y position snaps to the curve, so the value always matches the trace. The box
shows the value (M with sign, or SNR) and the distance in nmi. Near the right or top edge
the box flips to the other side of the dot to stay inside the plot.

While you drag, the panel's "BUDGET AT MARKER" section updates live.

![Figure 7. Readout dragged from 50 nmi to 24.99 nmi: M = +23.0 dB; the panel budget follows (L_bf = 125.0 dB).](images/fig07_readout_dragged.png)

**What keeps or resets the readout position**

| Action | Readout |
|---|---|
| Plot button or Enter | Returns to the user distance |
| Mode switch, Y axis, Log distance, ±3 dB sweep | Stays where you left it (clipped to the new x range) |

**Hover line.** Moving the mouse over the plot updates the status line at the bottom:
d in nmi and km, P_r, M, and in Advanced mode SNR, at the cursor's distance. It does not
move the readout.

---

## 9. The Link budget panel

The panel is a scrollable text box with four sections.

| Section | Simple mode | Advanced mode |
|---|---|---|
| LINK | P_t (dBm and W), f, G_t / G_r, total cable loss, S, design M (fixed) | EIRP, f, Tx G / L, Rx G / L, misc/fade |
| NOISE | — | B, NF, T_A, T_in, N = kT_inB, SNR_req, S = N + SNR_req, S entered, design M |
| DISTANCES | Closure (M = 0), M = design margin, Ref. ±3 dB, user distance, M at user, in nmi and km | same |
| BUDGET AT MARKER | Line items from P_t to Margin at the readout distance | same, plus − N, = SNR, − SNR_req |

In Advanced mode the panel is longer than the window at default size; scroll it with the
scroll bar or mouse wheel to reach the SNR and Margin lines (Figure 8). The scroll position
is kept while you drag the readout.

![Figure 8. Advanced-mode panel scrolled to the bottom.](images/fig08_info_panel_scrolled.png)

**Hide info ▸** removes the panel and widens the plot; the button then reads
**Show info ◂**.

![Figure 9. Panel hidden.](images/fig09_panel_hidden.png)

---

## 10. Saving the plot

**Save Image** opens a Save dialog (the native Windows Save As dialog on Windows; Tk's own
dialog on Linux, shown in Figure 10). The default name is `snr_plot.png`.

| Format | Extension | Type |
|---|---|---|
| PNG | .png | Raster, 300 dpi |
| JPEG | .jpg, .jpeg | Raster, 300 dpi |
| PDF | .pdf | Vector |
| SVG | .svg | Vector |

The saved figure is the current plot, including the readout at its current position, with
the panel text placed in a box to its right, so the file is self-contained. The image is
cropped tight to its contents; the default plot saved as PNG measured about
2,860 × 1,400 px. The on-screen panel is not changed. A confirmation box shows the saved path.

![Figure 10. Save dialog (Linux look).](images/fig10_save_dialog.png)

![Figure 11. Confirmation after saving.](images/fig11_saved_message.png)

![Figure 12. The saved PNG for the 400 nmi Simple-mode case (scaled down).](images/fig12_saved_image.png)

---

## 11. Messages, errors and known layout limits

**Input errors.** Plot checks every visible field. A bad value opens an *Input error*
box naming the field; nothing is redrawn until it is fixed.

![Figure 13. Typing "9l5" in Frequency.](images/fig13_input_error.png)

| Message | Cause |
|---|---|
| Invalid number for: *field* | Text that is not a number |
| Value must be finite for: *field* | `inf` or `nan` |
| Transmit power (W) must be > 0. | P_t ≤ 0 |
| Frequency must be > 0. / User distance must be > 0. | f or d_user ≤ 0 |
| Cable loss must be >= 0 dB. | Negative total cable loss (Simple) |
| Noise bandwidth must be > 0. | B ≤ 0 (Advanced) |
| Noise figure must be >= 0 dB. | NF < 0 (Advanced) |
| Antenna noise temperature must be >= 0 K. | T_A < 0 (Advanced) |
| Rx cable loss must be >= 0 dB … | L_r < 0 (Advanced) |
| Total noise temperature is 0 K … | T_A = 0 K, NF = 0 dB and L_r = 0 dB together |
| Save failed | The file could not be written (path, permissions, file open elsewhere) |

In Simple mode only the seven visible fields must be valid; a hidden Advanced field
with unfinished text falls back to its default and does not block Plot.

**Known layout limits** (observed while capturing these figures):

- **Input groups wrap to fit the window.** The input groups flow left to right and
  start a new row whenever the next group would not fit at its full width, so no group
  is squeezed or hidden. The rows are re-flowed whenever the window is resized. At the
  default 1100 px width, Advanced mode uses two rows (Transmitter, Path, Receiver, Noise;
  then Requirement, Polarization, Pointing; Figure 14) and Simple mode uses one. A
  narrower window, larger fonts or display scaling above 100 % add rows, which leaves
  less height for the plot; widen or maximize the window to get it back. (Before this
  change the groups wrapped after a fixed four per row, and at 1100 px with the Linux
  fonts the Noise group was squeezed by a few pixels, or hidden at 150 % scaling.)
- If the readout sits at the very left edge of the x range, press on its value box or
  the right half of the dot to grab it.

![Figure 14. Advanced mode at the default 1100 × 720 px: all seven input groups fit on two rows.](images/fig14_advanced_default_width.png)

---

## 12. Reference values for the defaults

Read from the app at user distance 50 nmi (92.6 km), f = 915 MHz. Use these to confirm
a fresh install gives the same answers.

| Quantity | Simple | Advanced |
|---|---|---|
| P_r at 50 nmi | −83.0 dBm | −83.0 dBm |
| L_bf at 50 nmi | 131.0 dB | 131.0 dB |
| Reference level | S = −100.0 dBm | N + SNR_req = −107.0 dBm |
| T_in / N | — | 1155 K / −117.0 dBm |
| SNR at 50 nmi | — | 34.0 dB |
| M at user (50 nmi) | +17.0 dB | +24.0 dB |
| Closes (M = 0) | 353.63 nmi (654.9 km) | 792.23 nmi (1467.2 km) |
| M = 20 dB at | 35.36 nmi (65.5 km) | 79.22 nmi (146.7 km) |
| Ref. +3 dB / −3 dB closure | 250.35 / 499.52 nmi | 560.86 / 1119.06 nmi |

The README's "Worked example (app defaults)" derives each number by hand. Note that both
closure distances far exceed the radio horizon of antennas near the ground (§1).

---

## 13. Planned for a later version

The following are in an open pull request (PR 6) and are **not** in `main` yet, so they
are not described above: CSV export of the curve, interactive `.mplfig` and HTML exports,
and polarization and pointing-loss inputs in Advanced mode. This guide will need a short
update when that PR is merged.
