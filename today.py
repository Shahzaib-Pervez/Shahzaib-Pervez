"""
Builds dark_mode.svg and light_mode.svg — Shahzaib Pervez's GitHub profile card.

Left:  colour ASCII portrait (portrait.json, made by ascii_portrait.py)
Right: neofetch-style facts + live GitHub stats pulled from the GraphQL API

Runs every day in GitHub Actions (.github/workflows/build.yaml). Locally:
    GITHUB_TOKEN=$(gh auth token) python today.py
Only public, non-fork repositories are counted. Per-repo line counts are cached in cache/loc.json and
recomputed only when a repository's default branch moves.
"""
import datetime as dt
import json
import os
import urllib.request
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
USER = os.environ.get("USER_NAME", "Shahzaib-Pervez")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
CACHE = os.path.join(HERE, "cache", "loc.json")
ENROLLED = dt.date(2024, 12, 11)         # GitHub / BS(AI) engineering start date

# ── card geometry ───────────────────────────────────────────────────────────────────────────────
W, H, BAR = 1025, 672, 40                 # BAR = height of the window title bar
ART_X, ART_Y, ART_FONT, ART_LH = 18, 80, 4.35, 5.0
INFO_X, INFO_Y, INFO_FONT, INFO_LH, INFO_CHARS = 452, 78, 16, 20, 58
ADVANCE = 0.602

THEMES = {
    "dark": dict(bg1="#0d1117", bg2="#161b22", bar="#ffffff", bar_op=0.035, sep="#30363d",
                 text="#c9d1d9", key="#ffa657", value="#79c0ff", cc="#4d5562", add="#3fb950", dele="#f85149",
                 muted="#7d8590", glow="#8b5cf6", glow_op=0.24, glow2="#22d3ee", glow2_op=0.10,
                 grad=("#a78bfa", "#22d3ee", "#f472b6"),
                 blocks=("#ff7b72", "#ffa657", "#e3b341", "#3fb950", "#39c5cf", "#58a6ff", "#bc8cff", "#f778ba")),
    "light": dict(bg1="#ffffff", bg2="#f6f8fa", bar="#000000", bar_op=0.03, sep="#d0d7de",
                  text="#24292f", key="#bc4c00", value="#0550ae", cc="#b6bec7", add="#1a7f37", dele="#cf222e",
                  muted="#57606a", glow="#8b5cf6", glow_op=0.10, glow2="#0969da", glow2_op=0.06,
                  grad=("#8250df", "#0969da", "#bf3989"),
                  blocks=("#cf222e", "#bc4c00", "#9a6700", "#1a7f37", "#1b7c83", "#0969da", "#8250df", "#bf3989")),
}
KEYS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


# ── GitHub data ─────────────────────────────────────────────────────────────────────────────────
def graphql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    if "errors" in out:
        raise RuntimeError(out["errors"])
    return out["data"]


def github_stats():
    me = graphql("""query($login:String!){ user(login:$login){ id followers{ totalCount }
        repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST,REPOSITORY]){ totalCount } } }""",
                 login=USER)["user"]
    repos, cursor = [], None
    while True:
        page = graphql("""query($login:String!,$id:ID!,$after:String){ user(login:$login){
            repositories(first:50, after:$after, ownerAffiliations:OWNER, privacy:PUBLIC, isFork:false){
              pageInfo{ hasNextPage endCursor }
              nodes{ name stargazerCount defaultBranchRef{ target{ ... on Commit{
                oid history(author:{id:$id}){ totalCount } } } } } } } }""",
                       login=USER, id=me["id"], after=cursor)["user"]["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    add = dele = commits = 0
    for r in repos:
        tgt = (r["defaultBranchRef"] or {}).get("target") or {}
        n = tgt.get("history", {}).get("totalCount", 0)
        commits += n
        c = cache.get(r["name"])
        if not c or c["oid"] != tgt.get("oid"):
            c = {"oid": tgt.get("oid"), "add": 0, "del": 0}
            after = None
            while n:
                h = graphql("""query($owner:String!,$name:String!,$id:ID!,$after:String){
                    repository(owner:$owner,name:$name){ defaultBranchRef{ target{ ... on Commit{
                      history(first:100, after:$after, author:{id:$id}){
                        pageInfo{ hasNextPage endCursor } nodes{ additions deletions } } } } } } }""",
                            owner=USER, name=r["name"], id=me["id"], after=after)
                hist = h["repository"]["defaultBranchRef"]["target"]["history"]
                for node in hist["nodes"]:
                    c["add"] += node["additions"]
                    c["del"] += node["deletions"]
                if not hist["pageInfo"]["hasNextPage"]:
                    break
                after = hist["pageInfo"]["endCursor"]
            cache[r["name"]] = c
        add += c["add"]
        dele += c["del"]
    cache = {k: v for k, v in cache.items() if k in {r["name"] for r in repos}}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=1, sort_keys=True)
    return dict(repos=len(repos), stars=sum(r["stargazerCount"] for r in repos),
                contributed=me["repositoriesContributedTo"]["totalCount"],
                followers=me["followers"]["totalCount"], commits=commits, add=add, dele=dele)


