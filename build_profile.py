"""Builds the animated SVGs on the profile page.

    python build_profile.py          # everything
    python build_profile.py city     # only the contribution skyline (what the daily workflow runs)

The night city and the man on the ledge are 3D renders made by art/scene.html (open it in a
browser). This script embeds them in SVG and adds the motion: traffic, windows, beacons, clouds.
The skyline needs a GITHUB_TOKEN environment variable to read the contribution calendar.
"""
import base64
import json
import math
import os
import random
import sys
import urllib.request
from datetime import date
from pathlib import Path

USER = "animeshy071-web"
HERE = Path(__file__).resolve().parent
ART, OUT = HERE / "art", HERE / "assets" / "night"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
CALM = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def n(v, d=1):
    s = f"{v:.{d}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def embed(name):
    return "data:image/webp;base64," + base64.b64encode((ART / name).read_bytes()).decode()


# ---------------------------------------------------------------- the hero camera, matching art/scene.html
CP, CT, FOV = (0, 191.25, -4.3), (.42, 190.98, 0), 37
CELL = 52
TOWERS = [(-5, 29, 318), (-2, 36, 262), (4, 33, 285), (-9, 25, 236), (8, 24, 228), (-14, 38, 250), (13, 40, 246), (2, 48, 300)]


def norm(v):
    m = math.sqrt(sum(a * a for a in v))
    return tuple(a / m for a in v)


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def project(p, w, h):
    f = norm(tuple(a - b for a, b in zip(CT, CP)))
    r = norm(cross((0, 1, 0), f))
    u = cross(f, r)
    d = tuple(a - b for a, b in zip(p, CP))
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    z = dot(d, f)
    k = h / 2 / math.tan(math.radians(FOV / 2)) / z
    return w / 2 + dot(d, r) * k, h / 2 - dot(d, u) * k, k


def pcg(v):
    v &= 0xFFFFFFFF
    s = (v * 747796405 + 2891336453) & 0xFFFFFFFF
    w = (((s >> ((s >> 28) + 4)) ^ s) * 277803737) & 0xFFFFFFFF
    return (w >> 22) ^ w


def h2(x, z, k):
    return pcg(x + 5000 + pcg(z + 5000 + pcg(k + 5000))) / 4294967295


# ---------------------------------------------------------------- hero
TITLE = {"A": ("M0 100L38 0L76 100M14 64H62", 76), "N": ("M0 100V0L66 100V0", 66), "I": ("M0 0V100", 0),
         "M": ("M0 100V0L42 70L84 0V100", 84), "E": ("M52 0H0V100H52M0 48H44", 52),
         "S": ("M57 17C51 5 41 0 30 0C13 0 4 10 4 24C4 39 15 44 31 49C48 54 60 61 60 77C60 91 47 100 31 100C16 100 5 94 0 81", 60),
         "H": ("M0 0V100M66 0V100M0 48H66", 66)}


