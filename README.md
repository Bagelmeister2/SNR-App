# SNR-App
Plots the signal-to-noise ratio (SNR) and the link margin over receiver sensitivity
as a function of distance, using the free-space path loss (FSPL) model and a
thermal noise floor (kTB plus receiver noise figure).

![SNR-App main window in Simple mode with default inputs](docs/images/snr-app-simple.png)

**How to use it:** see the [user guide](docs/USER_GUIDE.md) ([PDF, 21 pages](docs/USER_GUIDE.pdf))
for installing on Windows, every input with its units and default, both modes,
reading the plot, the readout, the info panel, zoom and exporting. The sections below are
the quick overview and the reference (equations, inputs, worked example).

Features:
- Two modes in one window, sharing one set of values (see "Modes"):
  - **Simple**: seven datasheet inputs; plots the margin over receiver
    sensitivity, M = P_r − S, with a fixed 20 dB design margin.
  - **Advanced**: the full thermal noise model; plots M = SNR − SNR_req, or SNR
    itself, selectable.
- Margin bands: red where the link does not close (M < 0), amber between 0 and the
  design margin, green above it.
- Draggable readout: grab the orange number on the plot and drag it along the
  curve; it snaps to the trace, and the info panel shows the line-item budget at
  that distance.
- Collapsible "Link budget" panel on the right (Hide info / Show info) with inputs,
  noise terms, closure and design-margin distances (nmi and km).
- Log distance axis, ±3 dB sweep of the reference level, hover readout in the
  status line, dual x axis (nmi bottom, km top).
- Advanced mode adds polarization mismatch loss (linear/circular pairs, angle ψ,
  finite cross-pol discrimination) and Tx/Rx antenna pointing loss.
- Export… writes PNG, JPEG, PDF or SVG at 300 dpi (with the panel text beside the
  plot), CSV data, an interactive HTML page or an interactive matplotlib file
  (see "Exports").
- Matplotlib toolbar under the plot for zoom, pan and home.

Intended Use:
This tool provides a quick way to visualize link budget margins over distance
for RF communication systems. It is useful for engineers performing preliminary
link analysis, system design studies, or educational demonstrations of FSPL effects.

Running:
```
py -m pip install -r requirements.txt
py SNRvsDistance.py
```
See README.txt for step-by-step Windows setup.

Code layout: `linkcore.py` holds every equation (pure functions, sources in the
docstrings), `plotting.py` the shared plot, `SNRvsDistance.py` the Tk window only.
Tests (headless, no display needed):
```
py -m pip install pytest
py -m pytest
```
GitHub Actions runs the same tests on every push and pull request.

## Modes

Switch with the Mode buttons at the top. Values typed in one mode are kept in the
other; Simple mode hides fields, it never resets them.

| | Simple | Advanced |
|---|---|---|
| Inputs | P_t, G_t, f, user distance, cable loss (total), G_r, S | All 21 (see "Inputs explained") |
| Margin plotted | M = P_r − S (eq. 9) | M = SNR − SNR_req (eq. 10), or SNR |
| Noise model | Not used | eq. 4–7 |
| Design margin | Fixed 20 dB | Input (default 20 dB) |
| Misc/fade, polarization, pointing loss | Not applied (a banner gives the total if non-zero) | Applied |

**Cable loss across modes.** Simple mode has one total cable loss. When it changes,
the Rx share is kept and the difference goes to the Tx side, because only the Rx
share enters the noise temperature (eq. 4) and the Tx share only lowers EIRP. If
the new total is below the old Rx share, all of it becomes Rx loss. Advanced →
Simple shows L_t + L_rx. In Simple mode the split has no effect on the result.

**Why both modes share one axis.** Advanced mode's reference level is the
sensitivity implied by the noise model, S = N + SNR_req (eq. 7), so
SNR − SNR_req = P_r − N − SNR_req = P_r − S. Both modes therefore plot "received
power over a sensitivity", with the bands at the same margin values; only the
source of S differs (datasheet vs. noise model). The SNR view adds SNR_req back to
the y values and shifts the bands up by the same amount.

**Default sensitivity.** −100 dBm, kept from earlier versions. The Advanced
defaults imply S = N + SNR_req = −107.0 dBm, so with defaults Simple mode is 7 dB
more conservative than Advanced mode (closure 353.6 vs. 792.2 nmi, ×0.45).
Enter your radio's datasheet value.

