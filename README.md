# SNR-App
Plots the Signal-to-Noise Ratio (SNR) margin relative to receiver sensitivity as a function of distance, using the  Free-Space Path Loss (FSPL) model.

Features:
- User input fields for transmit power, antenna gains, cable losses, frequency, 
  receiver sensitivity, and user-defined distance.
- Computes Equivalent Isotropically Radiated Power (EIRP) and closed-form 
  distance where SNR margin = 20 dB.
- Displays SNR margin curve with guides for:
    • 0 dB margin (minimum link closure)
    • 20 dB margin (typical design threshold)
    • User-specified distance
- Interactive draggable marker to inspect SNR margin values anywhere along the curve.
- Dual x-axis: distance in nautical miles (bottom) and kilometers (top).
- Parameter summary box with link budget details.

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

Notes:
- The plotted quantity is received power minus receiver sensitivity
  (link margin); no noise bandwidth or noise figure is modelled.
- The x axis scales with the user distance (user + 10 nmi, or 2x the
  user distance below 10 nmi). If the 20 dB distance is more than 10x
  the user distance, it is left off the plot and the parameter box marks
  it "(off plot)".
