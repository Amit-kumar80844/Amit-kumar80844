#!/usr/bin/env python3
"""Generate the profile's GitHub-powered SVG graphics."""
import datetime as dt, json, os, random, urllib.request
from urllib.parse import quote
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "amit-kumar80844")
TOKEN = os.environ.get("GH_TOKEN", "")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
W = 830

# ---- design tokens ---------------------------------------------------------
BG, CARD, BORDER = "#0b1016", "#111820", "#222c38"
TEXT, MUTED, ACCENT = "#e6edf3", "#8b98a5", "#f0651f"
HEAT = ["#141c1a", "#0e4429", "#006d32", "#26a641", "#39d353"]
SANS = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
LANG = {"Jupyter Notebook": "#e8590c", "Kotlin": "#a97bff", "Python": "#4b8bbe",
        "HTML": "#e34c26", "TypeScript": "#3b82d6", "Java": "#c98a2b",
        "JavaScript": "#e6c619", "CSS": "#7a5cff", "Shell": "#4eaa25"}
def lc(name): return LANG.get(name, "#8b98a5")

# ---- data ------------------------------------------------------------------
QUERY = """query($login:String!){user(login:$login){name bio location
followers{totalCount}
repositories(ownerAffiliations:OWNER,isFork:false,first:100,orderBy:{field:PUSHED_AT,direction:DESC}){
 totalCount nodes{name description stargazerCount forkCount primaryLanguage{name}
 languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}
pinnedItems(first:4,types:REPOSITORY){nodes{... on Repository{name description stargazerCount forkCount primaryLanguage{name}}}}
contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}}}"""
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

def fetch():
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": "bearer " + TOKEN, "Content-Type": "application/json"})
    u = json.load(urllib.request.urlopen(req, timeout=30))["data"]["user"]
    repos = u["repositories"]["nodes"]
    pins = [p for p in u["pinnedItems"]["nodes"] if p] or sorted(
        repos, key=lambda r: -r["stargazerCount"])[:4]
    size = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            size[e["node"]["name"]] = size.get(e["node"]["name"], 0) + e["size"]
    tot = sum(size.values()) or 1
    langs = [(n, round(100 * s / tot)) for n, s in sorted(size.items(), key=lambda x: -x[1])][:5]
    days = []
    for wk in u["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for d in wk["contributionDays"]:
            days.append((d["date"], d["contributionCount"], LEVEL[d["contributionLevel"]]))
    return dict(name=u["name"] or USER, bio=u["bio"], loc=u["location"] or "",
        followers=u["followers"]["totalCount"], nrepos=u["repositories"]["totalCount"],
        stars=sum(r["stargazerCount"] for r in repos), pins=pins, repos=repos, langs=langs,
        days=days, total=u["contributionsCollection"]["contributionCalendar"]["totalContributions"])

def fetch_public_repositories():
    """Get the current public repository list without requiring a token."""
    url = "https://api.github.com/users/%s/repos?per_page=100&sort=pushed" % quote(USER)
    req = urllib.request.Request(url, headers={"User-Agent": "profile-readme-generator"})
    response = json.load(urllib.request.urlopen(req, timeout=30))
    repos = [
        {"name": r["name"], "primaryLanguage": {"name": r["language"]} if r["language"] else None}
        for r in response if not r["fork"]
    ]
    counts = {}
    for repo in repos:
        language = (repo["primaryLanguage"] or {}).get("name")
        if language:
            counts[language] = counts.get(language, 0) + 1
    langs = [(name, count) for name, count in sorted(counts.items(), key=lambda item: -item[1])[:5]]
    return {"repos": repos, "langs": langs}

def sample():
    rnd, today = random.Random(7), dt.date.today()
    start = today - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    days, d = [], start
    while d <= today:
        lv = rnd.choices([0, 1, 2, 3, 4], [62, 18, 11, 6, 3])[0]
        days.append((d.isoformat(), lv * 2 if lv else 0, lv)); d += dt.timedelta(days=1)
    R = lambda n, l, desc, s=0: dict(name=n, description=desc, stargazerCount=s, forkCount=0, primaryLanguage={"name": l})
    pins = [R("ApiRateLimiterSDK", "Java", "", 1), R("Textify", "Kotlin", "", 2),
            R("Image_DownLoader_App", "Kotlin", "This app will help to download images from the internet free of cost.", 1),
            R("Store-Management-System", "JavaScript", "", 1)]
    repos = pins + [R("Portfolio", "Jupyter Notebook", ""), R("Weather-app", "Python", ""),
        R("SleepHelping-App", "Kotlin", ""), R("Android_Note_app", "Kotlin", ""),
        R("CVS_in_Java", "Java", ""), R("Live_Image_Rec", "Python", ""),
        R("Personal-Finance", "Kotlin", ""), R("workflow", "Jupyter Notebook", "")]
    return dict(name="Amit Kumar", bio="Building with Jupyter Notebook on GitHub.", loc="India",
        followers=2, nrepos=32, stars=18, pins=pins, repos=repos,
        langs=[("Jupyter Notebook", 75), ("Kotlin", 16), ("Python", 6), ("HTML", 2), ("TypeScript", 2)],
        days=days, total=413)

def streaks(days):
    cur = best = run = 0
    for _, c, _ in days:
        run = run + 1 if c else 0; best = max(best, run)
    seq = [c for _, c, _ in days]
    if seq and seq[-1] == 0: seq = seq[:-1]      # today may not be over yet
    for c in reversed(seq):
        if c: cur += 1
        else: break
    return cur, best

# ---- svg helpers -----------------------------------------------------------
def tr(s, n): return s if len(s) <= n else s[:n - 1] + "…"
def text(x, y, s, size=12, fill=TEXT, weight=400, anchor="start", font=SANS):
    return '<text x="%s" y="%s" font-size="%s" fill="%s" font-weight="%s" text-anchor="%s" font-family="%s">%s</text>' % (
        x, y, size, fill, weight, anchor, font, escape(str(s)))
def card(x, y, w, h, i, strip=None):
    s = '<clipPath id="c%s"><rect x="%s" y="%s" width="%s" height="%s" rx="14"/></clipPath>' % (i, x, y, w, h)
    s += '<rect x="%s" y="%s" width="%s" height="%s" rx="14" fill="%s" stroke="%s"/>' % (x, y, w, h, CARD, BORDER)
    if strip:
        s += '<rect x="%s" y="%s" width="5" height="%s" fill="%s" clip-path="url(#c%s)"/>' % (x, y, h, strip, i)
    return s
def svg(h, body, defs="", style=""):
    return ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="%d" height="%d" viewBox="0 0 %d %d" role="img">'
            '<defs>%s<style>%s</style></defs><rect width="%d" height="%d" rx="16" fill="%s" stroke="%s"/>%s</svg>') % (
            W, h, W, h, defs, style, W, h, BG, BORDER, body)