**±3 dB sweep.** Draws M ± 3 dB, i.e. the reference (S or SNR_req) 3 dB better
and worse. In free space this scales every distance by 10^(±3/20) = ×1.413 / ×0.708
(rule 2 under "Inputs explained"); the panel lists the swept closure distances.

For what each input means, how it moves the result and typical values, see
"Inputs explained". A step-by-step hand calculation with the default inputs is in
"Worked example (app defaults)".

## Exports

Choose the format in the Export… dialog's file-type list.

| Format | Contents |
|---|---|
| PNG, JPEG, PDF, SVG | The plot at 300 dpi, with the info-panel text beside it. |
| CSV | Sections separated by blank rows: inputs; results (EIRP, losses, N, closure and design-margin distances, notes); the line-item budget at the readout; then the plotted curve, one row per distance (`distance_nmi, distance_km, L_bf_dB, Pr_dBm, margin_dB`, plus `SNR_dB, Pr_minus_entered_S_dB` in Advanced mode). UTF-8 with BOM so Excel shows ψ and ± correctly; MATLAB reads it with `readcell`. |
| Interactive HTML (`.html`) | One self-contained page (no internet or extra software): the plot, hover readout, a marker you click or drag along the curve with the line-item budget beside it, mouse-wheel zoom, Shift-drag pan, double-click to reset. Opens in any browser; easy to email. |
| Interactive matplotlib (`.mplfig`) | The matplotlib figure itself, like a MATLAB `.fig`. Reopen with `py open_plot.py snr_plot.mplfig` for a window with zoom, pan and save, and the draggable readout. |

`.mplfig` files are Python pickles, which can run code when opened: only open
files you or a trusted colleague made.

## Equations and sources

All quantities in dB/dBm unless noted. Linear ratios are written L, F.

| # | Quantity | Equation | Source |
|---|---|---|---|
| 1 | EIRP | EIRP = P_t + G_t − L_t | [2], [4] Ch. 14 |
| 2 | Free-space basic transmission loss | L_bf = 32.45 + 20 log₁₀ f(MHz) + 20 log₁₀ d(km) | [1] eq. (6), [2] |
| 3 | Received power at receiver input | P_r = EIRP − L_misc − L_bf + G_r − L_rx | [2], [4] Ch. 14 |
| 4 | Noise temperature at receiver input | T_in = T_A / L + T₀ (1 − 1/L) + T₀ (F − 1) | [3], [4] Ch. 10 |
| 5 | Noise power | N = 10 log₁₀(k T_in B · 10³) dBm | [3], [4] Ch. 10, [5] |
| 6 | SNR | SNR = P_r − N | [4] Ch. 14 |
| 7 | Sensitivity implied by the noise model | S = N + SNR_req | [4] Ch. 14 |
| 8 | Distance for a target P_r | d = 10^((EIRP − L_misc + G_r − L_rx − P_r,target − 32.45 − 20 log₁₀ f) / 20) km | eq. 2 and 3 solved for d |
| 9 | Margin, Simple mode | M = P_r − S, with P_r = P_t + G_t − L_cable + G_r − L_bf | eq. 3 with L_misc = 0, L_t + L_rx = L_cable |
| 10 | Margin, Advanced mode | M = SNR − SNR_req = P_r − (N + SNR_req) | eq. 6, 7 |
| 11 | Polarization loss | L_pol = −10 log₁₀(PLF); PLF = cos²ψ (linear–linear), ½ (linear–circular), 1 (circular, same hand), 0 (opposite hand). With finite XPD: PLF = cos²ψ + sin²ψ · 10^(−XPD/10), and 10^(−XPD/10) for opposite hands | [14] Sec. 2.12.2; XPD floor is an approximation (see notes) |
| 12 | Pointing loss (each end) | L_point = 12 (θ / θ₃dB)² dB, valid for θ ≤ 1.29 θ₃dB | [19] recommends 1 and Annex 1: G(ψ) = G_m − 3 (ψ/ψ_b)², ψ_b = θ₃dB / 2 |

In Advanced mode eq. 3 becomes
P_r = EIRP − L_point,t − L_misc − L_bf − L_pol − L_point,r + G_r − L_rx.

Notes on the equations:
- **FSPL constant.** For f in MHz and d in km the constant is
  20 log₁₀(4π · 10⁶ · 10³ / c) = 32.4478 dB, which follows from Friis's
  free-space loss (4πd/λ)² [2]. ITU-R P.525 rounds it to 32.4 [1]; the code uses
  the unrounded value. The earlier version of this app used 32.44 (−0.008 dB).
