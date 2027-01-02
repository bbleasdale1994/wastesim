"""Level 1 - unit tests: each building block does exactly what its equation says.

These run in seconds and need no full-plant run. A failure here means a coding error.
"""
import math
from dataclasses import replace

import numpy as np
import pytest
import simpy

from harness import Params, cornet_max_productivity_g_L_d, ws
import virtual_lab as vl


@pytest.fixture
def sys_():
    p = Params()
    return ws.System(simpy.Environment(), p)


# ---- streams carry the mass they should -----------------------------------------------------
MINERALS = (ws.NA, ws.POT, ws.PO4, ws.ORGP, ws.SO4, ws.SULF, ws.ORGS) + ws.METALS


def minerals(c):
    """Named elements are carved out of the generic ash, so total solids must count them too."""
    return float(sum(c[i] for i in MINERALS))


def test_feces_stream_mass(sys_):
    p, m = sys_.p, 0.25
    c = sys_.feces_event(m)
    solids = c[ws.VSD] + c[ws.VSI] + c[ws.ASH] + minerals(c)
    assert solids == pytest.approx(m * p.feces_ts_kg_cmd / p.feces_wet_kg_cmd)
    assert c[ws.W] + solids == pytest.approx(m)
    # protein sulfur is carved out of the degradable solids but is still part of the VS the
    # methane potential was set on
    assert c[ws.CH4P] == pytest.approx(p.b0_feces * (c[ws.VSD] + c[ws.VSI] + c[ws.ORGS]))


def test_urine_stream_mass(sys_):
    c = sys_.urine_event(0.4)
    assert c[ws.W] + c[ws.SALT] + minerals(c) == pytest.approx(0.4)
    assert c[ws.UREA] > 0
    # urine carries the body's sodium, potassium, phosphorus and sulfur
    for i in (ws.NA, ws.POT, ws.PO4, ws.SO4):
        assert c[i] > 0


def test_algae_stream_mass(sys_):
    p = sys_.p
    c = sys_.algae_stream(1.0, 3.0)
    assert c[ws.VSDA] + c[ws.VSI] + c[ws.ASH] + minerals(c) == pytest.approx(1.0)
    assert c[ws.W] == pytest.approx(3.0)
    assert c[ws.ORGN] == pytest.approx(sys_.sp["n_frac"])
    assert c[ws.CH4PA] == pytest.approx(p.b0_algae * p.algae_vs_of_ts)


@pytest.mark.parametrize("kind", ["tp", "wipe", "pha"])
def test_consumable_stream_mass(sys_, kind):
    p, dry = sys_.p, 2.0
    c = sys_.consumable_stream(kind, dry)
    vsd = c[ws.VSDP] if kind == "pha" else c[ws.VSDC]
    assert vsd + c[ws.VSI] + c[ws.ASH] == pytest.approx(dry)
    wf = getattr(p, f"{kind}_water_frac")
    assert c[ws.W] == pytest.approx(dry * wf / (1 - wf))
    assert c[ws.ORGN] == 0 and c[ws.TAN] == 0, "paper, wipes and PHA carry no nitrogen"


# ---- tanks move material without creating or losing any -----------------------------------
def test_vessel_take_is_proportional_and_conserving():
    v = ws.Vessel("t", 100.0)
    v.c[ws.W], v.c[ws.TAN], v.c[ws.VSD] = 50.0, 0.2, 5.0
    before = v.c.copy()
    out = v.take(11.0)
    assert ws.vol_of(out) == pytest.approx(11.0)
    assert np.allclose(out + v.c, before)
    assert out[ws.TAN] / out[ws.W] == pytest.approx(before[ws.TAN] / before[ws.W])


