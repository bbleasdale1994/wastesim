W, H = 2560, 1440
INK, MUT, LINE = "#1d1b31", "#6b6880", "#d9d5e6"
C = dict(urine="#eb6834", nitr="#eda100", feed="#e34948", dig="#6250d6", water="#2a78d6",
         gas="#1baf7a", solid="#6f6b7d", algae="#108a63", crop="#1f9d3f", o2="#2a78d6",
         co2="#9b97a8")
o = []; A = o.append

def box(x, y, w, h, title, lines=(), ac=INK, fill="#ffffff", ts=26):
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="15" fill="{fill}" stroke="{ac}" stroke-width="3"/>')
    A(f'<text x="{x+w/2}" y="{y+36}" text-anchor="middle" font-size="{ts}" font-weight="700" fill="{INK}">{title}</text>')
    for i, l in enumerate(lines):
        A(f'<text x="{x+w/2}" y="{y+64+i*24}" text-anchor="middle" font-size="19" fill="{MUT}">{l}</text>')

def pill(cx, cy, rx, ry, t, sub, ac):
    A(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#ffffff" stroke="{ac}" stroke-width="3.5"/>')
    A(f'<text x="{cx}" y="{cy-2}" text-anchor="middle" font-size="26" font-weight="700" fill="{ac}">{t}</text>')
    A(f'<text x="{cx}" y="{cy+24}" text-anchor="middle" font-size="18" fill="{MUT}">{sub}</text>')

def ar(pts, c, lab=None, lx=0, ly=0, dash=None, an="middle"):
    d = f'M {pts[0][0]} {pts[0][1]} ' + ' '.join(f'L {p[0]} {p[1]}' for p in pts[1:])
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="4"{da} marker-end="url(#m{c[1:]})" stroke-linejoin="round"/>')
    if lab:
        A(f'<text x="{lx}" y="{ly}" text-anchor="{an}" font-size="19" font-weight="600" fill="{c}">{lab}</text>')

A(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Calibri, Arial, sans-serif">')
A('<defs>')
for c in set(C.values()) | {INK}:
    A(f'<marker id="m{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" '
      f'orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="{c}"/></marker>')
A('</defs>')
A(f'<rect width="{W}" height="{H}" fill="#fcfbff"/>')

# ---------------- cabin air -------------------------------------------------
A(f'<rect x="120" y="38" width="2390" height="76" rx="22" fill="#eef4fd" stroke="{C["o2"]}" stroke-width="3"/>')
A(f'<text x="330" y="86" font-size="30" font-weight="700" fill="{INK}">CABIN AIR</text>')
A(f'<text x="530" y="85" font-size="20" fill="{MUT}">shared O\u2082 and CO\u2082 \u2014 the crew breathe it; the algae and the crops refresh it</text>')

# ---------------- crew ------------------------------------------------------
box(60, 470, 200, 240, "CREW \u00d7 10", ("250-day", "mission"), INK, "#f4f2fb")
ar([(160, 114), (160, 470)], C["o2"]); ar([(212, 470), (212, 114)], C["co2"])
A(f'<text x="128" y="300" text-anchor="end" font-size="19" font-weight="600" fill="{C["o2"]}">O\u2082 in</text>')
A(f'<text x="244" y="300" font-size="19" font-weight="600" fill="{C["co2"]}">CO\u2082 out</text>')

# ---------------- urine line (band 1, y=170) --------------------------------
box(330, 170, 250, 130, "URINE HOLD", ("collection buffer", "15.6 kg/day"), C["urine"])
box(650, 170, 260, 130, "NITRIFICATION", ("dual batch tanks", "bacteria: NH\u2084\u207a \u2192 NO\u2083\u207b"), C["nitr"])
box(980, 170, 240, 130, "NH\u2083 STRIPPER", ("membrane", "contactor"), C["nitr"])
ar([(260, 520), (300, 520), (300, 235), (330, 235)], C["urine"], "urine", 300, 150)
ar([(580, 235), (650, 235)], C["urine"])
ar([(910, 235), (980, 235)], C["nitr"], "nitrified urine", 945, 155)

# ---------------- feces / digestion (band 2, y=400) -------------------------
box(330, 400, 250, 140, "FEED PREP", ("feces, paper, wipes,", "PHA + dilution water"), C["feed"])
box(650, 400, 260, 140, "ACID STAGE", ("AD1 \u00b7 dual batch", "solids \u2192 fatty acids"), C["feed"])
box(980, 400, 240, 140, "METHANE STAGE", ("AD2 \u00b7 dual \u00b7 35 \u00b0C", "acids \u2192 methane"), C["gas"])
box(1290, 400, 230, 140, "DEWATER", ("centrifuge", "liquid : cake"), C["solid"])
ar([(260, 620), (300, 620), (300, 470), (330, 470)], C["feed"], "feces + trash", 300, 690)
ar([(580, 470), (650, 470)], C["feed"]); ar([(910, 470), (980, 470)], C["feed"])
ar([(1220, 470), (1290, 470)], C["dig"])

# ---------------- pyrolysis + char ------------------------------------------
box(980, 660, 240, 130, "PYROLYSIS", ("~550 \u00b0C oven", "cake \u2192 biochar"), C["solid"])
ar([(1405, 540), (1405, 590), (1100, 590), (1100, 660)], C["solid"], "cake", 1250, 578)
ar([(980, 725), (900, 725), (900, 540)], C["solid"], "char back to AD2", 880, 660, an="end")
pill(1430, 725, 112, 56, "0.3 kg/d", "surplus biochar", C["solid"])
ar([(1220, 725), (1318, 725)], C["solid"])

# ---------------- gas handling ----------------------------------------------
box(1290, 170, 270, 130, "GAS SPLIT +", ("compressor \u00b7 CH\u2084 to store,", "CO\u2082 back to the plants"), C["gas"])
ar([(1100, 400), (1100, 345), (1425, 345), (1425, 300)], C["gas"], "biogas", 1240, 334)
pill(1800, 112, 118, 56, "2.3 m\u00b3/d", "methane store", C["gas"])
ar([(1560, 212), (1682, 212), (1682, 112)], C["gas"])

# ---------------- recombine + pasteurize (hub) ------------------------------
box(1620, 390, 260, 160, "RECOMBINE", ("nutrient blend:", "nitrate + digestate", "+ water membrane"), C["dig"])
ar([(1220, 235), (1585, 235), (1585, 420), (1620, 420)], C["nitr"])
ar([(1520, 470), (1620, 470)], C["dig"], "digestate", 1570, 448)
box(1620, 610, 260, 120, "PASTEURIZE", ("70 \u00b0C", "kills pathogens"), C["dig"])
ar([(1750, 550), (1750, 610)], C["dig"])

# ---------------- algae branch ----------------------------------------------
box(1960, 560, 270, 250, "ALGAE REACTOR", ("Chlorella \u00b7 9 tubes", "12 in \u00d7 2.4 m",
    "55 thin LED rods/tube", "1,406 L \u00b7 41.6 kW LED"), C["algae"])
ar([(1880, 650), (1960, 650)], C["dig"], "feed", 1918, 630)
ar([(2095, 560), (2095, 116)], C["o2"], "O\u2082 5.2 kg/day", 2112, 400, an="start")
ar([(2270, 116), (2270, 700), (2230, 700)], C["co2"], "CO\u2082", 2296, 400, an="start")
box(2300, 560, 200, 110, "HARVEST", ("centrifuge", "keeps 1 g/L"), C["algae"])
ar([(2230, 615), (2300, 615)], C["algae"])
box(2300, 700, 200, 110, "FOOD DRYER", ("paste \u2192", "dry powder"), C["algae"])
ar([(2400, 670), (2400, 700)], C["algae"])
pill(2400, 905, 108, 54, "0.4 kg/d", "algae powder", C["algae"])
ar([(2400, 810), (2400, 849)], C["algae"])

# ---------------- hydroponic crops -------------------------------------------
A(f'<rect x="1960" y="1000" width="540" height="270" rx="18" fill="#f1fbf3" stroke="{C["crop"]}" stroke-width="4"/>')
A(f'<text x="2230" y="1046" text-anchor="middle" font-size="30" font-weight="700" fill="{INK}">HYDROPONIC CROPS</text>')
A(f'<text x="2230" y="1076" text-anchor="middle" font-size="19" fill="{MUT}">stacked racks, LED lit \u00b7 fed from the recombined liquor</text>')
for i, (nm, sub) in enumerate([("NFT film", "grain, leaves"), ("Deep water", "legume, fruit"), ("Deep bed", "tubers")]):
    bx = 1990 + i * 172
    A(f'<rect x="{bx}" y="1098" width="156" height="78" rx="12" fill="#ffffff" stroke="{C["crop"]}" stroke-width="2.5"/>')
    A(f'<text x="{bx+78}" y="1129" text-anchor="middle" font-size="21" font-weight="700" fill="{INK}">{nm}</text>')
    A(f'<text x="{bx+78}" y="1155" text-anchor="middle" font-size="17" fill="{MUT}">{sub}</text>')
A(f'<text x="2230" y="1210" text-anchor="middle" font-size="20" fill="{MUT}">ship: 30 m\u00b2 of canopy on 6.3 m\u00b2 of floor</text>')
A(f'<text x="2230" y="1242" text-anchor="middle" font-size="20" fill="{MUT}">Moon: 67 m\u00b2 per person, all of the food</text>')
ar([(1880, 700), (1920, 700), (1920, 1050), (1960, 1050)], C["dig"], "nutrient solution", 1908, 985, an="end")
ar([(2010, 1000), (2010, 975), (1890, 975), (1890, 116)], C["o2"], "O\u2082", 1872, 300, an="end")
ar([(2535, 116), (2535, 1120), (2500, 1120)], C["co2"], "CO\u2082", 2512, 300, an="end")

# ---------------- food to the crew -------------------------------------------
box(1280, 1285, 320, 115, "CREW FOOD", ("algae powder +", "salad, fruit, tubers, grain"), C["crop"])
ar([(2292, 905), (1950, 905), (1950, 1278), (1700, 1278), (1700, 1348), (1600, 1348)], C["algae"])
ar([(1960, 1150), (1680, 1150), (1680, 1328), (1600, 1328)], C["crop"], "edible harvest", 1830, 1138)
ar([(1280, 1348), (160, 1348), (160, 710)], C["crop"], "to the crew", 700, 1328)
ar([(2050, 1270), (2050, 1422), (1240, 1422), (1240, 635), (455, 635), (455, 540)], C["feed"],
   "inedible stalks and leaves \u2192 digesters", 1660, 1410)

# ---------------- water + fertilizer ------------------------------------------
box(1620, 800, 260, 130, "WATER RESERVE", ("1,756 L internal loop", "+ water from dryers"), C["water"])
ar([(1750, 730), (1750, 800)], C["water"])
pill(1430, 865, 112, 56, "~9 L/d", "purified water", C["water"])
ar([(1620, 865), (1542, 865)], C["water"])
box(1620, 1000, 260, 120, "FERTILIZER", ("dries surplus", "nutrients + salts"), C["dig"])
ar([(1750, 930), (1750, 1000)], C["dig"])
pill(1430, 1060, 112, 56, "0.66 kg/d", "N-P-K salts", C["dig"])
ar([(1620, 1060), (1542, 1060)], C["dig"])

# ---------------- legend -------------------------------------------------------
A(f'<rect x="330" y="880" width="850" height="330" rx="16" fill="#ffffff" stroke="{LINE}" stroke-width="2.5"/>')
A(f'<text x="372" y="925" font-size="24" font-weight="700" fill="{INK}">STREAMS</text>')
leg = [("urine", "urine"), ("nitrified urine", "nitr"), ("digester feed / residue", "feed"),
       ("digestate \u00b7 nutrients", "dig"), ("water", "water"), ("biogas", "gas"),
       ("solids \u00b7 biochar", "solid"), ("algae", "algae"), ("crops", "crop"),
       ("O\u2082 to the cabin", "o2"), ("CO\u2082 to the plants", "co2")]
for i, (lab, k) in enumerate(leg):
    cx, cy = 372 + (i // 6) * 410, 965 + (i % 6) * 34
    A(f'<line x1="{cx}" y1="{cy}" x2="{cx+52}" y2="{cy}" stroke="{C[k]}" stroke-width="5"/>')
    A(f'<text x="{cx+66}" y="{cy+7}" font-size="20" fill="{INK}">{lab}</text>')
A(f'<text x="372" y="1185" font-size="19" font-style="italic" fill="{MUT}">Figures: 10 crew, steady state. The lunar colony runs the same loop with the greenhouse enlarged to feed everyone.</text>')
A('</svg>')
open('/home/claude/diagram/system_diagram.svg', 'w').write('\n'.join(o))
print("svg written")