- **Noise temperature chain (eq. 4).** Antenna (T_A) → Rx cable (loss L at physical
  temperature T₀ = 290 K) → receiver (noise factor F). A matched lossy line at
  temperature T has equivalent input noise temperature (L − 1) T, and a receiver has
  (F − 1) T₀ [3], [4]. Antenna and line noise are referred through the line (× 1/L)
  to the receiver input. With T_A = T₀ = 290 K this reduces to F T₀, so the cable
  then lowers only the signal; with a cold antenna (T_A < T₀, see [6]) the cable
  also adds noise.
- **Constants.** k = 1.380649 × 10⁻²³ J/K (exact) [5]; T₀ = 290 K, the standard
  reference temperature for noise figure [3], [4]; kT₀ = −173.98 dBm/Hz.
- **Noise bandwidth.** B is the receiver's equivalent noise bandwidth, not the
  occupied or 3 dB bandwidth. Use the receiver/modem datasheet value.

- **Polarization (eq. 11).** Ideal antennas give a perfect null for crossed
  polarizations, which no real link has. The app adds the antenna's cross-polar
  response in power, XPD dB below the co-polar response, so cross-pol loss is
  capped at XPD. This is an approximation (it ignores the phase between the co-
  and cross-polar components); use the measured XPD of your antennas, or 20 dB
  if unknown *(practice)*. Defaults: linear–linear, ψ = 0 → 0 dB.
- **Pointing (eq. 12).** The ITU-R S.672 main-lobe pattern is parabolic in dB
  [19]; with ψ_b = θ₃dB/2 it is 12(θ/θ₃dB)², which gives 3 dB at half the 3 dB
  beamwidth, as it must. It holds in the main lobe up to a·ψ_b with a = 2.58 for
  −20 dB side lobes, i.e. θ ≤ 1.29 θ₃dB; beyond that the info panel shows a
  warning. Defaults: 0° error, 60° beamwidth → 0 dB. The antenna gains stay the
  boresight values; pointing loss is the reduction from boresight.

Assumptions and limits:
- Free space only: no ground reflection (two-ray), terrain, atmospheric gas
  absorption (ITU-R P.676) or rain (ITU-R P.838). Lump any of these into
  "Misc/fade loss". Polarization and pointing have their own inputs in Advanced mode.
- Far field, matched antennas, line-of-sight path. FSPL is not valid inside
  the far-field distance 2D²/λ.
- Rx cable at T₀ = 290 K physical temperature; Rx cable loss must be ≥ 0 dB.
- SNR is evaluated at the receiver input. No interference, phase noise,
  implementation loss or processing gain is modelled; include these in the
  required SNR.
- The entered sensitivity is kept for comparison; the parameter box shows it
  next to the sensitivity implied by the noise model.

## Inputs explained

Each input below lists what it is, where it enters the equations above (eq. numbers
refer to the table in "Equations and sources"), how strongly it moves the result,
and typical values. Bracketed numbers are the references at the end of this file.
"Typical" values from general practice, rather than from a cited document, are
marked *(practice)*; check your own hardware's datasheet before relying on them.

### Two rules that explain every sensitivity

1. **Every input in dB adds directly to SNR.** P_r and N are sums of dB terms
   (eq. 3, 5), so +1 dB anywhere in the signal path is +1 dB of SNR at every
   distance, and +1 dB of noise is −1 dB of SNR. One exception: Rx cable loss
   with T_A below 290 K also adds noise (eq. 4), so it costs more than 1:1
   (see its row below).
2. **Range scales as 10^(ΔdB/20).** FSPL grows as 20 log₁₀ d (eq. 2), so
   - doubling distance costs 20 log₁₀ 2 = **6.02 dB**, and 10× distance costs **20 dB**;
   - any change of Δ dB in the budget multiplies the closure distances (eq. 8) by
     10^(Δ/20): +3 dB → ×1.41, +6 dB → ×2.0, +10 dB → ×3.16, +20 dB → ×10.

### Transmitter side