def milestone(v):
    return next((n for n in (10, 25, 50, 100, 250, 500, 1000, 2500, 5000) if v < n), v)

# ---- 1. header: metro map --------------------------------------------------
def header(d):
    H, hx, hy = 310, W // 2, 178
    b = text(28, 38, "Projects, mapped by language.", 20, TEXT, 700)
    b += text(28, 58, "Recent repositories from my GitHub profile.", 12, MUTED)
    slots = [("L", 85), ("R", 85), ("L", 271), ("R", 271), ("L", hy)]
    langs = [n for n, _ in d["langs"]][:5]
    for (side, y), name in zip(slots, langs):
        col = lc(name)
        bx = hx - abs(hy - y) if y != hy else hx - 40
        f = (lambda x: x) if side == "L" else (lambda x: W - x)
        b += '<path d="M%s %s H%s L%s %s" fill="none" stroke="%s" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>' % (
            f(26), y, f(bx), f(hx), hy, col)
        pw = len(name) * 6.6 + 22
        px = 14 if side == "L" else W - 14 - pw
        b += '<rect x="%s" y="%s" width="%s" height="24" rx="12" fill="%s"/>' % (px, y - 12, pw, col)
        b += text(px + pw / 2, y + 4, name, 11, "#0b1016", 700, "middle")
        stops = [r["name"] for r in d["repos"] if (r["primaryLanguage"] or {}).get("name") == name][:3]
        x0, x1 = 14 + pw + 34, bx - 14
        for i, s in enumerate(stops):
            x = x0 + (x1 - x0) * (i / (len(stops) - 1) if len(stops) > 1 else .5)
            ax = f(x)
            repo = next(r for r in d["repos"] if r["name"] == s and (r["primaryLanguage"] or {}).get("name") == name)
            href = escape("https://github.com/%s/%s" % (USER, repo["name"]), {'"': '&quot;'})
            b += '<a xlink:href="%s"><title>Open %s on GitHub</title><circle cx="%s" cy="%s" r="6" fill="%s" stroke="#fff" stroke-width="2.5"/></a>' % (href, escape(repo["name"]), ax, y, BG)
            b += '<a xlink:href="%s">%s</a>' % (href, text(ax, y - 14, tr(s, 13), 10, TEXT, 500, "middle"))
    b += '<circle cx="%s" cy="%s" r="36" fill="%s" stroke="%s" stroke-width="4"/>' % (hx, hy, BG, ACCENT)
    b += text(hx, hy + 9, "AK", 26, TEXT, 700, "middle")
    b += '<rect x="%s" y="%s" width="164" height="22" rx="11" fill="%s" stroke="%s"/>' % (hx - 82, hy + 44, BG, BORDER)
    b += text(hx, hy + 59, "@" + USER, 11, TEXT, 600, "middle", MONO)
    return svg(H, b)