def uptime(start, today):
    y, m, d = today.year - start.year, today.month - start.month, today.day - start.day
    if d < 0:
        m -= 1
        d += (today.replace(day=1) - dt.timedelta(days=1)).day
    if m < 0:
        y, m = y - 1, m + 12
    p = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
    return f"{p(y, 'year')}, {p(m, 'month')}, {p(d, 'day')}"


# ── card text ───────────────────────────────────────────────────────────────────────────────────
def line(key, value):
    dots = INFO_CHARS - len(key) - len(value) - 5
    return [(". ", "cc"), (key, "key"), (":", None), (" " + "." * max(dots, 1) + " ", "cc"), (value, "value")]


def header(title):
    return [(title, "grad"), (" " + "─" * (INFO_CHARS - len(title) - 1), "cc")]


def pair(k1, v1, k2, v2, split=33):
    left = [(". ", "cc"), (k1, "key"), (":", None), (" " + "." * max(split - len(k1) - len(v1) - 6, 1) + " ", "cc"), (v1, "value")]
    used = sum(len(t) for t, _ in left)
    rest = INFO_CHARS - used - 3
    right = [(" | ", "cc"), (k2, "key"), (":", None), (" " + "." * max(rest - len(k2) - len(v2) - 3, 1) + " ", "cc"), (v2, "value")]
    return left + right


def loc_line(s):
    key, net = "Lines of Code", f"{s['add'] - s['dele']:,}"
    tail = f" ( {s['add']:,}++, {s['dele']:,}-- )"
    dots = INFO_CHARS - len(key) - 5 - len(net) - len(tail)
    return [(". ", "cc"), (key, "key"), (":", None), (" " + "." * max(dots, 1) + " ", "cc"), (net, "value"),
            (" ( ", None), (f"{s['add']:,}++", "add"), (", ", None), (f"{s['dele']:,}--", "dele"), (" )", None)]


def info_lines(s):
    blank = [("", None)]
    return [
        header("shahzaib@pervez"),
        line("OS", "Windows, Linux"),
        line("Uptime.Engineering", uptime(ENROLLED, dt.date.today())),
        line("Host", "Air University, Islamabad"),
        line("Kernel", "BS Artificial Intelligence"),
        line("IDE", "VS Code, Jupyter, Qt Creator"),
        blank,
        line("Languages.Programming", "Python, C++, JavaScript"),
        line("Languages.Web & Data", "React, HTML, CSS, SQL"),
        line("Languages.Real", "Urdu, English"),
        blank,
        line("AI.ML", "Scikit-learn, HistGBM, DuckDB, Pandas"),
        line("Dev.Stack", "Qt/C++, Vite, Flask, Bootstrap"),
        line("Mission", "practical AI systems & clean software"),
        blank,
        header("- Highlights"),
        line("FlyRank ML Internship", "Search Intelligence Capstone"),
        line("Cricfy_DSA & StockPilot", "Qt/C++ & React Apps"),
        blank,
        header("- Contact"),
        line("GitHub", "github.com/Shahzaib-Pervez"),
        line("LinkedIn", "in/shahzaib-pervez-a43ba9329"),
        line("Location", "Islamabad, Pakistan"),
        blank,
        header("- GitHub Stats"),
        pair("Repos", f"{s['repos']}" + (f" {{Contributed: {s['contributed']}}}" if s["contributed"] else ""),
             "Stars", f"{s['stars']:,}"),
        pair("Commits", f"{s['commits']:,}", "Followers", f"{s['followers']:,}"),
        loc_line(s),
    ]