| Input | Units | Enters | Effect on result | Typical values |
|---|---|---|---|---|
| **Transmit power** P_t | W (converted to dBm: 10 log₁₀(1000 P)) | eq. 1 → EIRP → eq. 3 | +1 dB P_t = +1 dB SNR. Doubling watts = +3.01 dB, range ×1.41. 10× watts = +10 dB, range ×3.16. | LoRa chip SX1276: up to +20 dBm (0.1 W) [7]. 902–928 MHz Part 15 digital systems: 1 W (30 dBm) conducted max [9]. Aircraft ATC/Mode S transponders: 70–500 W peak (48.5–57 dBm) [13]. |
| **Tx antenna gain** G_t | dBi | eq. 1 | dB for dB, same as P_t. In this model gain is a fixed number; it does not change with frequency. | Isotropic 0 dBi; half-wave dipole 2.15 dBi [14]; electrically short handheld whips are below a dipole [14]; Yagis and patch arrays 6–15 dBi *(practice)*; dish G = η(πD/λ)² with η ≈ 0.55–0.7 [14] (a 4 ft dish at 12 GHz ≈ 41.5 dBi). |
| **Tx cable loss** L_t | dB | eq. 1 | −1 dB L_t = +1 dB SNR. Only reduces signal (Tx side adds no receiver noise). Include connectors and any filter/diplexer. | LMR-400 at 900 MHz: 3.9 dB / 100 ft (12.8 dB / 100 m) [10], so the 1 dB default ≈ 25 ft of LMR-400. Thin RG-58-class cable is several times worse *(practice)*. |

Note on regulatory limits: under 47 CFR 15.247(b)(4), a 902–928 MHz device using an
antenna above 6 dBi must cut conducted power by the excess gain [9]. The defaults
(1 W into 10 dBi) are 4 dB over that rule for an unlicensed device; a compliant
setup would be about 4 dB worse in every number below (range ×0.63).

### Path

| Input | Units | Enters | Effect on result | Typical values |
|---|---|---|---|---|
| **Frequency** f | MHz | eq. 2 (+20 log₁₀ f) | With fixed antenna gains, doubling f costs 6.02 dB (range ×0.5). Does **not** affect noise in this model. With fixed antenna *size* (dishes), gain rises 20 log₁₀ f at each end, so higher f can win overall [2], [14]. | 902–928 MHz ISM (default 915) [9]; 1090 MHz ATC/ADS-B replies [13]; 1575.42 MHz GPS L1 [11]; ~12 GHz Ku-band satellite downlink *(practice)*. |
| **Misc/fade loss** L_misc | dB | eq. 3 | dB for dB loss of SNR, at every distance. Use it for everything the free-space model leaves out. | 0 dB for clear line of sight. Polarization and pointing have their own inputs in Advanced mode (eq. 11, 12); do not count them here too. Rain at Ku band: per [18]. Multipath (Rayleigh) fading, see derivation below: ≈10 dB for 90 %, **20 dB for 99 %**, 30 dB for 99.9 % availability [15]. |

**Rayleigh fade depth (derivation).** In a Rayleigh channel the received power p is
exponentially distributed about its mean p̄ [15]: P(p < x p̄) = 1 − e^(−x).
For an outage probability P_out, x = −ln(1 − P_out), so the needed allowance is
−10 log₁₀(−ln(1 − P_out)) dB: P_out = 10 % → 9.8 dB, 1 % → 20.0 dB, 0.1 % → 30.0 dB.

### Receiver side and noise

