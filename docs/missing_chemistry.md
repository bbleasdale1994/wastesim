# Missing chemistry: what could accumulate or run out

A review of species the simulation does not track. The sim's 18-component vector covers water,
four solids pools, ash, lumped "salts", methane potential, VFA (as methane equivalent), four
nitrogen forms and biochar. Everything below is outside that.

Ranked by how likely it is to actually bite, using the colony run (100-person module: 1,688 L/day
digester feed, 33 m3/day methane, 102 kg/day dry crop residue).

## Tier 1 - can stop the system working

### 1. Hydrogen sulfide and sulfate-reducing bacteria
Sulfur enters as urine sulfate (~0.49 g S/person/day), feces (0.16) and crop residue (~1.53 at
0.15 % of dry mass) = **2.2 g S/person/day, 0.22 kg/day per module**. Three separate failures:

- Sulfate reducers out-compete methanogens for hydrogen and acetate, so methane drops before
  any toxicity appears.
- Dissolved sulfide reaches **50-90 mg/L** in the liquor at this load; acetoclastic methanogens
  are the most sensitive group.
- Biogas carries **850-1,700 ppmv H2S**. A solid-oxide fuel cell needs single-digit ppm, so the
  lunar design's fuel cell would be poisoned within days without a scrubber. H2S also corrodes
  steel and is lethal to the crew at 100 ppm in air.

Interacts with trace metals below: sulfide precipitates Ni, Co and Fe out of solution.

### 2. Sodium
**The only element with no biological sink.** Crew excrete ~4 g Na/person/day; plants and algae
want almost none. At 0.4 kg/day into a 13,100 L recombination tank that is 0.03 g/L/day, reaching
the ~5 g/L methanogen inhibition level in about **160 days** if nothing is purged.

The sim does purge salt (PBR blowdown above 15 g/L, hydroponics above 3 g/L), so this is handled
in bulk - but the single SALT pool cannot tell sodium from potassium, magnesium or the trace
metals. Every blowdown that removes the sodium you must lose also removes the potassium,
magnesium and nickel you must keep. **This is the strongest argument for splitting the salt pool.**

### 3. Alkalinity and pH
Nothing in the model has a pH. Consequences:

- Nitrification consumes 7.14 g CaCO3-equivalent per g N oxidised; the module turns over
  **7.9 kg/day**. The sim's own note that nitrification stalls near 50 % without base dosing is
  exactly this effect, currently hard-coded rather than computed. In a closed loop the
  alkalinity should cycle back when plants take up nitrate and release hydroxide, but nothing
  checks that the two balance - and if they do not, nitrification stalls and nitrite builds.
- The **VFA-to-alkalinity ratio** is the standard early-warning indicator of digester failure.
  It cannot be computed in the current model.
- Ammonia inhibition is applied to total ammonium; see below.

### 4. Trace metals: Ni, Co, Se, Mo, Fe, W
Methanogen enzyme cofactors, not optional. Published sufficiency for stable food-waste digestion
is Co 1.0, Ni 1.0, Fe 10 and Se 0.1 mg/kg fresh matter, with cobalt becoming critical at
0.01 mg/kg and nickel at 0.03. Cobalt and selenium are the ones usually short in real substrates.

Specific enzymes that stop without them:

| Enzyme | Metal | What stops |
|---|---|---|
| Methyl-CoM reductase (cofactor F430) | Ni | The terminal methane-forming step. No nickel, no methane. |
| Corrinoids / vitamin B12 | Co | Methyl transfer in acetoclastic methanogenesis |
| Formate dehydrogenase | Mo or W, Se | Hydrogenotrophic route |
| Hydrogenases | Ni, Fe | Interspecies hydrogen transfer |
| CO dehydrogenase / acetyl-CoA synthase | Ni, Fe, Co | Acetate oxidation |
| **Nitrate reductase** | **Mo** | **Algae and crops using nitrate.** The whole point of nitrifying the urine. |
| RuBisCO | Mg | Carbon fixation in algae and crops |
| Carbonic anhydrase | Zn | Algal CO2 concentrating mechanism |
| Ammonia monooxygenase | Cu | Nitrification, step 1 |

