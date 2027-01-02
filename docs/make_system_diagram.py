"""M.A.R.S. system diagram. Shapes are registered by name; arrows connect edge
anchors, so an endpoint can only land on the centre of an edge (or an explicit
offset along it). check() then verifies the geometry before the file is written."""
W, H = 2560, 1440
INK, MUT, LINE = "#1d1b31", "#6b6880", "#d9d5e6"
C = dict(urine="#eb6834", nitr="#eda100", feed="#e34948", dig="#6250d6", water="#2a78d6",
         gas="#1baf7a", solid="#6f6b7d", algae="#108a63", crop="#1f9d3f", o2="#2a78d6",
         co2="#9b97a8")
o, R, ARROWS, LABELS = [], {}, [], []
A = o.append

# ---------------------------------------------------------------- shapes ----
def box(name, x, y, w, h, title, lines=(), ac=INK, fill="#ffffff", ts=26):
    R[name] = (x, y, w, h)
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="15" fill="{fill}" stroke="{ac}" stroke-width="3"/>')
    A(f'<text x="{x+w/2}" y="{y+36}" text-anchor="middle" font-size="{ts}" font-weight="700" fill="{INK}">{title}</text>')
    for i, l in enumerate(lines):
        A(f'<text x="{x+w/2}" y="{y+64+i*24}" text-anchor="middle" font-size="19" fill="{MUT}">{l}</text>')

