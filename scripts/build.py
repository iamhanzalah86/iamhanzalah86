#!/usr/bin/env python3
"""Regenerates the Signal Run profile images (assets/*.svg) and README.md from live GitHub data.

Usage:
  python scripts/build.py                      # live data from the GitHub API (needs GH_TOKEN)
  python scripts/build.py --fixture FILE.json  # offline, for testing the layout

Environment:
  GH_TOKEN     token used for the API. A classic personal access token with the read:user scope also counts
               PRIVATE contributions (if your profile setting allows it). The default Actions token counts public ones only.
  GH_USER      your username (default: repository owner, else the USER constant below)
  PROFILE_TAGLINE  one line shown under your name
"""
from __future__ import annotations

import argparse, base64, datetime as dt, html, json, os, sys, urllib.request
from pathlib import Path

USER = "iamhanzalah86"
TAGLINE = "Computer Science student at Riphah, Islamabad."
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

MONO = "ui-monospace,'SF Mono',SFMono-Regular,Menlo,Consolas,'Liberation Mono','Courier New',monospace"
BG, PANEL, LINE, TEAL, DIM, TXT, SEC, YEL = '#04100e', '#0a1a17', '#14403a', '#2dd4bf', '#0e2622', '#e6fffa', '#6b9d95', '#facc15'
LV = {1: '#0f7a68', 2: '#14b08f', 3: '#2be0b0', 4: '#7dffd9'}
LANG_COLORS = {"C++": "#ff4d8d", "Dart": "#14b8a6", "Python": "#3b82f6", "CMake": "#ef4444", "TypeScript": "#2f74c0", "JavaScript": "#f1c40f",
               "Java": "#e76f00", "C": "#7c8aa5", "HTML": "#ff7a59", "CSS": "#8b5cf6", "Assembly": "#9aa0a6", "Shell": "#4ade80", "PowerShell": "#2563eb",
               "Kotlin": "#a97bff", "Swift": "#f05138", "Go": "#00add8", "Rust": "#dea584"}
FALLBACK = ["#f472b6", "#22d3ee", "#a3e635", "#fb923c", "#c084fc"]
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

# ------------------------------------------------------------------ data
QUERY = """
query($login:String!){
  user(login:$login){
    avatarUrl(size:160)
    followers{totalCount}
    contributionsCollection{ contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount contributionLevel } } } }
    repositories(first:100, ownerAffiliations:OWNER, privacy:PUBLIC, isFork:false, orderBy:{field:PUSHED_AT, direction:DESC}){
      totalCount
      nodes{ name description stargazerCount languages(first:8, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name } } } }
    }
  }
  allPublic: user(login:$login){ repositories(privacy:PUBLIC, ownerAffiliations:OWNER){ totalCount } }
}"""


def gql(token: str, login: str) -> dict:
    req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
                                 headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "signal-run-profile"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    if out.get("errors"):
        raise SystemExit(f"GitHub API error: {out['errors']}")
    return out["data"]


