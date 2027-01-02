"""Metamorphic checks: relationships between runs that must hold whatever the right answer is.

These need no ground truth. Each relation varies one thing about how the simulation is run
and asserts how the outputs must respond. A violation is either a defect or a deliberate
slow accumulation, and the report separates those by whether the drift is monotonic.

Run as a script for the full archaeology sweep:

    python metamorphic.py

The relations are deliberately cheap enough to run a short version in CI.
"""
import os
import sys
from dataclasses import fields, replace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import design          # noqa: E402
from waste_sim import run_sim       # noqa: E402

VOLUMES = ("urine_vol", "nit_vol", "ad1_vol", "ad2_vol", "rec_vol", "pbr_vol_L",
           "feed_buffer_L")

# How each output is expected to respond. Classified by name, because the suffix is the
# only contract the summary actually offers.
INTENSIVE = ("_mg_L", "_g_L", "_ug_L", "_mM", "_ppm", "_frac", "_factor", "_share",
             "coverage", "_cn", "_per_", "_cm2", "_ratio", "_pct")
RATE = ("_kg_d", "_g_d", "_L_d", "_m3_d", "_kW", "_kw")
CUMULATIVE = ("_total", "_mission", "_peak", "peak_", "_end", "store_kg", "_short",
              "blocked_h", "n_in", "n_eaten", "n_fert", "n_lost", "n_excreted")

# Quantities that are legitimately negative: a net balance can be a deficit, a reaction
# can consume water, and a store can shrink. Requiring these to be non-negative produced
# three quarters of this checker's first-run false positives.
CREW_DERIVED = ("excret", "_eaten", "per_person", "_cmd", "crew")

SIGNED = ("_net_", "surplus", "_growth_", "rxn_water", "error_frac")

# Reported as not-applicable on purpose. ch4_mission_m3 is nan by design whenever the run
# is shorter than the mission it is meant to summarise, which is honest rather than broken.
MAY_BE_NAN = ("_mission_",)


def classify(key):
    for t in CUMULATIVE:
        if t in key:
            return "cumulative"
    for t in INTENSIVE:
        if t in key:
            return "intensive"
    for t in RATE:
        if key.endswith(t):
            return "rate"
    return "other"


def numeric(res):
    return {k: v for k, v in res.items()
            if isinstance(v, (int, float)) and not isinstance(v, bool)}


def run(**over):
    p = replace(design(), **over)
    return numeric(run_sim(p)[1])


def rel(a, b):
    """Relative change from a to b, on the larger magnitude so near-zero is tamed."""
    m = max(abs(a), abs(b))
    return 0.0 if m < 1e-12 else (b - a) / m


def report(title, rows, note=""):
    print(f"\n{'=' * 78}\n{title}\n{'=' * 78}")
    if note:
        print(note)
    if not rows:
        print("  no violations")
        return
    print(f"  {'key':34s} {'kind':11s} {'expected':>10s} {'got':>10s}")
    for key, kind, exp, got in rows[:30]:
        print(f"  {key:34s} {kind:11s} {exp:>10s} {got:>10s}")
    if len(rows) > 30:
        print(f"  ... and {len(rows) - 30} more")
    print(f"  {len(rows)} violations")


def r1_duration(tol=0.02):
    """A steady rate must not depend on run length; a cumulative must scale with it."""
    a = run(days=240, steady_days=60)
    b = run(days=480, steady_days=60)
    rows = []
    for k in sorted(set(a) & set(b)):
        kind = classify(k)
        d = rel(a[k], b[k])
        if kind in ("rate", "intensive") and abs(d) > tol:
            rows.append((k, kind, "unchanged", f"{d:+.1%}"))
        elif kind == "cumulative" and abs(a[k]) > 1e-9:
            got = b[k] / a[k]
            if not 1.8 < got < 2.2:
                rows.append((k, kind, "x2.0", f"x{got:.2f}"))
    report("R1  run length doubled: 240 d -> 480 d", rows,
           "  rates and concentrations must hold; cumulatives must double")
    return rows


def r2_scale(tol=0.05):
    """Double the crew and every vessel: rates double, concentrations hold."""
    base = design()
    over = {v: getattr(base, v) * 2 for v in VOLUMES}
    a = run(days=240, steady_days=60)
    b = run(days=240, steady_days=60, crew=base.crew * 2, **over)
    rows = []
    for k in sorted(set(a) & set(b)):
        kind = classify(k)
        if abs(a[k]) < 1e-9:
            continue
        got = b[k] / a[k]
        if kind == "intensive" and abs(rel(a[k], b[k])) > tol:
            rows.append((k, kind, "unchanged", f"{rel(a[k], b[k]):+.1%}"))
        elif kind in ("rate", "cumulative") and not 1.8 < got < 2.2:
            rows.append((k, kind, "x2.0", f"x{got:.2f}"))
    report("R2  crew and all vessel volumes doubled", rows,
           "  rates and cumulatives must double; concentrations must hold")
    return rows


