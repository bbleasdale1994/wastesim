# What the simulation assumes, and how well each assumption is supported

## How criticality was decided

Not by judgement. Every numeric parameter was nudged by 10 % and the model re-run, 264
runs in all, measuring the effect on the eight outputs a design is actually judged by:
launch mass, oxygen coverage, methane, biomass, water balance, supplement mass, algae
eaten and crop food.

Raw effect sizes are misleading on their own, because some outputs are far noisier than
others. `water_out_L_d` varies 6.3 % on the random seed alone, so a 4 % response in it
means nothing. Each effect is therefore divided by that output's measured seed-to-seed
noise, giving an influence in **multiples of noise**. A parameter that moves its output by
less than one noise width cannot be distinguished from chance.

The result is blunt:

| | Count |
|---|---|
| Parameters swept | 264 |
| Moved nothing at all | 65 |
| Moved less than their output's noise floor | 57 |
| Genuinely influential | ~140, of which ~30 strongly |

So nearly half the model's parameters cannot be shown to matter at all at this design
point. That is not a criticism: most are there to let the design move. But it means
arguing about most of them is wasted effort, and the thirty that do matter deserve all the
attention.

The noise floor was measured over 240-day runs and the sweep used 90-day runs, so the
ratios are indicative rather than exact. Ranking is robust; the precise multiples are not.

## The finding that reframes the list

**The most influential parameter in the entire model has no physical basis at all.**

`rec_export_frac` moves launch mass by 48 % for a 10 % change — 174 times its noise floor,
more than twice the next parameter. It is the level above which recombined liquor is drawn
off as fertiliser. That is an operating decision, not a property of nature. Nobody can
cite a paper for it.

This splits the list in two, and the split matters more than the ranking:

- **Design choices.** You set them. Sensitivity tells you where optimisation pays, and a
  high rank is an opportunity rather than a risk.
- **Physical and biological constants.** Nature sets them. Sensitivity tells you which
  ones need a defensible source, and a high rank with weak evidence is a genuine risk.

Of the top ten by influence, **seven are design choices**. The model's biggest levers are
mostly things you control, which is encouraging — but it also means the headline ESM
number is far more sensitive to an operating decision than to any measured constant.

## Tier 1: influential, and the evidence matters

These are physical or biological quantities. A weak source here is a real exposure.

| Parameter | Value | Influence | Drives | Evidence |
|---|---|---|---|---|
| `crew_o2_kg_cmd` | 0.82 kg/person-day | 44× | O₂ coverage | **A** — NASA BVAD, with exercise |
| `pq_nh4` | 1.05 | 40× | O₂ coverage | **B** — standard photosynthetic quotient |
| `b0_algae` | 0.35 m³/kg VS | 26× | methane | **B** — comment cites a 0.30–0.35 range, no paper |
| `algae_s_frac` | 0.005 | 25× | supplement | **D** — undocumented |
| `algae_vs_of_ts` | 0.92 | 15× | methane | **D** — undocumented |
| `led_ppe` | 3.0 µmol/J | 15× | O₂ coverage | **B** — reasoned from a 3.4 limit less 10 % |
| `b0_pha` | 0.30 m³/kg VS | 12× | methane | **B** — reasoned from PHB/PHBV theory |
| `algae_mg_frac` | 3.5×10⁻³ | 11× | supplement | **C** — my estimate, carries 1.9 kg launch mass |
| `b0_cellulose` | 0.35 m³/kg VS | 10× | methane | **B** — theoretical 0.415, tissue 0.33–0.38 |
| `algae_vs_degradable` | 0.80 | 10× | methane | **D** — undocumented |
| `pq_no3` | 1.30 | 9.5× | O₂ coverage | **B** — standard photosynthetic quotient |
| `internal_delivery` | 0.95 | 8.6× | O₂ coverage | **D** — undocumented |
| `algae_na_cap_g` | 2.0 g/person-day | 50× | algae eaten | **B** — UN Protein Advisory Group nucleic acid limit |

**The four D-grade entries are the real finding.** `algae_s_frac`, `algae_vs_of_ts`,
`algae_vs_degradable` and `internal_delivery` are all in the top twelve by influence and
none has any recorded source. Three of them concern algal composition, which is the least
defensible part of the model and the part everything else depends on.

`algae_mg_frac` sits eleventh. It is mine, it is an estimate, and it carries a 1.9 kg
launch-mass consequence — but it is not top-tier, which is a useful correction to how
loudly I have been flagging it.

## Tier 2: influential, but yours to choose

No citation exists or is needed. A high rank here marks where optimisation pays.

