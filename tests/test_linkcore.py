"""Hand-calculation checks for linkcore. Reference values are computed by hand from
the cited equations (see README "Worked example (app defaults)"), not from the code."""
import math

import numpy as np
import pytest

import linkcore as lc


def test_fspl_constant_matches_friis():
    # 20 log10(4 pi 1e9 / c) with c exact [5]; ITU-R P.525 rounds this to 32.4 [1]
    assert lc.FSPL_CONST_DB == pytest.approx(32.4478, abs=5e-5)


def test_fspl_matches_itu_p525_within_rounding():
    # ITU-R P.525-5 eq. (6) with the rounded 32.4 constant: 915 MHz, 92.6 km
    itu = 32.4 + 20 * math.log10(915) + 20 * math.log10(92.6)
    assert float(lc.fspl_db(915.0, 92.6)) == pytest.approx(itu + 0.0478, abs=1e-4)


def test_w_to_dbm():
    assert lc.w_to_dbm(1.0) == pytest.approx(30.0)
    assert lc.w_to_dbm(0.001) == pytest.approx(0.0)
    with pytest.raises(ValueError):
        lc.w_to_dbm(0.0)


def test_noise_temperature_reduces_to_f_t0_for_hot_antenna():
    # With T_A = T0 the cable term cancels: T_in = F T0 [4] Ch. 10
    f_lin = 10 ** 0.6
    assert lc.rx_input_noise_temp_k(290.0, 1.0, 6.0) == pytest.approx(f_lin * 290.0)


def test_noise_temperature_cold_antenna_adds_cable_noise():
    # T_A = 50 K, L = 1 dB, NF = 0 dB: T_in = 50/L + 290 (1 - 1/L)
    L = 10 ** 0.1
    expected = 50 / L + 290 * (1 - 1 / L)
    assert lc.rx_input_noise_temp_k(50.0, 1.0, 0.0) == pytest.approx(expected)


def test_kt0_density():
    # kT0 = -173.98 dBm/Hz [3], [5]
    assert lc.noise_power_dbm(290.0, 1.0) == pytest.approx(-173.975, abs=1e-3)


def test_advanced_defaults_match_worked_example():
    b = lc.budget(lc.LinkParams(), "advanced")
    # N = kT0 + 10 log10(F T0 / T0) + 10 log10(125e3) = -173.975 + 6.0 + 50.969
    assert b.n_dbm == pytest.approx(-117.006, abs=1e-3)
    assert b.eirp_dbm == pytest.approx(39.0)
    assert float(b.snr_db(50.0)) == pytest.approx(33.998, abs=1e-3)
    assert b.closure_nmi == pytest.approx(792.2, abs=0.05)
    assert b.dm_nmi == pytest.approx(79.22, abs=0.005)
    # Margin axis: M = SNR - SNR_req
    assert float(b.margin_db(50.0)) == pytest.approx(23.998, abs=1e-3)


def test_closure_distance_is_where_margin_is_zero():
    for mode in lc.MODES:
        b = lc.budget(lc.LinkParams(), mode)
        assert float(b.margin_db(b.closure_nmi)) == pytest.approx(0.0, abs=1e-9)
        assert float(b.margin_db(b.dm_nmi)) == pytest.approx(b.design_margin_db, abs=1e-9)


def test_distance_for_pr_matches_budget():
    p = lc.LinkParams()
    b = lc.budget(p, "advanced")
    d = lc.distance_for_pr_nmi(b.eirp_dbm, p.freq_mhz, p.rx_gain_dbi, p.rx_loss_db,
                               p.misc_loss_db, b.ref_dbm)
    assert d == pytest.approx(b.closure_nmi, rel=1e-12)


def test_simple_mode_plan_values():
    # Plan doc: P_t 30 dBm, G_t = G_r = 10 dBi, L_c = 0, f = 915 MHz, S = -100 dBm
    p = lc.LinkParams(tx_loss_db=0.0, rx_loss_db=0.0, rx_sens_dbm=-100.0)
    b = lc.budget(p, "simple")
    assert b.closure_nmi == pytest.approx(445.2, abs=0.05)
    assert b.dm_nmi == pytest.approx(44.52, abs=0.005)
    assert b.design_margin_db == lc.SIMPLE_DESIGN_MARGIN_DB == 20.0
    assert b.n_dbm is None