def pill(name, cx, cy, rx, ry, t, sub, ac):
    R[name] = (cx-rx, cy-ry, 2*rx, 2*ry)
    A(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#ffffff" stroke="{ac}" stroke-width="3.5"/>')
    A(f'<text x="{cx}" y="{cy-2}" text-anchor="middle" font-size="26" font-weight="700" fill="{ac}">{t}</text>')
    A(f'<text x="{cx}" y="{cy+24}" text-anchor="middle" font-size="18" fill="{MUT}">{sub}</text>')

# anchors: centre of an edge, or an offset along it
def L(n, dy=0): x, y, w, h = R[n]; return (x, y + h/2 + dy)
def Rt(n, dy=0): x, y, w, h = R[n]; return (x + w, y + h/2 + dy)
def T(n, dx=0): x, y, w, h = R[n]; return (x + w/2 + dx, y)
def B(n, dx=0): x, y, w, h = R[n]; return (x + w/2 + dx, y + h)

def ar(pts, c, lab=None, lx=0, ly=0, an="middle", fs=19):
    ARROWS.append(pts)
    d = f'M {pts[0][0]} {pts[0][1]} ' + ' '.join(f'L {p[0]} {p[1]}' for p in pts[1:])
    A(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="4" marker-end="url(#m{c[1:]})" stroke-linejoin="round"/>')
    if lab:
        LABELS.append((lab, lx, ly, an, fs))
        A(f'<text x="{lx}" y="{ly}" text-anchor="{an}" font-size="{fs}" font-weight="600" fill="{c}">{lab}</text>')

A(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Calibri, Arial, sans-serif">')
A('<defs>')
for c in set(C.values()) | {INK}:
    A(f'<marker id="m{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" '
      f'orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="{c}"/></marker>')
A('</defs>')
A(f'<rect width="{W}" height="{H}" fill="#fcfbff"/>')

# ---------------------------------------------------------------- boxes -----
R["cabin"] = (120, 38, 2390, 76)
A(f'<rect x="120" y="38" width="2390" height="76" rx="22" fill="#eef4fd" stroke="{C["o2"]}" stroke-width="3"/>')
A(f'<text x="168" y="86" font-size="30" font-weight="700" fill="{INK}">CABIN AIR</text>')
A(f'<text x="370" y="85" font-size="20" fill="{MUT}">shared O\u2082 and CO\u2082 \u2014 the crew breathe it; the algae and the crops refresh it</text>')

box("crew", 60, 470, 200, 240, "CREW \u00d7 10", ("250-day", "mission"), INK, "#f4f2fb")
box("urine", 330, 170, 250, 130, "URINE HOLD", ("collection buffer", "15.6 kg/day"), C["urine"])
box("nitr", 650, 170, 260, 130, "NITRIFICATION", ("dual batch tanks", "bacteria: NH\u2084\u207a \u2192 NO\u2083\u207b"), C["nitr"])
box("strip", 980, 170, 240, 130, "NH\u2083 STRIPPER", ("membrane", "contactor"), C["nitr"])
box("gas", 1290, 170, 270, 130, "GAS SPLIT +", ("compressor \u00b7 CH\u2084 out,", "CO\u2082 back to the plants"), C["gas"])
pill("ch4", 1730, 235, 115, 52, "2.3 m\u00b3/d", "methane store", C["gas"])
box("feed", 330, 400, 250, 140, "FEED PREP", ("feces, paper, wipes, PHA", "250 L buffer \u00b7 8 % solids"), C["feed"])
box("ad1", 650, 400, 260, 140, "ACID STAGE", ("AD1 \u00b7 dual batch", "solids \u2192 fatty acids"), C["feed"])
box("ad2", 980, 400, 240, 140, "METHANE STAGE", ("AD2 \u00b7 dual \u00b7 35 \u00b0C", "acids \u2192 methane"), C["gas"])
box("dewat", 1290, 400, 230, 140, "DEWATER", ("centrifuge", "liquid : cake"), C["solid"])
box("pyro", 980, 660, 240, 130, "PYROLYSIS", ("~550 \u00b0C oven", "cake \u2192 biochar"), C["solid"])
pill("char", 1430, 725, 112, 56, "0.3 kg/d", "surplus biochar", C["solid"])
box("recomb", 1620, 390, 260, 160, "RECOMBINE", ("nutrient blend:", "nitrate + digestate", "+ water membrane"), C["dig"])
box("past", 1620, 625, 260, 120, "PASTEURIZE", ("70 \u00b0C", "kills pathogens"), C["dig"])
box("water", 1620, 800, 260, 130, "WATER RESERVE", ("1,756 L internal loop", "+ water from dryers"), C["water"])
pill("wpill", 1430, 865, 112, 56, "~9 L/d", "purified water", C["water"])
box("fert", 1620, 1000, 260, 120, "FERTILIZER", ("dries surplus", "nutrients + salts"), C["dig"])
pill("npk", 1430, 1060, 112, 56, "0.66 kg/d", "N-P-K salts", C["dig"])
box("algae", 1960, 560, 270, 250, "ALGAE REACTOR", ("Chlorella \u00b7 9 tubes", "12 in \u00d7 2.4 m",
    "55 thin LED rods/tube", "1,406 L \u00b7 41.6 kW LED"), C["algae"])
box("harv", 2300, 560, 200, 110, "HARVEST", ("centrifuge", "keeps 1 g/L"), C["algae"])
box("dryer", 2300, 700, 200, 110, "FOOD DRYER", ("paste \u2192", "dry powder"), C["algae"])
pill("algp", 2400, 905, 108, 54, "0.4 kg/d", "algae powder", C["algae"])
box("food", 1280, 1285, 320, 115, "CREW FOOD", ("algae powder +", "salad, fruit, tubers, grain"), C["crop"])

# crops panel
R["crops"] = (2000, 1000, 500, 270)
A(f'<rect x="2000" y="1000" width="500" height="270" rx="18" fill="#f1fbf3" stroke="{C["crop"]}" stroke-width="4"/>')
A(f'<text x="2250" y="1046" text-anchor="middle" font-size="30" font-weight="700" fill="{INK}">HYDROPONIC CROPS</text>')
A(f'<text x="2250" y="1076" text-anchor="middle" font-size="19" fill="{MUT}">stacked racks, LED lit \u00b7 fed from the recombined liquor</text>')
for i, (nm, sub) in enumerate([("NFT film", "grain, leaves"), ("Deep water", "legume, fruit"), ("Deep bed", "tubers")]):
    bx = 2016 + i * 162
    A(f'<rect x="{bx}" y="1098" width="148" height="78" rx="12" fill="#ffffff" stroke="{C["crop"]}" stroke-width="2.5"/>')
    A(f'<text x="{bx+74}" y="1129" text-anchor="middle" font-size="21" font-weight="700" fill="{INK}">{nm}</text>')
    A(f'<text x="{bx+74}" y="1155" text-anchor="middle" font-size="17" fill="{MUT}">{sub}</text>')
A(f'<text x="2250" y="1210" text-anchor="middle" font-size="20" fill="{MUT}">ship: 30 m\u00b2 of canopy on 6.3 m\u00b2 of floor</text>')
A(f'<text x="2250" y="1242" text-anchor="middle" font-size="20" fill="{MUT}">Moon: 67 m\u00b2 per person, all of the food</text>')

# ---------------------------------------------------------------- arrows ----
ar([(135, 114), (135, 470)], C["o2"], "O\u2082 in", 103, 300, "end")
ar([(185, 470), (185, 114)], C["co2"], "CO\u2082 out", 217, 300, "start")
ar([Rt("crew", -60), (295, 530), (295, 235), L("urine")], C["urine"], "urine", 318, 150, "start")
ar([Rt("crew", 60), (310, 650), (310, 470), L("feed")], C["feed"], "feces + trash", 272, 690, "start")
ar([Rt("urine"), L("nitr")], C["urine"])
ar([Rt("nitr"), L("strip")], C["nitr"], "nitrified urine", 945, 152)
ar([Rt("strip"), (1245, 235), (1245, 140), (1585, 140), (1585, 470), L("recomb")], C["nitr"])
ar([Rt("feed"), L("ad1")], C["feed"])
ar([Rt("ad1"), L("ad2")], C["feed"])
ar([Rt("ad2"), L("dewat")], C["dig"])
ar([Rt("dewat"), L("recomb")], C["dig"], "digestate", 1570, 448)
ar([T("ad2"), (1100, 345), (1425, 345), B("gas")], C["gas"], "biogas", 1240, 334)
ar([Rt("gas"), L("ch4")], C["gas"])
ar([B("dewat"), (1405, 590), (1100, 590), T("pyro")], C["solid"], "cake", 1252, 578)
ar([L("pyro"), (780, 725), B("ad1")], C["solid"], "char back to AD2", 958, 660, "end")
ar([Rt("pyro"), L("char")], C["solid"])
ar([B("recomb"), T("past")], C["dig"])
ar([Rt("past"), L("algae")], C["dig"])
ar([B("past"), T("water")], C["water"])
ar([L("water"), Rt("wpill")], C["water"])
ar([B("water"), T("fert")], C["dig"])
ar([L("fert"), Rt("npk")], C["dig"])
ar([T("algae"), (2095, 114)], C["o2"], "O\u2082 5.2 kg/day", 2112, 400, "start")
ar([(2270, 114), (2270, 685), Rt("algae")], C["co2"], "CO\u2082", 2296, 400, "start")
ar([Rt("algae", -70), L("harv")], C["algae"])
ar([B("harv"), T("dryer")], C["algae"])
ar([B("dryer"), T("algp")], C["algae"])
ar([Rt("recomb"), (1940, 470), (1940, 1135), L("crops")], C["dig"], "nutrient solution", 1928, 985, "end")
ar([T("crops"), (2250, 975), (1905, 975), (1905, 114)], C["o2"], "O\u2082", 1872, 300, "end")
ar([(2535, 114), (2535, 1135), Rt("crops")], C["co2"], "CO\u2082", 2512, 300, "end")
ar([L("algp"), (1970, 905), (1970, 1240), (1440, 1240), T("food")], C["algae"])
ar([B("crops", -170), (2080, 1342), Rt("food")], C["crop"], "edible harvest", 2070, 1318, "end")
ar([L("food"), (160, 1342), B("crew")], C["crop"], "to the crew", 700, 1322)
ar([B("crops", 170), (2420, 1422), (1240, 1422), (1240, 635), (455, 635), B("feed")], C["feed"],
   "inedible stalks and leaves \u2192 digesters", 1860, 1410)

# ---------------------------------------------------------------- legend ----
R["legend"] = (330, 880, 850, 330)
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

# ---------------------------------------------------------------- checks ----
def check():
    bad = []
    names = list(R)
    def inside(p, r, pad=0):
        x, y, w, h = r
        return x + pad < p[0] < x + w - pad and y + pad < p[1] < y + h - pad
    for i, a in enumerate(names):
        for b in names[i+1:]:
            ax, ay, aw, ah = R[a]; bx, by, bw, bh = R[b]
            if ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
                bad.append(f"shapes overlap: {a} / {b}")
    for pts in ARROWS:
        ends = {pts[0], pts[-1]}
        for s, e in zip(pts, pts[1:]):
            for t in range(1, 40):
                p = (s[0] + (e[0]-s[0])*t/40, s[1] + (e[1]-s[1])*t/40)
                for n, r in R.items():
                    if inside(p, r, 4) and not any(inside(q, r, -6) or
                            (r[0]-6 <= q[0] <= r[0]+r[2]+6 and r[1]-6 <= q[1] <= r[1]+r[3]+6) for q in ends):
                        bad.append(f"arrow {pts[0]}->{pts[-1]} crosses {n}")
                        break
                else:
                    continue
                break
    for lab, lx, ly, an, fs in LABELS:
        wdt = 0.52 * fs * len(lab)
        x0 = {"middle": lx - wdt/2, "start": lx, "end": lx - wdt}[an]
        lb = (x0, ly - fs, wdt, fs * 1.25)
        for n, r in R.items():
            if lb[0] < r[0]+r[2] and r[0] < lb[0]+lb[2] and lb[1] < r[1]+r[3] and r[1] < lb[1]+lb[3]:
                bad.append(f"label '{lab}' overlaps {n}")
    seen = set()
    return [b for b in bad if not (b in seen or seen.add(b))]

problems = check()
import os
HERE = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(HERE, 'system_diagram.svg')
open(out, 'w').write('\n'.join(o))
print(f"wrote {out}\n{len(problems)} problems")
for p in problems:
    print("  -", p)
