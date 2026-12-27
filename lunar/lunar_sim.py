"""
lunar_sim.py - one lunar colony module, hour by hour
=====================================================
Re-uses the 10-crew waste loop unchanged (waste_sim.System: urine nitrification, two-stage digestion,
biochar, recombination, algae reactor) and adds around it:

  * a greenhouse (crops.Greenhouse, NASA MEC crop model) that feeds the crew, makes O2 from CO2,
    transpires water that the dehumidifiers recover, and takes its nitrogen from the recombined
    liquor (nitrified urine + digestate) through a hydroponic nutrient solution
  * crop residue and kitchen waste shredded into the digesters (or charred)
  * a Shackleton-rim power plant (power.PowerPlant: fission + solar + battery) dispatched every hour;
    grow lights and algae LEDs are dimmed when power runs short
  * a carbon loop: methane is stored as fuel, or burned in a fuel cell when the crops need CO2
    (as_needed), pyrolysis gas is burned to CO2; CO2 or N that the loop cannot supply is imported
    and counted

Nothing in the 10-crew sim changes: LunarSystem is a subclass that wraps System.step().
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import replace, asdict

import numpy as np
import pandas as pd
import simpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import waste_sim as ws                                   # noqa: E402
from waste_sim import (System, Vessel, NC, W, VSD, VSI, ASH, SALT, CH4P, VFA, UREA, TAN, NO3, ORGN,   # noqa: E402
                       CHAR, VSDA, VSDC, CH4PC, VSDP, VSD_POOLS, CH4P_POOLS, n_total, vol_of,
                       CH4_KG_PER_M3, LCH4_KG_PER_L, pbr_vol_for_led)
from crops import (CROPS, Greenhouse, size_areas, cycle_stats, harvest_day, MWC,   # noqa: E402
                   layout, yield_factor, GROW_SYSTEMS)
from power import PowerPlant, sunlight_series, size_plant                         # noqa: E402
from lunar_params import LunarParams, base_from_reference                         # noqa: E402

_KW, _KWLED = ws.LOG_COLS.index("kW"), ws.LOG_COLS.index("kW_led")
CH4_MJ_PER_M3 = 35.8              # lower heating value, 0 C / 1 atm
O2_KG_PER_M3_CH4 = 2 * 32 / 22.414
CO2_KG_PER_M3_CH4 = 44 / 22.414
H2O_KG_PER_M3_CH4 = 2 * 18 / 22.414
# pyrolysis gas burned in an afterburner, as CH1.5O0.6 (est. tar/gas mix): per kg
PYRO_CO2, PYRO_O2, PYRO_H2O = 44 / 23.1, 1.075 * 32 / 23.1, 0.75 * 18 / 23.1


# ---------------------------------------------------------------------------
# Sizing one module
# ---------------------------------------------------------------------------
def residue_per_day(areas, co2, ppf_scale=1.0) -> dict:
    """Edible and inedible dry kg/day the areas give at nominal light."""
    ed = ined = 0.0
    for name, a in areas.items():
        st = cycle_stats(name, co2, ppf=CROPS[name]["ppf"] * ppf_scale)
        ed += a * st["edible_g_m2_d"] / 1000
        ined += a * (st["total_g_m2_d"] - st["edible_g_m2_d"]) / 1000
    return dict(edible_kg_d=ed, inedible_kg_d=ined)


def design_module(p: LunarParams) -> tuple[LunarParams, dict, PowerPlant]:
    """Size the greenhouse, tanks, algae reactor, gas stores and power plant for one module by scaling the
    optimised 10-crew design to the module's flows. Returns (params, crop areas m2, power plant)."""
    crew = p.module_crew
    s = crew / 10.0                                         # reference design is 10 crew
    sp = p.sp()
    alg_g = 40.0                                            # algae eaten g/CM-d (nucleic-acid cap)
    kcal_crops = (p.diet_kcal - alg_g * sp["kcal_per_g"]) * p.crop_food_frac
    # size the canopy against the yield its growing system actually gives, so that
    # picking regolith beds or a different hydroponic method changes the area needed
    _yf = {c: yield_factor(c, p.grow_system, p.regolith_share)
           for c in set(p.diet) | set(p.veg_g_fresh)}
    areas = dict(p.gh_area) if p.gh_area else size_areas(
        crew, kcal_crops, p.diet, p.veg_g_fresh, p.gh_co2_ppm, p.area_margin, p.gh_ppf_scale,
        yields=_yf)
    rd = residue_per_day(areas, p.gh_co2_ppm, p.gh_ppf_scale)
    # digester feed solids per day (dry kg) vs the reference (feces + consumables + recycled algae)
    cons = crew * (p.tp_kg_cmd + p.wipe_kg_cmd + p.pha_kg_cmd)
    feces = crew * p.feces_ts_kg_cmd
    led = p.algae_led_kw_per_person * crew
    algae_ad = 3.1 * (led / 41.587)                         # reference: ~3.1 kg/d algae to AD at 41.6 kW
    food_waste = 0.05 * rd["edible_kg_d"]                  # processing losses, ~5 % of the harvest
    solids = feces + cons + algae_ad + rd["inedible_kg_d"] * p.residue_to_ad + food_waste
    water_in = rd["inedible_kg_d"] * p.residue_to_ad * 9.0 + crew * (p.feces_wet_kg_cmd - p.feces_ts_kg_cmd)
    feed_L = max(solids / p.ad_target_ts, solids + water_in)
    ref_feed_L = 90.0                                       # reference design AD1 flow, L/d
    fa = feed_L / ref_feed_L
    pbr_vol = pbr_vol_for_led(led, replace(p, led_kw=led)) if led > 0 else 0.0
    crop_co2_kg_d = (rd["edible_kg_d"] + rd["inedible_kg_d"]) * 0.42 * 44 / 12
    q = replace(
        p, crew=crew,
        urine_vol=p.urine_vol * s, nit_vol=p.nit_vol * s,
        ad1_vol=p.ad1_vol * fa, ad2_vol=p.ad2_vol * fa, feed_buffer_L=p.feed_buffer_L * fa,
        rec_vol=p.rec_vol * max(s, fa), water_reserve_L=p.water_reserve_L * max(s, fa),
        water_store_init_L=p.water_store_init_L * max(s, fa),
        led_kw=led, pbr_vol_L=pbr_vol,
        co2_store_max_kg=max(30.0 * s, p.co2_buffer_d * crop_co2_kg_d),
        co2_store_init_kg=0.5 * max(30.0 * s, p.co2_buffer_d * crop_co2_kg_d),
        o2_store_max_kg=p.o2_buffer_d * crew * p.crew_o2_kg_cmd,
        o2_store_init_kg=0.5 * p.o2_buffer_d * crew * p.crew_o2_kg_cmd,
    )
    gh = Greenhouse(areas, p.gh_co2_ppm, ppf_scale=p.gh_ppf_scale)
    crop_kw = gh.lit_kw(p.gh_ppe, p.gh_delivery)
    nonled_kw = 0.72 * fa                                   # reference waste-loop loads besides LEDs: 0.72 kW
    lay = layout(areas, p.grow_system, p.regolith_share)
    crit = (nonled_kw + lay["totals"]["aux_kw"] + crop_kw * p.gh_aux_frac
            + p.habitat_kw_per_person * crew)
    avg = crit + crop_kw * (1 + 1 / p.gh_cool_cop) + led * (1 + 1 / p.gh_cool_cop)
    pz = size_plant(avg, crit, p.site_lit_frac, p.nuc_frac, p.battery_h, p.bat_eff_rt)
    plant = PowerPlant(nuclear_kw=p.nuclear_kw if p.nuclear_kw >= 0 else pz["nuclear_kw"],
                       solar_kw=p.solar_kw if p.solar_kw >= 0 else pz["solar_kw"],
                       battery_kwh=p.battery_kwh if p.battery_kwh >= 0 else pz["battery_kwh"],
                       eff_rt=p.bat_eff_rt, c_rate=p.bat_c_rate, reserve=p.bat_reserve)
    q = replace(q, nuclear_kw=plant.nuclear_kw, solar_kw=plant.solar_kw, battery_kwh=plant.battery_kwh)
    return q, areas, plant


