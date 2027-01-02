"""virtual_lab.py - run the model's own digester and algae-reactor code as if it were a lab test,
so its numbers can be compared one-to-one with real bench data.

Two virtual experiments, each driving the unmodified waste_sim.System (no equations are copied):

1. Virtual BMP test (biochemical methane potential, the standard lab test for digester feeds,
   e.g. VDI 4630 / ISO 11734): one sealed batch bottle at 35 C with an inoculum, one dose of
   substrate, cumulative methane read daily.
       python virtual_lab.py bmp --substrate cellulose --days 30
       python virtual_lab.py bmp --substrate algae --data lab_data/my_bmp.csv

2. Virtual photobioreactor test: a well-mixed flat panel with a set lit area per volume and
   light intensity, run at a fixed culture density; biomass productivity is measured.
       python virtual_lab.py pbr --a-light 25 --pfd 620
       python virtual_lab.py pbr --cornet      (all 25 published Arthrospira runs, see below)

Measured-data CSV for the BMP comparison: two columns, `day` and `ml_ch4_per_g_vs` (cumulative,
blank-corrected, normalized to 0 C and 1 atm). See VALIDATION.md.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from dataclasses import replace

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import simpy  # noqa: E402
import waste_sim as ws  # noqa: E402
from params import Params  # noqa: E402

SUBSTRATES = ("feces", "algae", "cellulose", "pha")


# ---------------------------------------------------------------------------
# 1. Virtual BMP
# ---------------------------------------------------------------------------
def _substrate(s: ws.System, kind: str, vs_kg: float) -> np.ndarray:
    """Composition vector for `vs_kg` of volatile solids, built with the model's own stream builders."""
    p = s.p
    if kind == "feces":
        vs_per_kg_wet = p.feces_ts_kg_cmd / p.feces_wet_kg_cmd * p.feces_vs_of_ts
        return s.feces_event(vs_kg / vs_per_kg_wet)
    if kind == "algae":
        return s.algae_stream(vs_kg / p.algae_vs_of_ts, 0.0)
    k = {"cellulose": "tp", "pha": "pha"}[kind]
    return s.consumable_stream(k, vs_kg / getattr(p, f"{k}_vs_of_ts"))


def virtual_bmp(substrate="cellulose", vs_g=10.0, liquid_L=1.0, days=30, tan_g_L=1.0,
                char_g_L=0.0, acclimated=True, p: Params | None = None) -> pd.DataFrame:
    """Batch digestion of one substrate dose in one AD2 vessel, using the model's own kinetics.

    vs_g: substrate volatile solids added (g). liquid_L: inoculum liquid volume (L).
    tan_g_L: ammonium-N already in the inoculum (g/L). char_g_L: biochar in the bottle (g/L).
    acclimated: if False, the PHA start-up lag (pha_lag_d) applies from day 0.
    Returns daily cumulative methane (mL at 0 C, 1 atm) and mL per g VS added."""
    if substrate not in SUBSTRATES:
        raise ValueError(f"substrate must be one of {SUBSTRATES}")
    p = p or Params()
    # isolate the digesters: no crew, no consumables, no LEDs, no stripping or char top-up
    p = replace(p, days=days, led_kw=0.0, tp_kg_cmd=0.0, wipe_kg_cmd=0.0, pha_kg_cmd=0.0,
                char_dose_g_L=0.0, ad_strip_per_d=0.0, extra_waste_kg_cmd=0.0,
                pha_lag_d=(p.pha_lag_d if not acclimated else 0.0))
    env = simpy.Environment()
    s = ws.System(env, p)
    for v in s.ad1.vessels() + s.ad2.vessels():
        v.c[:] = 0.0
    bottle = s.ad2.t[0]
    bottle.c[ws.W] = liquid_L
    bottle.c[ws.TAN] = tan_g_L / 1000 * liquid_L
    bottle.c[ws.CHAR] = char_g_L / 1000 * liquid_L
    bottle.add(_substrate(s, substrate, vs_g / 1000))
    s.ad2.state = ["holding", "holding"]           # sealed: never drains
    s.ad2.hold_end = [float("inf"), float("inf")]
    s.ad1.state = ["holding", "holding"]
    s.ad1.hold_end = [float("inf"), float("inf")]

    out = []

    def logger():
        while True:
            out.append((env.now / 24, s.cum["ch4_m3"]))
            yield env.timeout(24)

    env.process(logger())
    env.process(s.plant())
    env.run(until=days * 24 + 1e-9)
    out.append((env.now / 24, s.cum["ch4_m3"]))
    df = pd.DataFrame(out, columns=["day", "ch4_m3"])
    df["day"] = df["day"].round(6)
    df = df.drop_duplicates("day", keep="last")
    df["ml_ch4"] = df["ch4_m3"] * 1e6
    df["ml_ch4_per_g_vs"] = df["ml_ch4"] / vs_g
    return df[["day", "ml_ch4", "ml_ch4_per_g_vs"]].reset_index(drop=True)


