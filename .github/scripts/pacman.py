#!/usr/bin/env python3
"""Generate an arcade-style Pac-Man contribution graph (animated SVG).

Every day in the last year is a pellet: bigger/brighter = more contributions, and
your best days are glowing power pellets. Pac-Man chomps through the maze row by
row eating them, chased by four ghosts. Pure SVG/SMIL, so it plays when embedded
with <img> on a GitHub profile. Standard library only.

  pacman.py [--out assets/pacman.svg]       real data (needs GITHUB_TOKEN)
  pacman.py --mock [--out path]             random data for local testing
"""
import argparse
import json
import math
import os
import random
import urllib.request

USER = os.environ.get("GH_USER", "Aaditya514")
TOKEN = os.environ.get("GITHUB_TOKEN")

W, H = 1000, 330
PX, PY = 17.2, 27.0          # pellet pitch
PR = 11.0                    # Pac-Man radius
SPEED = 330.0                # px / second
READY = 1.4                  # "READY!" pause at loop start
HOLD = 2.4                   # pause at loop end
GHOSTS = [("#FF4D4D", 74), ("#FFB8DE", 118), ("#61DAFB", 162), ("#FFB347", 206)]  # colour, lag in px
YEL = "#FFE135"
WALL = "#3B5BFF"
DOT = [("#33405e", 1.7), ("#1b97c0", 2.8), ("#61DAFB", 3.6), ("#A78BFA", 4.4), ("#F472B6", 6.0)]
TXT, MUT = "#E6EDF3", "#8B949E"
FONT = "'JetBrains Mono','Fira Code','SF Mono',Menlo,Consolas,'DejaVu Sans Mono',monospace"
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def fetch():
    q = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
      totalContributions weeks{contributionDays{contributionCount contributionLevel weekday}}}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": q, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": "pacman-graph"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    cells = {}
    for wi, w in enumerate(cal["weeks"]):
        for d in w["contributionDays"]:
            cells[(wi, d["weekday"])] = LEVELS[d["contributionLevel"]]
    return len(cal["weeks"]), cells, cal["totalContributions"]


def mock():
    random.seed(11)
    n, cells, total = 53, {}, 0
    for i in range(n):
        for j in range(7):
            if i == n - 1 and j > 3:
                continue
            c = 0 if random.random() < 0.5 else random.choice([1, 2, 3, 5, 8, 14])
            cells[(i, j)] = 0 if c == 0 else 1 if c < 2 else 2 if c < 4 else 3 if c < 8 else 4
            total += c
    return n, cells, total


