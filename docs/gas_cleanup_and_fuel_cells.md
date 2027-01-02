# Biogas cleanup and the fuel cell

## What the gas actually carries

The digesters make 4.13 m³ of biogas a day, 2.56 m³ of it methane. That gas carries
hydrogen sulfide at a mission mean of **3,366 ppmv**, which is 21.1 g of H₂S a day, or
19.9 g of sulfur. Over a 250-day mission that is 5.28 kg of H₂S and 4.97 kg of sulfur.

The limit is the problem. A techno-economic review of biogas cleaning for small off-grid
solid oxide fuel cells recommends below **2 ppmv** for biogas-SOFC systems, and its own
comparison table lists **below 1 ppm**; it also notes that no confirmed safe limit has been
established, and that damage occurs at low ppm given long enough exposure
([Wasajja 2020](https://doi.org/10.1016/j.fuproc.2019.106215), not read in full). The
model uses 1 ppmv. So the gas is roughly **3,400 times** too dirty to feed a fuel cell,
and on a long mission the exposure argument matters more than the instantaneous number.

## Why this is worth more than it looks

The loop is carrying a sulfur supplement of 13.1 g a day while the crew excrete only
6.5 g of sulfur a day. Meanwhile 19.9 g of sulfur a day is walking out of the liquid phase
and into the gas. The sulfur in the biogas is **152 %** of the sulfur being launched as a
consumable.

That reframes the scrubber. It is not only a component that protects the fuel cell; it is
the piece that closes the sulfur loop. Recover that sulfur as sulfate and the supplement
stops being needed at all.

## The options, and what each costs

Capacities and efficiencies below are from the same review unless stated.

| Route | Outlet | Capacity | Sulfur | Mission sorbent |
|---|---|---|---|---|
| Zinc oxide | < 1 ppm from > 2000 ppmv in | 34.1 g S / 100 g | lost as ZnS | 14.6 kg at book capacity |
| Zinc oxide, half utilisation | < 1 ppm | ~17 g S / 100 g | lost | 29.2 kg |
| Impregnated activated carbon | < 1 ppm | up to 300 g H₂S / kg | lost | 17.6 kg |
| Iron oxide | not stated | higher than ZnO at low temperature | regenerable near 100 °C | small, reused |
| Micro-aeration, biological | up to 95 % removal | — | oxidised to S⁰ or sulfate | none |
| Water scrubbing | suited to high-H₂S gas | — | recovered by partial oxidation | none, but heavy water use |

Two points decide this for a spacecraft. Zinc oxide reaches the spec in one step but is
hard to regenerate and is normally replaced, so 15 to 30 kg of sorbent has to be launched
and then stored as spent ZnS for the rest of the trip. Biological removal consumes no
sorbent and turns the sulfide into sulfate, which is exactly the form the loop wants back,
but it tops out near 95 % and cannot reach 1 ppm by itself; its start-up capacity is also
very low, which is why the review notes a second unit is needed.

The combination is what works:

| Bulk stage | Polisher needed | Sulfur returned to the loop |
|---|---|---|
| micro-aeration at 90 % | 1.46 kg ZnO | 4.47 kg |
| micro-aeration at 95 % | 0.73 kg ZnO | 4.72 kg |
| micro-aeration at 98 % | 0.29 kg ZnO | 4.87 kg |

At 95 % the consumable falls from about 15 kg to under a kilogram and nearly 4.7 kg of
sulfur comes back as a nutrient. A regenerable iron-oxide or Cu-ZnO bed in place of the
ZnO polisher would cut even that; Cu-ZnO/SiO₂ recovers full capacity in air at 550 °C for
up to ten cycles, which suits a system that already has a hot fuel cell to draw heat from.

A design tool now exists for sizing such beds specifically for SOFC duty
([Rozzi 2025](https://doi.org/10.1016/j.jclepro.2025.145382), not read in full), which is
the reference to use if the bed is ever sized properly rather than by capacity alone.

## Fuel cells, from the start

A fuel cell is not a battery. A battery holds its reactants inside and goes flat; a fuel
cell is fed from outside and runs as long as fuel arrives. It is also not an engine. There
is no combustion, no piston and no turbine, so it is not bound by the Carnot limit that
caps heat engines, which is why fuel cells reach efficiencies a small generator cannot.

What happens is an ordinary oxidation reaction split into halves and made to pay a toll.
Burning methane in air throws all the energy out as heat. A fuel cell separates the fuel
from the oxygen with an electrolyte that passes ions but not electrons. The fuel gives up
its electrons at the anode, the oxygen wants them at the cathode, and the only route
between the two is the external circuit. The electrons do work on the way. The products
are the same as combustion, carbon dioxide and water, but a good part of the energy leaves
as electricity rather than heat.

The electrolyte defines the type, and the type defines everything else.

**Proton exchange membrane (PEM).** A polymer membrane that conducts protons, running at
about 80 °C. The membrane has to stay wet, so humidity control is the thing that limits
its life. It needs hydrogen, and clean hydrogen: a reformer upstream has to turn methane
into hydrogen first and then clean it up. Its sulfur tolerance is the tightest of all, at
around 0.1 ppmv. It starts from cold without help.

**Alkaline (AFC).** Potassium hydroxide electrolyte near 90 °C, pure hydrogen only, and
intolerant of carbon dioxide, which carbonates the electrolyte. Corrosion limits its life.

**Solid oxide (SOFC).** A ceramic electrolyte, usually yttria-stabilised zirconia, that
conducts oxide ions at 500 to 1000 °C. Stacks run from 1 kW to 2 MW at about 60 %
electrical efficiency on a lower-heating-value basis, against challenges of
high-temperature corrosion, long start-up, and a limited number of shutdowns
([US DOE fuel cell comparison](https://www.energy.gov/eere/fuelcells/articles/comparison-fuel-cell-technologies-fact-sheet),
no DOI).

NASA's own comparison for spacecraft puts it plainly: alkaline and PEM take pure hydrogen
or clean reformate at around 90 °C and 80 °C, and both bootstrap from cold; the solid oxide
cell takes carbon monoxide and hydrogen from "dirty" reformate at about 800 °C, does not
bootstrap, and is limited by thermal cycles rather than corrosion or humidity
([Scott 2011](https://ntrs.nasa.gov/citations/20110023643), no DOI; not read in full).
Spacecraft have flown the other two: Gemini used a PEM cell in 1964, Apollo and the Shuttle
Orbiter used alkaline cells.

## Why the solid oxide cell is the one for this system

Four reasons, and they are specific rather than general.

It eats methane. The high temperature lets it reform hydrocarbons at or near the anode
instead of needing a separate clean hydrogen supply, which is precisely why NASA took it up
for methane-fuelled landers: it accepts dirty reactants without much reforming
([Ryan 2014](https://ntrs.nasa.gov/citations/20140017030), no DOI; not read in full). Work
at the same centre went further and used the cell's own steam exhaust as the reforming
agent, so the reformer is fed by the stack it feeds
([Mwara 2015](https://ntrs.nasa.gov/citations/20150021134), no DOI; not read in full).

Its exhaust is two things the loop already wants. Oxidising methane gives carbon dioxide
and water. The water is recoverable, and the carbon dioxide goes back to the algae, which
is the same carbon the carbon ledger is currently storing as a 1.6 m³ surplus. Running the
methane through a fuel cell does not throw the carbon away; it hands it back to the front
of the loop.

Its waste heat is useful rather than a problem. At 800 °C the heat can drive the digester
heating, the pasteuriser and the regeneration of a Cu-ZnO sulfur bed, all of which the
system already needs.

And it is the most sulfur-tolerant of the three, which matters here because the gas is
sour. But "most tolerant" still means 1 to 2 ppmv against 3,366, so the scrubber is not
optional on any of them.

The cost is start-up. It will not bootstrap from cold and it does not like being cycled,
so it wants to run continuously, and the methane supply is a batch process. That is the
real design tension to work through, and the methane store is what resolves it.