def analytic_bmp(t_days, b0_ml_g, kh_d, km_d):
    """Closed-form solution of the model's two first-order steps in series
    (solids -> VFA at kh, VFA -> CH4 at km). Valid when inhibition stays constant,
    i.e. for nitrogen-free substrates (cellulose, PHA)."""
    t = np.asarray(t_days, float)
    if abs(km_d - kh_d) < 1e-9:
        return b0_ml_g * (1 - np.exp(-kh_d * t) * (1 + kh_d * t))
    return b0_ml_g * (1 - (km_d * np.exp(-kh_d * t) - kh_d * np.exp(-km_d * t)) / (km_d - kh_d))


def fit_first_order(day, y):
    """Standard BMP kinetic fit B(t) = B0 (1 - exp(-k t)). Returns (B0, k, r2)."""
    day, y = np.asarray(day, float), np.asarray(y, float)
    best = (None, None, -np.inf)
    for k in np.exp(np.linspace(np.log(0.005), np.log(3.0), 400)):
        f = 1 - np.exp(-k * day)
        b0 = float(f @ y / max(f @ f, 1e-12))
        res = y - b0 * f
        r2 = 1 - (res @ res) / max(((y - y.mean()) ** 2).sum(), 1e-12)
        if r2 > best[2]:
            best = (b0, float(k), float(r2))
    return best


def compare_bmp(measured: pd.DataFrame, model: pd.DataFrame) -> dict:
    """Goodness of fit between measured and simulated cumulative methane (mL/g VS)."""
    y = measured["ml_ch4_per_g_vs"].to_numpy(float)
    yhat = np.interp(measured["day"].to_numpy(float), model["day"], model["ml_ch4_per_g_vs"])
    res = y - yhat
    ss_tot = ((y - y.mean()) ** 2).sum()
    b0_m, k_m, r2_m = fit_first_order(measured["day"], y)
    b0_s, k_s, _ = fit_first_order(model["day"], model["ml_ch4_per_g_vs"])
    return dict(n_points=len(y), rmse_ml_g=float(np.sqrt((res ** 2).mean())),
                r2=float(1 - (res @ res) / ss_tot) if ss_tot > 0 else float("nan"),
                final_measured=float(y[-1]), final_model=float(yhat[-1]),
                final_error_pct=float((yhat[-1] - y[-1]) / max(abs(y[-1]), 1e-9) * 100),
                fit_measured_b0=b0_m, fit_measured_k=k_m, fit_measured_r2=r2_m,
                fit_model_b0=b0_s, fit_model_k=k_s)


# ---------------------------------------------------------------------------
# 2. Virtual photobioreactor
# ---------------------------------------------------------------------------
def virtual_pbr(a_light_m=25.0, pfd=500.0, days=20, warmup_days=5, absorb=0.99,
                species="Spirulina", light_tier=None, p: Params | None = None) -> dict:
    """Light-limited, well-mixed flat panel lit on one face, using the model's own growth code.
    a_light_m: lit surface per culture volume (1/m) = 1 / panel depth.
    pfd: photon flux on the lit surface (umol/m2/s, PAR). The model's own light cap (i_max) applies.
    Culture density is held where `absorb` of the light is absorbed (the condition of the published
    data). CO2 and nitrogen are kept in excess. Returns productivity in g/L/d."""
    p = p or Params()
    depth = 1.0 / a_light_m
    vol_L = 10.0
    k_abs = p.sp()["k_abs"] if p.species == species else Params(species=species).sp()["k_abs"]
    x_set = -math.log(1 - absorb) / (k_abs * depth) / 1000              # g/L
    area = vol_L / 1000 / depth
    led_kw = pfd * area / (1000 * p.led_ppe * 1.0)
    p = replace(p, species=species, light_tier=light_tier or p.light_tier, pbr_shape="panel", light_path_m=depth, lit_area_factor=1.0,
                internal_light_frac=0.0, pbr_vol_L=vol_L, x_set=x_set, led_kw=led_kw,
                photoperiod_h=24, days=days, tp_kg_cmd=0.0, wipe_kg_cmd=0.0, pha_kg_cmd=0.0,
                co2_store_init_kg=1e6, co2_store_max_kg=1e9,
                # only the variant that carries an oxygen store has this parameter
                **({"o2_store_max_kg": 1e9} if hasattr(p, "o2_store_max_kg") else {}),
                i_max=max(p.i_max, pfd))     # a bench test runs at the light it was given
    # deliver exactly `pfd` to the lit face (no fixture/reflector losses in a bench test)
    p = replace(p, **_unit_delivery(p))
    env = simpy.Environment()
    s = ws.System(env, p)
    s.biomass = x_set * vol_L / 1000
    marks = {}

    def logger():
        while True:
            marks[round(env.now / 24)] = s.cum["biomass"]
            yield env.timeout(24)

    env.process(logger())
    env.process(s.plant())
    env.run(until=days * 24 + 1e-9)
    marks[round(env.now / 24)] = s.cum["biomass"]
    grown = marks[days] - marks[warmup_days]
    ppf = p.led_kw * 1000 * p.led_ppe * p.delivery()
    return dict(a_light=a_light_m, pfd_set=pfd, pfd_model=min(ppf / area, p.i_max), x_g_L=x_set,
                productivity_g_L_d=grown / (vol_L / 1000) / (days - warmup_days))   # kg/m3/d = g/L/d


