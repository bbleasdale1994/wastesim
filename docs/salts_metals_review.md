# Salts and metals in the M.A.R.S. loop

Nothing in the loop is near a published inhibition threshold for sodium at day 250, and
the digesters are the safest stage of all. The pressure is concentrated in two places the
simulation already reports but does not act on: the recombination tank, which sits exactly
at the membrane's 60 g/L ceiling, and the biogas, which carries 2,604 ppm of hydrogen
sulfide against a 1 ppm fuel-cell limit. Sodium is the species to watch, not because it is
high now but because it rises in a straight line and the loop has no mechanism that removes
it faster than the crew add it.

## Where things concentrate

### Sodium by stage

Converting the simulated sodium to the NaCl-equivalent units the literature uses puts the
whole loop in a modest band at day 250: 1.4 g/L in both digesters, 5.6 g/L in the algae
reactor, 6.5 g/L in the urine and nitrification tanks, and 9.8 g/L in the recombination
tank. The gradient is the interesting part. The digesters are dilute because they are fed
with dilution water; the recombination tank is four times saltier than they are because the
water-recovery membrane concentrates everything it does not pass.

### The recombination tank is full

Total dissolved solids in the recombination tank read 60.6 g/L against a `rec_tds_max` of
60 g/L. That is not a warning sign, it is the model's own hard stop, already reached. Every
further kilogram of salt entering the loop has to be accommodated somewhere else, which is
why the reactor's TDS keeps climbing at 0.026 g/L per day with no sign of levelling. The
tank also holds the loop's highest potassium (3,558 mg/L), phosphate (1,362 mg/L) and iron
(15.7 mg/L).

### Phosphorus is being stripped, not stored

Phosphate runs 1,362 mg/L in the recombination tank and 5.6 mg/L in the algae reactor. The
algae are pulling phosphorus down to near exhaustion while everything else accumulates, so
phosphorus is the one nutrient whose risk is scarcity rather than build-up. That matches
the nutrient-headroom figures, where phosphorus is the tightest of the tracked elements.

## What the evidence says by stage

### Anaerobic digestion has margin