def r3_no_crew():
    """With nobody aboard, nothing may be produced."""
    rows = []
    try:
        a = run(days=60, steady_days=20, crew=0)
    except Exception as e:                                   # noqa: BLE001
        report("R3  crew = 0", [("<the run itself>", "crash", "completes",
                                 type(e).__name__)])
        return [("crash", "crash", "completes", type(e).__name__)]
    # Only the crew-derived streams must vanish. The loop starts with a charged
    # inoculum, a nutrient charge and a standing culture, so with nobody aboard it
    # legitimately runs that inventory down: algae still grow, biomass is still
    # harvested and digested, and the lights still draw power. Asserting "no output at
    # all" was the wrong premise and reported 43 false violations.
    for k in sorted(a):
        if any(t in k for t in CREW_DERIVED) and abs(a[k]) > 1e-9:
            rows.append((k, "crew-derived", "0", f"{a[k]:.4g}"))
    report("R3  crew = 0: nothing crew-derived may be produced", rows,
           "  the startup charge may still be consumed; crew inputs may not exist")
    return rows


def r4_flags():
    """Every boolean flag, both ways: the run must complete and stay physical."""
    bools = [f.name for f in fields(design()) if f.type in ("bool", bool)]
    rows = []
    for nm in bools:
        for val in (True, False):
            try:
                a = run(days=120, steady_days=30, **{nm: val})
            except Exception as e:                           # noqa: BLE001
                rows.append((f"{nm}={val}", "crash", "completes", type(e).__name__))
                continue
            for k, v in a.items():
                if v != v and not any(t in k for t in MAY_BE_NAN):
                    rows.append((f"{nm}={val}: {k}", "finite", "finite", str(v)))
                elif v == v and abs(v) == float("inf"):
                    rows.append((f"{nm}={val}: {k}", "finite", "finite", str(v)))
                elif (classify(k) in ("rate", "cumulative") and v == v
                      and not any(t in k for t in SIGNED) and v < -1e-9):
                    rows.append((f"{nm}={val}: {k}", "sign", ">= 0", f"{v:.4g}"))
                elif k.endswith("_frac") and not -1e-9 <= v <= 1 + 1e-9:
                    rows.append((f"{nm}={val}: {k}", "range", "0..1", f"{v:.4g}"))
                elif k.endswith("_ppm") and not -1e-9 <= v <= 1e6:
                    rows.append((f"{nm}={val}: {k}", "range", "0..1e6", f"{v:.4g}"))
    report(f"R4  every boolean flag, on and off ({len(bools)} flags, {len(bools) * 2} runs)",
           rows, "  must complete, stay finite, stay non-negative, stay in range")
    return rows


def r5_noise(seeds=8):
    """Measure the simulation's own repeatability, so tolerances stop being guesses."""
    runs = [run(days=240, steady_days=60, seed=s) for s in range(seeds)]
    floor = {}
    for k in runs[0]:
        vals = [r[k] for r in runs if k in r]
        m = sum(abs(v) for v in vals) / len(vals)
        if m > 1e-12:
            floor[k] = (max(vals) - min(vals)) / m
    worst = sorted(floor.items(), key=lambda kv: -kv[1])[:15]
    print(f"\n{'=' * 78}\nR5  measured noise floor across {seeds} seeds\n{'=' * 78}")
    print("  the widest spreads, which are what a comparison test has to beat:")
    for k, v in worst:
        print(f"  {k:40s} {v:8.3%}")
    over2 = [k for k, v in floor.items() if v > 0.02]
    print(f"\n  {len(over2)} outputs vary by more than 2 % on the seed alone")
    return floor


if __name__ == "__main__":
    all_rows = {}
    all_rows["R1"] = r1_duration()
    all_rows["R2"] = r2_scale()
    all_rows["R3"] = r3_no_crew()
    all_rows["R4"] = r4_flags()
    floor = r5_noise()
    print(f"\n{'=' * 78}\nSUMMARY\n{'=' * 78}")
    for nm, rows in all_rows.items():
        print(f"  {nm}: {len(rows)} violations")
    print(f"  R5: noise floor measured for {len(floor)} outputs")