def f(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def pac_d(a, r=PR):
    x, y = r * math.cos(a), r * math.sin(a)
    return f"M0 0 L{f(x)} {f(-y)} A{r} {r} 0 1 0 {f(x)} {f(y)} Z"


def ghost_d(shift):
    a, b = (11, 7.3) if shift == 0 else (7.3, 11)
    return (f"M-11 {a} V-1 A11 11 0 0 1 11 -1 V{a} L7.33 {b} L3.67 {a} L0 {b} L-3.67 {a} L-7.33 {b} Z")


def build(n_weeks, cells, total):
    span_x = PX * (n_weeks - 1)
    x0 = (W - span_x) / 2
    y0 = 92.0
    pos = lambda i, j: (x0 + PX * i, y0 + PY * j)

    # route: row by row, alternating direction (like eating a maze)
    order, row_start = [], {}
    for j in range(7):
        cols = [i for i in range(n_weeks) if (i, j) in cells]
        if j % 2:
            cols.reverse()
        row_start[j] = len(order)
        order += [(i, j) for i in cols]
    pts = [pos(i, j) for i, j in order]
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    L = cum[-1]
    d_path = "M" + " L".join(f"{f(x)} {f(y)}" for x, y in pts)

    dmax = max(g[1] for g in GHOSTS)
    t_end = READY + (L + dmax) / SPEED
    T = t_end + HOLD
    tn = lambda t: min(1.0, max(0.0, t / T))

    # ---- pellets
    pellets = []
    for (i, j), lvl in sorted(cells.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        x, y = pos(i, j)
        col, r = DOT[lvl]
        k = order.index((i, j)) if False else None
        pellets.append((i, j, x, y, col, r, lvl))
    idx_of = {c: k for k, c in enumerate(order)}
    pel = []
    for i, j, x, y, col, r, lvl in pellets:
        te = READY + cum[idx_of[(i, j)]] / SPEED
        kt = f"0;{tn(te):.4f};{tn(T - .7):.4f};1"
        eat = f'<animate attributeName="opacity" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" keyTimes="{kt}" values="1;0;1;1"/>'
        if lvl == 4:
            pel.append(
                f'<circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="{col}" filter="url(#glow)">{eat}'
                f'<animate attributeName="r" values="{r};{r - 1.6};{r}" dur=".7s" repeatCount="indefinite"/></circle>'
            )
        else:
            pel.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="{col}">{eat}</circle>')

    # ---- Pac-Man
    open_d, shut_d = pac_d(0.62), pac_d(0.04)
    pac = (
        f'<g filter="url(#glow)"><animateMotion dur="{T:.2f}s" repeatCount="indefinite" rotate="auto" calcMode="linear" '
        f'keyPoints="0;0;1;1" keyTimes="0;{tn(READY):.4f};{tn(READY + L / SPEED):.4f};1" path="{d_path}"/>'
        f'<path fill="{YEL}" d="{open_d}"><animate attributeName="d" dur=".26s" repeatCount="indefinite" '
        f'values="{open_d};{shut_d};{open_d}"/></path></g>'
    )

    # ---- ghosts (chase along the same route, lagging by `lag` px)
    ghosts = []
    for color, lag in GHOSTS:
        t0 = READY + lag / SPEED
        t1 = t0 + L / SPEED
        ev = [(0.0, 1)]
        for j in range(1, 7):
            if j in row_start and row_start[j] < len(order):
                ev.append((READY + (cum[row_start[j]] + lag) / SPEED, 1 if j % 2 == 0 else -1))
        ev = [(t, d) for k, (t, d) in enumerate(ev) if k == 0 or t < T]
        kt = ";".join(f"{tn(t):.4f}" for t, _ in ev)

        def eye(sx):
            vals = ";".join(f(sx + d * 1.7) for _, d in ev)
            return (f'<circle cx="{f(sx + 1.7)}" cy="-1.4" r="1.9" fill="#1d3bff"><animate attributeName="cx" calcMode="discrete" '
                    f'dur="{T:.2f}s" repeatCount="indefinite" keyTimes="{kt}" values="{vals}"/></circle>')
        ghosts.append(
            f'<g><animate attributeName="opacity" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" '
            f'keyTimes="0;{tn(t0):.4f};1" values="0;1;1"/>'
            f'<animateMotion dur="{T:.2f}s" repeatCount="indefinite" calcMode="linear" keyPoints="0;0;1;1" '
            f'keyTimes="0;{tn(t0):.4f};{tn(t1):.4f};1" path="{d_path}"/>'
            f'<path fill="{color}" d="{ghost_d(0)}"><animate attributeName="d" dur=".4s" repeatCount="indefinite" '
            f'values="{ghost_d(0)};{ghost_d(1)};{ghost_d(0)}"/></path>'
            f'<ellipse cx="-4" cy="-1.5" rx="3.3" ry="4.1" fill="#fff"/><ellipse cx="4" cy="-1.5" rx="3.3" ry="4.1" fill="#fff"/>'
            f'{eye(-4)}{eye(4)}</g>'
        )

    fade = f"0;{tn(t_end):.4f};{tn(t_end + .5):.4f};{tn(T - .15):.4f};1"
    actors = (
        f'<g><animate attributeName="opacity" dur="{T:.2f}s" repeatCount="indefinite" keyTimes="{fade}" values="1;1;0;0;1"/>'
        f'{"".join(ghosts)}{pac}</g>'
    )

    # ---- frame + chrome
    fx, fy = x0 - 30, y0 - 32
    fw, fh = span_x + 60, PY * 6 + 64
    ready = (
        f'<g><animate attributeName="opacity" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" '
        f'keyTimes="0;{tn(READY - .1):.4f};1" values="1;0;0"/>'
        f'<rect x="{f(W / 2 - 62)}" y="{f(y0 + PY * 3 - 16)}" width="124" height="32" rx="8" fill="#0a0e17" fill-opacity=".92"/>'
        f'<text x="{W / 2}" y="{f(y0 + PY * 3 + 7)}" font-size="21" font-weight="800" letter-spacing="3" fill="{YEL}" text-anchor="middle">READY!'
        f'<animate attributeName="opacity" values="1;1;0;0;1" keyTimes="0;.7;.72;.9;1" dur=".9s" repeatCount="indefinite"/></text></g>'
    )
    lx = W - 262
    legend = "".join(
        f'<circle cx="{lx + 46 + k * 26}" cy="{H - 31}" r="{DOT[k][1] + 1.2 if k < 4 else 7}" fill="{DOT[k][0]}"/>' for k in range(5)
    )
    body = f"""
<rect width="{W}" height="{H}" rx="18" fill="url(#bg)"/>
<rect width="{W}" height="{H}" rx="18" fill="url(#grid)"/>
<text x="30" y="40" font-size="14" fill="{MUT}">// pacman.exe</text>
<circle cx="172" cy="36" r="4" fill="#34D399"><animate attributeName="opacity" values="1;.25;1" dur="1.3s" repeatCount="indefinite"/></circle>
<text x="{W - 30}" y="40" font-size="13" fill="{YEL}" text-anchor="end" letter-spacing="2">1UP <tspan fill="{TXT}">{total:06d}</tspan></text>
<g filter="url(#glow)" fill="none" stroke="{WALL}">
  <rect x="{f(fx)}" y="{f(fy)}" width="{f(fw)}" height="{f(fh)}" rx="26" stroke-width="3.2"/>
  <rect x="{f(fx + 7)}" y="{f(fy + 7)}" width="{f(fw - 14)}" height="{f(fh - 14)}" rx="20" stroke-width="1.2" stroke-opacity=".7"/>
</g>
{"".join(pel)}
{actors}
{ready}
<text x="30" y="{H - 26}" font-size="14" fill="{TXT}">{total}<tspan fill="{MUT}"> contributions in the last year</tspan></text>
<text x="{lx}" y="{H - 26}" font-size="12" fill="{MUT}">Less</text>{legend}
<text x="{lx + 46 + 5 * 26 - 4}" y="{H - 26}" font-size="12" fill="{MUT}">More</text>
"""
    defs = f"""<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#07090f"/><stop offset="1" stop-color="#0d0b1c"/></linearGradient>
<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="{WALL}" fill-opacity=".14"/></pattern>
<filter id="glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="2.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>"""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}">\n'
        f"<defs>{defs}</defs>{body}</svg>\n"
    ), T


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="assets/pacman.svg")
    ap.add_argument("--mock", action="store_true")
    a = ap.parse_args()
    n, cells, total = mock() if a.mock else fetch()
    svg, T = build(n, cells, total)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"wrote {a.out}: {len(svg) // 1024} KB, {total} contributions, loop {T:.1f}s")


if __name__ == "__main__":
    main()