def test_simple_mode_uses_total_cable_loss_only():
    # 2 dB of cable loss shortens range by 10^(-2/20) regardless of the Tx/Rx split
    a = lc.budget(lc.LinkParams(tx_loss_db=2.0, rx_loss_db=0.0), "simple")
    b = lc.budget(lc.LinkParams(tx_loss_db=0.5, rx_loss_db=1.5), "simple")
    assert a.closure_nmi == pytest.approx(b.closure_nmi)
    assert a.closure_nmi == pytest.approx(445.2 * 10 ** (-2 / 20), abs=0.05)


def test_simple_mode_ignores_misc_loss_and_reports_it():
    b = lc.budget(lc.LinkParams(misc_loss_db=4.0), "simple")
    assert b.hidden_loss_db == 4.0
    assert b.closure_nmi == pytest.approx(lc.budget(lc.LinkParams(), "simple").closure_nmi)


def test_sweep_scales_range_by_20log_rule():
    # Free space: 3 dB of margin is a range factor of 10^(3/20) = 1.413 [1], [2]
    for mode in lc.MODES:
        b = lc.budget(lc.LinkParams(), mode)
        lo, hi = b.sweep_nmi
        assert lo / b.closure_nmi == pytest.approx(10 ** (-3 / 20))
        assert hi / b.closure_nmi == pytest.approx(10 ** (3 / 20))


def test_line_items_sum_to_received_power_and_margin():
    for mode in lc.MODES:
        b = lc.budget(lc.LinkParams(misc_loss_db=1.5), mode)
        items = b.line_items(50.0)
        labels = [k for k, _ in items]
        i_pr = labels.index("= P_r (dBm)")
        assert sum(v for _, v in items[:i_pr]) == pytest.approx(items[i_pr][1])
        assert items[i_pr][1] == pytest.approx(float(b.pr_dbm(50.0)))
        assert items[-1][1] == pytest.approx(float(b.margin_db(50.0)))


@pytest.mark.parametrize("total, prev_rx, expected", [
    (2.0, 1.0, (1.0, 1.0)),   # unchanged split
    (5.0, 1.0, (4.0, 1.0)),   # increase goes to Tx
    (0.5, 1.0, (0.0, 0.5)),   # total below old Rx share
    (0.0, 1.0, (0.0, 0.0)),
])
def test_split_cable_loss(total, prev_rx, expected):
    assert lc.split_cable_loss(total, prev_rx) == pytest.approx(expected)


def test_split_cable_loss_rejects_negative():
    with pytest.raises(ValueError):
        lc.split_cable_loss(-1.0, 0.0)


@pytest.mark.parametrize("mode, kwargs", [
    ("simple", dict(tx_power_w=0.0)),
    ("simple", dict(freq_mhz=-1.0)),
    ("simple", dict(user_dist_nmi=0.0)),
    ("simple", dict(tx_loss_db=-3.0, rx_loss_db=1.0)),
    ("advanced", dict(noise_bw_khz=0.0)),
    ("advanced", dict(nf_db=-1.0)),
    ("advanced", dict(t_ant_k=-1.0)),
    ("advanced", dict(rx_loss_db=-1.0)),
    ("advanced", dict(t_ant_k=0.0, nf_db=0.0, rx_loss_db=0.0)),
    ("advanced", dict(freq_mhz=math.inf)),
])
def test_validation_rejects(mode, kwargs):
    with pytest.raises(ValueError):
        lc.budget(lc.LinkParams(**kwargs), mode)


def test_simple_mode_does_not_validate_noise_fields():
    # Hidden Advanced fields must not block Simple mode
    lc.budget(lc.LinkParams(noise_bw_khz=0.0, nf_db=-1.0), "simple")


def test_plot_range_rules():
    assert lc.plot_range_nmi(50.0, 1000.0) == pytest.approx((0.1, 60.0))
    assert lc.plot_range_nmi(5.0, 1000.0) == pytest.approx((0.1, 10.0))
    # Design-margin point within 10x the user distance pulls the range out
    assert lc.plot_range_nmi(50.0, 79.22)[1] == pytest.approx(1.05 * 79.22)
    xmin, _ = lc.plot_range_nmi(0.01, 0.01)
    assert xmin == pytest.approx(0.005)


