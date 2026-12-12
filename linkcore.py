"""Link-budget calculation core for SNR-App. Pure functions, no Tk, no plotting.

Both app modes use this module:
  - Simple mode: sensitivity-based free-space budget, margin M = P_r - S.
  - Advanced mode: thermal noise model, margin M = SNR - SNR_req = P_r - (N + SNR_req).
Writing both as "P_r minus a reference level" lets one plot, one distance solver
and one set of tests serve both modes.

Equations and sources (see README.md, "Equations and sources"):

[1] ITU-R P.525-5 (11/2024), "Calculation of free-space attenuation",
    Sec. 2.3 eq. (6): L_bf = 32.4 + 20 log10 f(MHz) + 20 log10 d(km) dB.
    https://www.itu.int/rec/R-REC-P.525
[2] H. T. Friis, "A Note on a Simple Transmission Formula," Proc. IRE,
    vol. 34, no. 5, pp. 254-256, May 1946, doi:10.1109/JRPROC.1946.234568.
[3] H. T. Friis, "Noise Figures of Radio Receivers," Proc. IRE, vol. 32,
    no. 7, pp. 419-422, Jul. 1944, doi:10.1109/JRPROC.1944.232049.
[4] D. M. Pozar, Microwave Engineering, 4th ed., Wiley, 2012, Ch. 10
    (noise temperature, noise figure, lossy line, cascades) and Ch. 14
    (Friis formula, link budget, system noise temperature).
[5] BIPM, The International System of Units (SI Brochure), 9th ed., 2019:
    k = 1.380649e-23 J/K exactly; c = 299 792 458 m/s exactly.
    https://physics.nist.gov/cgi-bin/cuu/Value?k
[6] ITU-R P.372-18 (09/2026), "Radio noise" (external/antenna noise
    temperature). https://www.itu.int/rec/R-REC-P.372
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, fields

import numpy as np

KM_PER_NMI = 1.852          # exact, international nautical mile
DM_MAX_FACTOR = 10.0        # show the design-margin point only if within 10x the user distance
SIMPLE_DESIGN_MARGIN_DB = 20.0  # Simple mode: fixed design margin over sensitivity
SWEEP_DB = 3.0              # +/- sweep applied to the margin reference level

MODES = ("simple", "advanced")

# --- Physical constants -----------------------------------------------------
K_BOLTZMANN = 1.380649e-23  # J/K, exact by definition [5]
T0_K = 290.0                # K, standard reference temperature for noise figure [3], [4]
C_M_PER_S = 299_792_458.0   # m/s, exact by definition [5]

# FSPL constant for f in MHz and d in km: 20*log10(4*pi*1e6*1e3 / c) = 32.4478 dB.
# Derived from the Friis free-space loss (4*pi*d/lambda)^2 [2]; ITU-R P.525
# eq. (6) rounds it to 32.4 [1]. The unrounded value is used here.
FSPL_CONST_DB = 20.0 * math.log10(4.0 * math.pi * 1e6 * 1e3 / C_M_PER_S)


# --- Elementary equations ---------------------------------------------------
def w_to_dbm(watts: float) -> float:
    """Power in dBm: P = 10 log10(P_W / 1 mW)."""
    if watts <= 0:
        raise ValueError("Transmit power (W) must be > 0.")
    return 10 * math.log10(watts * 1000.0)


def fspl_db(f_mhz, d_km):
    """Free-space basic transmission loss (dB) between isotropic antennas [1] eq. (6), [2]."""
    return FSPL_CONST_DB + 20.0 * np.log10(f_mhz) + 20.0 * np.log10(d_km)


def rx_input_noise_temp_k(t_ant_k: float, rx_loss_db: float, nf_db: float) -> float:
    """System noise temperature (K) referred to the receiver input.

    Chain: antenna (T_A) -> Rx cable (loss L, physical temperature T0) -> receiver (F).
      - A matched lossy line at physical temperature T has gain 1/L and
        equivalent input noise temperature T_e = (L - 1) T            [4] Ch. 10
      - Receiver equivalent input noise temperature T_e = (F - 1) T0  [3], [4] Ch. 10
    Referring the antenna and line noise through the line (x 1/L) to the receiver input:
      T_in = T_A / L + T0 (1 - 1/L) + T0 (F - 1)
    With T_A = T0 this reduces to F*T0: the cable then lowers only the signal, not the
    noise at the receiver input.
    """
    L = 10.0 ** (rx_loss_db / 10.0)
    F = 10.0 ** (nf_db / 10.0)
    return t_ant_k / L + T0_K * (1.0 - 1.0 / L) + T0_K * (F - 1.0)


def noise_power_dbm(t_sys_k: float, bw_hz: float) -> float:
    """Thermal noise power N = k T B (dBm) [3], [4]. At T = 290 K, kT = -173.98 dBm/Hz."""
    return 10.0 * math.log10(K_BOLTZMANN * t_sys_k * bw_hz * 1e3)


def distance_for_pr_nmi(eirp_dbm, f_mhz, rx_gain_db, rx_loss_db, misc_loss_db, pr_target_dbm):
    """Closed-form distance (nmi) at which received power equals pr_target_dbm.

    Solves Pr = EIRP - L_misc - L_bf(f, d) + G_r - L_rx for d, with L_bf from [1] eq. (6).
    """
    rhs = (eirp_dbm - misc_loss_db + rx_gain_db - rx_loss_db - pr_target_dbm
           - FSPL_CONST_DB - 20.0 * math.log10(f_mhz))
    d_km = 10.0 ** (rhs / 20.0)
    return d_km / KM_PER_NMI


def split_cable_loss(total_db: float, prev_rx_db: float) -> tuple[float, float]:
    """Map Simple mode's combined cable loss onto Advanced mode's Tx/Rx pair.

    The Rx share is kept where possible because it is the share that enters the
    noise temperature (eq. for T_in above); the change goes to the Tx side, which
    only lowers EIRP. If the new total is below the old Rx share, all of it is Rx.
    Returns (tx_loss_db, rx_loss_db) with tx + rx == total.
    """
    if total_db < 0:
        raise ValueError("Cable loss must be >= 0 dB.")
    rx = min(max(prev_rx_db, 0.0), total_db)
    return total_db - rx, rx


# --- Parameters ---------------------------------------------------------------
@dataclass
class LinkParams:
    """Every input of both modes. Simple mode reads a subset; switching modes never
    discards a value. Units are in the field names."""
    tx_power_w: float = 1.0
    tx_gain_dbi: float = 10.0
    tx_loss_db: float = 1.0
    freq_mhz: float = 915.0
    rx_gain_dbi: float = 10.0
    rx_loss_db: float = 1.0
    rx_sens_dbm: float = -100.0
    user_dist_nmi: float = 50.0
    noise_bw_khz: float = 125.0
    nf_db: float = 6.0
    t_ant_k: float = 290.0
    snr_req_db: float = 10.0
    misc_loss_db: float = 0.0
    design_margin_db: float = 20.0

    @property
    def cable_loss_total_db(self) -> float:
        return self.tx_loss_db + self.rx_loss_db


# Inputs shown per mode, in display order: (field name, label, group).
FIELD_LABELS = {
    "tx_power_w": "Transmit power (W)",
    "tx_gain_dbi": "Tx antenna gain (dBi)",
    "tx_loss_db": "Tx cable loss (dB)",
    "freq_mhz": "Frequency (MHz)",
    "rx_gain_dbi": "Rx antenna gain (dBi)",
    "rx_loss_db": "Rx cable loss (dB)",
    "rx_sens_dbm": "Rx min sensitivity (dBm)",
    "user_dist_nmi": "User distance (nmi)",
    "noise_bw_khz": "Noise bandwidth (kHz)",
    "nf_db": "Rx noise figure (dB)",
    "t_ant_k": "Antenna noise temp (K)",
    "snr_req_db": "Required SNR (dB)",
    "misc_loss_db": "Misc/fade loss (dB)",
    "design_margin_db": "Design margin (dB)",
}


def validate(p: LinkParams, mode: str) -> None:
    """Raise ValueError with a user-facing message if the inputs cannot be computed."""
    if mode not in MODES:
        raise ValueError(f"Unknown mode: {mode}")
    for f in fields(p):
        v = getattr(p, f.name)
        if not math.isfinite(v):
            raise ValueError(f"Value must be finite for: {FIELD_LABELS[f.name]}")
    if p.tx_power_w <= 0:
        raise ValueError("Transmit power (W) must be > 0.")
    if p.freq_mhz <= 0:
        raise ValueError("Frequency must be > 0.")
    if p.user_dist_nmi <= 0:
        raise ValueError("User distance must be > 0.")
    if mode == "simple":
        if p.cable_loss_total_db < 0:
            raise ValueError("Cable loss must be >= 0 dB.")
        return
    if p.noise_bw_khz <= 0:
        raise ValueError("Noise bandwidth must be > 0.")
    if p.nf_db < 0:
        raise ValueError("Noise figure must be >= 0 dB.")
    if p.t_ant_k < 0:
        raise ValueError("Antenna noise temperature must be >= 0 K.")
    if p.rx_loss_db < 0:
        raise ValueError("Rx cable loss must be >= 0 dB (passive line in the noise model).")
    if rx_input_noise_temp_k(p.t_ant_k, p.rx_loss_db, p.nf_db) <= 0:
        raise ValueError("Total noise temperature is 0 K (T_A = 0 K, NF = 0 dB, "
                         "Rx loss = 0 dB): SNR is undefined. Raise at least one.")


# --- Budget -------------------------------------------------------------------
@dataclass
class LinkBudget:
    """Result of budget(): everything the plot, info panel and tests need.

    Received power at the receiver input, Friis [2], [4] Ch. 14:
        P_r(d) = P_t + G_t - L_t - L_misc - L_bf(f, d) + G_r - L_r
               = pr_const_dbm - L_bf(f, d)
    Margin:  M(d) = P_r(d) - ref_dbm, where
        Simple:   ref = S (entered sensitivity)            -> M = P_r - S
        Advanced: ref = N + SNR_req (implied sensitivity)  -> M = SNR - SNR_req
    """
    mode: str
    params: LinkParams
    pt_dbm: float
    eirp_dbm: float
    pr_const_dbm: float      # every distance-independent term of P_r
    ref_dbm: float           # margin reference level (S or N + SNR_req)
    design_margin_db: float
    closure_nmi: float       # M = 0
    dm_nmi: float            # M = design margin
    t_in_k: float | None = None
    n_dbm: float | None = None
    hidden_loss_db: float = 0.0   # Advanced-only losses that Simple mode ignores
    sweep_nmi: tuple[float, float] = field(default=(math.nan, math.nan))

    def pr_dbm(self, d_nmi):
        return self.pr_const_dbm - fspl_db(self.params.freq_mhz, np.asarray(d_nmi) * KM_PER_NMI)

    def margin_db(self, d_nmi):
        return self.pr_dbm(d_nmi) - self.ref_dbm

    def snr_db(self, d_nmi):
        """SNR = P_r - N [4] Ch. 14. Advanced mode only."""
        if self.n_dbm is None:
            raise ValueError("SNR is defined only in Advanced mode.")
        return self.pr_dbm(d_nmi) - self.n_dbm

    def line_items(self, d_nmi: float) -> list[tuple[str, float]]:
        """Budget terms at one distance, in signal-flow order. The running sum of
        the signed terms up to "= P_r" equals pr_dbm(d), and margin = P_r - ref."""
        p = self.params
        lbf = float(fspl_db(p.freq_mhz, d_nmi * KM_PER_NMI))
        items = [("P_t", self.pt_dbm), ("+ G_t", p.tx_gain_dbi)]
        if self.mode == "simple":
            items.append(("- L_cable (total)", -p.cable_loss_total_db))
            items += [("- L_bf", -lbf), ("+ G_r", p.rx_gain_dbi)]
        else:
            items += [("- L_t", -p.tx_loss_db), ("- L_misc", -p.misc_loss_db),
                      ("- L_bf", -lbf), ("+ G_r", p.rx_gain_dbi), ("- L_r", -p.rx_loss_db)]
        pr = float(self.pr_dbm(d_nmi))
        items.append(("= P_r (dBm)", pr))
        if self.mode == "simple":
            items += [("- S", -self.ref_dbm), ("= Margin", pr - self.ref_dbm)]
        else:
            items += [("- N", -self.n_dbm), ("= SNR", pr - self.n_dbm),
                      ("- SNR_req", -p.snr_req_db), ("= Margin", pr - self.ref_dbm)]
        return items


def budget(p: LinkParams, mode: str) -> LinkBudget:
    """Compute the distance-independent link budget for a mode. Validates first."""
    validate(p, mode)
    pt_dbm = w_to_dbm(p.tx_power_w)
    if mode == "simple":
        # Simple: one combined cable loss, no misc loss, no noise model.
        loss_db = p.cable_loss_total_db
        eirp = pt_dbm + p.tx_gain_dbi - loss_db   # all cable loss lumped at the Tx side
        pr_const = eirp + p.rx_gain_dbi
        ref = p.rx_sens_dbm
        dm = SIMPLE_DESIGN_MARGIN_DB
        t_in = n = None
        hidden = p.misc_loss_db
    else:
        eirp = pt_dbm + p.tx_gain_dbi - p.tx_loss_db          # EIRP [2], [4] Ch. 14
        pr_const = eirp - p.misc_loss_db + p.rx_gain_dbi - p.rx_loss_db
        t_in = rx_input_noise_temp_k(p.t_ant_k, p.rx_loss_db, p.nf_db)
        n = noise_power_dbm(t_in, p.noise_bw_khz * 1e3)       # N = k T_in B [3], [4]
        ref = n + p.snr_req_db                                # S = N + SNR_req [4] Ch. 14
        dm = p.design_margin_db
        hidden = 0.0

    def dist(target_pr):
        # Same closed form as distance_for_pr_nmi with every constant term folded in.
        rhs = pr_const - target_pr - FSPL_CONST_DB - 20.0 * math.log10(p.freq_mhz)
        return 10.0 ** (rhs / 20.0) / KM_PER_NMI

    return LinkBudget(
        mode=mode, params=p, pt_dbm=pt_dbm, eirp_dbm=eirp, pr_const_dbm=pr_const,
        ref_dbm=ref, design_margin_db=dm, closure_nmi=dist(ref), dm_nmi=dist(ref + dm),
        t_in_k=t_in, n_dbm=n, hidden_loss_db=hidden,
        # Closure with the reference raised / lowered by SWEEP_DB (worse / better radio)
        sweep_nmi=(dist(ref + SWEEP_DB), dist(ref - SWEEP_DB)),
    )


# --- Plot range ---------------------------------------------------------------
def plot_range_nmi(user_nmi: float, dm_nmi: float) -> tuple[float, float]:
    """x range (nmi) for the plot.

    The range scales with the user distance: +10 nmi of headroom for longer links,
    2x the user distance for short ones (< 10 nmi) so the marker is not squashed
    against the left edge. The design-margin point is included only if it is
    within DM_MAX_FACTOR x the user distance. The start sits below every marker so
    interpolation never clamps to the first sample; it is floored at 1e-4 nmi
    (~0.6 ft) so log10(d) stays finite.
    """
    if user_nmi >= 10.0:
        xmax = max(user_nmi + 10.0, 1.2 * user_nmi)
    else:
        xmax = 2.0 * user_nmi
    if dm_nmi <= DM_MAX_FACTOR * user_nmi:
        xmax = max(xmax, 1.05 * dm_nmi)
    xmin = max(1e-4, min(0.1, 0.5 * user_nmi, 0.5 * dm_nmi))
    return xmin, xmax


def distance_grid(xmin: float, xmax: float, log: bool = False, n: int = 1200) -> np.ndarray:
    """Sample distances: geometric spacing on a log axis so points stay evenly spaced
    on screen, linear otherwise."""
    return np.geomspace(xmin, xmax, n) if log else np.linspace(xmin, xmax, n)