def test_dual_tank_conserves_and_holds_for_hrt():
    t = ws.DualTank("d", cap=100.0, hrt_h=48.0, high=0.9, low=0.3, drain_L_h=5.0, start_frac=0.0)
    total_in, total_out, now = np.zeros(ws.NC), np.zeros(ws.NC), 0
    batch = np.zeros(ws.NC); batch[ws.W] = 10.0; batch[ws.TAN] = 0.01
    first_close = None
    for now in range(400):
        rej = t.add(batch, now)
        total_in += batch - rej
        if first_close is None and t.state[0] == "holding":
            first_close = now
        total_out += t.drain(now, t.drain_offer(now))
        if t.state[0] == "draining":
            assert now >= first_close + 48, "a batch drained before its hold time was up"
    inside = sum(v.c for v in t.vessels())
    assert np.allclose(total_in, total_out + inside)


# ---- reactor geometry and light ------------------------------------------------------------
def test_tube_geometry_by_hand():
    p = Params(pbr_shape="tube", pbr_vol_L=1000.0, tube_d_m=0.305, tube_h_m=2.4, rods_per_tube=6, rod_d_m=0.05)
    g = ws.pbr_geometry(p)
    v_tube = math.pi / 4 * (0.305 ** 2 - 6 * 0.05 ** 2) * 2.4
    assert g["v_tube_L"] == pytest.approx(v_tube * 1000)
    assert g["n_tubes"] * g["v_tube_L"] == pytest.approx(1000.0)
    assert g["wall"] == pytest.approx(g["n_tubes"] * math.pi * 0.305 * 2.4)
    assert g["area_in"] == pytest.approx(g["n_tubes"] * 6 * math.pi * 0.05 * 2.4)


def test_tube_geometry_rejects_impossible_rods():
    """Six 5 cm rods do not fit in a 10 cm tube. The model should refuse (ValueError) rather than
    return a negative tube volume and a negative tube count. Known open issue (tube count is
    derived from culture volume)."""
    p = Params(pbr_shape="tube", tube_d_m=0.10, rods_per_tube=6, rod_d_m=0.05)
    with pytest.raises(ValueError):
        ws.pbr_geometry(p)


def test_light_depth_beer_lambert():
    p = Params()
    d = ws.light_depth(p)["light_depth_mm"] / 1000
    assert d == pytest.approx(math.log(10) / (p.sp()["k_abs"] * p.x_set * 1000))


def test_crew_gas_profile_sums_to_daily_totals():
    o2, co2 = ws.crew_gas_profile(0.82, 1.04)
    assert sum(o2) == pytest.approx(0.82) and sum(co2) == pytest.approx(1.04)
    assert len(o2) == 24


# ---- digester kinetics against the closed-form solution ------------------------------------
@pytest.mark.parametrize("substrate,kh_name", [("cellulose", "kh_cellulose_d"), ("pha", "kh_pha_d")])
def test_batch_digestion_matches_analytic_solution(substrate, kh_name):
    """Nitrogen-free substrate in a sealed bottle: the hourly code must reproduce the exact
    two-step first-order solution (solids -> fatty acids -> methane)."""
    p = Params()
    tan = 1.0
    sim = vl.virtual_bmp(substrate, vs_g=10, liquid_L=1.0, days=40, tan_g_L=tan, p=p)
    b0 = (p.b0_cellulose if substrate == "cellulose" else p.b0_pha) * 1000   # mL/g VS
    km = p.k_meth_d / (1 + tan / p.ki_tan)
    exact = vl.analytic_bmp(sim["day"], b0, getattr(p, kh_name), km)
    err = np.abs(sim["ml_ch4_per_g_vs"] - exact).max() / b0
    assert err < 0.02, f"max deviation {err*100:.2f} % of B0"


def test_batch_digestion_never_exceeds_b0():
    p = Params()
    for sub, b0 in (("cellulose", p.b0_cellulose), ("pha", p.b0_pha), ("algae", p.b0_algae)):
        sim = vl.virtual_bmp(sub, days=80, p=p)
        assert sim["ml_ch4_per_g_vs"].iloc[-1] <= b0 * 1000 * (1 + 1e-6)