# ---- 2. heatmap + jet ------------------------------------------------------
def heatmap(d):
    H, CELL, STEP, X0, Y0, DUR = 262, 11, 14, 56, 82, 12
    days = d["days"]
    first = dt.date.fromisoformat(days[0][0])
    off = (first.weekday() + 1) % 7
    b = text(28, 38, "Contribution flight log", 18, TEXT, 700)
    b += text(28, 58, "%s contributions in the last year" % d["total"], 12, MUTED)
    for i, n in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        b += text(X0 - 10, Y0 + i * STEP + 9, n, 9, MUTED, 400, "end")
    last_m, last_col = None, -9
    cells = ""
    for i, (date, cnt, lv) in enumerate(days):
        col, row = (i + off) // 7, (i + off) % 7
        x, y = X0 + col * STEP, Y0 + row * STEP
        m = date[5:7]
        if row == 0 and m != last_m:
            if col - last_col >= 3:
                b += text(x, Y0 - 8, dt.date.fromisoformat(date).strftime("%b"), 9, MUTED)
                last_col = col
            last_m = m
        delay = (x + 30) / (W + 60) * DUR
        cells += ('<rect class="g" style="animation-delay:%.2fs" x="%s" y="%s" width="%s" height="%s" rx="2.5" fill="%s">'
                  '<title>%s: %s contributions</title></rect>') % (delay, x, y, CELL, CELL, HEAT[lv], date, cnt)
    b += cells
    # jet lane
    ly = Y0 + 7 * STEP + 44
    b += '<line x1="20" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-dasharray="2 8" stroke-linecap="round"/>' % (ly, W - 20, ly, BORDER)
    jet = ('<g><rect x="-150" y="-1.5" width="132" height="3" rx="1.5" fill="url(#trail)"/>'
           '<polygon points="-18,0 -30,-4 -30,4" fill="#ff9d2e"><animate attributeName="points" dur="0.25s" repeatCount="indefinite" '
           'values="-18,0 -30,-4 -30,4;-18,0 -38,-3 -38,3;-18,0 -30,-4 -30,4"/></polygon>'
           '<path d="M22 0 L6 -3.5 L-14 -3.5 L-18 0 L-14 3.5 L6 3.5Z M4 0 L-9 -15 L-14 -15 L-9 0Z M4 0 L-9 15 L-14 15 L-9 0Z '
           'M-12 -3 L-18 -8 L-20 -8 L-17 -3Z M-12 3 L-18 8 L-20 8 L-17 3Z" fill="#dfe7ee"/>'
           '<ellipse cx="8" cy="0" rx="5" ry="2" fill="#38bdf8"/></g>')
    b += '<g><animateMotion dur="%ss" repeatCount="indefinite" path="M-30,%s L%s,%s"/>%s</g>' % (DUR, ly, W + 30, ly, jet)
    # legend
    lx = W - 28 - 5 * 15 - 60
    b += text(lx, ly + 36, "Less", 10, MUTED, 400, "end")
    for i, c in enumerate(HEAT):
        b += '<rect x="%s" y="%s" width="11" height="11" rx="2.5" fill="%s"/>' % (lx + 8 + i * 15, ly + 27, c)
    b += text(lx + 8 + 5 * 15 + 4, ly + 36, "More", 10, MUTED)
    rnd = random.Random(3)
    for _ in range(26):
        b += '<circle cx="%d" cy="%d" r="%.1f" fill="#fff" opacity="%.2f"/>' % (rnd.randint(20, W - 20), rnd.randint(ly - 22, ly + 18), rnd.choice([.6, .9, 1.1]), rnd.choice([.15, .25, .4]))
    defs = '<linearGradient id="trail" x1="0" x2="1"><stop offset="0" stop-color="#38bdf8" stop-opacity="0"/><stop offset="1" stop-color="#7dd3fc" stop-opacity=".9"/></linearGradient>'
    style = (".g{stroke:#d9ffe5;stroke-width:1.5;stroke-opacity:0;animation:glow %ss linear infinite}"
             "@keyframes glow{0%%{stroke-opacity:.95}9%%{stroke-opacity:0}100%%{stroke-opacity:0}}"
             "@media (prefers-reduced-motion:reduce){.g{animation:none}}") % DUR
    return svg(H, b, defs, style)

