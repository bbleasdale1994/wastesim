"""Shared helpers for the test and validation suite.

`run_instrumented` does exactly what waste_sim.run_sim does, but lets a test watch every
simulated hour (to check invariants) and every batch of digester feed (to count what went in).
It calls the model's own System, summarize and n_audit, so nothing about the model is copied.
"""
from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import fields, replace

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import simpy  # noqa: E402
import waste_sim as ws  # noqa: E402
from params import Params  # noqa: E402

DESIGN_FILE = os.path.join(ROOT, "best_design.json")

GOLDEN_FILE = os.path.join(HERE, "reference", "golden_results.json")

# Physical constants used by the checks (independent of params.py)
CH4_KG_PER_M3 = 0.717        # methane gas at 0 C, 1 atm
LCH4_KG_PER_L = 0.4226       # liquid methane at its boiling point (-162 C)


def params_from(path=DESIGN_FILE, **over) -> Params:
    """Params from a design file (unknown keys ignored), with overrides."""
    with open(path) as f:
        d = json.load(f)
    d = d.get("params", d)
    names = {f.name for f in fields(Params)}
    p = Params(**{k: v for k, v in d.items() if k in names})
    return replace(p, **over) if over else p


def design(**over) -> Params:
    """The current optimized design exactly as stored in best_design.json (run length included),
    with optional overrides."""
    return params_from(DESIGN_FILE, **over)


# ---------------------------------------------------------------------------
# Inventories (what is inside the plant right now)
# ---------------------------------------------------------------------------
def all_vessels(s):
    return ([s.urine, s.rec, s.feed_buf, s.pbr] + s.nit.vessels() + s.ad1.vessels() + s.ad2.vessels())


def loose_streams(s):
    return [s.ad_feed_queue, s.inbox_urine, s.inbox_feces]


def water_inventory(s) -> float:
    """kg of liquid water held anywhere in the plant (tanks, queues, clean-water store).
    Water inside today's not-yet-released consumables counts too."""
    w = sum(v.c[ws.W] for v in all_vessels(s)) + sum(c[ws.W] for c in loose_streams(s))
    w += s.water
    hours_left = 24 - (int(s.env.now) % 24) if s.env.now > 0 else 24
    w += s.cons_today[ws.W] * hours_left / 24.0 if hours_left < 24 else 0.0
    return float(w)


def ch4_inventory(s) -> float:
    """m3 of methane still waiting inside the plant: unreleased potential + VFA not yet converted."""
    tot = 0.0
    for v in all_vessels(s):
        tot += sum(v.c[i] for i in ws.CH4P_POOLS) + v.c[ws.VFA]
    for c in loose_streams(s):
        tot += sum(c[i] for i in ws.CH4P_POOLS) + c[ws.VFA]
    return float(tot)


# ---------------------------------------------------------------------------
# Instrumented run
# ---------------------------------------------------------------------------
def run_instrumented(p: Params, on_hour=None, on_feed=None):
    """Same as waste_sim.run_sim, plus optional hooks.
    on_hour(s): called after every simulated hour.
    on_feed(comp): called with every composition vector added to the digester feed buffer.
    Returns (df, res, s)."""
    env = simpy.Environment()
    s = ws.System(env, p)
    s._w0 = water_inventory(s)
    s._ch4_0 = ch4_inventory(s)
    n0 = ws.n_inventory(s)

    if on_feed is not None:
        add0 = s.feed_buf.add

        def add(comp, _add0=add0):
            on_feed(comp.copy())
            _add0(comp)
        s.feed_buf.add = add
    if on_hour is not None:
        step0 = s.step

        def step(_step0=step0):
            _step0()
            on_hour(s)
        s.step = step

    for i in range(p.crew):
        env.process(s.crew_member(i))
    env.process(s.meals())
    env.process(s.plant())
    env.run(until=p.days * 24)
    df = pd.DataFrame(s.log, columns=ws.LOG_COLS)
    res = ws.summarize(p, s, df)
    res.update(ws.n_audit(s, n0))
    return df, res, s


