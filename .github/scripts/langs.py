#!/usr/bin/env python3
"""Build an animated 'most used languages' card from the user's own (non-fork) repos.

Usage:
  GITHUB_TOKEN=... python langs.py --user Genius-mu --out dist/langs.svg
  python langs.py --fake --out langs.svg
"""
import argparse, json, os, urllib.request
from pathlib import Path

RED = "#ef4444"
HERE = Path(__file__).resolve().parent
SKIP = {"HTML", "CSS", "SCSS", "Jupyter Notebook", "Dockerfile", "Makefile", "Shell", "Batchfile", "PowerShell"}
TOP = 6


def fetch(user, token):
    q = """query($u:String!,$after:String){user(login:$u){repositories(first:100,after:$after,ownerAffiliations:OWNER,isFork:false){
      pageInfo{hasNextPage endCursor}
      nodes{languages(first:12,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""
    totals, colors, after = {}, {}, None
    while True:
        req = urllib.request.Request("https://api.github.com/graphql",
            data=json.dumps({"query": q, "variables": {"u": user, "after": after}}).encode(),
            headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "langs-card"})
        with urllib.request.urlopen(req, timeout=30) as r:
            out = json.load(r)
        if out.get("errors"):
            raise SystemExit(f"GraphQL error: {out['errors']}")
        repos = out["data"]["user"]["repositories"]
        for n in repos["nodes"]:
            for e in n["languages"]["edges"]:
                name = e["node"]["name"]
                totals[name] = totals.get(name, 0) + e["size"]
                colors[name] = e["node"]["color"] or "#8c959f"
        if not repos["pageInfo"]["hasNextPage"]:
            break
        after = repos["pageInfo"]["endCursor"]
    return totals, colors


def fake():
    t = {"TypeScript": 5200, "JavaScript": 2600, "CSS": 900, "Python": 500, "GLSL": 300, "HTML": 700, "PLpgSQL": 200}
    c = {"TypeScript": "#3178c6", "JavaScript": "#f1e05a", "CSS": "#663399", "Python": "#3572A5", "GLSL": "#5686a5",
         "HTML": "#e34c26", "PLpgSQL": "#336790"}
    return t, c


def render(totals, colors):
    fonts = json.loads((HERE / "fonts.json").read_text())
    items = sorted(((k, v) for k, v in totals.items() if k not in SKIP), key=lambda x: -x[1])
    if not items:
        items = sorted(totals.items(), key=lambda x: -x[1])
    head, rest = items[:TOP], sum(v for _, v in items[TOP:])
    if rest:
        head.append(("Other", rest)); colors["Other"] = "#8c959f"
    total = sum(v for _, v in head) or 1
    W, H = 1000, 250
    bx, by, bw, bh = 0, 24, W, 14
    segs, x, gap = [], bx, 4
    for i, (name, v) in enumerate(head):
        w = max(bw * v / total - gap, 3)
        d = 0.2 + i * 0.12
        segs.append(f'<rect x="{x:.1f}" y="{by}" width="{w:.1f}" height="{bh}" rx="{bh/2}" fill="{colors[name]}" '
                    f'class="seg" style="animation-delay:{d:.2f}s"/>')
        x += w + gap
    rows, per_col = [], (len(head) + 2) // 3
    colw = W / 3
    for i, (name, v) in enumerate(head):
        c, r = divmod(i, per_col)
        cx, cy = c * colw, 92 + r * 44
        pct = 100 * v / total
        rows.append(f'''<g class="up" style="animation-delay:{0.9 + i*0.08:.2f}s">
  <circle cx="{cx+7}" cy="{cy-6}" r="6" fill="{colors[name]}"/>
  <text x="{cx+24}" y="{cy}" class="nm fg">{name}</text>
  <text x="{cx+colw-36}" y="{cy}" text-anchor="end" class="pc mute">{pct:.1f}%</text>
  <path d="M{cx+24} {cy+14}H{cx+colw-36}" class="rule" stroke-width="1"/></g>''')
    H = 92 + per_col * 44
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -4 {W} {H}" width="{W}" height="{H+4}" role="img"
 aria-label="Most used languages: {', '.join(f'{n} {100*v/total:.1f}%' for n, v in head)}">
<defs><style>
@font-face{{font-family:'SM';font-weight:500;src:url(data:font/woff;base64,{fonts['medium']}) format('woff')}}
.fg{{fill:#0d1117}} .mute{{fill:#57606a}} .rule{{stroke:#d0d7de}} .track{{fill:#eaeef2}}
@media (prefers-color-scheme: dark){{.fg{{fill:#f0f6fc}} .mute{{fill:#9198a1}} .rule{{stroke:#30363d}} .track{{fill:#21262d}}}}
.nm{{font:500 17px 'SM',Inter,'Segoe UI',Helvetica,Arial,sans-serif}}
.pc{{font:500 15px 'SM',Inter,'Segoe UI',Helvetica,Arial,sans-serif;font-feature-settings:'tnum'}}
.seg{{transform-box:fill-box;transform-origin:left center;transform:scaleX(0);animation:grow .9s cubic-bezier(.6,0,.2,1) forwards}}
.up{{opacity:0;animation:up .7s cubic-bezier(.2,.8,.2,1) forwards}}
@keyframes grow{{to{{transform:scaleX(1)}}}}
@keyframes up{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
</style></defs>
<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="{bh/2}" class="track"/>
{''.join(segs)}
{''.join(rows)}
</svg>'''


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "Genius-mu"))
    ap.add_argument("--out", default="dist/langs.svg")
    ap.add_argument("--fake", action="store_true")
    a = ap.parse_args()
    totals, colors = fake() if a.fake else fetch(a.user, os.environ["GITHUB_TOKEN"])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(render(totals, colors))
    print(json.dumps(sorted(totals.items(), key=lambda x: -x[1])[:10]))