| Input | Units | Enters | Effect on result | Typical values |
|---|---|---|---|---|
| **Rx antenna gain** G_r | dBi | eq. 3 | +1 dB = +1 dB SNR. The model treats antenna noise separately (T_A), so gain raises signal only. | Same range as G_t above. |
| **Rx cable loss** L_rx | dB, ≥ 0 | eq. 3 (signal) **and** eq. 4 (noise) | Always lowers the signal dB for dB. With T_A = 290 K the line is at the same temperature as the antenna, so noise at the receiver input is unchanged and SNR drops exactly L_rx dB. With a cold antenna (T_A < 290 K) the cable also **adds** noise, so it costs more than L_rx. This is why LNAs are mounted at the antenna. | Same cables as Tx side [10]; 0.1–0.5 dB if the LNA is at the antenna *(practice)*. |
| **Rx noise figure** NF | dB, ≥ 0 | eq. 4: T₀(F − 1) | With T_A = 290 K, N = kT₀B + NF (+1 dB NF = −1 dB SNR exactly). With a cold antenna, a low NF matters much more (see what-ifs below). | SX1276-class LoRa receivers: ≈6 dB assumed by Semtech [8]; discrete low-noise amplifiers 0.5–2 dB *(practice)*; integrated transceivers 3–10 dB *(practice)*. |
| **Antenna noise temp** T_A | K | eq. 4: T_A / L | Sets the noise the antenna itself collects. 290 K means the antenna sees the warm Earth (or you do not know better). Lower T_A only helps if NF and L_rx are also low. | Terrestrial antenna pointed at the horizon: ≈290 K. Earth-station antenna looking at clear sky at 1–10 GHz: tens of K [6] Sec. 3.1. Below ~250 MHz man-made noise dominates: ITU-R P.372 residential, F_am = 72.5 − 27.7 log₁₀ f(MHz) dB, T_A = 290·10^(F_am/10) [6] Table 1 → ≈14,900 K at 100 MHz, ≈420,000 K at 30 MHz. |
| **Noise bandwidth** B | kHz | eq. 5 (+10 log₁₀ B) | Doubling B = −3.01 dB SNR; 10× B = −10 dB. Narrower is better for SNR but limits data rate. | LoRa: 7.8–500 kHz (125 kHz default) [7]; narrowband land-mobile FM: 12.5 kHz channels *(practice)*; GPS C/A: ≈2 MHz main lobe (1.023 Mchip/s) [11]; Wi-Fi: 20–160 MHz *(practice)*. |

Noise what-ifs (rest of the defaults unchanged, ΔN relative to the default 1155 K):

| T_A (K) | L_rx (dB) | NF (dB) | T_in (K) | ΔN = Δ(−SNR) (dB) |
|---|---|---|---|---|
| 290 | 1 | 6 | 1155 | 0.00 (default) |
| 290 | 1 | 7 | 1453 | +1.00 |
| 50 | 1 | 6 | 964 | −0.78 |
| 290 | 0 | 1 | 365 | −5.00 |
| 50 | 1 | 1 | 174 | −8.21 |
| 50 | 0 | 1 | 125 | −9.65 |

Lowering T_A from 290 K to 50 K gains only 0.78 dB with a 6 dB NF receiver, but
9.65 dB with a 1 dB NF LNA at the antenna (L_rx = 0). The receiver noise has to
be small before a cold sky is worth anything.

### Antenna losses (Advanced mode)

| Input | Units | Enters | Effect on result | Typical values |
|---|---|---|---|---|
| **Polarization pair** | choice | eq. 11 | Linear–circular costs 3.01 dB; circular of opposite hand costs XPD dB. | Most terrestrial links are linear–linear; GPS and many satellite links are RHCP [11]. |
| **Pol. angle ψ** | deg | eq. 11 (linear–linear only) | 0° → 0 dB, 45° → 3.01 dB, 60° → 6.02 dB, 90° → XPD. | A handheld whip tilted 30–60° from vertical *(practice)*. |
| **Cross-pol discrim. XPD** | dB, ≥ 0 | eq. 11 | Caps the loss for crossed polarizations. | 15–30 dB for typical antennas, 30+ dB for good feeds *(practice)*; default 20 dB. |
| **Tx / Rx pointing error θ** | deg, ≥ 0 | eq. 12 | 12(θ/θ₃dB)²: half the beamwidth costs 3 dB. Matters only for directional antennas. | Use the expected error (mount, wind, tracking). |
| **Tx / Rx 3 dB beamwidth θ₃dB** | deg, > 0 | eq. 12 | Narrower beams make the same error cost more. | Half-wave dipole: 78° in the E-plane [14]; 10 dBi Yagi ≈ 50–60° *(practice)*; dish θ₃dB ≈ 70 λ/D degrees [14]. |

### Requirements and margins (these do not change the SNR curve)

