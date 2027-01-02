"""benchmarks.py - the model's numbers compared with published measurements (validation).

Each benchmark takes a finished run (results dict, the System object, the Params and the digester
feed tally) and returns a value, a status (PASS / WARN / FAIL) and the published range it was
judged against. tests/test_7_validation.py turns these into pass/fail tests; validate.py prints
them as a scorecard and writes VALIDATION_REPORT.md.

Add a benchmark by appending to BENCHMARKS. Keep each tied to a source someone can look up.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

import waste_sim as ws


@dataclass
class Benchmark:
    key: str
    name: str
    unit: str
    compute: Callable          # (res, s, p, feed) -> float
    passes: Callable           # value -> bool
    warns: Callable            # value -> bool (checked only if not passing)
    published: str             # the published range, in words
    source: str                # citation + link
    meaning: str               # what a failure would mean for the design


def status(b: Benchmark, v: float) -> str:
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "FAIL"
    return "PASS" if b.passes(v) else ("WARN" if b.warns(v) else "FAIL")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def cornet_max_g_L_d(a_light_m, pfd, photoperiod_h=24.0, fd=0.0, nitrogen="NH4"):
    """Cornet (2020) eq. 22: highest productivity an Arthrospira culture can reach in a light-limited,
    well-mixed reactor (validated to +/-15 % on 31 runs). g dry biomass per L per day."""
    rho_m, alpha, K = 0.80, 0.9, 90.0
    phi = 2.4e-9 if nitrogen == "NH4" else 1.85e-9
    rx = (1 - fd) * rho_m * phi * 2 * alpha / (1 + alpha) * a_light_m * K * math.log(1 + pfd / K)
    return rx * 3600 * photoperiod_h


def design_light(p):
    g = ws.pbr_geometry(p)
    ppf = p.led_kw * 1000 * p.led_ppe * p.delivery()
    return g["area"] / (p.pbr_vol_L / 1000), min(ppf / max(g["area"], 1e-9), p.i_max)


def best_measured_g_L_d(p, a_light_m, pfd):
    """Highest productivity measured for this kind of alga at this lit area per volume and light:
    Spirulina - Cornet 2020 eq. 22; Chlorella - the best lab record curve (C. sorokiniana, 1.0 g/mol at
    2,100 umol/m2/s, Cuaresma 2009), i.e. 1.8 g/mol at low light saturating with K = 1,080."""
    if p.species == "Spirulina":
        return cornet_max_g_L_d(a_light_m, pfd, p.photoperiod_h, nitrogen="NH4")
    y0, K = 1.8, 1080.0
    return y0 * K * math.log(1 + pfd / K) * 1e-6 * 3600 * p.photoperiod_h * a_light_m / 1000   # g/L/d


def pbr_vs_cornet(res, s, p, feed):
    a, pfd = design_light(p)
    model = res["biomass_kg_d"] / p.pbr_vol_L * 1000                         # g/L/d
    return model / best_measured_g_L_d(p, a, pfd)


def pbr_vs_hardware(res, s, p, feed):
    return res["biomass_kg_d"] / p.pbr_vol_L * 1000 / 1.29


def quantum_requirement(res, s, p, feed):
    sp = p.sp()
    o2_mol_per_g = sp["co2_per_g"] / 44 * p.pq_nh4
    return 1.0 / (p.light_curve()[0] * o2_mol_per_g)                          # photons absorbed per O2


def algae_yield(res, s, p, feed):
    alg_vs = feed[ws.VSDA] / max(p.algae_vs_degradable, 1e-9)
    tot = sum(s.cum_ch4p.values())
    if alg_vs <= 0 or tot <= 0:
        return float("nan")
    return s.cum["ch4_m3"] * s.cum_ch4p["algae"] / tot / alg_vs              # m3 CH4 / kg VS fed


def overall_yield(res, s, p, feed):
    vs = feed[ws.VSD] + feed[ws.VSDA] + feed[ws.VSDC] + feed[ws.VSDP] + feed[ws.VSI]
    return s.cum["ch4_m3"] / vs if vs > 0 else float("nan")


def methane_vs_potential(res, s, p, feed):
    pot = sum(feed[i] for i in ws.CH4P_POOLS)
    return s.cum["ch4_m3"] / pot if pot > 0 else float("nan")


SPIRULINA_AD = ("Spirulina in continuous digesters: 0.21-0.26 L CH4/g VS (OLR study, "
                "https://pmc.ncbi.nlm.nih.gov/articles/PMC4683858); 0.30 L/g VS at 25 d HRT and 0.39 L/g VS "
                "in a 29-day batch (SIM 2011 meeting paper, https://sim.confex.com/sim/33rd/webprogram/Paper17602.html)")

BENCHMARKS = [
    Benchmark(
        "pbr_vs_cornet", "Algae reactor productivity vs the best ever measured", "x best",
        pbr_vs_cornet,
        passes=lambda v: v <= 1.0, warns=lambda v: v <= 1.15,
        published="Spirulina: no reactor beat Cornet's limit by >15 %. Chlorella: best lab record "
                  "1.0 g/mol at 2,100 umol/m2/s (0.5 g/L/h in a 14 mm panel). Judged at the design's "
                  "lit area per volume and light",
        source="Cornet 2020, arXiv:2011.05320, https://arxiv.org/abs/2011.05320; Cuaresma et al. 2009 "
               "(C. sorokiniana SLP panel), https://ariasmontano.uhu.es/bitstreams/b4e5120c-ed93-4f90-af49-905cb1dd51b7/download",
        meaning="above 1 the model beats the best reactor ever measured; the real reactor would need to be "
                "bigger by at least this factor"),
    Benchmark(
        "pbr_vs_hardware", "Algae reactor productivity vs long-term life-support hardware", "x 1.29 g/L/d",
        pbr_vs_hardware,
        passes=lambda v: v <= 1.3, warns=lambda v: v <= 2.6,
        published="1.29 g/L/d max over 188 days, Chlorella vulgaris in the ISS-candidate membrane "
                  "raceway reactor (up to 12.2 g/L)",
        source="Helisch et al. 2020, Life Sci. Space Res. 24:91-107, doi:10.1016/j.lssr.2019.08.001",
        meaning="above 1.3x the design leans on doing better than any long-running space-type reactor; "
                "fine as a goal, but it is not yet demonstrated"),
    Benchmark(
        "quantum_requirement", "Photons absorbed per O2 released", "photons/O2",
        quantum_requirement,
        passes=lambda v: 9.7 <= v <= 45, warns=lambda v: 8 <= v < 9.7,
        published="8 theoretical minimum; 9.7 best measured (Chlorella); 21 in a lab PBR; 39 outdoors",
        source="Ley & Mauzerall 1982 via BioNumbers 106363 https://bionumbers.hms.harvard.edu/bionumber.aspx?id=106363; "
               "Wageningen thesis 'Modeling of microalgal metabolism' https://agris.fao.org/search/en/records/669f66af00eb85b7d72ca263",
        meaning="below 8 would break physics; this checks the yield on light at low light only"),
    Benchmark(
        "algae_ch4_yield", "Methane from recycled algae (as run)", "m³/kg VS",
        algae_yield,
        passes=lambda v: 0.20 <= v <= 0.30, warns=lambda v: 0.15 <= v <= 0.40,
        published="0.21-0.30 continuous; up to 0.39 in long batch tests",
        source=SPIRULINA_AD,
        meaning="above 0.30 the digesters get more from algae than continuous digesters have shown"),
    Benchmark(
        "overall_ch4_yield", "Methane per kg of solids fed to the digesters", "m³/kg VS",
        overall_yield,
        passes=lambda v: 0.20 <= v <= 0.40, warns=lambda v: 0.15 <= v <= 0.47,
        published="0.21-0.30 (Spirulina, continuous); 0.47 for a full-scale feces plant; "
                  "cellulose theoretical 0.415",
        source=SPIRULINA_AD + "; Zhang et al. 2017 https://ijabe.org/index.php/ijabe/article/view/2703",
        meaning="a value near the top of the range leans on optimistic B0 or biochar assumptions"),
    Benchmark(
        "ch4_over_b0", "Methane made / methane potential fed (B0 x VS)", "ratio",
        methane_vs_potential,
        passes=lambda v: v <= 1.0, warns=lambda v: v <= 1.15,
        published="B0 is the ultimate yield measured without biochar; above 1 means biochar is assumed "
                  "to add methane beyond it",
        source="model definition (params.py: B0 = ultimate m3 CH4 per kg VS)",
        meaning="the extra comes from the biochar 'opens inert solids' assumption"),
    Benchmark(
        "ad2_free_tan", "Ammonium in the methane stage", "g N/L",
        lambda res, s, p, feed: res["ad2_free_tan_g_L"],
        passes=lambda v: v < 1.5, warns=lambda v: v < 3.0,
        published="no harm below 1 g/L; inhibition from 1.5-3 g/L; inhibited at any pH above 3 g/L",
        source="review in Int. J. Environ. Sci. Technol. 2024, https://link.springer.com/article/10.1007/s13762-024-06029-1; "
               "Jiang et al. 2019 https://dspace.lib.cranfield.ac.uk/handle/1826/14385",
        meaning="above 1.5 g/L real digesters lose methane and can fail"),
    Benchmark(
        "feces_b0", "Feces methane potential used (B0)", "m³/kg VS",
        lambda res, s, p, feed: p.b0_feces,
        passes=lambda v: 0.25 <= v <= 0.47, warns=lambda v: 0.15 <= v <= 0.55,
        published="0.47 m3 CH4/kg VS measured in a full-scale human-feces biogas plant",
        source="Zhang et al. 2017, Int J Agric & Biol Eng 10(2) https://ijabe.org/index.php/ijabe/article/view/2703",
        meaning="an input; check it against a BMP test on the crew diet"),
    Benchmark(
        "biogas_ch4_frac", "Methane share of biogas", "fraction",
        lambda res, s, p, feed: p.ch4_frac_biogas,
        passes=lambda v: 0.60 <= v <= 0.70, warns=lambda v: 0.55 <= v <= 0.75,
        published="62-69 % for Spirulina digestion",
        source="Spirulina OLR study, https://pmc.ncbi.nlm.nih.gov/articles/PMC4683858",
        meaning="sets how much CO2 comes back with the biogas"),
]


def evaluate(res, s, p, feed) -> list[dict]:
    rows = []
    for b in BENCHMARKS:
        try:
            v = float(b.compute(res, s, p, feed))
        except Exception as e:      # a broken benchmark must show, not vanish
            v = float("nan")
            b = Benchmark(**{**b.__dict__, "meaning": f"could not compute: {e}"})
        rows.append(dict(key=b.key, name=b.name, value=v, unit=b.unit, status=status(b, v),
                         published=b.published, source=b.source, meaning=b.meaning))
    return rows