# ---- 3. profile cards ------------------------------------------------------
def profile(d):
    H = 672
    cur, best = streaks(d["days"])
    b = card(0, 0, W, 124, "id", ACCENT)
    b += '<circle cx="70" cy="62" r="38" fill="%s" stroke="%s" stroke-width="3"/>' % (BG, ACCENT)
    b += text(70, 71, "AK", 24, TEXT, 700, "middle")
    b += text(128, 54, d["name"], 28, TEXT, 700)
    b += text(128, 78, d["bio"] or "Building on GitHub.", 13, MUTED)
    meta = " · ".join(x for x in (d["loc"], "%s followers" % d["followers"], "%s repositories" % d["nrepos"]) if x)
    b += text(128, 100, meta, 12, MUTED)
    b += text(W - 30, 66, d["stars"], 46, TEXT, 700, "end")
    b += text(W - 30, 88, "total stars", 12, MUTED, 400, "end")
    # stations
    for i, r in enumerate(d["pins"][:4]):
        x, y = (0, 138) if i % 2 == 0 else (422, 138)
        if i >= 2: y = 252
        ln = (r["primaryLanguage"] or {}).get("name", "Unknown"); col = lc(ln)
        b += card(x, y, 408, 100, "s%d" % i, col)
        b += text(x + 24, y + 26, "Station %02d" % (i + 1), 11, MUTED)
        b += text(x + 24, y + 49, tr(r["name"], 26), 15, TEXT, 700, "start", MONO)
        b += text(x + 24, y + 69, tr(r["description"] or "A project in progress.", 54), 12, MUTED)
        b += '<circle cx="%s" cy="%s" r="17" fill="%s" fill-opacity=".18" stroke="%s"/>' % (x + 372, y + 36, col, col)
        b += text(x + 372, y + 42, ln[0], 15, col, 700, "middle")
        b += text(x + 24, y + 89, "★ %s    %s forks" % (r["stargazerCount"], r["forkCount"]), 11, MUTED)
        b += '<circle cx="%s" cy="%s" r="4" fill="%s"/>' % (x + 150, y + 85, col)
        b += text(x + 160, y + 89, ln, 11, TEXT)
    # lines
    b += card(0, 366, 408, 200, "ln")
    b += text(24, 396, "Lines", 15, TEXT, 700)
    for i, (n, p) in enumerate(d["langs"]):
        y = 424 + i * 28
        b += text(24, y + 4, n, 12, TEXT) + text(384, y + 4, "%s%%" % p, 12, MUTED, 400, "end")
        b += '<rect x="136" y="%s" width="200" height="8" rx="4" fill="%s"/>' % (y - 4, BORDER)
        b += '<rect x="136" y="%s" width="%s" height="8" rx="4" fill="%s"/>' % (y - 4, max(8, 2 * p), lc(n))
    # signal
    b += card(422, 366, 408, 200, "sg")
    b += text(446, 396, "Profile signal", 15, TEXT, 700)
    tiles = [("Stars", d["stars"], "#facc15"), ("Contributions", d["total"], "#38bdf8"),
             ("Repos", d["nrepos"], "#a97bff"), ("Followers", d["followers"], "#39d353")]
    for i, (lab, v, col) in enumerate(tiles):
        x, y = 446 + (i % 2) * 186, 414 + (i // 2) * 70
        m = milestone(v)
        b += '<rect x="%s" y="%s" width="170" height="60" rx="10" fill="%s" stroke="%s"/>' % (x, y, BG, BORDER)
        b += text(x + 12, y + 20, lab, 11, MUTED) + text(x + 158, y + 20, "next %s" % m, 10, MUTED, 400, "end")
        b += text(x + 12, y + 44, v, 22, col, 700)
        b += '<rect x="%s" y="%s" width="146" height="4" rx="2" fill="%s"/>' % (x + 12, y + 51, BORDER)
        b += '<rect x="%s" y="%s" width="%.0f" height="4" rx="2" fill="%s"/>' % (x + 12, y + 51, max(4, 146 * v / m), col)
    # streaks
    b += card(0, 580, W, 90, "st")
    for i, (lab, val, unit) in enumerate([("Running for", cur, "days"), ("Longest streak", best, "days"),
                                          ("Contributions this year", d["total"], "")]):
        x = 40 + i * 270
        if i: b += '<line x1="%s" y1="600" x2="%s" y2="650" stroke="%s"/>' % (x - 24, x - 24, BORDER)
        b += text(x, 612, lab, 12, MUTED) + text(x, 648, ("%s %s" % (val, unit)).strip(), 28, TEXT, 700)
    return svg(H, b)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if TOKEN:
        data = fetch()
        visuals = (("header", header), ("heatmap", heatmap), ("profile", profile))
    else:
        data = fetch_public_repositories()
        visuals = (("header", header),)
    for name, fn in visuals:
        with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8") as f:
            f.write(fn(data))
    print("updated", ", ".join(name for name, _ in visuals), "for", USER,
          "using live GitHub data")