def test_distance_grid():
    g = lc.distance_grid(0.1, 100.0, log=True, n=4)
    assert g == pytest.approx([0.1, 1.0, 10.0, 100.0])
    assert np.all(np.diff(lc.distance_grid(0.1, 100.0)) > 0)


# --- Polarization and pointing loss (Advanced) -------------------------------
@pytest.mark.parametrize("mode, angle, xpd, expected", [
    ("linear", 0.0, math.inf, 0.0),
    ("linear", 45.0, math.inf, 10 * math.log10(2)),          # cos^2 45 = 1/2 [7]
    ("linear", 60.0, math.inf, -20 * math.log10(0.5)),       # cos 60 = 1/2 -> 6.02 dB
    ("lin_circ", 0.0, 20.0, 10 * math.log10(2)),             # 3.01 dB [7]
    ("circ_same", 0.0, 20.0, 0.0),
    ("circ_opp", 0.0, 20.0, 20.0),                           # capped at XPD
    ("linear", 90.0, 20.0, 20.0),                            # cross-pol capped at XPD
    ("linear", 90.0, 30.0, 30.0),
])
def test_polarization_loss(mode, angle, xpd, expected):
    assert lc.polarization_loss_db(mode, angle, xpd) == pytest.approx(expected, abs=1e-9)


def test_polarization_xpd_floor_formula():
    # 80 deg, XPD 20 dB: PLF = cos^2 80 + sin^2 80 * 0.01
    c2 = math.cos(math.radians(80)) ** 2
    expected = -10 * math.log10(c2 + (1 - c2) * 0.01)
    assert lc.polarization_loss_db("linear", 80.0, 20.0) == pytest.approx(expected)


def test_ideal_cross_pol_is_infinite():
    assert math.isinf(lc.polarization_loss_db("circ_opp", 0.0, math.inf))


@pytest.mark.parametrize("err, bw, expected", [
    (0.0, 10.0, 0.0),
    (5.0, 10.0, 3.0),      # half the 3 dB beamwidth -> 3 dB, by definition [8]
    (10.0, 10.0, 12.0),
    (1.0, 2.0, 3.0),
])
def test_pointing_loss(err, bw, expected):
    assert lc.pointing_loss_db(err, bw) == pytest.approx(expected)


def test_pointing_matches_itu_s672_main_lobe():
    # S.672: G = Gm - 3 (psi / psi_b)^2 with psi_b = theta_3dB / 2 [8]
    psi, theta3 = 3.7, 11.0
    assert lc.pointing_loss_db(psi, theta3) == pytest.approx(3 * (psi / (theta3 / 2)) ** 2)


def test_antenna_losses_enter_advanced_budget_only():
    base = lc.budget(lc.LinkParams(), "advanced")
    p = lc.LinkParams(pol_mode="lin_circ", tx_point_err_deg=5.0, tx_bw3_deg=10.0,
                      rx_point_err_deg=2.0, rx_bw3_deg=20.0)
    b = lc.budget(p, "advanced")
    total = 10 * math.log10(2) + 3.0 + 12 * 0.01
    assert float(base.margin_db(50.0) - b.margin_db(50.0)) == pytest.approx(total)
    assert b.closure_nmi / base.closure_nmi == pytest.approx(10 ** (-total / 20))
    s = lc.budget(p, "simple")
    assert s.hidden_loss_db == pytest.approx(total)
    assert s.closure_nmi == pytest.approx(lc.budget(lc.LinkParams(), "simple").closure_nmi)


def test_defaults_add_no_antenna_loss():
    b = lc.budget(lc.LinkParams(), "advanced")
    assert b.losses == {"pol": 0.0, "point_tx": 0.0, "point_rx": 0.0}
    assert float(b.snr_db(50.0)) == pytest.approx(33.998, abs=1e-3)


def test_pointing_outside_main_lobe_adds_note():
    b = lc.budget(lc.LinkParams(rx_point_err_deg=80.0, rx_bw3_deg=60.0), "advanced")
    assert len(b.notes) == 1 and "Rx" in b.notes[0]


@pytest.mark.parametrize("kwargs", [
    dict(pol_mode="elliptical"),
    dict(xpd_db=-1.0),
    dict(tx_bw3_deg=0.0),
    dict(rx_point_err_deg=-1.0),
])
def test_antenna_validation(kwargs):
    with pytest.raises(ValueError):
        lc.budget(lc.LinkParams(**kwargs), "advanced")
