# SNR-App user guide

This guide walks through the app window by window: how to start it, what every
control does, how to read the plot, and a few common tasks. The equations, input
sensitivities, typical values and sources are in the [README](../README.md); this
guide links to those sections instead of repeating them.

Contents:

1. [Install and start](#1-install-and-start)
2. [The window at a glance](#2-the-window-at-a-glance)
3. [Your first plot (Simple mode)](#3-your-first-plot-simple-mode)
4. [Simple mode inputs](#4-simple-mode-inputs)
5. [Advanced mode inputs](#5-advanced-mode-inputs)
6. [Reading the plot](#6-reading-the-plot)
7. [The readout, the info panel and the status line](#7-the-readout-the-info-panel-and-the-status-line)
8. [Plot options](#8-plot-options)
9. [Switching modes](#9-switching-modes)
10. [Saving an image](#10-saving-an-image)
11. [Common tasks](#11-common-tasks)
12. [Error messages](#12-error-messages)
13. [Limits of the model](#13-limits-of-the-model)

---

## 1. Install and start

You need Python 3 with Tk (the python.org Windows installer includes it) plus
numpy and matplotlib. From Command Prompt or PowerShell, in the repository folder:

```
py -m pip install -r requirements.txt
py SNRvsDistance.py
```

You can also double-click `SNRvsDistance.py`. [README.txt](../README.txt) has the
step-by-step Windows setup, including how to check the install.

The window opens in **Simple mode** with an empty plot. Press **Plot** (or Enter)
to draw it.

## 2. The window at a glance

![SNR-App in Simple mode with default inputs](images/snr-app-simple.png)

From top to bottom:

| Area | What it holds |
|---|---|
| **Top bar** | Mode: **Simple** / **Advanced**. On the right: **Plot**, **Save Image**, **Hide info ▸** (or **Show info ◂**) and **Quit**. |
| **Plot options** | **Log distance**, **±3 dB sweep**, and in Advanced mode the **Y axis** choice: *Margin (SNR − SNR_req)* or *SNR*. These redraw at once. |
| **Input boxes** | One box per group. Simple mode: Transmitter, Path, Receiver. Advanced mode adds Noise and Requirement, and more fields per box. |
| **Banner** (orange text) | Simple mode only: says what the simple model leaves out (the noise model, and any misc/fade loss you entered in Advanced mode). |
| **Plot** | Margin (or SNR) against distance, with colored margin bands, the closure and design-margin distances, your user distance, and the orange draggable readout. The legend is under the plot. |
| **Link budget panel** (right) | Inputs, noise terms (Advanced), key distances in nmi and km, and the line-item budget at the readout distance. Scrolls when it is taller than the window. |
| **Status line** (bottom) | Live readout at the mouse position: distance, received power, margin, and SNR in Advanced mode. |

## 3. Your first plot (Simple mode)

1. Start the app. It opens in Simple mode with default values for a 915 MHz,
   1 W link with 10 dBi antennas at each end.
2. Replace the defaults with your radio's numbers (see the table in
   [section 4](#4-simple-mode-inputs)). The most important one is the receiver
   sensitivity from the datasheet.
3. Press **Plot** or Enter.
4. Read the result:
   - the blue curve is the margin M over receiver sensitivity;
   - where it crosses 0 dB (red dashed line) is the farthest the link closes.
     With the defaults that is 353.63 nmi, beyond the 60 nmi plot range, so the
     line is not drawn (see [section 6](#6-reading-the-plot));
   - where it crosses 20 dB (green dotted line) is the farthest it keeps the
     20 dB design margin;
   - the purple dash-dot line is your user distance, and the orange label sits on
     the curve there.
5. Look at the **Link budget** panel for the exact numbers.

With the defaults, the panel shows the link closing at 353.63 nmi, keeping a
20 dB margin out to 35.36 nmi, and a margin of +17.0 dB at the 50 nmi user
distance. So at 50 nmi the link works, but with 3 dB less margin than the
20 dB design target. The README's
["Worked example (app defaults)"](../README.md#worked-example-app-defaults)
does the same numbers by hand.

## 4. Simple mode inputs

Simple mode is for a quick check from datasheet values. It plots the margin over
receiver sensitivity, M = P_r − S, with a fixed 20 dB design margin and no noise
model.

| Box | Field | Enter | Default |
|---|---|---|---|
| Transmitter | Transmit power (W) | Conducted transmit power in watts, > 0 | 1 |
| Transmitter | Tx antenna gain (dBi) | Transmit antenna gain | 10 |
| Path | Frequency (MHz) | Carrier frequency, > 0 | 915 |
| Path | User distance (nmi) | The distance you care about, > 0. Sets the plot range and where the readout starts; it does not change the curve. | 50 |
| Path | Cable loss, total (dB) | Tx plus Rx cable, connector and filter loss, ≥ 0 | 2 |
| Receiver | Rx antenna gain (dBi) | Receive antenna gain | 10 |
| Receiver | Rx sensitivity (dBm, datasheet) | The receiver's minimum sensitivity at your data rate and bandwidth | −100 |

The −100 dBm default is a placeholder. Enter your radio's datasheet value; for
example, an SX1276 LoRa receiver at 125 kHz is −123 dBm (SF7) to −136 dBm (SF12)
(README reference [7]). Each dB of better sensitivity is 1 dB more margin
everywhere and multiplies every distance by 10^(1/20) = 1.12.

## 5. Advanced mode inputs

Advanced mode uses the full thermal noise model: it works out the noise floor N
from the bandwidth, noise figure and antenna temperature, and plots the margin over
the required SNR, M = SNR − SNR_req (or SNR itself, see
[section 8](#8-plot-options)).

![SNR-App in Advanced mode with default inputs](images/snr-app-advanced.png)

This screenshot was taken with the window widened to 1240 px. At the default
1100 px width the Requirement box can run off the right edge, depending on your
system's fonts; drag the window wider if it does.

| Box | Field | Enter | Default |
|---|---|---|---|
| Transmitter | Transmit power (W) | As in Simple mode | 1 |
| Transmitter | Tx antenna gain (dBi) | As in Simple mode | 10 |
| Transmitter | Tx cable loss (dB) | Cable, connectors and filters between transmitter and antenna | 1 |
| Path | Frequency (MHz) | As in Simple mode | 915 |
| Path | User distance (nmi) | As in Simple mode | 50 |
| Path | Misc/fade loss (dB) | Anything free space leaves out: fading, rain, polarization mismatch, foliage | 0 |
| Receiver | Rx antenna gain (dBi) | As in Simple mode | 10 |
| Receiver | Rx cable loss (dB) | Cable between antenna and receiver, ≥ 0. It lowers the signal and, with a cold antenna, adds noise. | 1 |
| Receiver | Rx min sensitivity (dBm) | Datasheet sensitivity. Advanced mode only draws it as a gray dotted comparison curve; it does not enter the noise model. | −100 |
| Noise | Noise bandwidth (kHz) | The receiver's equivalent noise bandwidth, > 0 | 125 |
| Noise | Rx noise figure (dB) | Receiver noise figure, ≥ 0 | 6 |
| Noise | Antenna noise temp (K) | 290 K for an antenna that sees the Earth or when unknown; lower for an antenna looking at clear sky | 290 |
| Requirement | Required SNR (dB) | SNR your modulation needs at the target error rate | 10 |
| Requirement | Design margin (dB) | Extra margin you want above the required SNR | 20 |

For what each input means, how strongly it moves the result and typical values
with sources, see ["Inputs explained"](../README.md#inputs-explained) in the
README.

## 6. Reading the plot

**Bands.** The background is shaded by margin:

| Color | Meaning |
|---|---|
| Red | M < 0: the link does not close |
| Amber | 0 ≤ M < design margin: the link closes, but with less margin than you asked for |
| Green | M ≥ design margin: the link closes with the full design margin |

**Curves and lines.**

| Line | Meaning |
|---|---|
| Solid blue | The margin M (or SNR in the SNR view) at each distance |
| Thin blue dashed (with the sweep on) | The same curve with the reference 3 dB better and worse |
| Gray dotted (Advanced only) | Margin over the entered datasheet sensitivity, P_r − S, for comparison with the noise model |
| Red dashed vertical | Closure distance, where M = 0 |
| Green dotted vertical, with a green dot | Design-margin distance, where M = design margin |
| Purple dash-dot vertical | Your user distance |

**Axes.** Distance is in nautical miles along the bottom and kilometers along the
top. The x range is the user distance + 10 nmi (or twice the user distance below
10 nmi). If the closure or design-margin distance is beyond that range, its line
is not drawn, but the info panel still lists it. To see a far closure distance,
raise the user distance or turn on **Log distance**.

The curve falls 6.02 dB for every doubling of distance (20 dB per decade). On
the log axis it is therefore a straight line.

## 7. The readout, the info panel and the status line

**Readout.** The orange label on the curve shows the margin (or SNR) and the
distance. Click and hold on the label or its dot and drag left or right; it slides
along the curve and the number updates. It keeps its place when you change plot
options or switch modes.

**Link budget panel.** It updates as you drag. Its sections:

| Section | Contents |
|---|---|
| LINK | The inputs that set the received power. Advanced mode shows EIRP and the losses. |
| NOISE (Advanced only) | Bandwidth, noise figure, antenna temperature, the noise temperature T_in, the noise floor N, the required SNR, the sensitivity implied by the noise model (S = N + SNR_req) and the sensitivity you entered |
| DISTANCES | Closure and design-margin distances, the closure distances with the reference 3 dB better and worse, the user distance, and the margin at the user distance; nmi and km |
| BUDGET AT MARKER | The line-item budget at the readout distance, from P_t down to the margin. Each line is a signed dB term, so you can add them up. |

When the closure distance is beyond 100 nmi the panel adds "Free space only: no
horizon check". The model ignores the Earth's curvature; see Step 12 of the
README's worked example for the radio horizon.

Press **Hide info ▸** to give the plot the full width, and **Show info ◂** to bring
the panel back.

**Status line.** Move the mouse over the plot to read distance (nmi and km),
received power, margin, and SNR (Advanced) at the cursor without moving the
readout.

## 8. Plot options

| Option | Effect |
|---|---|
| **Log distance** | Logarithmic x axis. Useful when the closure and design-margin distances are far apart, since every factor of 10 in distance gets the same width. |
| **±3 dB sweep** | Adds two dashed curves: the reference level (S in Simple mode, SNR_req in Advanced) 3 dB better and 3 dB worse. In free space that scales every distance by ×1.41 or ×0.71. The panel lists the swept closure distances. |
| **Y axis** (Advanced only) | *Margin (SNR − SNR_req)*, the default, or *SNR*. The SNR view shows the same curve shifted up by the required SNR, with the bands shifted by the same amount. |

## 9. Switching modes

Both modes share one set of values. Simple mode hides fields; it never resets
them, so you can switch back and forth freely.

- **Cable loss.** Simple mode has one total cable loss; Advanced mode has separate
  Tx and Rx cable losses. Going from Advanced to Simple, the total is L_t + L_rx.
  When you change the total in Simple mode, the Rx share is kept and the
  difference goes to the Tx side (the Rx share matters for noise in Advanced mode).
  If the new total is smaller than the old Rx share, all of it becomes Rx loss.
- **Misc/fade loss** is not applied in Simple mode. If it is not zero, the banner
  says so.
- **Different reference, same axis.** Simple mode measures margin against the
  datasheet sensitivity; Advanced mode measures it against the sensitivity implied
  by the noise model, S = N + SNR_req. With the defaults that is −107.0 dBm, 7 dB
  better than the −100 dBm datasheet default, so Advanced mode shows 7 dB more
  margin (closure at 792.2 nmi instead of 353.6 nmi). Neither is wrong; they
  answer the question with different data. Enter a real datasheet sensitivity and
  the two should agree to within a few dB. The README section
  ["Modes"](../README.md#modes) explains why both modes plot on one axis.

## 10. Saving an image

Press **Save Image** and pick a format in the dialog's file-type list: PNG, JPEG,
PDF or SVG. Images are saved at 300 dpi with the info-panel text placed to the
right of the plot, so the file stands alone in a report. PDF and SVG are vector formats, best for documents that will be scaled or
printed.

## 11. Common tasks

**Will my link close at a given distance?**
Enter your values, set **User distance** to that distance and press **Plot**. The
last line of DISTANCES, "M at user", is the margin there. Positive means the link
closes; at or above the design margin means it closes with the margin you want.

**How far will my link reach?**
Read "Closes, M=0" (maximum range) and "M = 20 dB" (range with the design margin)
under DISTANCES. If the lines are off the plot, turn on **Log distance** or raise
the user distance.

**How much more power, gain or sensitivity do I need?**
Drag the readout to the distance you need, or set the user distance there, and read
the margin. If it is −4 dB against a 20 dB design margin, you need 24 dB more from
any mix of the dB inputs: power, either antenna gain, less cable loss, or better
sensitivity (Simple) or required SNR and noise figure (Advanced). Each dB counts
once, and each 6 dB doubles the range.

**Does my datasheet sensitivity agree with the noise model?**
In Advanced mode, compare "S=N+SNR_req" and "S entered" in the NOISE section, or
the solid blue curve against the gray dotted curve. If the entered sensitivity is
much worse than N + SNR_req, either the required SNR is too low or the datasheet
includes losses the model leaves out. The README's
["Cross-check of the noise model against a datasheet"](../README.md#requirements-and-margins-these-do-not-change-the-snr-curve)
shows this check for a LoRa receiver.

**What if the path has extra loss?**
In Advanced mode, put the extra loss in **Misc/fade loss**: for example 3 dB for
linear-to-circular polarization or 20 dB for 99 % Rayleigh fading (README,
["Path"](../README.md#path)). Do not count the same fading again in the design
margin.

## 12. Error messages

If a field holds something the app cannot use, **Plot** shows an "Input error"
message and keeps the previous plot.

| Message | Fix |
|---|---|
| Invalid number for: *field* | The field is empty or not a number. Use digits, a decimal point and a minus sign only (for example `-123`, `0.5`). |
| Value must be finite for: *field* | `inf` or `nan` was typed. Enter a real number. |
| Transmit power (W) must be > 0. | Enter a positive power in watts (0.1 W = 20 dBm). |
| Frequency must be > 0. | Enter the frequency in MHz. |
| User distance must be > 0. | Enter a positive distance in nmi. |
| Cable loss must be >= 0 dB. | Losses are entered as positive numbers. |
| Noise bandwidth must be > 0. | Enter the bandwidth in kHz. |
| Noise figure must be >= 0 dB. | Noise figure cannot be negative. |
| Antenna noise temperature must be >= 0 K. | Enter a temperature in kelvin. |
| Rx cable loss must be >= 0 dB (passive line in the noise model). | The Rx cable is modeled as a passive line; put any gain (such as an LNA) in the Rx antenna gain and noise figure instead. |
| Total noise temperature is 0 K (…): SNR is undefined. | T_A = 0 K, NF = 0 dB and Rx loss = 0 dB together mean no noise. Raise at least one of them. |

In Simple mode, a hidden Advanced-only field with unfinished text never blocks
the plot; the app uses that field's default instead.

## 13. Limits of the model

The app models free-space loss and thermal noise only. It does not include ground
reflection, terrain, the Earth's curvature (radio horizon), atmospheric or rain
absorption, interference, or processing gain. Fold known extra losses into
**Misc/fade loss** and processing gain into **Required SNR**. The full list is
under "Assumptions and limits" in the README's
["Equations and sources"](../README.md#equations-and-sources).