def test_pha_lag_only_without_acclimation():
    p = Params(pha_lag_d=5.0)
    raw = vl.virtual_bmp("pha", days=8, acclimated=False, p=p)
    assert raw.loc[raw["day"] <= 4, "ml_ch4"].max() == pytest.approx(0.0, abs=1e-9)
    acc = vl.virtual_bmp("pha", days=8, acclimated=True, p=p)
    assert acc.loc[acc["day"] == 4, "ml_ch4"].iloc[0] > 0


def test_first_order_fit_recovers_known_curve():
    t = np.arange(0, 31)
    b0, k, r2 = vl.fit_first_order(t, 300 * (1 - np.exp(-0.2 * t)))
    assert b0 == pytest.approx(300, rel=0.01) and k == pytest.approx(0.2, rel=0.03) and r2 > 0.999


# ---- the independent benchmark formula is implemented right --------------------------------
@pytest.mark.parametrize("a,q,meas_kg_m3_h", [(25, 1590, 0.033), (40, 530, 0.041), (25, 620, 0.019)])
def test_cornet_formula_reproduces_paper(a, q, meas_kg_m3_h):
    pred = cornet_max_productivity_g_L_d(a, q, nitrogen="NO3")
    assert pred == pytest.approx(meas_kg_m3_h * 24, rel=0.25)


# ---- light response and rod packing ------------------------------------------------------------
def test_photon_efficiency_shape():
    p = Params(light_tier="iss")
    assert p.photon_efficiency(1e-6) == pytest.approx(1.0, abs=1e-6)
    qs = [50, 200, 500, 1000, 2000]
    eff = [p.photon_efficiency(q) for q in qs]
    assert all(a > b for a, b in zip(eff, eff[1:])), "efficiency must fall as light rises"
    assert Params(light_tier="linear").photon_efficiency(2000) == 1.0


def test_tiers_are_ordered():
    """Better technology must give at least as much algae per photon at every light level."""
    order = ["iss", "engineered", "best_lab"]
    for q in (100, 500, 1000, 2000):
        y = [Params(light_tier=t).light_curve()[0] * Params(light_tier=t).photon_efficiency(q) for t in order]
        assert y[0] < y[1] < y[2]


def test_best_lab_tier_hits_the_record_yield():
    """Best-lab tier: 1.0 g per mol of photons at 2,100 umol/m2/s (Cuaresma 2009)."""
    p = Params(light_tier="best_lab")
    assert p.light_curve()[0] * p.photon_efficiency(2100) == pytest.approx(1.0, rel=0.03)


def test_max_rods_hand_check():
    # 2 cm rods, 1.5 cm gaps, 30.5 cm tube: centres inside a 25.5 cm circle on a 3.5 cm hex grid:
    # (pi/4 x 0.255^2) / (0.866 x 0.035^2) = 48.1 cells -> 48 + 1 = 49
    assert ws.max_rods(Params(tube_d_m=0.305, rod_d_m=0.02, rod_gap_m=0.015)) == 49
    assert ws.max_rods(Params(tube_d_m=0.05, rod_d_m=0.05, rod_gap_m=0.015)) == 0


def test_light_path_is_mean_chord():
    """Light path = pi x culture cross-section / lit perimeter (mean chord). Plain tube: pi*D/4."""
    p = Params(pbr_shape="tube", rods_per_tube=0, tube_d_m=0.30)
    assert ws.pbr_geometry(p)["path_out"] == pytest.approx(math.pi * 0.30 / 4)
    thin = ws.pbr_geometry(Params(pbr_shape="tube", rods_per_tube=37, rod_d_m=0.02))
    fat = ws.pbr_geometry(Params(pbr_shape="tube", rods_per_tube=6, rod_d_m=0.05))
    assert thin["a_light"] > fat["a_light"] and thin["path_in"] < fat["path_in"]