| Input | Units | Enters | Effect on result | Typical values |
|---|---|---|---|---|
| **Required SNR** SNR_req | dB | eq. 7, 8; red guide line | Moves the closure line and both closure distances; the SNR curve itself is unchanged. +1 dB requirement = closure distance ×0.89. Convert from E_b/N₀: SNR = E_b/N₀ + 10 log₁₀(R_b / B) [16]. | LoRa SF7 to SF12: −7.5 to −20 dB (spreading gain makes it negative) [7]. Uncoded BPSK at BER 10⁻⁵: E_b/N₀ = 9.6 dB [16]. DVB-S2: E_s/N₀ from −2.35 dB (QPSK 1/4) to 16.05 dB (32APSK 9/10) [12]. The 10 dB default is conservative for LoRa. |
| **Design margin** | dB | green guide line; eq. 8 with target N + SNR_req + margin | Moves the design-margin distance by 10^(−Δ/20); does not touch the curves. The design-margin distance is always the closure distance × 10^(−margin/20) (20 dB → ÷10). | Margin covers what the model does not: fading, aging, pointing, interference. Fixed line-of-sight links commonly carry 3–10 dB *(practice)*; the 20 dB default is about the 99 % Rayleigh fade depth derived above. Do not count fading twice in both Misc/fade loss and here. |
| **Rx min sensitivity** S | dBm | Simple: eq. 9, the margin reference. Advanced: dotted curve only, P_r − S | In Simple mode +1 dB of S is −1 dB of margin. In Advanced mode it is shown for comparison with a datasheet; it does not enter the noise model. If the noise model is right, S ≈ N + SNR_req. | SX1276 at 125 kHz: −123 dBm (SF7) to −136 dBm (SF12) [7]. Mode S transponder MTL: −74 ± 3 dBm [13]. GPS L1 C/A minimum received signal: −158.5 dBW = −128.5 dBm, below the thermal noise in its band; it works because despreading adds processing gain [11]. |
| **User distance** | nmi | evaluation point only | Picks where the SNR marker sits and sets the plot range. It does not change any curve. | Must also be within the radio horizon, which free space ignores (see the worked example). |

**Cross-check of the noise model against a datasheet.** Semtech writes LoRa
sensitivity as S = −174 + 10 log₁₀ B + NF + SNR [8]. For B = 125 kHz, NF = 6 dB and
SF12 (SNR = −20 dB) [7]: −174 + 50.97 + 6 − 20 = **−137.0 dBm**, against the
datasheet's measured −136 dBm [7]. The app's defaults are this same receiver with
SNR_req = +10 dB instead of −20 dB.

## Worked example (app defaults)

The steps below are Advanced mode. Simple mode with its defaults (S = −100 dBm,
total cable loss 2 dB) is short: P_r(50 nmi) = 30 + 10 − 2 + 10 − 131.01 =
−83.01 dBm, so M = +17.0 dB; closure (M = 0) at 353.63 nmi and M = 20 dB at
35.36 nmi (eq. 8 with target −100 and −80 dBm).

Inputs: P_t = 1 W, G_t = 10 dBi, L_t = 1 dB, f = 915 MHz, G_r = 10 dBi, L_rx = 1 dB,
S = −100 dBm, d = 50 nmi, B = 125 kHz, NF = 6 dB, T_A = 290 K, SNR_req = 10 dB,
L_misc = 0 dB, design margin = 20 dB.

Every number below was checked against the app: the code's own functions were run
headless and the plot's parameter box reads EIRP 39.0 dBm, T_in = 1155 K,
N = −117.0 dBm, S (N+SNR_req) = −107.0 dBm, SNR 34.0 dB @ 50.00 nmi,
SNR = req @ 792.23 nmi, SNR = req+20 dB @ 79.22 nmi.

**Step 1. Transmit power in dBm.**
P_t = 10 log₁₀(1 W × 1000 mW/W) = **30.00 dBm**

**Step 2. EIRP (eq. 1).**
EIRP = 30.00 + 10 − 1 = **39.00 dBm** (7.9 W)

**Step 3. Distance.**
d = 50 nmi × 1.852 km/nmi = **92.60 km** (57.54 statute mi)

**Step 4. Free-space path loss (eq. 2).**

| Term | Value (dB) |
|---|---|
| Constant 20 log₁₀(4π·10⁹ / c) | 32.4478 |
| 20 log₁₀(915) | 59.2284 |
| 20 log₁₀(92.60) | 39.3322 |
| **L_bf** | **131.0084** |

**Step 5. Received power at the receiver input (eq. 3).**
P_r = 39.00 − 0 − 131.01 + 10 − 1 = **−83.01 dBm**

**Step 6. Noise temperature at the receiver input (eq. 4).**
L = 10^(1/10) = 1.2589, F = 10^(6/10) = 3.9811

| Term | Expression | Value (K) |
|---|---|---|
| Antenna through cable | T_A / L = 290 / 1.2589 | 230.36 |
| Cable's own noise | T₀(1 − 1/L) = 290 × 0.20567 | 59.64 |
| Receiver | T₀(F − 1) = 290 × 2.9811 | 864.51 |
| **T_in** | | **1154.51** |

