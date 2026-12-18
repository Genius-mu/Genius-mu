#!/usr/bin/env python3
"""Build a custom animated contribution-streak card (assets for the profile README).

Usage:
  GITHUB_TOKEN=... python streak.py --user Genius-mu --out dist/streak.svg
  python streak.py --fake --out streak.svg        # local preview with sample data
No third-party dependencies.
"""
import argparse, datetime as dt, json, os, random, urllib.request
from pathlib import Path

RED = "#ef4444"
HERE = Path(__file__).resolve().parent


# ----------------------------------------------------------------- data
def gql(query, variables, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "streak-card"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        raise SystemExit(f"GraphQL error: {out['errors']}")
    return out["data"]


def fetch_days(user, token):
    created = gql("query($u:String!){user(login:$u){createdAt}}", {"u": user}, token)["user"]["createdAt"]
    start_year = int(created[:4])
    today = dt.datetime.now(dt.timezone.utc)
    q = """query($u:String!,$from:DateTime!,$to:DateTime!){user(login:$u){
      contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
    days = {}
    for y in range(start_year, today.year + 1):
        frm = max(f"{y}-01-01T00:00:00Z", created)
        to = f"{y}-12-31T23:59:59Z" if y < today.year else today.strftime("%Y-%m-%dT%H:%M:%SZ")
        cal = gql(q, {"u": user, "from": frm, "to": to}, token)["user"]["contributionsCollection"]["contributionCalendar"]
        for w in cal["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    return created[:10], days


def fake_days():
    random.seed(7)
    start = dt.date(2025, 7, 18); today = dt.date.today()
    days, d = {}, start
    while d <= today:
        days[d.isoformat()] = 0 if (d < today - dt.timedelta(days=114) and random.random() < .3) else random.randint(1, 90)
        d += dt.timedelta(days=1)
    return start.isoformat(), days


def stats(first, days):
    dates = sorted(days)
    total = sum(days.values())
    longest = cur = 0; l_rng = c_start = None; best = (None, None)
    for ds in dates:
        if days[ds] > 0:
            if cur == 0: c_start = ds
            cur += 1
            if cur > longest: longest, best = cur, (c_start, ds)
        else:
            cur = 0
    # current streak: today may still be empty, so start from yesterday in that case
    i = len(dates) - 1
    if i >= 0 and days[dates[i]] == 0: i -= 1
    cs = 0; end = dates[i] if i >= 0 else None
    while i >= 0 and days[dates[i]] > 0:
        cs += 1; i -= 1
    cur_rng = (dates[i + 1], end) if cs else (None, None)
    return dict(total=total, first=first, current=cs, cur_rng=cur_rng, longest=longest, long_rng=best)


# ----------------------------------------------------------------- render
def fmt(d):
    if not d: return "—"
    x = dt.date.fromisoformat(d)
    return x.strftime("%b ") + str(x.day) + ("" if x.year == dt.date.today().year else x.strftime(", %Y"))


def odometer(value, cx, base, size, cls, delay, uid):
    """Rolling-digit number centred on cx. Each digit scrolls up to its final value."""
    s = f"{value:,}"
    slot, comma = size * 0.62, size * 0.30
    width = sum(comma if ch == "," else slot for ch in s)
    x = cx - width / 2; lh = size * 1.15; parts = []; k = 0
    for ch in s:
        if ch == ",":
            parts.append(f'<text x="{x + comma/2:.1f}" y="{base}" text-anchor="middle" class="{cls}">,</text>')
            x += comma; continue
        d = int(ch)
        stack = "".join(f'<text x="{x + slot/2:.1f}" y="{base + n*lh:.1f}" text-anchor="middle" class="{cls}">{n % 10}</text>'
                        for n in range(0, 10 + d + 1))
        to = -(10 + d) * lh
        parts.append(f'<g style="--to:{to:.1f}px;animation:roll {1.6 + k*0.12:.2f}s cubic-bezier(.15,.85,.25,1) {delay + k*0.06:.2f}s both">{stack}</g>')
        x += slot; k += 1
    return (f'<clipPath id="c{uid}"><rect x="{cx - width/2 - 6:.1f}" y="{base - size*0.9:.1f}" width="{width + 12:.1f}" height="{size*1.12:.1f}"/></clipPath>'
            f'<g clip-path="url(#c{uid})">{"".join(parts)}</g>')


def render(s):
    fonts = json.loads((HERE / "fonts.json").read_text())
    W, H = 1000, 300
    cols = [W * 0.18, W * 0.5, W * 0.82]
    R = 74; cy = 140; C = 2 * 3.14159 * R
    today = "Present"
    flame = ("M0 -22 C 9 -12 14 -4 12 6 C 10 15 3 20 0 20 C -3 20 -10 15 -12 6 C -14 -4 -6 -9 -3 -16 "
             "C -2 -9 2 -6 4 -8 C 6 -11 3 -17 0 -22 Z")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img"
 aria-label="{s['total']:,} total contributions, current streak {s['current']} days, longest streak {s['longest']} days">
<defs><style>
@font-face{{font-family:'SB';font-weight:700;src:url(data:font/woff;base64,{fonts['bold']}) format('woff')}}
@font-face{{font-family:'SM';font-weight:500;src:url(data:font/woff;base64,{fonts['medium']}) format('woff')}}
.fg{{fill:#0d1117}} .mute{{fill:#57606a}} .faint{{fill:#8c959f}} .rule{{stroke:#d0d7de}} .track{{stroke:#eaeef2}}
@media (prefers-color-scheme: dark){{.fg{{fill:#f0f6fc}} .mute{{fill:#9198a1}} .faint{{fill:#6e7681}} .rule{{stroke:#30363d}} .track{{stroke:#21262d}}}}
.big{{font:700 52px 'SB','Inter Display',Inter,'Segoe UI',Helvetica,Arial,sans-serif;font-feature-settings:'tnum'}}
.huge{{font:700 50px 'SB','Inter Display',Inter,'Segoe UI',Helvetica,Arial,sans-serif;font-feature-settings:'tnum';fill:{RED}}}
.lab{{font:500 16px 'SM',Inter,'Segoe UI',Helvetica,Arial,sans-serif}}
.cap{{font:500 11.5px 'SM',Inter,'Segoe UI',Helvetica,Arial,sans-serif;letter-spacing:2.4px}}
.date{{font:500 13px 'SM',Inter,'Segoe UI',Helvetica,Arial,sans-serif}}
.up{{opacity:0;animation:up .8s cubic-bezier(.2,.8,.2,1) forwards}}
.ring{{stroke-dasharray:{C:.1f};stroke-dashoffset:{C:.1f};animation:draw 1.8s cubic-bezier(.6,0,.2,1) .3s forwards}}
.fl{{transform-box:fill-box;transform-origin:50% 100%;animation:flick 1.4s ease-in-out infinite alternate}}
@keyframes roll{{from{{transform:translateY(0)}}to{{transform:translateY(var(--to))}}}}
@keyframes up{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
@keyframes flick{{0%{{transform:scale(1,1)}}50%{{transform:scale(.92,1.08)}}100%{{transform:scale(1.04,.95)}}}}
</style></defs>

<path d="M{W/3:.0f} 50V250M{2*W/3:.0f} 50V250" class="rule" stroke-width="1"/>

<!-- total -->
{odometer(s['total'], cols[0], 150, 52, 'big fg', .2, 'a')}
<g class="up" style="animation-delay:.9s">
  <text x="{cols[0]}" y="192" text-anchor="middle" class="lab mute">Total Contributions</text>
  <text x="{cols[0]}" y="218" text-anchor="middle" class="date faint">{fmt(s['first'])} – {today}</text>
</g>

<!-- current streak -->
<g transform="translate({cols[1]} {cy})">
  <circle r="{R}" fill="none" class="track" stroke-width="6"/>
  <circle r="{R}" fill="none" stroke="{RED}" stroke-width="6" stroke-linecap="round" class="ring" transform="rotate(-90)"/>
  <g transform="translate(0 {-R})"><circle r="17" fill="{RED}" opacity=".14"/>
    <path d="{flame}" fill="{RED}" class="fl" transform="scale(.62)"/></g>
</g>
{odometer(s['current'], cols[1], cy + 18, 50, 'huge', .4, 'b')}
<g class="up" style="animation-delay:1.3s">
  <text x="{cols[1]}" y="{cy + R + 34}" text-anchor="middle" class="cap" fill="{RED}">CURRENT STREAK</text>
  <text x="{cols[1]}" y="{cy + R + 56}" text-anchor="middle" class="date faint">{fmt(s['cur_rng'][0])} – {fmt(s['cur_rng'][1])}</text>
</g>

<!-- longest -->
{odometer(s['longest'], cols[2], 150, 52, 'big fg', .6, 'c')}
<g class="up" style="animation-delay:1.1s">
  <text x="{cols[2]}" y="192" text-anchor="middle" class="lab mute">Longest Streak</text>
  <text x="{cols[2]}" y="218" text-anchor="middle" class="date faint">{fmt(s['long_rng'][0])} – {fmt(s['long_rng'][1])}</text>
</g>
</svg>'''


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "Genius-mu"))
    ap.add_argument("--out", default="dist/streak.svg")
    ap.add_argument("--fake", action="store_true")
    a = ap.parse_args()
    first, days = fake_days() if a.fake else fetch_days(a.user, os.environ["GITHUB_TOKEN"])
    s = stats(first, days)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(render(s))
    print(json.dumps({k: v for k, v in s.items()}, default=str))