# ---------------------------------------------------------------------------
# Hour-by-hour watcher
# ---------------------------------------------------------------------------
class Watcher:
    """Checks the plant state after every simulated hour and remembers the worst breaches."""

    def __init__(self, p):
        self.p = p
        self.breaches = {}
        self.feed = np.zeros(ws.NC)
        self.hours = 0

    def _flag(self, key, value, when):
        if key not in self.breaches or abs(value) > abs(self.breaches[key][0]):
            self.breaches[key] = (value, when / 24)

    def on_feed(self, comp):
        self.feed += comp

    def on_hour(self, s):
        p, t = self.p, s.env.now
        self.hours += 1
        for v in all_vessels(s):
            if not np.all(np.isfinite(v.c)):
                self._flag(f"{v.name}: not a number", float("nan"), t)
                continue
            m = float(v.c.min())
            if m < -1e-9:
                self._flag(f"{v.name}: negative {ws.COMP_NAMES[int(v.c.argmin())]}", m, t)
            if v.cap > 0 and v.vol > v.cap * (1 + 1e-6) + 1e-9:
                self._flag(f"{v.name}: above 100 % full", v.vol / v.cap, t)
        stores = []
        # Not every variant carries an oxygen store: the deployed copy feeds the cabin air
        # directly. Check it where it exists rather than requiring it, so one harness can
        # run against either. Both copies reached 95 passes on this suite, but until this
        # line they could not run the same suite at all.
        if hasattr(s, "o2"):
            stores.append(("O2 store", s.o2, 0, p.o2_store_max_kg))
        for name, val, lo, hi in stores + [
                                  # a negative cap means the store is unbounded: the surplus
                                  # carbon is kept for the whole mission rather than vented
                                  ("CO2 store", s.co2, 0,
                                   p.co2_store_max_kg if p.co2_store_max_kg >= 0 else np.inf),
                                  ("water store", s.water, 0, np.inf),
                                  ("algae biomass", s.biomass, 0, np.inf),
                                  ("food store", s.food, 0, np.inf),
                                  ("char store", s.char, 0, np.inf)]:
            if not np.isfinite(val):
                self._flag(f"{name}: not a number", float("nan"), t)
            elif val < lo - 1e-9 or val > hi + 1e-9:
                self._flag(f"{name}: outside {lo}..{hi}", val, t)



# ---------------------------------------------------------------------------
# Audits
# ---------------------------------------------------------------------------
def water_audit(s) -> dict:
    """start + crew/consumable water in + reaction water = end + water to crew + losses."""
    c = s.cum
    w_in = c["crew_water_in"] + c["waste_water_in"] + c["cons_water_in"]
    lost = (c["cake_water_lost"] + c["brine_water_lost"] + c["fert_water_lost"]
            + c.get("food_dryer_lost", 0.0) + c.get("overflow_water", 0.0))
    lhs = s._w0 + w_in + c["rxn_water"]
    rhs = water_inventory(s) + c["water_out"] + lost
    return dict(water_start=s._w0, water_in=w_in, rxn=c["rxn_water"], water_end=water_inventory(s),
                water_out=c["water_out"], water_lost=lost, water_error_kg=lhs - rhs,
                water_error_frac=(lhs - rhs) / max(lhs, 1e-9))


# ---------------------------------------------------------------------------
# Independent published model: Cornet & Dussap maximum PBR productivity
# ---------------------------------------------------------------------------
def cornet_max_productivity_g_L_d(a_light_m, pfd, photoperiod_h=24.0, fd=0.0, nitrogen="NH4"):
    """Upper limit of volumetric productivity for Arthrospira (Spirulina) in a light-limited,
    well-mixed photobioreactor (Cornet 2020, arXiv:2011.05320, eq. 22, validated +/-15 % on
    31 reactor runs). a_light_m: lit surface / culture volume (1/m). pfd: mean PAR photon flux on
    the lit surface (umol/m2/s). Returns g dry biomass per L per day."""
    rho_m, alpha, K = 0.80, 0.9, 90.0
    phi = 2.4e-9 if nitrogen == "NH4" else 1.85e-9          # kg biomass per umol photons
    rx = (1 - fd) * rho_m * phi * 2 * alpha / (1 + alpha) * a_light_m * K * math.log(1 + pfd / K)
    return rx * 3600 * photoperiod_h                          # kg/m3/s -> g/L/d


def pbr_light_state(p: Params) -> dict:
    """Specific lit area and mean photon flux on the lit surface for a design."""
    g = ws.pbr_geometry(p)
    V = p.pbr_vol_L / 1000
    ppf = p.led_kw * 1000 * p.led_ppe * p.delivery()
    pfd = min(ppf / max(g["area"], 1e-9), p.i_max)
    return dict(a_light=g["area"] / V, pfd=pfd, area=g["area"], V_m3=V)