# ---------------------------------------------------------------------------
# The module
# ---------------------------------------------------------------------------
class LunarSystem(System):
    def __init__(self, env, p: LunarParams, areas: dict, plant: PowerPlant, sun: np.ndarray):
        super().__init__(env, p)
        self.gh = Greenhouse(areas, p.gh_co2_ppm, p.gh_stagger_d, p.gh_rh, p.dark_resp_frac,
                             p.gh_warm_start, p.gh_ppf_scale,
                             yields={c: yield_factor(c, p.grow_system, p.regolith_share) for c in areas})
        self.areas = dict(areas)
        self.power, self.sun = plant, sun
        self.led_nom = p.led_kw
        self.gh_led_kw = self.gh.lit_kw(p.gh_ppe, p.gh_delivery)
        self.area_total = sum(areas.values())
        self.layout = layout(areas, p.grow_system, p.regolith_share)
        lt = self.layout["totals"]
        hv = lt["water_L"] if p.hydro_L_per_m2 < 0 else p.hydro_L_per_m2 * self.area_total
        self.hydro = Vessel("hydro", hv, 1.0, 0.0, 1.0)
        self.hydro.c[NO3] = p.hydro_n_set_g_L * hv / 1000          # initial nutrient charge
        self.foodst = {k: 0.0 for k in areas}                      # kg dry edible in store
        self.res_store = np.zeros(NC)
        self.ch4_store = 0.0                                       # m3 kept as fuel
        self.fc_kw = 0.0
        self.prev_nonled_kw = 0.72 * p.ad1_vol / 569.0
        self._last_ch4 = self._last_pyro = 0.0
        self.lcum = dict(co2_import=0.0, n_import=0.0, ch4_burned=0.0, fc_kwh=0.0, crop_o2=0.0,
                         crop_co2=0.0, transp=0.0, transp_lost=0.0, tissue_water=0.0, crop_n=0.0,
                         harvest_edible=0.0, harvest_inedible=0.0, food_waste=0.0, residue_ad=0.0,
                         residue_char=0.0, food_import_kcal=0.0, crop_kcal_eaten=0.0, crop_n_eaten=0.0,
                         food_to_ad=0.0, hydro_feed_L=0.0, hydro_blowdown_N=0.0, hydro_salt=0.0,
                         ch4p_residue_fast=0.0, ch4p_residue_slow=0.0, ch4p_foodwaste=0.0,
                         ch4p_feces_only=0.0, ch4p_cellulose_cons=0.0, food_water_out=0.0, water_short_gh=0.0,
                         pyro_burn_kg=0.0, o2_for_burn=0.0, gen_kwh=0.0, solar_kwh=0.0, nuc_kwh=0.0,
                         spill_kwh=0.0, unmet_kwh=0.0, crop_led_kwh=0.0, alg_led_kwh=0.0, dim_h=0.0,
                         n_released=0.0, crop_kcal_harvest=0.0, water_makeup=0.0, char_burned=0.0,
                         fiber_feces_kg=0.0, fiber_eaten_kg=0.0,
                         edible_by_crop={k: 0.0 for k in areas})
        self.llog = []
        # O2 store: the full sim keeps one in System; the web sim sends algae O2 straight to the cabin
        # and only counts hourly surplus/deficit, so the module keeps its own store on top of it
        self._base_o2_store = "o2_vented" in self.cum
        self._o2_vent_key = "o2_vented" if self._base_o2_store else "o2_surplus"
        if not self._base_o2_store:
            self.o2 = p.o2_store_init_kg
        self._o2_h0, self._co2_h0 = self.o2_h.copy(), self.co2_h.copy()

    # ---- streams ----------------------------------------------------------------------------
    def residue_stream(self, crop: str, dry: float) -> np.ndarray:
        """Inedible biomass as digester feed: fast part with the feces pool (carries the N), fibre with the
        cellulose pool, the undigestible rest as inert VS."""
        p, c = self.p, CROPS[crop]
        s = np.zeros(NC)
        vs = dry * c["res_vs"]
        deg = vs * c["res_deg"]
        fast = deg * p.residue_fast_frac
        s[VSD] = fast
        s[VSDC] = deg - fast
        s[VSI] = vs - deg
        s[ASH] = dry - vs
        pot = c["res_b0"] * vs
        s[CH4P] = pot * fast / max(deg, 1e-12)
        s[CH4PC] = pot - s[CH4P]
        s[ORGN] = dry * c["res_n"]
        s[W] = dry * 9.0                                        # fresh residue is ~90 % water
        self.lcum["ch4p_residue_fast"] += s[CH4P]
        self.lcum["ch4p_residue_slow"] += s[CH4PC]
        return s

    def foodwaste_stream(self, crop: str, dry: float) -> np.ndarray:
        p, c = self.p, CROPS[crop]
        s = np.zeros(NC)
        vs = dry * p.foodwaste_vs
        s[VSD] = vs * 0.9
        s[VSI] = vs * 0.1
        s[ASH] = dry - vs
        s[CH4P] = p.foodwaste_b0 * vs
        s[ORGN] = dry * c["protein"] / 6.25
        wf = c["edible_water"]
        s[W] = dry * wf / (1 - wf)
        self.lcum["ch4p_foodwaste"] += s[CH4P]
        return s

    def feces_event(self, mass):
        c = super().feces_event(mass)
        # unfermented dietary fibre from a plant diet adds to the BVAD (space-food) feces
        x = getattr(self, "fiber_feces_kg_cmd", 0.0) * mass / self.p.feces_wet_kg_cmd
        if x > 0:
            c[VSD] += x * 0.95 * 0.6; c[VSI] += x * 0.95 * 0.4; c[ASH] += x * 0.05
            c[CH4P] += x * 0.95 * 0.30                         # fibre ~0.30 m3 CH4/kg VS (est.)
            c[W] += x * self.p.fiber_feces_water
            self.lcum["fiber_feces_kg"] += x
        self.lcum["ch4p_feces_only"] += c[CH4P]
        return c

    def consumable_stream(self, kind, dry_kg):
        c = super().consumable_stream(kind, dry_kg)
        self.lcum["ch4p_cellulose_cons"] += c[CH4PC]
        return c

    # ---- crew meals: crops + algae + shipped food ------------------------------------------------------
    def meals(self):
        p, sp = self.p, self.sp
        yield self.env.timeout(12.5)
        diet_tot = sum(p.diet.values())
        while True:
            # algae, exactly as the 10-crew sim (nucleic-acid and protein caps)
            cap_na = p.algae_na_cap_g / sp["na_frac"]
            base_prot = p.diet_protein_frac * p.diet_kcal / 4
            cap_prot = ((p.protein_cap_g_per_kg * p.body_mass_kg - base_prot)
                        / max(1e-6, sp["protein"] - p.diet_protein_frac * sp["kcal_per_g"] / 4))
            want_g = max(0.0, min(cap_na, cap_prot))
            have_g = self.food * 1000 / p.crew
            a = min(want_g, have_g)
            self.food -= a * p.crew / 1000
            self.cum["food_eaten"] += a * p.crew / 1000
            self.cum["n_eaten"] += a * p.crew / 1000 * sp["n_frac"]
            self.algae_intake_g = a
            kcal_need = (p.diet_kcal - a * sp["kcal_per_g"]) * p.crew
            want_crop = kcal_need * p.crop_food_frac
            # crops: staples by calorie share, vegetables by servings
            got_kcal = prot_g = n_kg = 0.0
            fib_kg = food_c = 0.0
            for name, share in p.diet.items():
                if name not in self.foodst:
                    continue
                c = CROPS[name]
                want_kg = want_crop * share / diet_tot / c["kcal"] / 1000
                eat = min(want_kg, self.foodst[name])
                self.foodst[name] -= eat
                got_kcal += eat * 1000 * c["kcal"]; prot_g += eat * 1000 * c["protein"]
                fib_kg += eat * c["fiber"]
            for name, g_fresh in p.veg_g_fresh.items():
                if name not in self.foodst:
                    continue
                c = CROPS[name]
                eat = min(p.crew * g_fresh * (1 - c["edible_water"]) / 1000, self.foodst[name])
                self.foodst[name] -= eat
                got_kcal += eat * 1000 * c["kcal"]; prot_g += eat * 1000 * c["protein"]
                fib_kg += eat * c["fiber"]
            # short on one crop: fill from whatever staple is in store
            short = want_crop - got_kcal
            for name in sorted(p.diet, key=lambda k: -self.foodst.get(k, 0.0)):
                if short <= 1e-6 or name not in self.foodst:
                    break
                c = CROPS[name]
                eat = min(short / c["kcal"] / 1000, self.foodst[name])
                self.foodst[name] -= eat
                got_kcal += eat * 1000 * c["kcal"]; prot_g += eat * 1000 * c["protein"]
                fib_kg += eat * c["fiber"]
                short -= eat * 1000 * c["kcal"]
            n_kg = prot_g / 6.25 / 1000
            shipped = max(0.0, kcal_need - got_kcal)
            self.lcum["food_import_kcal"] += shipped
            self.lcum["crop_kcal_eaten"] += got_kcal
            self.lcum["crop_n_eaten"] += n_kg
            self.cum["n_eaten"] += n_kg
            protein = a * sp["protein"] + (prot_g + shipped * p.diet_protein_frac / 4) / p.crew
            self.n_exc_g = protein / 6.25
            # fibre: the fermented part is burned by the body (extra breath CO2, extra O2), the rest is feces
            ff = fib_kg / p.crew
            self.fiber_feces_kg_cmd = ff * (1 - p.fiber_fermented)
            extra_co2 = ff * p.fiber_fermented * 0.444 * 44 / 12            # kg CO2/CM-d (fibre ~C6H10O5)
            self.o2_h = self._o2_h0 * (1 + extra_co2 * 32 / 44 / p.crew_o2_kg_cmd)
            self.co2_h = self._co2_h0 * (1 + extra_co2 / p.crew_co2_kg_cmd)
            self.lcum["fiber_eaten_kg"] += fib_kg
            # algae surplus -> AD (as the 10-crew sim)
            buffer_kg = p.food_buffer_days * p.crew * want_g / 1000
            if p.algae_surplus_to_ad and self.food > buffer_kg:
                extra = self.food - buffer_kg
                self.food = buffer_kg
                self.ad_feed_queue += self.algae_stream(extra, 0.0)
                self.cum["food_to_ad"] += extra
            # crop food beyond the store buffer -> digesters as food waste
            for name in self.foodst:
                c = CROPS[name]
                if name in p.diet:
                    daily = want_crop * p.diet[name] / diet_tot / c["kcal"] / 1000
                else:
                    daily = p.crew * p.veg_g_fresh.get(name, 0.0) * (1 - c["edible_water"]) / 1000
                if self.foodst[name] > daily * p.crop_food_buffer_d:
                    x = self.foodst[name] - daily * p.crop_food_buffer_d
                    self.foodst[name] -= x
                    self.res_store += self.foodwaste_stream(name, x)
                    self.lcum["food_to_ad"] += x
            yield self.env.timeout(24)

    # ---- hydroponic nutrient solution ------------------------------------------------------------------
    def hydro_n(self):
        v = self.hydro.c
        return v[TAN] + v[NO3] + v[UREA]

    def feed_hydro(self):
        """Top the nutrient solution up to its N setpoint with recombined liquor (like the algae make-up)."""
        p = self.p
        target = p.hydro_n_set_g_L * self.hydro.cap / 1000
        n_now = self.hydro_n()
        if n_now >= target:
            return
        rec_n = (self.rec.c[TAN] + self.rec.c[UREA] + self.rec.c[NO3]) / max(self.rec.vol, 1e-9)
        if rec_n <= 1e-9:
            return
        avail = max(0.0, self.rec.vol - p.rec_low * self.rec.cap)
        fv = min((target - n_now) / rec_n, avail)
        if fv <= 0:
            return
        f = self.rec.take(fv)
        # organics oxidised by root-zone microbes (O2 from the cabin, CO2 back to the store)
        o2_org = (f[VFA] * 2.857 + (f[VSD] + f[VSDA]) * 1.42 + f[VSDC] * 1.185 + f[VSDP] * 1.67)
        self.o2 -= o2_org
        self.co2 += o2_org * 44 / 32
        f[W] += 0.5625 * o2_org; self.cum["rxn_water"] += 0.5625 * o2_org
        for k in (VFA,) + VSD_POOLS + CH4P_POOLS:
            f[k] = 0
        n_min = f[ORGN]; f[ORGN] = 0; f[TAN] += n_min
        # solids caught on the root-zone filter go back to the digesters
        sol = np.zeros(NC)
        for k in (VSI, ASH, CHAR):
            sol[k] = f[k]; f[k] = 0
        self.ad_feed_queue += sol
        self.hydro.add(f)
        self.lcum["hydro_feed_L"] += fv

    # ---- one hour ---------------------------------------------------------------------------------
    def step(self):
        p = self.p
        now = self.env.now
        h = int(now)
        sun = float(self.sun[h]) if h < len(self.sun) else 1.0
        cop = p.gh_cool_cop
        crit = (self.prev_nonled_kw + self.layout["totals"]["aux_kw"]
                + self.gh_led_kw * p.gh_aux_frac + p.habitat_kw_per_person * p.crew)
        crop_kw = self.gh_led_kw * (1 + 1 / cop)
        alg_kw = self.led_nom * (1 + 1 / cop)
        prio = ("crops", "algae") if p.light_priority == "crops" else ("algae", "crops")
        d = self.power.dispatch(sun, crit, crop_kw, alg_kw, extra_kw=self.fc_kw, priority=prio)
        f_crop, f_alg = d["f_crop"], d["f_alg"]
        self.fc_kw = 0.0
        self._water_makeup()

        # 1. greenhouse ---------------------------------------------------------------------------
        self.feed_hydro()
        big = 1e12
        co2_burnable = 0.0
        if p.ch4_burn == "as_needed" and self.ch4_store > 0:
            co2_burnable = min(self.ch4_store, self._o2_burnable() / O2_KG_PER_M3_CH4) * CO2_KG_PER_M3_CH4
        co2_av = max(self.co2, 0.0) + co2_burnable + (big if p.co2_makeup else 0.0)
        n_av = self.hydro_n() + (big if p.n_makeup else 0.0)
        g = self.gh.hour(f_crop, co2_av, n_av)
        # CO2: store, then burn methane, then import
        co2_use = g["co2_up"]
        self.co2 -= co2_use
        if self.co2 < 0 and p.ch4_burn == "as_needed" and self.ch4_store > 0:
            m3 = min(self.ch4_store, -self.co2 / CO2_KG_PER_M3_CH4, self._o2_burnable() / O2_KG_PER_M3_CH4)
            self._burn_ch4(m3)
        self.o2 += g["o2_out"]
        self._co2_hold()
        self.lcum["crop_o2"] += g["o2_out"]; self.lcum["crop_co2"] += co2_use
        # N from the nutrient solution (nitrate first), import if short
        nu = g["n_up"]
        hv = self.hydro.c
        for k in (NO3, TAN, UREA):
            t = min(nu, hv[k]); hv[k] -= t; nu -= t
        if nu > 1e-12:
            self.lcum["n_import"] += nu
        self.lcum["crop_n"] += g["n_up"]
        hv[NO3] += g.get("n_release", 0.0); self.lcum["n_released"] += g.get("n_release", 0.0)
        # water: transpiration recovered by the dehumidifiers; tissue water from the solution
        tr, tw = g["h2o_transp"], g["h2o_tissue"]
        self.hydro.c[W] -= tr + tw
        rec_w = tr * p.condensate_recovery
        self.water += rec_w
        self.lcum["transp"] += tr; self.lcum["transp_lost"] += tr - rec_w; self.lcum["tissue_water"] += tw
        top = self.hydro.cap - self.hydro.vol
        if top > 0:
            if self.water < top:
                self._water_makeup(extra=top - self.water)
            give = min(top, max(0.0, self.water))
            self.hydro.c[W] += give; self.water -= give
        # salt blowdown of the nutrient solution
        tds = self.hydro.c[SALT] * 1000 / max(self.hydro.vol, 1e-9)
        if tds > p.hydro_tds_max:
            vb = self.hydro.vol * (tds - p.hydro_tds_max) / tds
            br = self.hydro.take(vb)
            self.water += br[W] * p.brine_recovery
            self.cum["brine_water_lost"] += br[W] * (1 - p.brine_recovery)
            self.lcum["hydro_salt"] += br[SALT]
            nb = br[UREA] + br[TAN] + br[NO3]
            self.cum["n_lost"] += nb; self.lcum["hydro_blowdown_N"] += nb
        # harvests
        for hv_ in g["harvest"]:
            c = CROPS[hv_["crop"]]
            ed, ined = hv_["edible_kg"], hv_["inedible_kg"]
            waste = ed * c["waste"]
            self.foodst[hv_["crop"]] += ed - waste
            self.lcum["edible_by_crop"][hv_["crop"]] += ed - waste
            self.lcum["crop_kcal_harvest"] += (ed - waste) * 1000 * c["kcal"]
            self.lcum["harvest_edible"] += ed; self.lcum["harvest_inedible"] += ined
            self.lcum["food_water_out"] += (ed - waste) * c["edible_water"] / (1 - c["edible_water"])
            if waste > 0:
                self.res_store += self.foodwaste_stream(hv_["crop"], waste)
                self.lcum["food_waste"] += waste
            to_ad = ined * p.residue_to_ad
            if to_ad > 0:
                self.res_store += self.residue_stream(hv_["crop"], to_ad)
                self.lcum["residue_ad"] += to_ad
            rest = ined - to_ad
            if rest > 0:                                         # dried (water back) and charred
                ww = rest * 9.0
                self.water += ww * p.cake_dryer_recovery
                self.cum["cake_water_lost"] += ww * (1 - p.cake_dryer_recovery)
                ch = rest * p.residue_char_yield
                self.char += ch
                self.cum["char_waste"] += ch
                self.cum["pyro_volatiles"] += rest - ch
                self.cum["n_lost"] += rest * c["res_n"]
                self.lcum["residue_char"] += rest
        # residue store -> digester feed, spread over residue_hold_d
        fr = 1 - math.exp(-1 / (p.residue_hold_d * 24))
        rel = self.res_store * fr
        self.res_store -= rel
        self.ad_feed_queue += rel

        # 2. waste loop + algae (the 10-crew model), algae LEDs at the dispatched level ---------------
        self.p.led_kw = self.led_nom * f_alg
        d0, s0 = self.cum["o2_deficit"], self.cum[self._o2_vent_key]
        try:
            super().step()
        finally:
            self.p.led_kw = self.led_nom
        if not self._base_o2_store:          # move the hour's algae/crew O2 balance into the module store
            bal = (self.cum[self._o2_vent_key] - s0) - (self.cum["o2_deficit"] - d0)
            self.cum["o2_deficit"], self.cum[self._o2_vent_key] = d0, s0
            self.o2 += bal
        last = self.log[-1]
        kw_total, kw_led = last[_KW], last[_KWLED]
        self.prev_nonled_kw = kw_total - kw_led

        # 3. carbon loop after the hour ----------------------------------------------------------------
        ch4_new = self.cum["ch4_m3"] - self._last_ch4
        self._last_ch4 = self.cum["ch4_m3"]
        self.ch4_store += ch4_new
        if p.ch4_burn == "all" and self.ch4_store > 0:
            self._burn_ch4(min(self.ch4_store, self._o2_burnable() / O2_KG_PER_M3_CH4))
        pyro_new = self.cum["pyro_volatiles"] - self._last_pyro
        self._last_pyro = self.cum["pyro_volatiles"]
        if p.pyro_gas_burn and pyro_new > 0:
            self.co2 += pyro_new * PYRO_CO2
            self.o2 -= pyro_new * PYRO_O2
            self.lcum["o2_for_burn"] += pyro_new * PYRO_O2
            self.water += pyro_new * PYRO_H2O
            self.lcum["pyro_burn_kg"] += pyro_new
        if p.char_burn_surplus and int(now) % 24 == 23:
            self._burn_char()
        if self.o2 < 0:
            self.cum["o2_deficit"] += -self.o2
            self.o2 = 0.0
        if self.o2 > p.o2_store_max_kg:
            self.cum[self._o2_vent_key] += self.o2 - p.o2_store_max_kg
            self.o2 = p.o2_store_max_kg

        # 4. energy log -------------------------------------------------------------------------------
        L = self.lcum
        L["gen_kwh"] += d["gen_kw"]; L["solar_kwh"] += d["solar_kw"]; L["nuc_kwh"] += self.power.nuclear_kw
        L["spill_kwh"] += d["spill_kw"]; L["unmet_kwh"] += d["unmet_kw"]
        L["crop_led_kwh"] += self.gh_led_kw * f_crop; L["alg_led_kwh"] += self.led_nom * f_alg
        if f_crop < 0.999:
            L["dim_h"] += 1
        self.llog.append((now / 24.0, sun, d["gen_kw"], d["solar_kw"], d["from_bat_kw"], d["charge_kw"],
                          d["spill_kw"], d["unmet_kw"], d["soc_frac"], f_crop, f_alg, crit,
                          g["co2_up"], g["o2_out"], g["h2o_transp"], g["n_up"], self.co2, self.o2,
                          self.ch4_store, L["co2_import"], L["n_import"], L["ch4_burned"],
                          sum(self.foodst.values()), self.gh.standing_dry_kg(), self.hydro_n() * 1000 / max(self.hydro.vol, 1e-9),
                          L["food_import_kcal"], L["crop_kcal_eaten"], L["harvest_edible"], L["harvest_inedible"],
                          self.cum[self._o2_vent_key], self.cum["o2_deficit"], self.water,
                          L["ch4p_residue_fast"], L["ch4p_residue_slow"], L["ch4p_foodwaste"], L["ch4p_feces_only"],
                          L["ch4p_cellulose_cons"], self.cum["ch4p_in_char"], L["water_makeup"], L["char_burned"],
                          L["food_water_out"], L["fc_kwh"]))

    def _o2_burnable(self):
        return max(0.0, self.o2 - self.p.burn_o2_reserve * self.p.o2_store_max_kg)

    def _water_makeup(self, extra=0.0):
        """Keep the internal water store at least water_hold_frac full from the habitat water system."""
        need = max(0.0, self.p.water_hold_frac * self.p.water_reserve_L - self.water) + extra
        if need > 0:
            self.water += need
            self.lcum["water_makeup"] += need

    def _co2_hold(self):
        """Refill the CO2 store to co2_hold_frac: burn stored methane (as_needed), then import."""
        p = self.p
        target = p.co2_hold_frac * p.co2_store_max_kg
        if self.co2 < target and p.ch4_burn == "as_needed" and self.ch4_store > 0:
            m3 = min(self.ch4_store, (target - self.co2) / CO2_KG_PER_M3_CH4,
                     self._o2_burnable() / O2_KG_PER_M3_CH4)
            self._burn_ch4(m3)
        if self.co2 < target and p.co2_makeup:
            self.lcum["co2_import"] += target - self.co2
            self.co2 = target
        self.co2 = max(self.co2, 0.0)

    def _burn_char(self):
        """Burn biochar beyond what the digesters need back to CO2."""
        p = self.p
        dose_kg_d = p.char_dose_g_L / 1000 * self.cum["flow_ad1"] / max(self.env.now / 24, 1.0)
        keep = max(50.0, dose_kg_d * p.char_keep_d)
        if self.char > keep and self._o2_burnable() > 0:
            x = min(self.char - keep, self._o2_burnable() / (p.char_c_frac * 32 / 12))
            self.char -= x
            self.co2 += x * p.char_c_frac * 44 / 12
            self.o2 -= x * p.char_c_frac * 32 / 12
            self.lcum["o2_for_burn"] += x * p.char_c_frac * 32 / 12
            self.lcum["char_burned"] += x

    def _burn_ch4(self, m3):
        if m3 <= 0:
            return
        self.ch4_store -= m3
        self.co2 += m3 * CO2_KG_PER_M3_CH4
        self.o2 -= m3 * O2_KG_PER_M3_CH4
        self.lcum["o2_for_burn"] += m3 * O2_KG_PER_M3_CH4
        self.water += m3 * H2O_KG_PER_M3_CH4
        kwh = m3 * CH4_MJ_PER_M3 / 3.6 * self.p.fc_eff
        self.fc_kw += kwh                                     # delivered next hour
        self.lcum["ch4_burned"] += m3
        self.lcum["fc_kwh"] += kwh


