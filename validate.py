"""validate.py - one command that checks the simulator and writes VALIDATION_REPORT.md.

    python validate.py                   # full report (about 1-2 minutes)
    python validate.py --quick           # skip the 24-run reactor comparison
    python validate.py --update-golden   # accept the current results as the new regression baseline

The report has three parts:
  1. Verification - is the code doing what the equations say? (mass balances, hour-by-hour limits)
  2. Validation   - do the equations match real measurements? (published benchmarks, virtual lab tests)
  3. Methane totals and steady-state checks for the current design

For pass/fail testing (e.g. before accepting a change) run:  python -m pytest tests
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "tests")]

import benchmarks as bm  # noqa: E402
import virtual_lab as vl  # noqa: E402
from harness import (GOLDEN_FILE, Watcher, ch4_inventory, design, run_instrumented,  # noqa: E402
                     water_audit, ws)

ICON = {"PASS": "✅ PASS", "WARN": "⚠️ WARN", "FAIL": "❌ FAIL"}


def md_table(rows, cols, heads):
    out = ["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)]
    for r in rows:
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(out)


def fmt(v, nd=3):
    if isinstance(v, (float, np.floating)):
        if not np.isfinite(v):
            return "n/a"
        return f"{v:.{nd}g}"
    return str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="skip the published-reactor comparison")
    ap.add_argument("--update-golden", action="store_true", help="save current results as the regression baseline")
    ap.add_argument("--out", default=os.path.join(HERE, "VALIDATION_REPORT.md"))
    a = ap.parse_args()

    p = design()
    print(f"Running the current design ({p.crew} crew, {p.days} days)...")
    w = Watcher(p)
    df, r, s = run_instrumented(p, on_hour=w.on_hour, on_feed=w.on_feed)

    if a.update_golden:
        keep = {k: v for k, v in r.items() if isinstance(v, (int, float, np.floating)) and np.isfinite(v)}
        os.makedirs(os.path.dirname(GOLDEN_FILE), exist_ok=True)
        json.dump(dict(saved=dt.datetime.now().isoformat(timespec="seconds"),
                       results={k: float(v) for k, v in keep.items()}), open(GOLDEN_FILE, "w"), indent=1)
        print(f"golden results saved to {GOLDEN_FILE}")

    # ---------------- 1. verification ----------------
    wa = water_audit(s)
    pot = sum(w.feed[i] for i in ws.CH4P_POOLS)
    released = sum(s.cum_ch4p.values())
    ver = [
        dict(check="Nitrogen balance closes", value=f"{r['n_error_frac']*100:.2e} %",
             status="PASS" if abs(r["n_error_frac"]) < 1e-9 else "FAIL"),
        dict(check="Water balance closes", value=f"{wa['water_error_kg']:.2e} kg over {p.days} d",
             status="PASS" if abs(wa["water_error_frac"]) < 1e-9 else "FAIL"),
        dict(check="Methane ≤ potential released by breakdown",
             value=f"{s.cum['ch4_m3']:.0f} ≤ {released:.0f} m³",
             status="PASS" if s.cum["ch4_m3"] <= released + 1e-9 else "FAIL"),
        dict(check="No tank, store or culture outside physical limits (checked every hour)",
             value=f"{len(w.breaches)} breaches in {w.hours:,} hours",
             status="PASS" if not w.breaches else "FAIL"),
        dict(check="Design runs without spills or water shortfall (steady window)",
             value=f"overflow {r['overflow_steady_L']:.0f} L, short {r['water_short_steady_L']:.0f} L",
             status="PASS" if r["overflow_steady_L"] == 0 and r["water_short_steady_L"] == 0 else "FAIL"),
    ]
    try:
        ws.pbr_geometry(ws.Params(pbr_shape="tube", tube_d_m=0.10, rods_per_tube=6, rod_d_m=0.05))
        ver.append(dict(check="Impossible tube geometry is refused (6 × 5 cm rods in a 10 cm tube)",
                        value="accepted, gives a negative tube count", status="FAIL"))
    except ValueError:
        ver.append(dict(check="Impossible tube geometry is refused", value="refused", status="PASS"))
    for v in ver:
        v["status"] = ICON[v["status"]]

    # ---------------- 2. validation ----------------
    bench = bm.evaluate(r, s, p, w.feed)
    for b in bench:
        b["value_s"] = f"{fmt(b['value'])} {b['unit']}"
        b["status_s"] = ICON[b["status"]]

    cornet = None
    if not a.quick:
        print("Running the virtual reactor at 24 published operating points...")
        cornet = vl.cornet_comparison()

    print("Running virtual BMP bottles...")
    bmp = {}
    for sub in vl.SUBSTRATES:
        sim = vl.virtual_bmp(sub, days=40, tan_g_L=1.0, p=p)
        b0, k, _ = vl.fit_first_order(sim["day"], sim["ml_ch4_per_g_vs"])
        bmp[sub] = dict(curve=sim, b0=b0, k=k, d10=float(sim.loc[sim.day == 10, "ml_ch4_per_g_vs"].iloc[0]),
                        d30=float(sim.loc[sim.day == 30, "ml_ch4_per_g_vs"].iloc[0]))

    # ---------------- 3. steady state + methane ----------------
    d = ws.daily(df)
    tds = d["pbr_tds_g_L"]
    settle = d.loc[tds >= 0.98 * tds.iloc[-30:].mean(), "day"]
    settle_day = int(settle.iloc[0]) if len(settle) else None
    start = p.days - p.steady_days

    # ---------------- plots ----------------
    figs = []
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        if cornet is not None:
            fig, ax = plt.subplots(figsize=(6.4, 4.6), dpi=150)
            for a_l, g in cornet.groupby("a_light"):
                ax.scatter(g["measured_g_L_d"], g["model_g_L_d"], label=f"{a_l:g} m²/m³ lit area", s=28)
            lim = max(cornet["measured_g_L_d"].max(), cornet["model_g_L_d"].max()) * 1.1
            ax.plot([0, lim], [0, lim], "k-", lw=1, label="model = measured")
            ax.fill_between([0, lim], [0, lim * 0.85], [0, lim * 1.15], color="0.85", label="±15 %")
            ax.set_xlim(0, lim); ax.set_ylim(0, lim)
            ax.set_xlabel("measured productivity (g/L/day)")
            ax.set_ylabel("model productivity (g/L/day)")
            ax.set_title("Algae growth: model vs 24 published Arthrospira runs")
            ax.legend(fontsize=7, loc="upper left"); ax.grid(alpha=.3)
            fig.tight_layout(); f = os.path.join(HERE, "validation_reactor.png"); fig.savefig(f); figs.append(f)
        fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=150)
        for sub, v in bmp.items():
            ax.plot(v["curve"]["day"], v["curve"]["ml_ch4_per_g_vs"], lw=2, label=sub)
        ax.set_xlabel("day"); ax.set_ylabel("cumulative CH₄ (mL per g VS)")
        ax.set_title("Virtual BMP bottles (35 °C, 1 g/L ammonium)")
        ax.legend(); ax.grid(alpha=.3)
        fig.tight_layout(); f = os.path.join(HERE, "validation_bmp.png"); fig.savefig(f); figs.append(f)
        fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=150)
        ax.plot(d["day"], tds, lw=2)
        ax.axvspan(start, p.days, color="0.9", label="averaging window")
        if settle_day is not None:
            ax.axvline(settle_day, color="k", ls="--", lw=1, label=f"settled ~day {settle_day}")
        ax.set_xlabel("day"); ax.set_ylabel("salt in culture (g/L)")
        ax.set_title("Is the plant in steady state? Culture salt over the run")
        ax.legend(fontsize=8); ax.grid(alpha=.3)
        fig.tight_layout(); f = os.path.join(HERE, "validation_steady_state.png"); fig.savefig(f); figs.append(f)
    except ImportError:
        print("matplotlib not installed: skipping plots")

    # ---------------- report ----------------
    counts = pd.Series([b["status"] for b in bench]).value_counts().to_dict()
    vcount = pd.Series([v["status"] for v in ver]).value_counts().to_dict()
    L = []
    L.append("# Simulator validation report")
    L.append(f"\nGenerated {dt.datetime.now():%Y-%m-%d %H:%M} by `python validate.py` · design: `best_design.json` · "
             f"{p.crew} crew · {p.days}-day run, last {p.steady_days} days averaged · seed {p.seed}\n")
    L.append("**Verification** (code does what the equations say): " +
             ", ".join(f"{n} {k}" for k, n in vcount.items()))
    L.append("\n**Validation** (equations match published measurements): " +
             ", ".join(f"{counts.get(k, 0)} {ICON[k]}" for k in ("PASS", "WARN", "FAIL")))
    if cornet is not None:
        L.append(f"\n**Virtual reactor vs 24 published runs:** model/measured median {cornet.ratio.median():.2f} "
                 f"(range {cornet.ratio.min():.2f}–{cornet.ratio.max():.2f}); a sound model sits near 1.0.")

    L.append("\n## 1. Verification\n")
    L.append(md_table(ver, ["check", "value", "status"], ["Check", "Result", "Status"]))
    if w.breaches:
        L.append("\nBreaches:\n" + "\n".join(f"- {k}: worst {v[0]:.4g} on day {v[1]:.1f}" for k, v in w.breaches.items()))

    L.append("\n## 2. Validation against published data\n")
    L.append(md_table(bench, ["name", "value_s", "status_s", "published"],
                      ["Benchmark", "Model", "Status", "Published"]))
    L.append("\n**What failures and warnings mean, and sources**\n")
    for b in bench:
        L.append(f"- **{b['name']}** ({ICON[b['status']]}): {b['meaning']}. Source: {b['source']}")

    if cornet is not None:
        L.append("\n### Virtual algae reactor vs published Arthrospira runs\n")
        L.append("The model's own growth code was run as a 10 L flat panel at the lit area per volume and light "
                 "intensity of each published run, with nutrients and CO₂ in excess and the culture held "
                 "where 99 % of light is absorbed.\n")
        c2 = cornet.copy()
        for col in ("measured_g_L_d", "model_g_L_d", "ratio"):
            c2[col] = c2[col].map(lambda x: f"{x:.3f}")
        L.append(md_table(c2.to_dict("records"), ["reactor", "a_light", "pfd", "measured_g_L_d", "model_g_L_d", "ratio"],
                          ["Run", "Lit area (m²/m³)", "Light (µmol/m²/s)", "Measured (g/L/d)", "Model (g/L/d)",
                           "Model ÷ measured"]))
        L.append("\n![reactor comparison](validation_reactor.png)")

    L.append("\n### Virtual BMP bottles (model only)\n")
    L.append("These are the methane curves the model predicts in a standard lab BMP test. Run the same test in a "
             "lab and compare with `python virtual_lab.py bmp --substrate <name> --data your.csv`.\n")
    L.append(md_table([dict(sub=k, d10=f"{v['d10']:.0f}", d30=f"{v['d30']:.0f}", b0=f"{v['b0']:.0f}",
                            k=f"{v['k']:.3f}") for k, v in bmp.items()],
                      ["sub", "d10", "d30", "b0", "k"],
                      ["Substrate", "Day 10 (mL/g VS)", "Day 30 (mL/g VS)", "Fitted B0", "Fitted k (1/d)"]))
    L.append("\n![virtual BMP](validation_bmp.png)")

    L.append("\n## 3. Steady state and methane totals\n")
    L.append(f"- Culture salt levels off at about day **{settle_day}** "
             f"(averaging window starts day {start}). Runs shorter than this report averages from a plant "
             f"that is still changing.")
    L.append(f"- Methane made over the whole {p.days}-day run: **{r['ch4_total_m3']:,.0f} m³** "
             f"({r['ch4_total_kg']:,.0f} kg, {r['ch4_total_liquid_L']:,.0f} L as liquid).")
    if np.isfinite(r.get("ch4_mission_m3", float("nan"))):
        m = r["ch4_mission_m3"]
        L.append(f"- At the end of the {p.mission_days}-day mission: **{m:,.0f} m³** "
                 f"({m*0.717:,.0f} kg, {m*0.717/0.4226:,.0f} L as liquid), counted from a cold start.")
    L.append(f"- Steady-state rate: {r['ch4_m3_d']:.2f} m³/day "
             f"(feces {r['ch4_feces_m3_d']:.2f}, algae {r['ch4_algae_m3_d']:.2f}, paper + wipes "
             f"{r['ch4_cellulose_m3_d']:.2f}, PHA {r['ch4_pha_m3_d']:.2f}, biochar bonus {r['ch4_biochar_m3_d']:.2f}).")
    L.append("\n![steady state](validation_steady_state.png)")

    L.append("\n---\nHow each check works, and how to add lab data: see `VALIDATION.md`.")
    open(a.out, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(f"\nReport written to {a.out}")
    for b in bench:
        print(f"  {b['status']:4s}  {b['name']}: {fmt(b['value'])} {b['unit']}")
    for v in ver:
        print(f"  {v['status'][-4:]:4s}  {v['check']}")


if __name__ == "__main__":
    main()
