"""Which assumptions actually matter: a one-at-a-time sensitivity sweep.

Criticality is not a matter of opinion. Nudge each parameter and see what moves. A
parameter whose 10 % change moves nothing needs no defending; one that moves the oxygen
balance or the launch mass needs a source.

Writes reference/sensitivity.json. Run as a script:

    python tests/sensitivity.py
"""
import json
import os
import sys
from dataclasses import fields, replace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import design          # noqa: E402
from waste_sim import run_sim       # noqa: E402

# The outputs a design is actually judged on. A parameter counts as influential if it
# moves any of them.
WATCH = ["esm_kg", "o2_coverage", "ch4_m3_d", "biomass_kg_d", "water_out_L_d",
         "supplement_total_g_d", "algae_eaten_g_cmd", "crop_food_g_d"]

STEP = 0.10          # relative nudge
DAYS = 90            # long enough to leave commissioning, short enough to run 200 times
STEADY = 30


def numeric_fields(p):
    out = []
    for f in fields(p):
        v = getattr(p, f.name)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        # structural or bookkeeping knobs: changing these changes the question, not the answer
        if f.name in ("days", "steady_days", "mission_days", "seed", "crew",
                      "commission_days"):
            continue
        if v == 0:
            continue     # a relative nudge of zero is no nudge
        out.append(f.name)
    return out


def run_one(base, name, step):
    v = getattr(base, name)
    try:
        return run_sim(replace(base, **{name: v * (1 + step)}))[1]
    except Exception as e:                                   # noqa: BLE001
        return {"__error__": f"{type(e).__name__}: {e}"}


def main():
    base_p = replace(design(), days=DAYS, steady_days=STEADY)
    ref = run_sim(base_p)[1]
    names = numeric_fields(base_p)
    print(f"{len(names)} numeric parameters, {STEP:.0%} nudge, {DAYS} d runs\n")

    rows = []
    for i, name in enumerate(names, 1):
        r = run_one(base_p, name, STEP)
        if "__error__" in r:
            rows.append({"param": name, "influence": None, "error": r["__error__"]})
            print(f"  [{i:3d}/{len(names)}] {name:34s} ERROR {r['__error__'][:40]}")
            continue
        eff = {}
        for k in WATCH:
            a, b = ref.get(k), r.get(k)
            if a is None or b is None or abs(a) < 1e-12:
                continue
            eff[k] = (b - a) / a
        infl = max((abs(v) for v in eff.values()), default=0.0)
        rows.append({"param": name, "influence": infl,
                     "drives": max(eff, key=lambda k: abs(eff[k])) if eff else None,
                     "effects": {k: round(v, 6) for k, v in eff.items() if abs(v) > 1e-4}})
        if i % 20 == 0:
            print(f"  [{i:3d}/{len(names)}] ...")

    rows.sort(key=lambda r: -(r["influence"] or -1))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "reference", "sensitivity.json")
    json.dump({"step": STEP, "days": DAYS, "watch": WATCH, "rows": rows},
              open(out, "w"), indent=1)
    print(f"\nwrote {out}")

    print(f"\n{'parameter':36s} {'influence':>10s}  drives")
    for r in rows[:40]:
        if r["influence"] is None:
            continue
        print(f"{r['param']:36s} {r['influence']:9.2%}  {r['drives']}")
    dead = [r for r in rows if r["influence"] == 0.0]
    print(f"\n{len(dead)} parameters moved nothing at all at {STEP:.0%}")


if __name__ == "__main__":
    main()