def _unit_delivery(p: Params) -> dict:
    """Parameter overrides that make Params.delivery() == 1 (bench light, no fixture losses)."""
    return dict(light_delivery=1.0, internal_delivery=1.0, internal_fouling=0.0)


CORNET_CSV = os.path.join(HERE, "tests", "reference", "cornet2020_arthrospira.csv")


def cornet_comparison(path=CORNET_CSV, light_tier="spirulina_cornet_no3") -> pd.DataFrame:
    """Run the virtual PBR (Spirulina) at every published Arthrospira run with no dark zone
    (Cornet 2020, Table 2) and compare simulated with measured productivity. light_tier picks which
    light-response law the model uses (the default is the one fitted to these runs)."""
    ref = pd.read_csv(path, comment="#")
    ref = ref[ref["fd"] == 0].reset_index(drop=True)
    rows = []
    for _, r in ref.iterrows():
        v = virtual_pbr(a_light_m=r["a_light_m"], pfd=r["pfd_umol_m2_s"], species="Spirulina",
                        light_tier=light_tier)
        meas = r["productivity_kg_m3_h"] * 24          # g/L/d
        rows.append(dict(reactor=r["reactor"], a_light=r["a_light_m"], pfd=r["pfd_umol_m2_s"],
                         measured_g_L_d=meas, model_g_L_d=v["productivity_g_L_d"],
                         ratio=v["productivity_g_L_d"] / meas))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bmp", help="virtual BMP batch test")
    b.add_argument("--substrate", choices=SUBSTRATES, default="cellulose")
    b.add_argument("--vs-g", type=float, default=10.0)
    b.add_argument("--liquid-L", type=float, default=1.0)
    b.add_argument("--days", type=int, default=30)
    b.add_argument("--tan-g-L", type=float, default=1.0, help="ammonium-N in the inoculum")
    b.add_argument("--char-g-L", type=float, default=0.0)
    b.add_argument("--data", help="CSV of measured cumulative methane (day, ml_ch4_per_g_vs)")
    b.add_argument("--plot", help="save a comparison plot to this PNG")
    q = sub.add_parser("pbr", help="virtual photobioreactor test")
    q.add_argument("--a-light", type=float, default=25.0, help="lit area per volume, 1/m")
    q.add_argument("--pfd", type=float, default=500.0, help="light on the lit surface, umol/m2/s")
    q.add_argument("--cornet", action="store_true", help="compare with 25 published Arthrospira runs")
    a = ap.parse_args()

    if a.cmd == "bmp":
        days = a.days
        meas = None
        if a.data:
            meas = pd.read_csv(a.data, comment="#")
            days = max(days, int(math.ceil(meas["day"].max())))
        sim = virtual_bmp(a.substrate, a.vs_g, a.liquid_L, days, a.tan_g_L, a.char_g_L)
        print(sim.to_string(index=False, float_format=lambda x: f"{x:.1f}"))
        b0, k, r2 = fit_first_order(sim["day"], sim["ml_ch4_per_g_vs"])
        print(f"\nModel first-order fit: B0 = {b0:.0f} mL/g VS, k = {k:.3f} /d (R2 {r2:.3f})")
        if meas is not None:
            cmp_ = compare_bmp(meas, sim)
            print("\nComparison with measured data:")
            for key, val in cmp_.items():
                print(f"  {key:18s} {val:.4g}" if isinstance(val, float) else f"  {key:18s} {val}")
            print("\nTo calibrate: set the substrate's b0 (m3/kg VS) to fit_measured_b0 / 1000 and its"
                  " hydrolysis rate near fit_measured_k in params.py, then re-run.")
        if a.plot:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(6, 4), dpi=150)
            ax.plot(sim["day"], sim["ml_ch4_per_g_vs"], label="model", lw=2)
            if meas is not None:
                ax.plot(meas["day"], meas["ml_ch4_per_g_vs"], "o", label="measured")
            ax.set_xlabel("day")
            ax.set_ylabel("cumulative CH4 (mL / g VS)")
            ax.set_title(f"Virtual BMP: {a.substrate}")
            ax.grid(alpha=.3)
            ax.legend()
            fig.tight_layout()
            fig.savefig(a.plot)
            print(f"plot saved to {a.plot}")
    else:
        if a.cornet:
            df = cornet_comparison()
            print(df.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
            print(f"\nmean model/measured = {df.ratio.mean():.2f}, range {df.ratio.min():.2f}-{df.ratio.max():.2f}")
        else:
            print(virtual_pbr(a.a_light, a.pfd))


if __name__ == "__main__":
    _main()