def hero():
    W, H, IW, IH = 1600, 900, 1656, 931.5         # the city is slightly larger than the frame so it can drift
    ox, oy = (W - IW) / 2, (H - IH) / 2
    rnd = random.Random(11)

    def at(x, y, z):
        px, py, k = project((x, y, z), IW, IH)
        return px + ox, py + oy, k

    css = ["@keyframes pan{from{transform:translateX(-20px)}to{transform:translateX(20px)}}.pan{animation:pan 38s ease-in-out infinite alternate}",
           "@keyframes near{from{transform:translateX(5px)}to{transform:translateX(-5px)}}.near{animation:near 38s ease-in-out infinite alternate}"]

    # Traffic: headlights come towards us on the left of the avenue, tail lights leave on the right.
    cars = ""
    for i, lane in enumerate((-16, -12, -8, -4, 4, 8, 12, 16)):
        out = lane > 0
        z0, z1, steps = 3000, 520, 14
        fr = []
        for s in range(steps + 1):
            q = s / steps
            z = z0 + (z1 - z0) * q
            x, y, k = at(lane, 1, z)
            p = (1 - q if out else q) * 100
            fr.append((p, f"{n(p)}%{{transform:translate({n(x)}px,{n(y)}px) scale({n(k * 1.15, 2)});opacity:{0 if s in (0,) else 1}}}"))
        css.append(f"@keyframes v{i}{{{''.join(c for _, c in sorted(fr))}}}")
        for j in range(4):
            dur = 21 + (i * 7) % 9
            x, y, k = at(lane, 1, 620 + 260 * j + 40 * i)
            cars += (f'<circle r="2.1" fill="url(#{"tail" if out else "head"})" transform="translate({n(x)} {n(y)}) scale({n(k * 1.15, 2)})" '
                     f'style="animation:v{i} {dur}s {n(-dur * (j + rnd.random() * .7) / 4)}s linear infinite"/>')

    beacons = ""
    for i, (cx, cz, h) in enumerate(TOWERS):
        x = cx * CELL + (h2(cx, cz, 14) - .5) * 5
        z = cz * CELL + (h2(cx, cz, 15) - .5) * 5
        px, py, _ = at(x, h * 1.17, z)
        if -10 < px < W + 10 and (cx, cz) != (13, 40):  # that tower stands behind another one
            beacons += f'<circle class="bc" style="animation-delay:-{n(i * .83, 2)}s" cx="{n(px)}" cy="{n(py)}" r="9" fill="url(#red)"/>'

    windows = ""
    for i, (x, y, r, g, b) in enumerate(json.loads((ART / "lights.json").read_text())):
        px, py = x / 2400 * IW + ox, y / 1350 * IH + oy
        style = f'style="animation-duration:{n(rnd.uniform(5, 17))}s;animation-delay:-{n(rnd.uniform(0, 17))}s"'
        if i % 2:
            windows += f'<circle class="gl" {style} cx="{n(px)}" cy="{n(py)}" r="{n(rnd.uniform(5, 8))}" fill="url(#lamp)" opacity=".3"/>'
        else:
            windows += f'<rect class="of" {style} x="{n(px - 3)}" y="{n(py - 2.6)}" width="6" height="5.2" rx="1" fill="#0b0c14" opacity="0"/>'

    stars = "".join(f'<circle class="st" style="animation-delay:-{n(rnd.uniform(0, 7))}s" cx="{rnd.randint(20, 1580)}" cy="{rnd.randint(14, 230)}" r="{rnd.choice((1, 1.3, 1.8))}"/>' for _ in range(34))
    clouds = "".join(f'<ellipse class="cl" style="animation-duration:{d}s;animation-delay:-{o}s" cx="0" cy="{y}" rx="{rx}" ry="{ry}" fill="url(#mist)" opacity="{a}"/>'
                     for y, rx, ry, d, o, a in ((150, 430, 34, 150, 20, .5), (232, 560, 30, 190, 120, .55), (96, 340, 22, 170, 80, .35), (345, 620, 40, 130, 60, .45)))
    css += ["@keyframes bc{0%,55%,100%{opacity:.12}12%,30%{opacity:1}}.bc{animation:bc 2.6s ease-in-out infinite}",
            "@keyframes gl{0%,100%{opacity:.05}50%{opacity:.75}}.gl{animation:gl 8s ease-in-out infinite}",
            "@keyframes of{0%,52%{opacity:0}53%,96%{opacity:.88}97%,100%{opacity:0}}.of{animation:of 12s linear infinite}",
            "@keyframes st{50%{opacity:.1}}.st{animation:st 5s ease-in-out infinite}",
            "@keyframes cl{from{transform:translateX(-650px)}to{transform:translateX(2250px)}}.cl{animation:cl 150s linear infinite}",
            "@keyframes fly{from{transform:translate(1660px,196px)}to{transform:translate(-60px,92px)}}.fly{animation:fly 70s -22s linear infinite}",
            "@keyframes bl{0%,8%{opacity:1}14%,100%{opacity:.08}}.bl{animation:bl 1.4s linear infinite}",
            "@keyframes sh{0%,91%{transform:translate(0,0);opacity:0}92%{opacity:1}96.5%,100%{transform:translate(-330px,118px);opacity:0}}.sh{animation:sh 17s 3s ease-in infinite}",
            "@keyframes sm{0%{transform:translateY(6px) scaleY(.6);opacity:0}35%{opacity:.5}100%{transform:translate(5px,-40px) scaleY(1.25);opacity:0}}.sm{transform-box:fill-box;transform-origin:50% 100%;animation:sm 4.8s ease-out infinite}",
            "@keyframes ti{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}.ti{animation:ti 1.6s ease-out backwards}", CALM]

    x, title = 92, ""
    for i, c in enumerate("ANIMESH"):
        d, w = TITLE[c]
        title += f'<g class="ti" style="animation-delay:{n(.25 + i * .13, 2)}s"><path d="{d}" transform="translate({n(x)} 84) scale(.86)"/></g>'
        x += (w + 46) * .86
    mx, my = 0, 0
    f = project((1.52, 190 + .12, -.10), W, H)
    mx, my = f[0], f[1]
    steam = "".join(f'<path class="sm" style="animation-delay:-{n(k * 1.6)}s" d="M{n(mx - 5 + k * 5)} {n(my)}c-7 -10 7 -18 0 -30s5 -16 1 -24" opacity=".25"/>' for k in range(3))

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Animesh. Just living. A man sits on the edge of a rooftop at night, looking out over a glowing city under a full moon.">
<style>{"".join(css)}</style>
<defs><clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath>
<radialGradient id="head"><stop stop-color="#fff"/><stop offset=".3" stop-color="#fff1d6" stop-opacity=".9"/><stop offset="1" stop-color="#ffd9a0" stop-opacity="0"/></radialGradient>
<radialGradient id="tail"><stop stop-color="#ffb09a"/><stop offset=".3" stop-color="#ff3d22" stop-opacity=".9"/><stop offset="1" stop-color="#ff2a10" stop-opacity="0"/></radialGradient>
<radialGradient id="red"><stop stop-color="#ffd0c4"/><stop offset=".18" stop-color="#ff3b2f"/><stop offset="1" stop-color="#ff2010" stop-opacity="0"/></radialGradient>
<radialGradient id="lamp"><stop stop-color="#ffe2b0"/><stop offset=".3" stop-color="#ffb560" stop-opacity=".6"/><stop offset="1" stop-color="#ff9a3c" stop-opacity="0"/></radialGradient>
<radialGradient id="mist"><stop stop-color="#8fa3cf" stop-opacity=".34"/><stop offset=".5" stop-color="#7c8dba" stop-opacity=".14"/><stop offset="1" stop-color="#7c8dba" stop-opacity="0"/></radialGradient>
<linearGradient id="shoot" x2="1"><stop stop-color="#fff"/><stop offset="1" stop-color="#cfe0ff" stop-opacity="0"/></linearGradient></defs>
<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="#07090f"/>
<g class="pan"><image href="{embed("city.webp")}" x="{n(ox)}" y="{n(oy, 2)}" width="{IW}" height="{IH}"/>
<g fill="#dfe8ff">{stars}</g>{windows}{cars}{beacons}</g>
{clouds}<g class="sh" opacity="0"><path d="M720 40L812 7" stroke="url(#shoot)" stroke-width="2.4" stroke-linecap="round"/></g>
<g class="fly" transform="translate(1180 167)"><circle r="1.6" fill="#fff"/><circle class="bl" cx="7" r="6" fill="url(#red)"/></g>
<g class="near"><image href="{embed("man.webp")}" x="-8" y="-4.5" width="1616" height="909"/><g fill="none" stroke="#dbe4f5" stroke-width="3" stroke-linecap="round">{steam}</g></g>
<g fill="none" stroke="#f4f1ea" stroke-width="7.5" stroke-linejoin="round" stroke-linecap="round">{title}</g>
<g class="ti" style="animation-delay:1.5s"><text x="90" y="220" font-family="{SANS}" font-size="29" fill="#d5d9e6">just living.</text></g>
</g></svg>'''


# ---------------------------------------------------------------- contribution skyline
def fetch_weeks():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set, so the contribution calendar cannot be read.")
    query = ("query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions "
             "weeks{contributionDays{date contributionCount}}}}}}")
    req = urllib.request.Request("https://api.github.com/graphql",
                                 json.dumps({"query": query, "variables": {"u": USER}}).encode(),
                                 {"Authorization": f"Bearer {token}", "User-Agent": "profile-city"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        sys.exit(f"GitHub returned an error: {data['errors']}")
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [(w["contributionDays"][0]["date"], sum(d["contributionCount"] for d in w["contributionDays"])) for w in cal["weeks"]]
    return cal["totalContributions"], weeks


def far_towers(base, lo, hi, seed, W):
    rnd, d, x = random.Random(seed), "", -10
    while x < W + 10:
        w, h = rnd.randint(26, 64), rnd.randint(lo, hi)
        d += f"M{x} {base}V{base - h}H{x + w}V{base}Z"
        if rnd.random() > .6:
            d += f"M{x + 8} {base - h}V{base - h - rnd.randint(8, 22)}H{x + w - 10}V{base - h}Z"
        if rnd.random() > .75:
            d += f"M{x + w // 2 - 1} {base - h}v-34h2v34z"
        x += w + rnd.randint(-6, 5)
    return d


def city(total, weeks):
    W, H, BASE, LEFT = 1600, 560, 372, 48
    slot = (W - 2 * LEFT) / len(weeks)
    best = max(c for _, c in weeks)
    cols = 2 if best <= 40 else 3 if best <= 90 else 4
    floor = min(16, 262 / max(1, math.ceil(best / cols)))
    bw, LOOP = slot - 3, 18
    css, shape, blocks, months, seen, note = "", "", "", "", None, ""
    rnd = random.Random(5)
    for i, (day, c) in enumerate(weeks):
        x = LEFT + i * slot
        floors = math.ceil(c / cols)
        top = BASE - floors * floor - (12 if c else 9 + rnd.randint(0, 9))
        shape += f"M{n(x)} {BASE}V{n(top)}H{n(x + bw)}V{BASE}Z"
        if c:
            ww = (bw - 6 - (cols - 1) * 3) / cols
            d = "".join(f"M{n(x + 3 + (k % cols) * (ww + 3))} {n(BASE - 6 - (k // cols + 1) * floor + 2.5)}h{n(ww)}v{n(floor - 4.5)}h-{n(ww)}z" for k in range(c))
            a = 4 + i / len(weeks) * 46
            css += f"@keyframes l{i}{{0%,{n(a)}%{{opacity:.1}}{n(a + 2)}%,96%{{opacity:1}}100%{{opacity:.1}}}}.l{i}{{animation:l{i} {LOOP}s linear infinite}}"
            blocks += f'<path class="l{i}" d="{d}"/>'
            if c == best and not note:
                end = x > W / 2
                note = (f'<text x="{n(x - 14 if end else x + bw + 14)}" y="{n(top + 20)}" text-anchor="{"end" if end else "start"}" font-size="22" fill="#e9dcc6">'
                        f'Best week: {c}</text>')
        m = date.fromisoformat(day)
        if m.month != seen and (seen is not None or m.day <= 7) and x < W - 70:
            months += f'<text x="{n(x)}" y="{BASE + 34}">{m.strftime("%b")}</text>'
        seen = m.month

    stars = "".join(f'<circle class="s" style="animation-delay:-{n(rnd.uniform(0, 6))}s" cx="{rnd.randint(10, 1590)}" cy="{rnd.randint(10, 190)}" r="{rnd.choice((1, 1.3, 1.8))}" opacity="{rnd.choice((.4, .6, .9))}"/>' for _ in range(60))
    css += ("@keyframes s{50%{opacity:.1}}.s{animation:s 5.5s ease-in-out infinite}"
            "@keyframes w{from{transform:translateX(0)}to{transform:translateX(-80px)}}.w{animation:w 7s linear infinite}" + CALM)
    ripples = "".join(f'M{x} {y}h{l}' for y, l, o in ((390, 46, 0), (404, 30, 36), (421, 54, 12), (440, 36, 50), (462, 60, 24), (488, 40, 8), (518, 56, 44))
                      for x in range(o - 80, W + 80, 80))
    plural = "contribution" if total == 1 else "contributions"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{total} {plural} in the last year, drawn as a night skyline. Each building is a week and each lit window is one contribution. Best week: {best}.">
<style>{css}</style>
<defs><clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath>
<linearGradient id="k" x2="0" y2="1"><stop stop-color="#05070d"/><stop offset=".6" stop-color="#0d1120"/><stop offset="1" stop-color="#2a1a17"/></linearGradient>
<linearGradient id="t" x2="0" y2="1"><stop stop-color="#1a2133"/><stop offset="1" stop-color="#241a1d"/></linearGradient>
<linearGradient id="u" x2="0" y2="1"><stop stop-color="#121726"/><stop offset="1" stop-color="#17131a"/></linearGradient>
<linearGradient id="a" gradientUnits="userSpaceOnUse" x1="0" y1="{BASE - 270}" x2="0" y2="{BASE}"><stop stop-color="#ffe3b3"/><stop offset="1" stop-color="#f3a04a"/></linearGradient>
<linearGradient id="v" x2="0" y2="1"><stop stop-color="#07090f" stop-opacity=".35"/><stop offset=".8" stop-color="#07090f" stop-opacity=".97"/></linearGradient>
<filter id="b" x="-2%" y="-5%" width="104%" height="110%"><feGaussianBlur stdDeviation="1.2 4"/></filter></defs>
<g clip-path="url(#c)" font-family="{SANS}"><rect width="{W}" height="{BASE}" fill="url(#k)"/><g fill="#dfe8ff">{stars}</g>
<path d="{far_towers(BASE, 70, 190, 3, W)}" fill="url(#t)" opacity=".55"/><path d="{far_towers(BASE, 30, 120, 8, W)}" fill="url(#u)"/>
<path d="{shape}" fill="#06080d" stroke="#2b3347" stroke-width="1"/><g fill="url(#a)">{blocks}</g>{note}
<rect y="{BASE}" width="{W}" height="{H - BASE}" fill="#07090f"/>
<g transform="matrix(1 0 0 -.62 0 {n(BASE * 1.62)})" opacity=".5" filter="url(#b)"><path d="{shape}" fill="#0b0e17"/><g fill="url(#a)">{blocks}</g></g>
<rect y="{BASE}" width="{W}" height="{H - BASE}" fill="url(#v)"/>
<path class="w" d="{ripples}" stroke="#07090f" stroke-width="2.6" opacity=".8"/>
<path d="M0 {BASE}H{W}" stroke="#4a3327" stroke-width="1.5"/>
<g font-size="21" fill="#8f97ab">{months}</g>
<text x="48" y="496" font-size="58" font-weight="650" fill="#f6f3ec">{total}</text>
<text x="{48 + 36 * len(str(total)) + 16}" y="474" font-size="27" fill="#e6e8ee">{plural} in the last year</text>
<text x="{48 + 36 * len(str(total)) + 16}" y="506" font-size="22" fill="#8f97ab">Each building is a week. Each lit window is one contribution.</text>
</g></svg>'''


def save(name, svg):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
    print(f"{name}: {len(svg.encode()) / 1024:.0f} KB")


if __name__ == "__main__":
    if "city" not in sys.argv[1:]:
        save("hero.svg", hero())
    save("city.svg", city(*fetch_weeks()))
