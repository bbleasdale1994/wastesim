"""Cut-away of the algae reactor: 12-inch tubes, LED rods inside, LED strips outside.
Rod positions are the same hexagonal packing max_rods() uses, not a decorative guess."""
import math
W, H = 2400, 1360
INK, MUT, LINE = "#1d1b31", "#6b6880", "#ded9ea"
GREEN, WALL, ROD, STRIP = "#1baf7a", "#5a5870", "#f0a315", "#e8622a"
CULT = "#d9f2e4"
o = []; A = o.append

# ---- geometry, straight from the model ------------------------------------
D, d, g, Hh = 0.305, 0.015, 0.015, 2.40      # tube id, rod od, rod gap, height (m)
K = 55                                        # rods_per_tube in the current design
pitch = d + g
usable = D - 2 * g - d                        # circle the rod centres must stay inside
pts = []
rows = int(usable / (math.sqrt(3) / 2 * pitch)) + 4
for iy in range(-rows, rows + 1):
    y = iy * math.sqrt(3) / 2 * pitch
    off = (pitch / 2) if iy % 2 else 0.0
    for ix in range(-rows, rows + 1):
        x = ix * pitch + off
        if math.hypot(x, y) <= usable / 2 + 1e-9:
            pts.append((x, y))
pts.sort(key=lambda q: math.hypot(*q))
pts = pts[:K]

A(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
  f'font-family="Calibri, Arial, sans-serif">')
A(f'<rect width="{W}" height="{H}" fill="#fcfbff"/>')
A(f'<text x="70" y="78" font-size="42" font-weight="700" fill="{INK}">Algae reactor: where the light comes from</text>')
A(f'<text x="70" y="118" font-size="23" fill="{MUT}">9.3 tubes of 12 in \u00d7 2.4 m \u00b7 1,406 L of culture \u00b7 '
  f'41.6 kW of LED \u00b7 55 rods inside every tube</text>')