The first two terms sum to exactly 290 K because T_A = T₀, so T_in = F·T₀ and the
cable has not changed the noise (it cost 1 dB of signal in step 5).

**Step 7. Noise power (eq. 5).**

| Term | Value |
|---|---|
| kT₀ = 10 log₁₀(1.380649×10⁻²³ × 290 × 1000) | −173.98 dBm/Hz |
| + 10 log₁₀(T_in / T₀) = 10 log₁₀ F | +6.00 dB |
| + 10 log₁₀ B = 10 log₁₀(125,000) | +50.97 dB |
| **N** | **−117.01 dBm** |

**Step 8. SNR at 50 nmi (eq. 6).**
SNR = −83.01 − (−117.01) = **34.00 dB**

**Step 9. Margins at 50 nmi.**

| Margin | Calculation | Value |
|---|---|---|
| Over required SNR | 34.00 − 10 | **24.00 dB** |
| Over required SNR + design margin | 34.00 − 30 | **4.00 dB** |
| Over entered sensitivity (dashed curve) | −83.01 − (−100) | 16.99 dB |
| Over noise-model sensitivity | −83.01 − (−107.01) | 24.00 dB |

**Step 10. Sensitivity implied by the noise model (eq. 7).**
S = N + SNR_req = −117.01 + 10 = **−107.01 dBm**. The entered default (−100 dBm) is
7 dB more pessimistic than the noise model; −107 dBm is the value consistent with
the other defaults. The default has not been changed; the dashed curve simply sits
7 dB below the SNR − SNR_req line.

**Step 11. Closure distances (eq. 8).** Because FSPL is 20 log₁₀ d, the margin at
a known distance converts straight to range:

| Point | Calculation | Distance |
|---|---|---|
| SNR = SNR_req (link closes) | 50 nmi × 10^(24.00/20) = 50 × 15.845 | **792.2 nmi** (1467 km) |
| SNR = SNR_req + 20 dB | 50 nmi × 10^(4.00/20) = 50 × 1.585 | **79.22 nmi** (146.7 km) |

Eq. 8 directly gives the same result; e.g. for closure, P_r,target = −107.01 dBm:
rhs = 39 − 0 + 10 − 1 + 107.01 − 32.45 − 59.23 = 63.33 dB, d = 10^(63.33/20) =
1467 km = 792.2 nmi.

**Step 12. Reality check: radio horizon.** Free space assumes a clear line of
sight, which the curvature of the Earth limits. With the standard 4/3 effective
Earth radius [17], the radio horizon from an antenna at height h is
d = √(2 · (4/3) · 6371 km · h), which works out to **d ≈ 1.23 √h(ft) nmi**. The total
path is the sum of both ends' horizons:

| Link | Equal heights needed at both ends | One end on the ground (h ≈ 0) |
|---|---|---|
| 50 nmi | ≈ 414 ft each | ≈ 1,660 ft |
| 79.2 nmi | ≈ 1,040 ft each | ≈ 4,160 ft |
| 792 nmi | ≈ 104,000 ft each (not ground-to-ground) | ≈ 415,000 ft |

So the defaults describe an air-to-ground or air-to-air link; between two masts at
ground level the horizon, terrain and Fresnel-zone clearance, not FSPL, limit
range. 792 nmi closure is only meaningful for, e.g., aircraft at altitude or a
satellite path.

References:
1. ITU-R Recommendation P.525-5 (11/2024), *Calculation of free-space attenuation*,
   Sec. 2.3, eq. (6). https://www.itu.int/rec/R-REC-P.525
2. H. T. Friis, "A Note on a Simple Transmission Formula," *Proc. IRE*, vol. 34,
   no. 5, pp. 254–256, May 1946. doi:10.1109/JRPROC.1946.234568
3. H. T. Friis, "Noise Figures of Radio Receivers," *Proc. IRE*, vol. 32, no. 7,
   pp. 419–422, Jul. 1944. doi:10.1109/JRPROC.1944.232049
4. D. M. Pozar, *Microwave Engineering*, 4th ed., Wiley, 2012. Ch. 10 (noise
   temperature, noise figure, lossy lines, cascades) and Ch. 14 (Friis formula,
   link budget, system noise).