| Parameter | Value | Influence | Drives |
|---|---|---|---|
| `rec_export_frac` | 0.85 | **174×** | launch mass |
| `tube_d_m` | 0.305 m | 75× | biomass |
| `rod_d_m` | 0.015 m | 29× | biomass |
| `pbr_vol_L` | 1,406 L | 25× | biomass |
| `ad_target_ts` | 0.08 | 24× | supplement |
| `rods_per_tube` | 55 | 24× | biomass |
| `pha_kg_cmd` | 0.20 kg/person-day | 24× | methane |
| `tank_low` | 0.30 | 16× | supplement |
| `led_kw` | 41.6 kW | 15× | O₂ coverage |
| `urine_low`, `nit_vol`, `urine_vol`, `ad2_vol`, `nit_hrt` | — | 10–15× | supplement, launch mass |

Four of the top six are photobioreactor geometry. The reactor's shape matters more to this
design than anything happening in the digesters, which is the opposite of where most of
the modelling attention has gone.

## Tier 3: well supported

These carry real citations, now verified.

| Parameter | Value | Source |
|---|---|---|
| `feces_ts_kg_cmd` | 0.032 kg/person-day | [Rose 2015](https://doi.org/10.1080/10643389.2014.1000761) |
| `urine_na_cmd` | 4.0 g/person-day | [Rose 2015](https://doi.org/10.1080/10643389.2014.1000761) |
| `defecations_per_day` | 1.2 | [Rose 2015](https://doi.org/10.1080/10643389.2014.1000761) |
| `diet_kcal` | 3,037 kcal | NASA BVAD exploration target |
| `nit_rate_gN_L_d` | 0.42 | [Etter 2011](https://doi.org/10.1016/j.watres.2010.10.007) — **the code says 2013; the paper is 2011** |
| urine nitrification route | — | [Udert 2012](https://doi.org/10.1016/j.watres.2011.11.020) |

Added during the salts work, and now backing the sodium terms:

| Behaviour | Source |
|---|---|
| Sodium inhibition of methanogenesis: peak ~6, half ~23, near-complete ~34 g Na/L | [Muñoz Sierra 2017](https://doi.org/10.1016/j.biortech.2017.03.032) |
| Trace metals not bioavailable at high salinity; dose rather than desalt | [Muñoz Sierra 2017](https://doi.org/10.1016/j.biortech.2017.03.032) |
| Sodium antagonism and adaptation in digesters | [Feijoo 1995](https://doi.org/10.1016/0141-0229%2894%2900011-f) |
| Two-stage digester tolerant to 2.4 g Na/L | [Xiao 2022](https://doi.org/10.3390/app12030956) |
| Sulfide protects methanogens from metal toxicity | [Zayed 2000](https://doi.org/10.1007/s002530000336) |
| Ammonia oxidisers hold above 98 % to 50 g NaCl/L | [Cui 2016](https://doi.org/10.1038/srep24825) |
| Nitrite oxidisers far more salt-sensitive than ammonia oxidisers | [Lin 2023](https://doi.org/10.1016/j.biortech.2023.129640) |
| Partial nitrification held by salinity plus free nitrous acid | [Zhao 2022](https://doi.org/10.1021/acs.est.1c05672) |
| *C. vulgaris* growth unchanged to 300 mM NaCl; amino acids decline | [Pinto 2025](https://doi.org/10.3390/bioengineering12030284) |
| Biogas H₂S limits and sorbent capacities for fuel cells | [Wasajja 2020](https://doi.org/10.1016/j.fuproc.2019.106215) |

Three comments name sources I could not confirm: the Cornet photobioreactor model, which
the benchmark file `cornet2020_arthrospira.csv` refers to; Mendoza-Geney on pyrolysis
energy; and Cai on biochar ammonium sorption. The Crossref matches for each scored too low
to cite safely, so they are listed as unconfirmed rather than guessed at.

## What I would do about it

**Source the four D-grade entries in Tier 1.** `algae_s_frac`, `algae_vs_of_ts`,
`algae_vs_degradable` and `internal_delivery` are all top-twelve influential with no
recorded provenance. A day in the *Chlorella* composition literature would cover the first
three, and the fourth is an optical calculation that can be derived rather than assumed.

**Record provenance as you go.** 191 of 208 fields have no source comment. The fix is a
convention, not a project: a citation or an explicit `(est.)` on every line, so the next
sweep can grade itself.

**Fix the Etter year.** The code says 2013; the paper is 2011. A wrong year makes a
citation unfollowable.

**Optimise `rec_export_frac` deliberately.** It is the single biggest lever in the model
and it is a free choice. Nothing else comes close.

**Stop worrying about 65 parameters.** They moved nothing at 10 %. They are not wrong,
they are simply not load-bearing at this design point — and that can be rechecked with one
command whenever the design moves.

Influence is measured at the current design point only. A parameter that is inert here can
become critical elsewhere: `metal_limits_meth` looked irrelevant until it was switched on,
and then it cut methane by 78 %.