# ── SVG ─────────────────────────────────────────────────────────────────────────────────────────
def art_rows(p):
    """One <text> per portrait row, split into same-colour <tspan> runs (spaces join any run)."""
    width = max(len(r) for r in p["text"])
    rows = []
    for text, keys in zip(p["text"], p["color"]):
        text = text.ljust(width)
        runs, cur, buf = [], None, ""
        for i, ch in enumerate(text):
            k = keys[i] if i < len(keys) and ch != " " else None
            if k is not None and cur is not None and k != cur:
                runs.append((cur, buf))
                buf = ""
            if k is not None:
                cur = k
            buf += ch
        runs.append((cur, buf))
        rows.append("".join(f'<tspan class="p{KEYS.index(k)}">{escape(b)}</tspan>' if k else escape(b) for k, b in runs))
    return rows, width


def svg(theme, portrait, info):
    t = THEMES[theme]
    p = portrait[theme]
    g1, g2, g3 = t["grad"]
    if theme == "light":     # thin 4 px glyphs wash out on white: thicken them with a hairline stroke
        pal_css = " ".join(f".p{i}{{fill:{c};stroke:{c}}}" for i, c in enumerate(p["palette"]))
        pal_css += " .art{font-weight:bold;stroke-width:.15px}"
    else:
        pal_css = " ".join(f".p{i}{{fill:{c}}}" for i, c in enumerate(p["palette"]))
    art_cx = ART_X + portrait["cols"] * ADVANCE * ART_FONT / 2
    art_cy = ART_Y + portrait["rows"] * ART_LH / 2
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" font-family="Consolas, \'DejaVu Sans Mono\', Menlo, \'Courier New\', monospace" '
        f'width="{W}px" height="{H}px" viewBox="0 0 {W} {H}">',
        '<defs>',
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["bg1"]}"/><stop offset="1" stop-color="{t["bg2"]}"/></linearGradient>',
        f'<linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{g1}"/><stop offset=".5" stop-color="{g2}"/><stop offset="1" stop-color="{g3}"/></linearGradient>',
        f'<linearGradient id="title" gradientUnits="userSpaceOnUse" x1="{INFO_X}" y1="0" x2="{INFO_X + 330}" y2="0">'
        f'<stop offset="0" stop-color="{g1}"/><stop offset=".55" stop-color="{g2}"/><stop offset="1" stop-color="{g3}"/></linearGradient>',
        f'<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{art_cx:.0f}" cy="{art_cy:.0f}" r="300">'
        f'<stop offset="0" stop-color="{t["glow"]}" stop-opacity="{t["glow_op"]}"/><stop offset="1" stop-color="{t["glow"]}" stop-opacity="0"/></radialGradient>',
        f'<radialGradient id="glow2" gradientUnits="userSpaceOnUse" cx="{W - 120}" cy="{BAR + 40}" r="360">'
        f'<stop offset="0" stop-color="{t["glow2"]}" stop-opacity="{t["glow2_op"]}"/><stop offset="1" stop-color="{t["glow2"]}" stop-opacity="0"/></radialGradient>',
        f'<clipPath id="card"><rect width="{W}" height="{H}" rx="14"/></clipPath>',
        '</defs>',
        '<style>',
        f'.key{{fill:{t["key"]}}} .value{{fill:{t["value"]}}} .cc{{fill:{t["cc"]}}} .add{{fill:{t["add"]}}} .dele{{fill:{t["dele"]}}}',
        '.grad{fill:url(#title);font-weight:bold}',
        f'text, tspan {{white-space: pre;}} .art{{font-size:{ART_FONT}px}} .info{{fill:{t["text"]}; font-size:{INFO_FONT}px}}',
        f'.bar{{fill:{t["muted"]}; font-size:13px}}',
        pal_css,
        '@keyframes fade{from{opacity:0}to{opacity:1}}',
        '@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}',
        '.f{animation:fade .7s ease-out backwards}',          # "backwards": if animation is off, text is still visible
        '.cursor{animation:blink 1.1s infinite}',
        '</style>',
        '<g clip-path="url(#card)">',
        f'<rect width="{W}" height="{H}" fill="url(#bg)"/>',
        f'<rect width="{W}" height="{H}" fill="url(#glow)"/>',
        f'<rect width="{W}" height="{H}" fill="url(#glow2)"/>',
        f'<rect width="{W}" height="{BAR}" fill="{t["bar"]}" fill-opacity="{t["bar_op"]}"/>',
        f'<line x1="0" y1="{BAR}" x2="{W}" y2="{BAR}" stroke="{t["sep"]}" stroke-width="1"/>',
        '</g>',
        f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="14" fill="none" stroke="url(#edge)" stroke-width="1.5"/>',
        '<circle cx="22" cy="20" r="6" fill="#ff5f57"/><circle cx="42" cy="20" r="6" fill="#febc2e"/><circle cx="62" cy="20" r="6" fill="#28c840"/>',
        f'<text class="bar" x="{W / 2}" y="25" text-anchor="middle">shahzaib@pervez: ~ — neofetch</text>',
    ]

    rows, width = art_rows(p)
    art_w = width * ADVANCE * ART_FONT
    for i, row in enumerate(rows):
        out.append(f'<text class="art f" style="animation-delay:{i * 0.008:.3f}s" x="{ART_X}" y="{ART_Y + i * ART_LH:.1f}" '
                   f'textLength="{art_w:.1f}" lengthAdjust="spacingAndGlyphs" xml:space="preserve">{row}</text>')

    for i, segs in enumerate(info):
        n = sum(len(s) for s, _ in segs)
        if not n:
            continue
        spans = "".join(f'<tspan class="{c}">{escape(s)}</tspan>' if c else f'<tspan>{escape(s)}</tspan>' for s, c in segs)
        out.append(f'<text class="info f" style="animation-delay:{0.25 + i * 0.045:.3f}s" x="{INFO_X}" y="{INFO_Y + i * INFO_LH}" '
                   f'textLength="{n * ADVANCE * INFO_FONT:.1f}" lengthAdjust="spacingAndGlyphs" xml:space="preserve">{spans}</text>')

    # neofetch colour blocks + a blinking prompt cursor
    y = INFO_Y + len(info) * INFO_LH
    delay = 0.25 + len(info) * 0.045
    blocks = "".join(f'<rect x="{INFO_X + 12 + i * 38}" y="{y - 4}" width="32" height="14" rx="3" fill="{c}"/>'
                     for i, c in enumerate(t["blocks"]))
    out.append(f'<g class="f" style="animation-delay:{delay:.2f}s">{blocks}</g>')
    cx = INFO_X + 12 + 8 * 38 + 14
    out.append(f'<text class="info f" style="animation-delay:{delay:.2f}s" x="{cx}" y="{y + 8}"><tspan class="add">❯</tspan></text>')
    out.append(f'<rect class="cursor" x="{cx + 18}" y="{y - 5}" width="9" height="17" fill="{t["text"]}"/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    stats = github_stats()
    info = info_lines(stats)
    with open(os.path.join(HERE, "portrait.json"), encoding="utf-8") as f:
        portrait = json.load(f)
    for theme in ("dark", "light"):
        with open(os.path.join(HERE, f"{theme}_mode.svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg(theme, portrait, info))
    print(json.dumps(stats))