LLOG_COLS = ["day", "sun", "gen_kW", "solar_kW", "bat_out_kW", "bat_in_kW", "spill_kW", "unmet_kW", "soc",
             "f_crop", "f_alg", "crit_kW", "crop_co2_kg_h", "crop_o2_kg_h", "transp_L_h", "crop_n_kg_h",
             "co2_store", "o2_store", "ch4_store_m3", "cum_co2_import", "cum_n_import", "cum_ch4_burned",
             "crop_food_kg", "standing_crop_kg", "hydro_N_g_L", "cum_food_import_kcal", "cum_crop_kcal_eaten",
             "cum_harvest_edible", "cum_harvest_inedible", "cum_o2_vented", "cum_o2_deficit", "water_store",
             "cum_ch4p_res_fast", "cum_ch4p_res_slow", "cum_ch4p_foodwaste", "cum_ch4p_feces",
             "cum_ch4p_cell_cons", "cum_ch4p_char", "cum_water_makeup", "cum_char_burned",
             "cum_food_water_out", "cum_fc_kwh"]


def n_inventory_lunar(s: LunarSystem) -> float:
    inv = ws.n_inventory(s)
    inv += n_total(s.hydro.c) + n_total(s.res_store) + s.gh.standing_n()
    inv += sum(kg * CROPS[k]["protein"] / 6.25 for k, kg in s.foodst.items())
    return inv


