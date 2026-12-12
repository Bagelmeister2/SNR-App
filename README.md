# SNR-App
Plots the signal-to-noise ratio (SNR) and the link margin over receiver sensitivity
as a function of distance, using the free-space path loss (FSPL) model and a
thermal noise floor (kTB plus receiver noise figure).

Features:
- Inputs: transmit power, antenna gains, cable losses, frequency, receiver
  sensitivity, user distance, noise bandwidth, receiver noise figure, antenna
  noise temperature, required SNR, misc/fade loss and design margin.
- Computes EIRP, the receiver-input noise temperature and noise power, the
  sensitivity implied by the noise model (N + SNR_req), and closed-form distances
  where SNR = SNR_req (link closure) and SNR = SNR_req + design margin.
- Plots SNR (Pr − N) and margin over the entered sensitivity (Pr − S), with guides
  for 0 dB, the required SNR, the design-margin SNR and the user distance.
- Interactive draggable marker to read SNR anywhere along the curve.
- Dual x-axis: distance in nautical miles (bottom) and kilometers (top).
- Parameter summary box with the link budget and noise details.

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

Assumptions and limits:
- Free space only: no ground reflection (two-ray), terrain, atmospheric gas
  absorption (ITU-R P.676), rain (ITU-R P.838) or polarization mismatch. Lump any
  of these into "Misc/fade loss".
- Far field, matched antennas, line-of-sight path. FSPL is not valid inside
  the far-field distance 2D²/λ.
- Rx cable at T₀ = 290 K physical temperature; Rx cable loss must be ≥ 0 dB.
- SNR is evaluated at the receiver input. No interference, phase noise,
  implementation loss or processing gain is modelled; include these in the
  required SNR.
- The entered sensitivity is kept for comparison; the parameter box shows it
  next to the sensitivity implied by the noise model.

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

Plot range:
- The x axis scales with the user distance (user + 10 nmi, or 2x the
  user distance below 10 nmi). If the design-margin distance is more than 10x
  the user distance, it is left off the plot and the parameter box marks
  it "(off plot)".