In a closed loop these do not leave in the product stream, so they should accumulate - except
that sulfide (item 1) precipitates them and biochar adsorbs them. Both sinks are in this design.

## Tier 2 - degrades performance, will not stop it

### 5. Free ammonia rather than total ammonium
The sim inhibits methanogenesis on TAN. The actual inhibitor is un-ionised NH3, whose share of
TAN rises roughly tenfold per pH unit and strongly with temperature. At pH 7.0 versus 8.0 the
same TAN is an order of magnitude more or less toxic. Needs item 3 first.

### 6. Dissolved oxygen in the photobioreactor
A closed dense culture supersaturates with its own oxygen. Above roughly 200-300 % of air
saturation, RuBisCO's oxygenase activity (photorespiration) measurably cuts yield. The light
model assumes every absorbed photon is available for carbon fixation.

### 7. Colored dissolved organic matter from digestate
Humic and phenolic compounds from digested material are brown and absorb exactly the wavelengths
the algae need. This is the main practical reason digestate is diluted before feeding algae. The
light model assumes an optically clear medium, so the sim will overestimate productivity whenever
digestate loading is high.

### 8. Magnesium and iron
Magnesium is the central atom of chlorophyll; iron is the metal algae need in the largest
quantity. Both precipitate as hydroxides or phosphates at the pH a growing culture creates,
which is why real media carry a chelator (EDTA or equivalent). A chelator is itself a consumable
that nothing in this loop regenerates.

### 9. Long-chain fatty acids
Chlorella is 22-33 % lipid. LCFAs released during digestion adsorb to cell membranes, inhibit
methanogens, and cause foaming and sludge flotation. Recycling algae to the digesters, which
this design does heavily, is the classic way to hit this.

### 10. Nitrite
The intermediate between ammonium and nitrate. It accumulates whenever the second nitrifying
step is slower than the first - which is what happens when alkalinity runs short. Toxic to
plants and algae in the low mg/L range, far below where nitrate matters.

### 11. Ethylene
A plant hormone, active at parts per billion, which plants emit and which accumulates in sealed
chambers. It causes leaf epinasty, flower abortion and poor seed set. This has repeatedly caused
crop failures in closed-chamber experiments and is a greenhouse problem, not a digester one.

## Tier 3 - worth a line in the model, unlikely to dominate

- **Nitrous oxide**: side product of nitrification and denitrification; both a nitrogen loss
  route and a cabin contaminant.
- **Chloride**: arrives with sodium, corrosive, and toxic to many crops above ~100 mg/L.
- **Algal autoinhibitors and root exudates**: recirculated medium accumulates organic compounds
  that suppress growth; the reason commercial systems replace medium periodically.
- **Phosphate precipitation as struvite**: ammonium + magnesium + phosphate spontaneously forms
  crystals in digesters and pipework. It is both a scaling nuisance and a convenient way to
  recover phosphorus.
- **Siloxanes**: only if silicone materials are in the waste stream, but they destroy fuel cells
  and engines.

## What this suggests tracking next

Splitting the SALT pool is the highest-value single change: it fixes items 2, 8 and most of 4,
and it is the same work as adding phosphorus and potassium. Sulfur is the highest-value new
species, because it has three independent failure modes and the fuel cell makes it urgent.
pH and alkalinity are a different kind of change - a derived state rather than a new component -
but without them items 3, 5 and 10 cannot be modelled at all.

## Sources

- Rose et al. 2015, *Crit Rev Environ Sci Technol* 45:1827 - urine and feces composition
- Choudhury et al. / Bioresource Technology 2021 review - H2S in biogas, 100-10,000 ppmv
- Sriprasert, Zhang & Banks (Southampton) - trace element sufficiency and critical levels
- Microorganisms 2020, 8:598 - Co, Ni, Se/W deficiency in mesophilic digestion
- Figures for this module come from the colony run in lunar/default_run/results.json