# ---- A: cross-section ------------------------------------------------------
cx, cy, R = 500, 690, 310
S = R / (D / 2)                                # px per metre
A(f'<text x="170" y="214" font-size="27" font-weight="700" fill="{INK}">ONE TUBE, LOOKING DOWN</text>')
# LED strips outside, sitting in the 10 cm gap between tubes
for i in range(24):
    a = i / 24 * 2 * math.pi
    x1, y1 = cx + (R + 16) * math.cos(a), cy + (R + 16) * math.sin(a)
    A(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="11" fill="{STRIP}"/>')
A(f'<circle cx="{cx}" cy="{cy}" r="{R+34}" fill="none" stroke="{STRIP}" stroke-width="2" '
  f'stroke-dasharray="6 8" opacity="0.6"/>')
A(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="{CULT}" stroke="{WALL}" stroke-width="9"/>')
for (x, y) in pts:
    A(f'<circle cx="{cx + x*S:.1f}" cy="{cy + y*S:.1f}" r="{d/2*S:.1f}" fill="{ROD}" stroke="#b9780a" stroke-width="1.5"/>')
# callouts
dy = cy - R - 62
A(f'<line x1="{cx-R}" y1="{dy}" x2="{cx+R}" y2="{dy}" stroke="{INK}" stroke-width="2"/>')
for ex in (cx-R, cx+R):
    A(f'<line x1="{ex}" y1="{dy-11}" x2="{ex}" y2="{dy+11}" stroke="{INK}" stroke-width="2"/>')
    A(f'<line x1="{ex}" y1="{dy}" x2="{ex}" y2="{cy-R*0.93:.0f}" stroke="{INK}" stroke-width="1" stroke-dasharray="4 5"/>')
A(f'<text x="{cx}" y="{dy-18}" text-anchor="middle" font-size="22" font-weight="600" fill="{INK}">30.5 cm inside (12 in)</text>')
rx0, ry0 = max(pts, key=lambda q: q[0] - q[1])       # a rod on the upper right
px0, py0 = cx + rx0 * S, cy + ry0 * S
A(f'<circle cx="{px0:.1f}" cy="{py0:.1f}" r="26" fill="none" stroke="{INK}" stroke-width="2.5"/>')
A(f'<line x1="{px0+24:.0f}" y1="{py0-14:.0f}" x2="{cx+R+70}" y2="{cy-170}" stroke="{INK}" stroke-width="2"/>')
for i, t in enumerate(("1.5 cm LED rod", "in a sealed sleeve", "1.5 cm of culture", "between neighbours")):
    A(f'<text x="{cx+R+80}" y="{cy-172+i*27}" font-size="21" fill="{INK}">{t}</text>')
leg = [("LED rod (inside)", ROD), ("LED strip (outside the wall)", STRIP),
       ("culture", CULT), ("tube wall", WALL)]
for i, (lab, col) in enumerate(leg):
    yy = 1130 + i * 36
    A(f'<rect x="180" y="{yy-16}" width="26" height="22" rx="5" fill="{col}" stroke="{LINE}"/>')
    A(f'<text x="220" y="{yy+2}" font-size="21" fill="{INK}">{lab}</text>')

# ---- B: elevation ----------------------------------------------------------
bx, by, bw, bh = 1150, 300, 210, 740          # 2.4 m tall
A(f'<text x="{bx-72}" y="214" font-size="27" font-weight="700" fill="{INK}">SIDE VIEW</text>')
A(f'<rect x="{bx-72}" y="{by-46}" width="{bw+144}" height="40" rx="8" fill="#eceaf6" stroke="{WALL}" stroke-width="3"/>')
A(f'<text x="{bx+bw/2}" y="{by-18}" text-anchor="middle" font-size="19" fill="{MUT}">gas + harvest header</text>')
A(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="{CULT}" stroke="{WALL}" stroke-width="7"/>')
for i in range(9):                              # rods run the full height
    rx = bx + 16 + i * (bw - 32) / 8
    A(f'<line x1="{rx:.0f}" y1="{by+8}" x2="{rx:.0f}" y2="{by+bh-8}" stroke="{ROD}" stroke-width="7"/>')
for side in (bx - 26, bx + bw + 26):            # outside strips, full height
    A(f'<line x1="{side}" y1="{by}" x2="{side}" y2="{by+bh}" stroke="{STRIP}" stroke-width="9"/>')
A(f'<rect x="{bx-72}" y="{by+bh+6}" width="{bw+144}" height="40" rx="8" fill="#eceaf6" stroke="{WALL}" stroke-width="3"/>')
A(f'<text x="{bx+bw/2}" y="{by+bh+34}" text-anchor="middle" font-size="19" fill="{MUT}">feed + circulation</text>')
A(f'<line x1="{bx-46}" y1="{by}" x2="{bx-46}" y2="{by+bh}" stroke="{INK}" stroke-width="2"/>')
for ey in (by, by + bh):
    A(f'<line x1="{bx-57}" y1="{ey}" x2="{bx-35}" y2="{ey}" stroke="{INK}" stroke-width="2"/>')
A(f'<text x="{bx-66}" y="{by+bh/2}" text-anchor="end" font-size="22" fill="{INK}">2.4 m</text>')
A(f'<text x="{bx-66}" y="{by+bh/2+26}" text-anchor="end" font-size="19" fill="{MUT}">floor to ceiling</text>')
A(f'<text x="{bx-40}" y="{by+bh+110}" font-size="20" fill="{MUT}">152 L of culture per tube</text>')
A(f'<text x="{bx-40}" y="{by+bh+138}" font-size="20" fill="{MUT}">55 rods, each 2.4 m long</text>')

# ---- C: the numbers --------------------------------------------------------
px, py = 1560, 200
A(f'<rect x="{px}" y="{py}" width="760" height="420" rx="18" fill="#ffffff" stroke="{LINE}" stroke-width="3"/>')
A(f'<text x="{px+34}" y="{py+52}" font-size="27" font-weight="700" fill="{INK}">WHERE THE LIT AREA IS</text>')
bar_y = py + 96
tot = 78.82
for lab, val, col in (("Rods inside", 57.54, ROD), ("Tube wall outside", 21.27, STRIP)):
    wbar = val / tot * 640
    A(f'<text x="{px+34}" y="{bar_y-8}" font-size="21" fill="{INK}">{lab}</text>')
    A(f'<rect x="{px+34}" y="{bar_y}" width="640" height="34" rx="6" fill="#f1eff8"/>')
    A(f'<rect x="{px+34}" y="{bar_y}" width="{wbar:.0f}" height="34" rx="6" fill="{col}"/>')
    A(f'<text x="{px+44+wbar:.0f}" y="{bar_y+25}" font-size="20" font-weight="700" fill="{INK}">'
      f'{val:.1f} m\u00b2 \u00b7 {val/tot*100:.0f} %</text>')
    bar_y += 86
rows_t = [("Total lit area", "78.8 m\u00b2"), ("Lit area per m\u00b3 of culture", "56.0 m\u00b2"),
          ("Mean light path through culture", "5.6 cm"), ("LED power per lit m\u00b2", "528 W")]
for i, (k, v) in enumerate(rows_t):
    yy = bar_y + 16 + i * 38
    A(f'<text x="{px+34}" y="{yy}" font-size="21" fill="{MUT}">{k}</text>')
    A(f'<text x="{px+694}" y="{yy}" text-anchor="end" font-size="21" font-weight="700" fill="{INK}">{v}</text>')

# bay plan
A(f'<text x="{px}" y="{py+490}" font-size="27" font-weight="700" fill="{INK}">THE BAY: 9.3 TUBES</text>')
A(f'<text x="{px}" y="{py+524}" font-size="20" fill="{MUT}">10 cm between tubes for the strips and access \u00b7 3.6 m\u00b3</text>')
for i in range(10):
    tx = px + 48 + (i % 5) * 140
    ty = py + 590 + (i // 5) * 150
    faded = ' opacity="0.35"' if i == 9 else ''
    A(f'<circle cx="{tx}" cy="{ty}" r="52" fill="{CULT}" stroke="{WALL}" stroke-width="5"{faded}/>')
    for j in range(14):
        a = j / 14 * 2 * math.pi
        A(f'<circle cx="{tx+38*math.cos(a):.1f}" cy="{ty+38*math.sin(a):.1f}" r="5" fill="{ROD}"{faded}/>')
        A(f'<circle cx="{tx+20*math.cos(a):.1f}" cy="{ty+20*math.sin(a):.1f}" r="5" fill="{ROD}"{faded}/>')
    A(f'<circle cx="{tx}" cy="{ty}" r="5" fill="{ROD}"{faded}/>')
    for j in range(10):
        a = j / 10 * 2 * math.pi
        A(f'<circle cx="{tx+62*math.cos(a):.1f}" cy="{ty+62*math.sin(a):.1f}" r="4" fill="{STRIP}"{faded}/>')
A(f'<text x="{px+48+4*140+70}" y="{py+590+150+90}" text-anchor="end" font-size="19" fill="{MUT}">'
  f'the tenth tube is partly filled: the model sizes by volume, so 9.3 tubes</text>')
A('</svg>')
open('/home/claude/pbr/pbr.svg', 'w').write('\n'.join(o))
print("rods drawn:", len(pts), " (model says 55, max that fit 69)")