def n_audit_lunar(s: LunarSystem, n0: float) -> dict:
    c, L = s.cum, s.lcum
    lhs = n0 + c["n_excreted"] + L["n_import"]
    rhs = n_inventory_lunar(s) + c["n_eaten"] + c["fert_N"] + c["n_lost"] + c["n_overflow"]
    return dict(n_error_frac=(lhs - rhs) / max(lhs, 1e-9), n_import_total=L["n_import"])


def run_module(p: LunarParams | None = None, return_system=False):
    p = base_from_reference() if p is None else p
    q, areas, plant = design_module(p)
    sun = sunlight_series(q.days * 24 + 24, q.site_lit_frac, q.site_summer_days, q.site_max_night_h,
                          q.season_start, seed=q.seed)
    env = simpy.Environment()
    s = LunarSystem(env, q, areas, plant, sun)
    n0 = n_inventory_lunar(s)
    for i in range(q.crew):
        env.process(s.crew_member(i))
    env.process(s.meals())
    env.process(s.plant())
    env.run(until=q.days * 24)
    df = pd.DataFrame(s.log, columns=ws.LOG_COLS)
    lf = pd.DataFrame(s.llog, columns=LLOG_COLS)
    res = ws.summarize(q, s, df)
    res.update(ws.n_audit(s, n0))           # base audit (ignores crops); the lunar audit replaces the error
    res.update(summarize_module(q, s, df, lf, areas))
    res.update(n_audit_lunar(s, n0))
    return (df, lf, res, s) if return_system else (df, lf, res)