def avatar_data_url(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "signal-run-profile"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw, ctype = r.read(), r.headers.get_content_type()
        return f"data:{ctype};base64,{base64.b64encode(raw).decode()}"
    except Exception as e:  # the avatar is optional
        print("avatar download failed:", e, file=sys.stderr)
        return None


def parse(data: dict, avatar: str | None, today: dt.date) -> dict:
    u = data["user"]
    days = {}
    first = None
    for wk in u["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for d in wk["contributionDays"]:
            date = dt.date.fromisoformat(d["date"])
            first = first or date
            days[date] = (LEVELS.get(d["contributionLevel"], 0), d["contributionCount"])
    repos = u["repositories"]["nodes"]
    size = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            size[e["node"]["name"]] = size.get(e["node"]["name"], 0) + e["size"]
    tot = sum(size.values()) or 1
    langs = [(n, round(100 * s / tot)) for n, s in sorted(size.items(), key=lambda x: -x[1])[:5] if round(100 * s / tot) >= 1]
    pool = [r for r in repos if r["name"].lower() != USER.lower()]
    pool.sort(key=lambda r: -r["stargazerCount"])  # stable: keeps recently-pushed order among equal stars
    missions = [(r["name"], r["description"] or "", r["stargazerCount"]) for r in pool[:6]]
    return {"user": USER, "avatar": avatar, "followers": u["followers"]["totalCount"], "repos": data["allPublic"]["repositories"]["totalCount"],
            "stars": sum(r["stargazerCount"] for r in repos), "total": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
            "days": days, "first": first, "last": max(days), "langs": langs, "missions": missions, "today": today}


def from_fixture(path: str) -> dict:
    f = json.load(open(path, encoding="utf-8"))
    days = {dt.date.fromisoformat(k): tuple(v) for k, v in f["days"].items()}
    return {"user": USER, "avatar": None, "followers": f["followers"], "repos": f["repos"], "stars": f["stars"], "total": sum(c for _, c in days.values()),
            "days": days, "first": dt.date.fromisoformat(f["first"]), "last": dt.date.fromisoformat(f["last"]),
            "langs": [tuple(x) for x in f["langs"]], "missions": [tuple(x) for x in f["missions"]], "today": dt.date.fromisoformat(f["today"])}

# ------------------------------------------------------------------ svg helpers
def esc(s): return html.escape(s, quote=True)

CSS = '''
@keyframes tw{0%,100%{opacity:.15}50%{opacity:.9}}
@keyframes flame{0%,100%{transform:scaleX(1);opacity:1}50%{transform:scaleX(.45);opacity:.7}}
@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}
@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes up{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
.st{animation:tw 3.2s ease-in-out infinite}
.fl{transform-box:fill-box;transform-origin:right;animation:flame .25s linear infinite}
.cur{animation:blink 1s steps(1) infinite}
.bar{transform-box:fill-box;transform-origin:left;animation:grow 1.2s cubic-bezier(.2,.7,.2,1) both}
.u{opacity:0;animation:up .7s ease-out forwards}
@media (prefers-reduced-motion:reduce){.st,.ship,.fl,.cur,.bar,.u{animation:none;opacity:1}}
''' + ''.join(f'@keyframes hit{k}{{0%{{fill:{DIM}}}1.5%{{fill:{c}}}100%{{fill:{c}}}}}\n' for k, c in LV.items())


def head(wid, hei, label, extra_css=''):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{wid}" height="{hei}" viewBox="0 0 {wid} {hei}" role="img" aria-label="{esc(label)}">'
            f'<style>{CSS}{extra_css}</style><rect width="{wid}" height="{hei}" rx="16" fill="{BG}"/>'
            f'<rect x=".75" y=".75" width="{wid-1.5}" height="{hei-1.5}" rx="15.5" fill="none" stroke="{LINE}" stroke-width="1.5"/>')


def txt(x, y, s, size=12, fill=TXT, weight=400, ls=0, anchor='start'):
    return f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" font-weight="{weight}" letter-spacing="{ls}" fill="{fill}" text-anchor="{anchor}">{esc(s)}</text>'


def panel(x, y, wd, h): return f'<rect x="{x}" y="{y}" width="{wd}" height="{h}" rx="10" fill="{PANEL}" stroke="{LINE}" stroke-width="1.2"/>'


def stars_bg(n, wid, hei):
    import random
    r = random.Random(7)
    return ''.join(f'<rect class="st" style="animation-delay:{r.random()*3:.2f}s" x="{r.randint(10,wid-10)}" y="{r.randint(8,hei-8)}" width="2" height="2" fill="#7dffd9"/>' for _ in range(n))


def runs(days, last, today):
    ds = sorted(d for d, (_, c) in days.items() if c > 0)
    best = run = 0; prev = None
    for d in ds:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best = max(best, run); prev = d
    cur = 0
    d = last if days.get(last, (0, 0))[1] > 0 else last - dt.timedelta(days=1)  # today may not be over yet
    while days.get(d, (0, 0))[1] > 0:
        cur += 1; d -= dt.timedelta(days=1)
    return cur, best


def color_for(name, i):
    return LANG_COLORS.get(name, FALLBACK[i % len(FALLBACK)])

# ------------------------------------------------------------------ images
def build_hero(D):
    days, first = D["days"], D["first"]
    ncols = (max(days) - first).days // 7 + 1
    P = 16 if ncols <= 53 else 15; cell = P - 3
    GX, GY = 28, 62
    cur, best = runs(days, D["last"], D["today"])
    cells = ''
    for i in range((max(days) - first).days + 1):
        d = first + dt.timedelta(days=i); col, row = i // 7, i % 7
        x, y = GX + col * P, GY + row * P
        lvl, cnt = days.get(d, (0, 0))
        if cnt > 0 and lvl > 0:
            delay = (col * P + 34) / (ncols * P + 34) * 14
            cells += f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{DIM}" style="animation:hit{lvl} 14s linear infinite;animation-delay:{delay:.2f}s"/>'
        else:
            cells += f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{DIM}"/>'
    travel = ncols * P + 1
    css = f'@keyframes fly{{from{{transform:translateX(-34px)}}to{{transform:translateX({travel}px)}}}}.ship{{animation:fly 14s linear infinite}}'
    sy = GY + 3 * P + 6
    ship = (f'<g class="ship"><g transform="translate({GX},{sy-9})"><rect class="fl" x="-12" y="6" width="12" height="6" fill="#fb923c"/><rect class="fl" x="-6" y="7.5" width="6" height="3" fill="#fde047"/>'
            f'<rect x="0" y="6" width="6" height="6" fill="#14b08f"/><rect x="6" y="3" width="12" height="12" fill="{TEAL}"/><rect x="18" y="6" width="12" height="6" fill="#7dffd9"/>'
            f'<rect x="6" y="-1" width="6" height="4" fill="#14b08f"/><rect x="6" y="15" width="6" height="4" fill="#14b08f"/><rect x="13" y="6" width="5" height="6" fill="#04100e"/></g></g>')
    tiles = [("LEVEL", str(D["today"].year)), ("STREAK", f"{cur} DAY" if cur == 1 else f"{cur} DAYS"), ("STARS", str(D["stars"])), ("FOLLOWERS", str(D["followers"]))]
    tl = ''
    for i, (a, b) in enumerate(tiles):
        x = 28 + i * 216
        tl += f'<g class="u" style="animation-delay:{.2+i*.12:.2f}s">' + panel(x, 200, 196, 64) + txt(x + 16, 222, a, 10, SEC, 600, 2) + txt(x + 16, 251, b, 24, TXT, 700) + '</g>'
    cp, cx = '', 118
    for i, (n, _) in enumerate(D["langs"][:4]):
        c = color_for(n, i); wd = len(n) * 9 + 46
        cp += (f'<rect x="{cx}" y="282" width="{wd}" height="28" rx="14" fill="{PANEL}" stroke="{c}" stroke-opacity=".7"/><rect x="{cx+8}" y="288" width="16" height="16" rx="4" fill="{c}"/>'
               + txt(cx + 32, 301, n, 12, TXT, 600))
        cx += wd + 12
    s = head(900, 360, f"Signal Run: a ship flies my real GitHub contribution grid. {D['total']} contributions in the last year.", css) + stars_bg(26, 900, 360)
    s += txt(28, 36, f"SIGNAL RUN · @{D['user'].upper()}", 11, TEAL, 600, 3) + txt(872, 36, f"HI-SCORE {D['total']}", 11, YEL, 700, 2, 'end')
    s += cells + ship + tl + txt(28, 301, 'POWER-UPS', 10, SEC, 600, 2) + cp
    s += txt(28, 338, 'The level is my real contribution grid; the ship hits every busy day.', 11, SEC) + f'<rect class="cur" x="590" y="328" width="7" height="12" fill="{TEAL}"/></svg>'
    return s


def identicon_fallback():
    ident = ["01110", "01010", "10101", "10101", "10001"]
    a = '<rect x="772" y="26" width="104" height="104" rx="16" fill="#f0f0f0" stroke="#2dd4bf" stroke-width="2"/>'
    for r, row in enumerate(ident):
        for c, ch in enumerate(row):
            if ch == '1': a += f'<rect x="{782+c*17}" y="{36+r*17}" width="17" height="17" fill="#86d9ae"/>'
    return a


def build_pilot(D):
    if D["avatar"]:
        av = (f'<clipPath id="av"><rect x="772" y="26" width="104" height="104" rx="16"/></clipPath><image href="{D["avatar"]}" x="772" y="26" width="104" height="104" preserveAspectRatio="xMidYMid slice" clip-path="url(#av)"/>'
              f'<rect x="772" y="26" width="104" height="104" rx="16" fill="none" stroke="{TEAL}" stroke-width="2"/>')
    else:
        av = identicon_fallback()
    tag = os.environ.get("PROFILE_TAGLINE", TAGLINE)
    s = head(900, 156, f"Pilot: {D['user']}") + txt(28, 40, 'PILOT', 10, SEC, 600, 3) + txt(28, 80, D['user'], 30, TXT, 700) + txt(28, 106, tag, 13, '#b6e6dc')
    s += txt(28, 134, f"{D['followers']} followers · {D['repos']} repositories · {D['stars']} stars", 11, SEC) + av + '</svg>'
    return s


def short(s, n): return s if len(s) <= n else s[:n - 1] + '…'


def build_missions(D):
    ms = D["missions"]
    s = head(900, 70 + max(len(ms), 1) * 46, "Missions by stars: " + ", ".join(m[0] for m in ms)) + txt(28, 38, 'MISSIONS · BY STARS', 10, SEC, 600, 3)
    for i, (n, d, st) in enumerate(ms):
        y = 62 + i * 46
        s += f'<g class="u" style="animation-delay:{.1+i*.1:.1f}s"><line x1="28" x2="872" y1="{y}" y2="{y}" stroke="{LINE}"/>'
        s += txt(28, y + 28, f'{i+1:02d}', 10, SEC) + f'<rect x="64" y="{y+13}" width="18" height="18" rx="5" fill="{TEAL}" fill-opacity=".18" stroke="{TEAL}"/><rect x="69" y="{y+18}" width="8" height="8" rx="2" fill="{TEAL}"/>'
        s += txt(94, y + 28, short(n, 26), 13, TXT, 700)
        if d: s += txt(420, y + 28, short(d, 52), 11, SEC)
        s += txt(872, y + 28, f'★ {st}', 11, SEC, 400, 0, 'end') + '</g>'
    return s + '</svg>'


def build_powerups(D):
    lg = D["langs"]; mx = max([p for _, p in lg] or [1])
    s = head(900, 70 + max(len(lg), 1) * 42, "Power-ups: " + ", ".join(f"{n} {p}%" for n, p in lg)) + txt(28, 38, 'POWER-UPS', 10, SEC, 600, 3)
    for i, (n, p) in enumerate(lg):
        y = 62 + i * 42; c = color_for(n, i)
        s += f'<rect x="28" y="{y}" width="22" height="22" rx="5" fill="{c}"/>' + txt(39, y + 16, n[0], 12, '#04100e', 800, 0, 'middle') + txt(62, y + 16, n, 12, TXT, 700)
        s += f'<rect x="170" y="{y+5}" width="620" height="12" rx="6" fill="{DIM}"/><rect class="bar" style="animation-delay:{.2+i*.12:.2f}s" x="170" y="{y+5}" width="{max(620*p/mx,6):.1f}" height="12" rx="6" fill="{c}"/>'
        s += txt(872, y + 16, f'{p}%', 11, SEC, 400, 0, 'end')
    return s + '</svg>'


def build_flight(D):
    days, first = D["days"], D["first"]
    ncols = (max(days) - first).days // 7 + 1; cur, best = runs(days, D["last"], D["today"])
    year = D["today"].year; score = sum(c for d, (_, c) in days.items() if d.year == year)
    s = head(900, 200, f"Flight log: last 26 weeks. Current run {cur} days, best run {best} days, {score} contributions this year.") + txt(28, 38, 'FLIGHT LOG · 26 WEEKS', 10, SEC, 600, 3)
    for i in range((max(days) - first).days + 1):
        d = first + dt.timedelta(days=i); col, row = i // 7, i % 7
        if col < ncols - 26: continue
        lvl, cnt = days.get(d, (0, 0))
        s += f'<rect x="{28+(col-(ncols-26))*16}" y="{60+row*16}" width="13" height="13" rx="2" fill="{LV[lvl] if cnt>0 and lvl>0 else DIM}"/>'
    for j, (a, b) in enumerate([("CURRENT RUN", f"{cur} day" + ("" if cur == 1 else "s")), ("BEST RUN", f"{best} days"), ("SCORE THIS YEAR", str(score))]):
        s += txt(470 + j * 132, 80, a, 10, SEC, 600, 2) + txt(470 + j * 132, 112, b, 22, TXT, 700)
    return s + '</svg>'


def build_readme(D):
    u = D["user"]
    links = ' · '.join(f'[{n}](https://github.com/{u}/{n})' for n, _, _ in D["missions"])
    return f'''<img src="assets/hero.svg" alt="Signal Run: a ship flies my real GitHub contribution grid. {D['total']} contributions in the last year." width="100%">

<img src="assets/pilot.svg" alt="Pilot: {u}. {D['followers']} followers, {D['repos']} repositories, {D['stars']} stars." width="100%">

<img src="assets/missions.svg" alt="Missions by stars: {', '.join(m[0] for m in D['missions'])}" width="100%">

{links}

<img src="assets/powerups.svg" alt="Power-ups: {', '.join(f'{n} {p}%' for n, p in D['langs'])}" width="100%">

<img src="assets/flightlog.svg" alt="Flight log: last 26 weeks of contributions" width="100%">

[GitHub](https://github.com/{u})
'''


def write(D):
    ASSETS.mkdir(parents=True, exist_ok=True)
    for name, fn in [("hero", build_hero), ("pilot", build_pilot), ("missions", build_missions), ("powerups", build_powerups), ("flightlog", build_flight)]:
        (ASSETS / f"{name}.svg").write_text(fn(D), encoding="utf-8")
    (ROOT / "README.md").write_text(build_readme(D), encoding="utf-8", newline="\n")
    cur, best = runs(D["days"], D["last"], D["today"])
    print(f"ok: total={D['total']} streak={cur} best={best} followers={D['followers']} repos={D['repos']} stars={D['stars']} langs={D['langs']}")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--fixture"); a = ap.parse_args()
    global USER
    USER = os.environ.get("GH_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or USER
    if a.fixture:
        D = from_fixture(a.fixture)
    else:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token: raise SystemExit("Set GH_TOKEN (see README of this repo / scripts/build.py).")
        data = gql(token, USER)
        D = parse(data, avatar_data_url(data["user"]["avatarUrl"]), dt.date.today())
    write(D)


if __name__ == "__main__":
    main()
