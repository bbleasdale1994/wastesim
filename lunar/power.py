"""
power.py - Shackleton-rim power: solar + batteries + fission, dispatched hourly
================================================================================
Sunlight at the site is a synthetic hourly series built to match published illumination figures:
  * annual sunlit fraction (Bussey et al. 2010, Kaguya topography: best point near Shackleton's rim
    lit 86 % of the year; two points <10 km apart lit 94 % together)
  * a summer stretch of continuous light (Mazarico et al. 2011, LOLA: a rim location is lit
    continuously ~240 days a year, longest total darkness ~1.5 days)
  * longest single night, by default 100 h (the design value NASA's BEACON study assumed for
    solar wings at the Shackleton rim; 36 h is Mazarico's best-site figure)
Outside summer, darkness comes as repeated eclipses whose length and frequency rise to a mid-winter
peak, scaled so the annual dark hours match (1 - lit fraction). The season repeats every draconic
year (346.62 d); the Sun circles the horizon once per synodic month (708.7 h).

Each hour the dispatcher meets the critical load first (waste loop, habitat, greenhouse fans and
pumps), then grow lights for crops, then the algae LEDs, using fission + solar, then the battery.
Lights are dimmed when power runs short; the battery keeps a reserve for critical loads only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

DRACONIC_H = 346.62 * 24
SYNODIC_H = 708.73


def sunlight_series(hours: int, lit_frac=0.86, summer_days=240.0, max_night_h=100.0,
                    start="summer", seed=0) -> np.ndarray:
    """1 = sun on the arrays, 0 = eclipsed, for each hour of the run."""
    rng = np.random.default_rng(seed)
    winter_h = DRACONIC_H - summer_days * 24
    dark_h = (1 - lit_frac) * DRACONIC_H
    # dark share at mid-winter so that the integral of f_max*sin over winter = dark hours
    f_max = min(0.98, dark_h / (winter_h * 2 / math.pi)) if winter_h > 0 else 0.0
    out = np.ones(hours)
    summer_h = summer_days * 24
    offset = 0.0 if start == "summer" else summer_h          # "winter": the run starts as winter begins
    t = 0.0
    while t < hours:
        phase = (t + offset) % DRACONIC_H
        if phase < summer_h:                                   # summer: continuous light
            t += summer_h - phase
            continue
        x = (phase - summer_h) / winter_h                      # 0..1 through winter
        f = f_max * math.sin(math.pi * x)
        if f <= 1e-3:
            t += 24
            continue
        night = max(1.0, max_night_h * math.sin(math.pi * x) * rng.uniform(0.8, 1.0))
        day = night * (1 - f) / f
        a, b = int(t), int(min(hours, t + night))
        out[a:b] = 0.0
        t += night + day
    return out


@dataclass
class PowerPlant:
    nuclear_kw: float
    solar_kw: float            # array output while sunlit
    battery_kwh: float
    eff_rt: float = 0.90       # battery round-trip efficiency
    c_rate: float = 0.5        # max battery power as share of capacity per hour
    reserve: float = 0.20      # share of capacity kept for critical loads
    soc: float = None          # kWh stored

    def __post_init__(self):
        if self.soc is None:
            self.soc = self.battery_kwh * 0.8

    def dispatch(self, sun: float, crit_kw: float, crop_kw: float, alg_kw: float, extra_kw: float = 0.0,
                 priority=("crops", "algae")) -> dict:
        """One hour. crop_kw / alg_kw: full-light demand of each light load incl. its cooling.
        extra_kw: power from other sources this hour (methane fuel cell). Returns delivered fractions."""
        gen = self.nuclear_kw + self.solar_kw * sun + extra_kw
        e_in = math.sqrt(self.eff_rt)
        pmax = self.c_rate * self.battery_kwh
        # what the battery can give: anything above the reserve for lights; down to zero for critical
        bat_lights = max(0.0, min(pmax, (self.soc - self.reserve * self.battery_kwh) * e_in))
        bat_all = max(0.0, min(pmax, self.soc * e_in))
        unmet = 0.0
        # 1. critical load
        if gen >= crit_kw:
            left = gen - crit_kw
            from_bat = 0.0
        else:
            from_bat = min(bat_all, crit_kw - gen)
            unmet = crit_kw - gen - from_bat
            left = 0.0
        bat_lights = max(0.0, min(bat_lights, bat_all - from_bat))
        # 2. lights, in priority order
        demand = {"crops": crop_kw, "algae": alg_kw}
        frac = {"crops": 0.0, "algae": 0.0}
        for k in priority:
            d = demand[k]
            if d <= 0:
                frac[k] = 1.0
                continue
            give = min(d, left)
            left -= give
            if give < d:
                b = min(bat_lights, d - give)
                bat_lights -= b
                from_bat += b
                give += b
            frac[k] = give / d
        # 3. battery: discharge what was used, charge with anything left
        self.soc -= from_bat / e_in
        room = self.battery_kwh - self.soc
        charge = min(left, pmax, room / e_in) if room > 0 else 0.0
        self.soc += charge * e_in
        spill = left - charge
        return dict(gen_kw=gen, solar_kw=self.solar_kw * sun, from_bat_kw=from_bat, charge_kw=charge,
                    spill_kw=spill, unmet_kw=unmet, f_crop=frac["crops"], f_alg=frac["algae"],
                    soc_frac=self.soc / self.battery_kwh if self.battery_kwh > 0 else 0.0)


def size_plant(avg_kw: float, crit_kw: float, lit_frac: float, nuc_frac=0.5, battery_h=24.0,
               eff_rt=0.90, margin=1.10) -> dict:
    """Nuclear covers nuc_frac of the average load (never less than the critical load); solar covers the
    rest on average given the sunlit share; the battery stores battery_h hours of the solar share."""
    nuc = max(crit_kw, nuc_frac * avg_kw)
    rest = max(0.0, avg_kw - nuc)
    # solar must also refill the battery through its losses during the dark share
    solar = rest / max(lit_frac, 1e-6) * (1 + (1 - lit_frac) * (1 / eff_rt - 1)) * margin
    return dict(nuclear_kw=nuc, solar_kw=solar, battery_kwh=rest * battery_h)