def summarize_module(p: LunarParams, s: LunarSystem, df, lf, areas) -> dict:
    n = p.steady_days * 24
    w, lw = df.iloc[-n:], lf.iloc[-n:]
    a, b = lf.iloc[-n - 1], lf.iloc[-1]
    D = p.steady_days
    per = lambda col: (b[col] - a[col]) / D
    crew = p.crew
    kcal_need = (per("cum_food_import_kcal") + per("cum_crop_kcal_eaten"))
    # methane by source: pool releases shared out by the potential each source put in over the run
    rel = {k: (df.iloc[-1][f"cum_ch4p_{k}"] - df.iloc[-n - 1][f"cum_ch4p_{k}"]) for k in ("feces", "algae", "cellulose", "pha")}
    tot = sum(rel.values())
    ch4 = w["ch4_m3_h"].sum() / D
    share = {k: v / tot for k, v in rel.items()} if tot > 0 else {k: 0 for k in rel}
    # feces pool = feces + fast residue + food waste + biochar bonus; cellulose pool = paper/wipes + residue fibre
    L = s.lcum
    fp = {"feces": L["ch4p_feces_only"], "residue": L["ch4p_residue_fast"], "food_waste": L["ch4p_foodwaste"],
          "biochar": s.cum["ch4p_in_char"]}
    cp = {"paper": L["ch4p_cellulose_cons"], "residue": L["ch4p_residue_slow"]}
    ft, ct = sum(fp.values()) or 1.0, sum(cp.values()) or 1.0
    src = {
        "feces": share["feces"] * fp["feces"] / ft,
        "crop_residue": share["feces"] * fp["residue"] / ft + share["cellulose"] * cp["residue"] / ct,
        "food_waste": share["feces"] * fp["food_waste"] / ft,
        "biochar_bonus": share["feces"] * fp["biochar"] / ft,
        "paper_wipes": share["cellulose"] * cp["paper"] / ct,
        "pha": share["pha"], "algae": share["algae"],
    }
    ch4_src = {f"ch4_{k}_m3_d": ch4 * v for k, v in src.items()}
    burned = per("cum_ch4_burned")
    stored_growth = (b["ch4_store_m3"] - a["ch4_store_m3"]) / D
    gen = lw["gen_kW"].mean()
    out = dict(
        module_crew=crew, n_modules=p.n_modules,
        gh_area_m2=sum(areas.values()), gh_area_m2_per_person=sum(areas.values()) / crew,
        **{f"area_{k}_m2": v for k, v in areas.items()},
        gh_led_kw=s.gh_led_kw, algae_led_kw=s.led_nom,
        crop_edible_kg_d=per("cum_harvest_edible"), crop_inedible_kg_d=per("cum_harvest_inedible"),
        crop_kcal_per_person_d=kcal_need and per("cum_crop_kcal_eaten") / crew,
        food_self_sufficiency=per("cum_crop_kcal_eaten") / kcal_need if kcal_need > 0 else 0.0,
        shipped_food_kg_d=per("cum_food_import_kcal") / 4000.0,        # ~4 kcal/g packaged food
        crop_o2_kg_d=lw["crop_o2_kg_h"].sum() / D, crop_co2_kg_d=lw["crop_co2_kg_h"].sum() / D,
        transpiration_L_d=lw["transp_L_h"].sum() / D,
        crop_n_uptake_kg_d=lw["crop_n_kg_h"].sum() / D,
        o2_surplus_kg_d=per("cum_o2_vented"), o2_shortfall_kg_d=per("cum_o2_deficit"),
        co2_import_kg_d=per("cum_co2_import"), n_import_kg_d=per("cum_n_import"),
        ch4_made_m3_d=ch4, ch4_burned_m3_d=burned, ch4_fuel_m3_d=ch4 - burned,
        ch4_fuel_kg_d=(ch4 - burned) * CH4_KG_PER_M3, ch4_store_growth_m3_d=stored_growth,
        **ch4_src,
        gen_kw=gen, nuclear_kw=s.power.nuclear_kw, solar_kw=s.power.solar_kw, battery_kwh=s.power.battery_kwh,
        solar_used_kw=(lw["solar_kW"].mean() - lw["spill_kW"].mean()), spill_kw=lw["spill_kW"].mean(),
        unmet_kw=lw["unmet_kW"].mean(), crop_light_delivered=lw["f_crop"].mean(),
        algae_light_delivered=lw["f_alg"].mean(),
        crop_dim_hours_frac=(lw["f_crop"] < 0.999).mean(),
        sunlit_frac=lw["sun"].mean(),
        hydro_N_g_L=lw["hydro_N_g_L"].mean(),
        water_makeup_L_d=per("cum_water_makeup"), food_water_to_crew_L_d=per("cum_food_water_out"),
        char_burned_kg_d=per("cum_char_burned"), fuel_cell_kw=per("cum_fc_kwh") / 24,
        crop_food_store_kg=float(b["crop_food_kg"]),
    )
    out.update({f"design_{k}": float(getattr(p, k)) for k in (
        "urine_vol", "nit_vol", "ad1_vol", "ad2_vol", "rec_vol", "feed_buffer_L", "water_reserve_L", "pbr_vol_L",
        "led_kw", "co2_store_max_kg", "o2_store_max_kg")})
    out["design_hydro_L"] = float(s.hydro.cap)
    out.update({f"edible_{k}_kg_total": float(v) for k, v in s.lcum["edible_by_crop"].items()})
    # masses for the module (power plant, greenhouse, radiators); waste loop ESM comes from ws.summarize
    heat_kw = gen                                             # all power ends up as heat to reject
    out.update(
        mass_power_plant_kg=(s.power.nuclear_kw * p.nuc_kg_per_kw + s.power.solar_kw * p.solar_kg_per_kw
                             + s.power.battery_kwh * p.bat_kg_per_kwh),
        mass_nuclear_kg=s.power.nuclear_kw * p.nuc_kg_per_kw,
        mass_solar_kg=s.power.solar_kw * p.solar_kg_per_kw,
        mass_battery_kg=s.power.battery_kwh * p.bat_kg_per_kwh,
        mass_greenhouse_kg=s.layout["totals"]["launch_kg"],
        mass_greenhouse_local_kg=s.layout["totals"]["local_kg"],
        mass_gh_volume_kg=s.layout["totals"]["volume_m3"] * p.veq_kg_per_m3,
        gh_canopy_m2=s.layout["totals"]["canopy_m2"],
        gh_floor_m2=s.layout["totals"]["floor_m2"],
        gh_volume_m3=s.layout["totals"]["volume_m3"],
        gh_tiers_effective=s.layout["totals"]["tiers_effective"],
        gh_solution_L=s.layout["totals"]["water_L"],
        gh_aux_kw=s.layout["totals"]["aux_kw"],
        gh_regolith_share=p.regolith_share,
        mass_radiators_kg=heat_kw * p.radiator_kg_per_kw,
        heat_reject_kw=heat_kw,
    )
    return out


if __name__ == "__main__":
    import time
    t0 = time.time()
    df, lf, r = run_module()
    print(f"ran in {time.time() - t0:.0f} s")
    for k, v in r.items():
        if isinstance(v, (float, int, np.floating)):
            print(f"{k:32s} {v:,.4g}")
