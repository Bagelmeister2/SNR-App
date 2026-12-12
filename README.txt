=========================================================
README: Installation and Running Guide (Windows)
=========================================================

SNRvsDistance.py is a desktop GUI (Tkinter + matplotlib) that plots
link margin over distance using the Free-Space Path Loss model.
It reads no input files; all parameters are entered in the window.

---------------------------------------------------------
Required Libraries
---------------------------------------------------------
1. numpy         (>= 1.21) numerical calculations
2. matplotlib    (>= 3.7)  plotting and the embedded figure
3. tkinter                 GUI toolkit; ships with the python.org
                           Windows installer (keep "tcl/tk and IDLE"
                           checked during installation)

---------------------------------------------------------
Installing Python
---------------------------------------------------------
1. Download and install Python (Windows installer):
   https://www.python.org/downloads/windows/

2. Verify the installation from Command Prompt:

   py --version

---------------------------------------------------------
Installing Python Libraries
---------------------------------------------------------
From Command Prompt or PowerShell, in the repository folder:

    py -m pip install -r requirements.txt

   (py is the Python launcher; -m runs pip as a module of that
   Python, so the libraries go to the interpreter you will use.)

---------------------------------------------------------
(Optional) Verifying Installation
---------------------------------------------------------
    py -c "import numpy, matplotlib, tkinter; print('OK')"

---------------------------------------------------------
Running the Script
---------------------------------------------------------
Either:
  - Double-click SNRvsDistance.py, or
  - From the repository folder:  py SNRvsDistance.py

To view or change the code, open it in IDLE (File -> Open...)
and press F5 (Run -> Run Module).

"Save Image" writes PNG, JPEG, PDF or SVG at 300 dpi.

=========================================================