The digesters are the least exposed stage, and by a wide margin. Specific methanogenic
activity peaks around 6 g Na⁺/L and falls to half at roughly 23 g Na⁺/L, with near-complete
inhibition by 34 g Na⁺/L ([Muñoz Sierra 2017](https://doi.org/10.1016/j.biortech.2017.03.032)).
A two-stage digester tolerated 2.4 g Na⁺/L with no obvious effect on acetate degradation,
activity declining only as sodium rose from 1.3 to 9.1 g Na⁺/L
([Xiao 2022](https://doi.org/10.3390/app12030956)). At 0.54 g Na⁺/L the simulated digesters
sit below even the stimulatory range, and the classical account of sodium inhibition holds
that antagonistic cations and adaptation raise the tolerated concentration further still
([Feijoo 1995](https://doi.org/10.1016/0141-0229%2894%2900011-f), not read in full). If
sodium ever does become a digester problem in this design, it will be because the dilution
water was cut, not because the crew got saltier.

### Nitrification loses its second step first

The more useful finding for this system is not that salinity stops nitrification but that
it truncates it. Nitrite-oxidising bacteria are markedly more salt-sensitive than
ammonia-oxidising bacteria: after 24 hours at 35 g NaCl/L, ammonia oxidisers retained 36.65%
of their activity and nitrite oxidisers only 7.15%
([Lin 2023](https://doi.org/10.1016/j.biortech.2023.129640), not read in full). The same
asymmetry is exploited deliberately, with 7.9 g/L NaCl and free nitrous acid together
holding a reactor at a 97.7% nitrite accumulation ratio for 200 days
([Zhao 2022](https://doi.org/10.1021/acs.est.1c05672), not read in full).

A 400-day reactor run shows how far ammonia oxidation itself can be pushed. Halophilic
consortia held ammonium removal above 98% at 30, 40 and 50 g NaCl/L; at 60 g/L removal
faltered for six days before recovering, and above 65 g/L it declined steadily, with
specific ammonium oxidation rates down 57%, 64% and 73% at 65, 75 and 85 g/L. Ammonia
oxidiser gene copies at 85 g/L fell to about a fifth of those at 30 g/L
([Cui 2016](https://doi.org/10.1038/srep24825)). Throughout all seven phases the nitrite
accumulation ratio exceeded 95% and nitrite oxidisers were undetectable, so the product was
nitrite rather than nitrate even at the lowest salinity tested.

At 6.5 g/L NaCl-equivalent the simulated nitrification tank is far below any of this, and
its 48 g/L total dissolved solids is mostly urea, ammonium and nitrate rather than salt. The
caution is about what would happen if sodium were allowed to climb: the first thing to fail
would be the conversion of nitrite to nitrate, and the model assumes that conversion goes to
completion.

### Sodium works through the metals

Sodium's most consequential effect in a digester may be indirect. In anaerobic membrane
bioreactors at high salinity, biomass lost total metal content for every element except
sodium and selenium, sodium itself accumulated about 36% in the exchangeable and
organic-sulfide fractions, and tungsten, molybdenum and selenium continued to wash out in
the effluent; the authors attribute the reactors' poor performance to metals that "were not
bioavailable at high salinity", and doubling the micronutrient dose restored COD removal to
about 90% ([Muñoz Sierra 2017](https://doi.org/10.1016/j.biortech.2017.03.032)). Tungsten at
0.5 mg/L raised specific methanogenic activity by 17%, but the optimum is narrow: above
1 mg/L activity fell, and at 5 mg/L it was about a third of the maximum. Cobalt chloride
gave no improvement at all, and vitamin B12 at 5 mg Co/L cut activity by roughly a third.

This cuts against the intuition that the answer to salt is less salt. For the digesters the
cheaper answer is more trace metals. It also exposes two gaps in the simulation: tungsten
and selenium are not tracked at all, and the metal-bioavailability term accounts for sulfide
and biochar binding but not for cation displacement by sodium.

Where metals do become toxic, sulfide is protective rather than merely competitive. Fifty
per cent inhibition of methanogenesis required at least 10 mg/L CuCl₂, 40 mg/L ZnCl₂ or
60 mg/L NiCl₂, and equimolar sulfide prevented the inhibition entirely, with up to 60 mg/L
NiCl₂ having no effect when sulfide was present
([Zayed 2000](https://doi.org/10.1007/s002530000336), not read in full). The simulated
digesters hold 0.061 mg/L free nickel and 0.052 mg/L free cobalt, three orders of magnitude
below those thresholds, so metal toxicity is not a live risk here. The sulfide chemistry the
model already carries is doing protective work, not just limiting uptake.

### The algae reactor is the exposed stage

The reactor at 96 mM Na⁺ sits just below the lowest salinity at which *C. vulgaris* has been
characterised in a two-stage cultivation, where 150 mM and 300 mM NaCl left specific growth
rate statistically unchanged at 0.22–0.24 d⁻¹ but drove measurable declines in several amino
acids, serine falling 0.19 and 0.27 mg gdw⁻¹ d⁻¹ at the two levels
([Pinto 2025](https://doi.org/10.3390/bioengineering12030284)). Growth rate is therefore the
wrong thing to worry about; protein quality is the right one, in a system that grows this
organism as crew protein. At the observed accumulation rate the reactor passes 150 mM within
roughly another 250 days, which matters for any mission longer than the reference 250-day
trip.

## What could remove them

### Selective sodium removal is the targeted fix

The European Space Agency's Salinity Reduction of Yellow Waters study addresses this exact
problem, on the grounds that urine's sodium chloride content is toxic to downstream
biological stages and limits their use. Its selected approach uses ion-exchange resins that
remove sodium selectively by replacing it with potassium, ahead of a combined oxidation and
nitrification step ([ESA SaRY project](https://nebula.esa.int/sites/default/files/neb_tec_studies/3244/public/4000135475%20-%20EX.pdf),
no DOI; not read in full). The swap is well suited to this loop: potassium is a plant
nutrient the crops want, so the exchanged cation is not dead weight, and placing the unit
upstream of nitrification protects the most salt-sensitive stage first.

### Electrodialysis splits the brine usefully

NASA work on the same problem treats the brine as a feedstock rather than a waste.
Electrodialysis cells combining anion, cation, monovalent-selective and bipolar membranes
separated an inorganic urine brine simulant into potable water, a phosphate-rich fertiliser
stream, and acid and base streams, with the explicit goal of recovering phosphate and
sulfate ([Hancock 2021](https://ntrs.nasa.gov/citations/20210010411), ICES-2021-223, no DOI;
not read in full). Earlier life-support work built a six-compartment electrodialysis cell to
remove sodium selectively from urine and a four-compartment electrolytic cell to convert
crop-residue nitrate into nitric acid
([NASA CELSS separations](https://ntrs.nasa.gov/citations/19990068012), no DOI; not read in
full). For this loop the attraction is that the same unit that removes sodium also produces
the acid and base a nitrification stage needs for pH control, and concentrates the phosphate
that the algae are currently stripping to exhaustion.

### Dose the metals rather than chase the salt

For the digesters specifically, the evidence points at supplementation before separation.
Doubling the micronutrient dose recovered COD removal at 10 g Na⁺/L, and tungsten gave the
largest single gain ([Muñoz Sierra 2017](https://doi.org/10.1016/j.biortech.2017.03.032)).
Given the narrow optimum, this is a case for a small, metered dose rather than a generous
one, and the existing supplement-dosing machinery in the model already has the right shape
for it.

### Let the nitrite stand, if it comes to that

If sodium ever does climb far enough to suppress nitrite oxidisers, the resulting nitrite is
not necessarily a failure. Partial nitrification is an engineering target in its own right,
reached deliberately with salinity and free nitrous acid
([Zhao 2022](https://doi.org/10.1021/acs.est.1c05672), not read in full), and both algae and
crops can take nitrite as a nitrogen source. The change that matters is in the model, which
currently assumes nitrification runs to nitrate.

## What the model would need

Four additions would let the simulation answer these questions itself rather than leaving
them to be inferred. A sodium inhibition term on algal growth, shaped from the 150 mM and
300 mM data, would stop the reactor reporting full productivity at any salinity. A
nitrite-oxidiser suppression term keyed to salinity would let partial nitrification emerge
instead of being assumed away. A sodium-displacement factor in the existing metal
bioavailability calculation would connect salinity to the trace-metal washout the digester
literature describes. And tracking sodium into the crop nutrient solution would show whether
the exported fertiliser is solving the problem or relocating it to the root zone.

None of these changes the present verdict, which is that at day 250 the loop is comfortable
on sodium everywhere, tight on phosphorus in the reactor, and far out of specification on
biogas hydrogen sulfide.