5. BIPM, *The International System of Units (SI Brochure)*, 9th ed., 2019
   (k and c exact). NIST value of k: https://physics.nist.gov/cgi-bin/cuu/Value?k
6. ITU-R Recommendation P.372-18 (09/2026), *Radio noise* (external noise and
   antenna noise temperature). https://www.itu.int/rec/R-REC-P.372
7. Semtech, *SX1276/77/78/79 Datasheet*, Rev. 7, May 2020: Table 9 (PA_BOOST
   +20 dBm), Table 10 (sensitivity at 125 kHz: −123 dBm SF7 to −136 dBm SF12),
   Sec. 4.1.1.2 (demodulator SNR −5 dB SF6 to −20 dB SF12), LoRa bandwidths
   7.8–500 kHz. https://www.semtech.com/products/wireless-rf/lora-connect/sx1276
8. Semtech, AN1200.22, *LoRa Modulation Basics*, Rev. 2, May 2015, Sec. 4
   (sensitivity = −174 + 10 log₁₀ B + NF + SNR, NF = 6 dB).
9. 47 CFR § 15.247(b)(3)–(b)(4), 902–928 MHz: 1 W conducted, reduced dB for dB
   for antenna gain above 6 dBi. https://www.ecfr.gov/current/title-47/part-15/section-15.247
10. Times Microwave Systems, *LMR-400 Flexible Low Loss Coaxial Cable* datasheet
    (3.9 dB/100 ft at 900 MHz). https://www.timesmicrowave.com
11. *IS-GPS-200N*, Navstar GPS Space Segment/Navigation User Interfaces, Sec. 3.3.1.6
    and Table 3-Va (L1 C/A minimum received power −158.5 dBW at a 3 dBi linear
    antenna). https://www.gps.gov/technical/icwg/IS-GPS-200N.pdf
12. ETSI EN 302 307 V1.3.1 (DVB-S2), Table 13 (ideal E_s/N₀ at quasi-error-free
    for each MODCOD). https://www.etsi.org/deliver/etsi_EN/302300_302399/302307/01.03.01_20/en_302307v010301a.pdf
13. 14 CFR Part 43, Appendix F, *ATC Transponder Tests and Inspections* (peak power
    18.5–21.0 dBW minimum, 27.0 dBW maximum; Mode S MTL −74 ± 3 dBm).
    https://www.law.cornell.edu/cfr/text/14/appendix-F_to_part_43
14. C. A. Balanis, *Antenna Theory: Analysis and Design*, 4th ed., Wiley, 2016:
    Ch. 2 (gain, aperture efficiency, polarization loss factor), Ch. 4 (half-wave
    dipole, 2.15 dBi), Ch. 15 (reflector antennas).
15. T. S. Rappaport, *Wireless Communications: Principles and Practice*, 2nd ed.,
    Prentice Hall, 2002, Ch. 5 (Rayleigh fading distribution).
16. B. Sklar, *Digital Communications: Fundamentals and Applications*, 2nd ed.,
    Prentice Hall, 2001: Ch. 3 (E_b/N₀ and SNR: SNR = (E_b/N₀)(R_b/W)) and Ch. 4
    (BPSK bit-error probability, E_b/N₀ = 9.6 dB at 10⁻⁵).
17. ITU-R Recommendation P.834, *Effects of tropospheric refraction on
    radiowave propagation* (effective Earth radius factor k = 4/3).
    https://www.itu.int/rec/R-REC-P.834
18. ITU-R Recommendations P.838 (*Specific attenuation model for rain*) and P.618
    (*Propagation data and prediction methods for Earth-space systems*).
    https://www.itu.int/rec/R-REC-P.838 , https://www.itu.int/rec/R-REC-P.618
19. ITU-R Recommendation S.672-4 (09/1997), *Satellite antenna radiation pattern
    for use as a design objective in the fixed-satellite service employing
    geostationary satellites*, recommends 1 and Annex 1 (main lobe
    G(ψ) = G_m − 3(ψ/ψ_b)², ψ_b = half the 3 dB beamwidth, valid to 2.58 ψ_b for
    −20 dB side lobes). https://www.itu.int/rec/R-REC-S.672

Plot range:
- The x axis scales with the user distance (user + 10 nmi, or 2x the
  user distance below 10 nmi). If the design-margin distance is more than 10x
  the user distance, it is left off the plot and the parameter box marks
  it "(off plot)".
