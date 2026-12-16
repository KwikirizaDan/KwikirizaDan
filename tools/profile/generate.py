"""Profile generator for github.com/KwikirizaDan.

Fetches GitHub data, then renders the animated SVGs in assets/ that README.md shows.
GitHub strips JavaScript from READMEs, so every animation here is CSS inside SVG.

Usage:  python tools/profile/generate.py            (fetch + render)
        python tools/profile/generate.py --offline  (render from saved data)

Settings (environment variables; in GitHub: Settings > Secrets and variables > Actions):
  PROFILE_EMAIL     variable: contact email shown on the profile (optional)
  PROFILE_LINKEDIN  variable: full LinkedIn URL (optional)
  PROFILE_TOKEN     secret: token with read access, to count private work (optional)
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import os
import random
import subprocess
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
DATA = ROOT / "tools" / "profile" / "data.json"
ICON_CACHE = ROOT / "tools" / "profile" / "icons"

# ── Profile content (edit here) ──────────────────────────────────────────────
LOGIN = "KwikirizaDan"
NAME = "Kwikiriza Dan"
ROLE = "Full-Stack Engineer · Health Data & Biometric Identity"
STACK_LINE = "OpenMRS · FHIR R4 · Next.js · FastAPI · PostgreSQL · Docker"
LOCATION = "Kampala, Uganda · UTC+3"
EMAIL = os.environ.get("PROFILE_EMAIL", "").strip()
LINKEDIN = os.environ.get("PROFILE_LINKEDIN", "").strip()

PROJECTS = [
    {
        "slug": "skolia", "title": "Skolia", "tag": "LIVE", "color": "#f5c518",
        "url": "https://skolia-omega.vercel.app",
        "desc": "School management system with 15+ modules: students, finance, HR, "
                "library, boarding and transport. Parent portal, generated report "
                "cards and a WhatsApp AI assistant for parents.",
        "tech": ["Next.js", "TypeScript", "PostgreSQL"],
    },
    {
        "slug": "lendwell", "title": "LendWell", "tag": "LIVE · 5 SACCOs", "color": "#22c55e",
        "url": "https://lendwel.vercel.app",
        "desc": "SACCO platform for savings, loans and fines. 3 interest modes, a "
                "5-step loan workflow, MTN MoMo / Airtel Money, and an audit trail on "
                "every ledger change. Offline desktop edition.",
        "tech": ["Next.js", "Electron", "SQLite"],
    },
    {
        "slug": "emr", "title": "Hospital EMR · GSI", "tag": "PRODUCTION", "color": "#38bdf8",
        "url": "",
        "desc": "EMR across 6 service points: 8 custom OpenMRS modules (theatre, "
                "peri-op, consent, fingerprint ID, audit), a FHIR R4 gateway, Keycloak "
                "SSO, Metabase reporting and Docker deploys. Private code.",
        "tech": ["OpenMRS", "Java", "Next.js", "FastAPI"],
    },
    {
        "slug": "ats", "title": "ATS Docs Generator", "tag": "OPEN SOURCE", "color": "#a78bfa",
        "url": "https://github.com/KwikirizaDan/ats-docs-generator",
        "desc": "API that turns CV data into ATS-friendly PDF, DOCX and HTML. Gemini "
                "extracts uploaded CVs and drafts cover letters. Telegram bot wizard, "
                "Make.com ready.",
        "tech": ["Next.js", "TypeScript", "Gemini", "Puppeteer"],
    },
    {
        "slug": "disastermap", "title": "DisasterMap Uganda API", "tag": "PRODUCTION", "color": "#f97316",
        "url": "",
        "desc": "Ingests weather and humanitarian alerts (ReliefWeb, WHO, FAO) and "
                "serves partners through rate-limited API keys, with SMS, USSD and "
                "WhatsApp alerts.",
        "tech": ["FastAPI", "PostGIS", "Redis"],
    },
    {
        "slug": "biometric", "title": "biometric-bridge", "tag": "BUILDING", "color": "#2dd4bf",
        "url": "",
        "desc": "Fingerprint (1:1 / 1:N) and face recognition toolkit with a mock "
                "scanner, liveness checks, score fusion and privacy-by-design docs. "
                "Coming soon.",
        "tech": ["SourceAFIS", "pgvector", "Next.js"],
    },
]

STACK = [  # (row label, skillicons ids, extra text chips)
    ("frontend", ["ts", "js", "react", "nextjs", "tailwind", "electron", "html", "css", "figma"], []),
    ("backend", ["python", "fastapi", "flask", "java", "spring", "nodejs", "php", "cs", "dotnet"], []),
    ("data", ["postgres", "mysql", "sqlite", "redis", "supabase"], ["Metabase", "PostGIS"]),
    ("devops", ["docker", "kubernetes", "githubactions", "linux", "git", "vercel", "prometheus", "grafana"], []),
    ("health/identity", [], ["OpenMRS", "FHIR R4", "Keycloak SSO", "OAuth 2.0 / OIDC", "SourceAFIS", "Fingerprint ID"]),
    ("quality/ai", [], ["Playwright", "pytest", "Jest", "n8n", "Claude Code"]),
]

# ── Theme ────────────────────────────────────────────────────────────────────
FONT = "'JetBrains Mono','Cascadia Code','Fira Code',Consolas,Menlo,monospace"
BG, PANEL, BORDER = "#0b1220", "#0f172a", "#1e293b"
TEXT, DIM, FAINT = "#e2e8f0", "#94a3b8", "#475569"
TEAL, BLUE, AMBER, GREEN = "#2dd4bf", "#38bdf8", "#fbbf24", "#22c55e"
W = 880

BASE_CSS = (f"text{{font-family:{FONT};}}"
            "@media (prefers-reduced-motion: reduce){*{animation:none!important;}}")


def svg(width: int, height: int, body: str, css: str = "", title: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img"><title>{escape(title)}</title>'
            f"<style>{BASE_CSS}{css}</style>{body}</svg>\n")


def panel(width: int, height: int) -> str:
    return f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="14" fill="{PANEL}" stroke="{BORDER}"/>'


def wrap(text: str, width: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + len(word) + 1 > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + ([cur] if cur else [])


# ── Data ─────────────────────────────────────────────────────────────────────
QUERY = """
query($login:String!){
  user(login:$login){
    createdAt
    followers{totalCount}
    pullRequests{totalCount}
    repositories(ownerAffiliations:OWNER, first:100, isFork:false, orderBy:{field:PUSHED_AT, direction:DESC}){
      totalCount
      nodes{ languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name color } } } }
    }
    contributionsCollection{
      contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } }
    }
  }
}"""


def token() -> str:
    for key in ("PROFILE_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(key):
            return os.environ[key]
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


def fetch() -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token()}", "User-Agent": "profile-generator"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        user = json.load(r)["data"]["user"]

    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    langs: dict[str, list] = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]
            langs.setdefault(n["name"], [0, n["color"] or FAINT])[0] += e["size"]
    top = sorted(langs.items(), key=lambda kv: -kv[1][0])[:6]
    total = sum(v[0] for _, v in top) or 1

    longest = cur = 0
    for d in days:
        cur = cur + 1 if d["contributionCount"] else 0
        longest = max(longest, cur)

    data = {
        "updated": dt.date.today().isoformat(),
        "since": user["createdAt"][:4],
        "followers": user["followers"]["totalCount"],
        "prs": user["pullRequests"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "year_total": cal["totalContributions"],
        "longest": longest,
        "langs": [{"name": k, "pct": round(v[0] * 100 / total, 1), "color": v[1]} for k, v in top],
        "weeks": cal["weeks"],
    }
    DATA.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return data


def icon(name: str) -> str:
    """Skill icon as a data URI (SVG images can't load external files), cached locally."""
    ICON_CACHE.mkdir(parents=True, exist_ok=True)
    path = ICON_CACHE / f"{name}.svg"
    if not path.exists():
        req = urllib.request.Request(f"https://skillicons.dev/icons?i={name}&theme=dark",
                                     headers={"User-Agent": "profile-generator"})
        with urllib.request.urlopen(req, timeout=30) as r:
            path.write_bytes(r.read())
    return "data:image/svg+xml;base64," + base64.b64encode(path.read_bytes()).decode()


# ── Building blocks ──────────────────────────────────────────────────────────
BEAT = [(0, 0), (120, 0), (128, -8), (136, 0), (156, 0), (164, 10), (174, -36), (184, 24),
        (192, 0), (216, 0), (230, -10), (246, 0), (300, 0)]


def ecg_path(x0: float, y0: float, repeats: int, period: int = 300) -> str:
    pts = [(x0 + x + i * period, y0 + y) for i in range(repeats) for x, y in BEAT]
    return "M" + " L".join(f"{x:.0f},{y:.0f}" for x, y in pts)


FACE_LM = [(-30, -20), (-31, -2), (-28, 16), (-21, 31), (-11, 41), (0, 44), (11, 41), (21, 31),
           (28, 16), (31, -2), (30, -20), (-17, -14), (-8, -14), (8, -14), (17, -14), (0, -2),
           (-6, 7), (6, 7), (-11, 21), (0, 24), (11, 21)]
FACE_MESH = [(0, 11), (11, 12), (12, 15), (15, 13), (13, 14), (14, 10), (12, 16), (16, 18), (18, 19),
             (19, 20), (20, 17), (17, 13), (16, 17), (15, 19), (3, 18), (7, 20), (1, 11), (9, 14), (5, 19)]


def face_panel() -> str:
    """Face recognition: landmarks, a mesh that draws itself, a scan line and a liveness tick."""
    mesh = " ".join(f"M{FACE_LM[a][0]},{FACE_LM[a][1]} L{FACE_LM[b][0]},{FACE_LM[b][1]}" for a, b in FACE_MESH)
    dots = "".join(f'<circle class="lm" style="animation-delay:{i*0.11:.2f}s" cx="{x}" cy="{y}" r="2.1" fill="{BLUE}"/>'
                   for i, (x, y) in enumerate(FACE_LM))
    brackets = "".join(
        f'<path class="brk" d="M{sx*44},{sy*40+(-sy)*12} L{sx*44},{sy*40} L{sx*44+(-sx)*12},{sy*40}" '
        f'fill="none" stroke="{BLUE}" stroke-width="2.4" stroke-linecap="round"/>'
        for sx in (-1, 1) for sy in (-1, 1))
    return f"""<g transform="translate(642,148)">
 <rect x="-66" y="-78" width="132" height="152" rx="16" fill="#071019" stroke="{BORDER}"/>
 <g clip-path="url(#fc)">
  <ellipse cx="0" cy="8" rx="33" ry="44" fill="none" stroke="{BLUE}" stroke-opacity=".35" stroke-width="1.5" stroke-dasharray="4 4"/>
  <path d="M-28,-30 Q0,-54 28,-30" fill="none" stroke="{BLUE}" stroke-opacity=".35" stroke-width="1.5"/>
  <path class="mesh" d="{mesh}" fill="none" stroke="{BLUE}" stroke-opacity=".55" stroke-width="1"/>
  {dots}{brackets}
  <rect class="fscan" x="-66" y="-78" width="132" height="30" fill="url(#fg)"/>
 </g>
 <text x="0" y="98" fill="{DIM}" font-size="11" text-anchor="middle">face · liveness <tspan class="ok" fill="{GREEN}">✓</tspan></text>
</g>"""


def header() -> str:
    css = """
.type{animation:type 1.4s steps(8) .3s both;}@keyframes type{from{width:0}to{width:110px}}
.f1{opacity:0;animation:fade .8s ease 1.7s forwards;}.f2{opacity:0;animation:fade .8s ease 2.2s forwards;}
.f3{opacity:0;animation:fade .8s ease 2.7s forwards;}@keyframes fade{to{opacity:1}}
.cursor{animation:blink 1s step-end infinite;}@keyframes blink{50%{opacity:0}}
.ecg{stroke-dasharray:1100;stroke-dashoffset:1100;animation:beat 3.4s linear infinite;}
@keyframes beat{to{stroke-dashoffset:-1100}}
.scan{animation:scan 2.4s ease-in-out infinite alternate;}@keyframes scan{to{transform:translateY(122px)}}
.dot{animation:pulse 1.6s ease-in-out infinite;}@keyframes pulse{50%{opacity:.3}}
.ring{animation:ring 3s ease-in-out infinite;}@keyframes ring{50%{stroke-opacity:.25}}
.fscan{animation:fscan 2.8s ease-in-out infinite alternate;}@keyframes fscan{to{transform:translateY(118px)}}
.lm{animation:lm 2.4s ease-in-out infinite;}@keyframes lm{0%,100%{opacity:.25}50%{opacity:1}}
.brk{animation:brk 2.4s ease-in-out infinite;transform-box:fill-box;transform-origin:center;}@keyframes brk{50%{transform:scale(.9)}}
.mesh{stroke-dasharray:400;stroke-dashoffset:400;animation:mesh 4s ease-in-out infinite;}@keyframes mesh{50%,100%{stroke-dashoffset:0}}
.ok{opacity:0;animation:ok 4s ease-in-out infinite;}@keyframes ok{0%,55%{opacity:0}65%,100%{opacity:1}}
"""
    ridges = "".join(
        f'<ellipse class="ring" style="animation-delay:{i*0.2:.1f}s" cx="0" cy="4" rx="{7+i*6.5}" ry="{10+i*8}" '
        f'fill="none" stroke="{TEAL}" stroke-opacity="{0.95-i*0.08:.2f}" stroke-width="2.2" '
        f'stroke-linecap="round" stroke-dasharray="{26+i*18} {7+i*3}" transform="rotate({i*11} 0 4)"/>'
        for i in range(7))
    body = f"""<defs>
 <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0f172a"/><stop offset="1" stop-color="#062a30"/></linearGradient>
 <linearGradient id="sg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{TEAL}" stop-opacity="0"/><stop offset=".8" stop-color="{TEAL}" stop-opacity=".3"/><stop offset="1" stop-color="{TEAL}" stop-opacity=".95"/></linearGradient>
 <filter id="glow" x="-5%" y="-50%" width="110%" height="200%"><feGaussianBlur stdDeviation="2.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
 <clipPath id="tc"><rect class="type" x="44" y="60" width="0" height="28"/></clipPath>
 <linearGradient id="fg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BLUE}" stop-opacity="0"/><stop offset=".8" stop-color="{BLUE}" stop-opacity=".25"/><stop offset="1" stop-color="{BLUE}" stop-opacity=".9"/></linearGradient>
 <clipPath id="fc"><rect x="-66" y="-78" width="132" height="152" rx="16"/></clipPath>
 <clipPath id="fp"><rect x="-66" y="-78" width="132" height="152" rx="16"/></clipPath>
</defs>
<rect x="1" y="1" width="{W-2}" height="318" rx="14" fill="url(#bg)" stroke="{BORDER}"/>
<circle cx="26" cy="24" r="6" fill="#ef4444"/><circle cx="46" cy="24" r="6" fill="#f59e0b"/><circle cx="66" cy="24" r="6" fill="#22c55e"/>
<text x="{W//2}" y="29" fill="{FAINT}" font-size="13" text-anchor="middle">dan@kampala: ~/profile</text>
<line x1="1" y1="44" x2="{W-1}" y2="44" stroke="{BORDER}"/>
<g clip-path="url(#tc)"><text x="46" y="80" fill="{TEAL}" font-size="17">$ whoami</text></g>
<text class="f1" x="44" y="132" fill="{TEXT}" font-size="44" font-weight="800">{escape(NAME)}<tspan class="cursor" fill="{TEAL}">_</tspan></text>
<text class="f2" x="46" y="166" fill="{BLUE}" font-size="16" font-weight="600">{escape(ROLE)}</text>
<text class="f2" x="46" y="192" fill="{DIM}" font-size="13">{escape(STACK_LINE)}</text>
<g class="f3">
 <rect x="44" y="208" width="214" height="28" rx="14" fill="#052e2b" stroke="#115e59"/>
 <circle class="dot" cx="62" cy="222" r="5" fill="{GREEN}"/>
 <text x="76" y="227" fill="#99f6e4" font-size="13">open to remote roles</text>
 <text x="274" y="227" fill="{DIM}" font-size="13">{escape(LOCATION)}</text>
</g>
<path class="ecg" d="{ecg_path(-10, 282, 4)}" fill="none" stroke="{TEAL}" stroke-width="2.4" stroke-linejoin="round" filter="url(#glow)"/>
{face_panel()}
<g transform="translate(786,148)">
 <rect x="-66" y="-78" width="132" height="152" rx="16" fill="#071019" stroke="{BORDER}"/>
 <g clip-path="url(#fp)">{ridges}<rect class="scan" x="-66" y="-78" width="132" height="34" fill="url(#sg)"/></g>
 <text x="0" y="98" fill="{DIM}" font-size="11" text-anchor="middle">1:N match · 98.7%</text>
</g>"""
    return svg(W, 320, body, css, f"{NAME}: {ROLE}")


def section(cmd: str, label: str) -> str:
    body = (f'<text x="10" y="34" fill="{TEAL}" font-size="16">$ {escape(cmd)}</text>'
            f'<text x="{10 + 9.6*(len(cmd)+2) + 18:.0f}" y="34" fill="{FAINT}" font-size="14"># {escape(label)}</text>'
            f'<line x1="10" y1="50" x2="{W-10}" y2="50" stroke="{BORDER}"/>')
    return svg(W, 60, body, title=label)


def button(label: str, sub: str, color: str) -> str:
    css = ".arr{animation:nudge 1.6s ease-in-out infinite;}@keyframes nudge{50%{transform:translateX(4px)}}"
    body = (f'<g class="b"><rect x="4" y="4" width="212" height="64" rx="12" fill="{PANEL}" stroke="{color}" stroke-opacity=".55"/>'
            f'<rect x="4" y="16" width="4" height="40" rx="2" fill="{color}"/>'
            f'<text x="24" y="32" fill="{TEXT}" font-size="15" font-weight="700">{escape(label)}</text>'
            f'<text x="24" y="52" fill="{DIM}" font-size="11">{escape(sub)}</text>'
            f'<text class="arr" x="198" y="42" fill="{color}" font-size="18" text-anchor="end">→</text></g>')
    return svg(220, 72, body, css, label)


def stats(d: dict) -> str:
    tiles = [(str(d["year_total"]), "contributions / yr", TEAL), (str(d["repos"]), "repositories", BLUE),
             (str(d["prs"]), "pull requests", AMBER), (f'{d["longest"]}d', "longest streak", GREEN),
             ("10", "paying clients", "#a78bfa"), (d["since"], "on GitHub since", DIM)]
    css = (".t{opacity:0;animation:up .6s ease forwards;}"
           "@keyframes up{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}"
           ".bar{transform-box:fill-box;transform-origin:left;animation:grow 1.2s ease .6s both;}"
           "@keyframes grow{from{transform:scaleX(0)}}")
    out = [panel(W, 250)]
    tw = (W - 48 - 5 * 12) / 6
    for i, (val, lab, col) in enumerate(tiles):
        x = 24 + i * (tw + 12)
        out.append(f'<g class="t" style="animation-delay:{i*0.12:.2f}s">'
                   f'<rect x="{x:.1f}" y="24" width="{tw:.1f}" height="92" rx="10" fill="{BG}" stroke="{BORDER}"/>'
                   f'<text x="{x+tw/2:.1f}" y="70" fill="{col}" font-size="28" font-weight="800" text-anchor="middle">{escape(val)}</text>'
                   f'<text x="{x+tw/2:.1f}" y="97" fill="{DIM}" font-size="11" text-anchor="middle">{escape(lab)}</text></g>')
    out.append(f'<text x="24" y="150" fill="{DIM}" font-size="12">top languages · by code size</text>')
    x, bw = 24.0, W - 48
    out.append('<g class="bar">')
    for lang in d["langs"]:
        w = bw * lang["pct"] / 100
        out.append(f'<rect x="{x:.1f}" y="162" width="{max(w-2, 1):.1f}" height="12" rx="3" fill="{lang["color"]}"/>')
        x += w
    out.append("</g>")
    lx = 24
    for lang in d["langs"]:
        label = f'{lang["name"]} {lang["pct"]:.0f}%'
        out.append(f'<circle cx="{lx+5}" cy="203" r="5" fill="{lang["color"]}"/>'
                   f'<text x="{lx+15}" y="207" fill="{TEXT}" font-size="12">{escape(label)}</text>')
        lx += 26 + int(7.4 * len(label))
    out.append(f'<text x="{W-24}" y="232" fill="{FAINT}" font-size="10" text-anchor="end">updated {d["updated"]}</text>')
    return svg(W, 250, "".join(out), css, "GitHub stats")


def city(d: dict) -> str:
    """Isometric night skyline: one building per day of the last year."""
    days = [(wi, di, day["contributionCount"], day["date"])
            for wi, w in enumerate(d["weeks"]) for di, day in enumerate(w["contributionDays"])]
    peak = max((c for _, _, c, _ in days), default=0) or 1
    busiest = max(days, key=lambda t: t[2]) if days else None
    s, cos, sin = 11.0, 0.866, 0.5
    ox, oy, H = 164, 118, 480
    css = """
.b{transform-box:fill-box;transform-origin:50% 100%;animation:rise 1.1s cubic-bezier(.2,.8,.2,1) both;}
@keyframes rise{from{transform:scaleY(0)}}
.star{animation:tw 3s ease-in-out infinite;}.win{animation:tw 4s ease-in-out infinite;}
@keyframes tw{50%{opacity:.15}}
"""
    rnd = random.Random(7)
    out = [f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="14" fill="#060b16" stroke="{BORDER}"/>',
           f'<text x="24" y="34" fill="{TEAL}" font-size="14">$ render --city contributions.json</text>']
    for _ in range(80):
        out.append(f'<circle class="star" cx="{rnd.randint(12, W-12)}" cy="{rnd.randint(50, 200)}" '
                   f'r="{rnd.choice([0.6, 0.9, 1.2])}" fill="#cbd5e1" style="animation-delay:{rnd.random()*3:.2f}s"/>')
    out.append(f'<circle cx="{W-92}" cy="78" r="22" fill="#fde68a" opacity=".9"/><circle cx="{W-82}" cy="72" r="20" fill="#060b16"/>')
    pal = [("#1e293b", "#151f30", "#0f1726"), ("#115e59", "#0d4a46", "#093b38"),
           ("#0f766e", "#0b5e58", "#084a45"), ("#14b8a6", "#0f9488", "#0b766c"), ("#5eead4", "#2dd4bf", "#14b8a6")]
    hw, hh = s * cos, s * sin
    for wi, di, c, _ in sorted(days, key=lambda t: (t[0] + t[1], t[0])):
        lvl = 0 if c == 0 else min(4, 1 + int(3 * c / peak))
        top, left, right = pal[lvl]
        h = 2.0 if c == 0 else 8 + 80 * (c / peak) ** 0.65
        x = ox + (wi - di + 6) * hw
        y = oy + (wi + di) * hh
        g = (f'<polygon points="{x:.1f},{y-h:.1f} {x+hw:.1f},{y+hh-h:.1f} {x:.1f},{y+2*hh-h:.1f} {x-hw:.1f},{y+hh-h:.1f}" fill="{top}"/>'
             f'<polygon points="{x-hw:.1f},{y+hh-h:.1f} {x:.1f},{y+2*hh-h:.1f} {x:.1f},{y+2*hh:.1f} {x-hw:.1f},{y+hh:.1f}" fill="{left}"/>'
             f'<polygon points="{x:.1f},{y+2*hh-h:.1f} {x+hw:.1f},{y+hh-h:.1f} {x+hw:.1f},{y+hh:.1f} {x:.1f},{y+2*hh:.1f}" fill="{right}"/>')
        for k in range(max(0, int(h // 13) - 1)):
            wy = y + 2 * hh - h + 9 + k * 12
            g += (f'<rect class="win" x="{x-hw/2-1:.1f}" y="{wy:.1f}" width="2" height="3" fill="#fde68a" '
                  f'style="animation-delay:{rnd.random()*4:.1f}s"/>')
        out.append(f'<g class="b" style="animation-delay:{wi*0.03:.2f}s">{g}</g>')
    note = f'{d["year_total"]} contributions in the last year'
    if busiest and busiest[2]:
        note += f' · busiest day {busiest[3]} ({busiest[2]})'
    out.append(f'<text x="24" y="{H-22}" fill="{DIM}" font-size="12">{escape(note)}</text>')
    out.append(f'<text x="{W-24}" y="{H-22}" fill="{FAINT}" font-size="11" text-anchor="end">one building per day</text>')
    return svg(W, H, "".join(out), css, "Contribution city")


def card(p: dict) -> str:
    css = ".bar{animation:glow 2.4s ease-in-out infinite;}@keyframes glow{50%{opacity:.45}}"
    tag_w = 16 + 7.2 * len(p["tag"])
    out = [f'<g class="c"><rect x="6" y="6" width="428" height="218" rx="14" fill="{PANEL}" stroke="{BORDER}"/>',
           f'<rect class="bar" x="6" y="6" width="428" height="4" rx="2" fill="{p["color"]}"/>',
           f'<text x="26" y="46" fill="{TEXT}" font-size="18" font-weight="800">{escape(p["title"])}</text>',
           f'<rect x="{414-tag_w:.0f}" y="28" width="{tag_w:.0f}" height="24" rx="12" fill="none" stroke="{p["color"]}"/>',
           f'<text x="{414-tag_w/2:.0f}" y="44" fill="{p["color"]}" font-size="11" font-weight="700" text-anchor="middle">{escape(p["tag"])}</text>']
    for i, line in enumerate(wrap(p["desc"], 50)[:5]):
        out.append(f'<text x="26" y="{80 + i*19}" fill="{DIM}" font-size="12.5">{escape(line)}</text>')
    x = 26.0
    for t in p["tech"]:
        w = 18 + 7.4 * len(t)
        out.append(f'<rect x="{x:.0f}" y="182" width="{w:.0f}" height="24" rx="6" fill="{BG}" stroke="{BORDER}"/>'
                   f'<text x="{x+w/2:.0f}" y="198" fill="{TEXT}" font-size="11.5" text-anchor="middle">{escape(t)}</text>')
        x += w + 8
    if p["url"]:
        label = "repo →" if "github.com" in p["url"] else "live demo →"
        out.append(f'<text x="414" y="199" fill="{p["color"]}" font-size="12" text-anchor="end">{label}</text>')
    out.append("</g>")
    return svg(440, 230, "".join(out), css, p["title"])


def stack() -> str:
    H = 40 + len(STACK) * 62
    css = ""
    out = [panel(W, H)]
    for i, (label, icons, chips) in enumerate(STACK):
        y = 22 + i * 62
        g = [f'<text x="28" y="{y+30}" fill="{TEAL}" font-size="13">{escape(label)}</text>']
        x = 190.0
        for name in icons:
            g.append(f'<image href="{icon(name)}" x="{x:.0f}" y="{y+6}" width="40" height="40"/>')
            x += 50
        for chip in chips:
            w = 20 + 7.4 * len(chip)
            g.append(f'<rect x="{x:.0f}" y="{y+12}" width="{w:.0f}" height="28" rx="8" fill="{BG}" stroke="{BORDER}"/>'
                     f'<text x="{x+w/2:.0f}" y="{y+31}" fill="{TEXT}" font-size="12" text-anchor="middle">{escape(chip)}</text>')
            x += w + 10
        out.append(f'<g class="r" style="animation-delay:{i*0.15:.2f}s">{"".join(g)}</g>')
    return svg(W, H, "".join(out), css, "Tech stack")


def footer(d: dict) -> str:
    css = (".ecg{stroke-dasharray:700;stroke-dashoffset:700;animation:beat 3.4s linear infinite;}"
           "@keyframes beat{to{stroke-dashoffset:-700}}"
           ".cursor{animation:blink 1s step-end infinite;}@keyframes blink{50%{opacity:0}}")
    contact = f"mail: {EMAIL}" if EMAIL else "github.com/KwikirizaDan"
    body = (panel(W, 130) +
            f'<text x="28" y="42" fill="{TEAL}" font-size="15">$ exit</text>'
            f'<text x="28" y="68" fill="{DIM}" font-size="13">heartbeat: stable · status: open to remote work · updated {d["updated"]}</text>'
            f'<text x="28" y="94" fill="{TEXT}" font-size="13">{escape(contact)}<tspan class="cursor" fill="{TEAL}"> █</tspan></text>'
            f'<path class="ecg" d="{ecg_path(560, 100, 1)}" fill="none" stroke="{TEAL}" stroke-width="2" stroke-linejoin="round"/>')
    return svg(W, 130, body, css, "Connection closed")


# ── README ───────────────────────────────────────────────────────────────────
def readme(d: dict) -> str:
    links = []
    if EMAIL:
        links.append((f"mailto:{EMAIL}", "email", "Email"))
    if LINKEDIN:
        links.append((LINKEDIN, "linkedin", "LinkedIn"))
    links += [("https://skolia-omega.vercel.app", "skolia", "Skolia live demo"),
              ("https://lendwel.vercel.app", "lendwell", "LendWell live demo"),
              ("https://github.com/KwikirizaDan/ats-docs-generator", "ats", "ATS Docs Generator repo")]
    pct = f"{100 // len(links)}%"
    btns = "".join(f'<a href="{u}"><img src="./assets/links/{n}.svg" width="{pct}" align="top" alt="{a}"></a>'
                   for u, n, a in links)
    rows = []
    for i in range(0, len(PROJECTS), 2):
        row = ""
        for p in PROJECTS[i:i + 2]:
            img = f'<img src="./assets/card-{p["slug"]}.svg" width="50%" align="top" alt="{escape(p["title"])}: {escape(p["desc"])}">'
            row += f'<a href="{p["url"]}">{img}</a>' if p["url"] else img
        rows.append(row)
    nl = "\n"
    return f"""<p align="center">
<img src="./assets/header.svg" width="100%" align="top" alt="{NAME}: {ROLE}. {STACK_LINE}. {LOCATION}. Open to remote roles.">
<img src="./assets/sec-links.svg" width="100%" align="top" alt="Links">
{btns}
<img src="./assets/sec-stats.svg" width="100%" align="top" alt="Activity">
<img src="./assets/stats.svg" width="100%" align="top" alt="{d['year_total']} contributions this year, {d['repos']} repositories, {d['prs']} pull requests, longest streak {d['longest']} days, 10 paying clients, on GitHub since {d['since']}.">
<img src="./assets/city.svg" width="100%" align="top" alt="Contribution city: an isometric night skyline with one building per day of the last year.">
<img src="./assets/sec-projects.svg" width="100%" align="top" alt="Projects">
{nl.join(rows)}
</p>

<p align="center">
<a href="https://skolia-omega.vercel.app"><img src="./assets/skolia-login.png" width="49%" alt="Skolia sign-in screen"></a>
<a href="https://lendwel.vercel.app"><img src="./assets/lendwell-login.png" width="49%" alt="LendWell sign-in screen"></a>
</p>

<p align="center">
<img src="./assets/sec-stack.svg" width="100%" align="top" alt="Tech stack">
<img src="./assets/stack.svg" width="100%" align="top" alt="Tech stack: TypeScript, React, Next.js, Python, FastAPI, Java, Spring, PostgreSQL, Redis, Docker, Kubernetes, OpenMRS, FHIR R4, Keycloak and more.">
<img src="./assets/footer.svg" width="100%" align="top" alt="Connection closed.">
</p>

<!-- Generated by tools/profile/generate.py: edit that file, not this one. -->
"""


def main() -> None:
    d = json.loads(DATA.read_text(encoding="utf-8")) if "--offline" in sys.argv else fetch()
    (ASSETS / "links").mkdir(parents=True, exist_ok=True)
    files = {
        "header.svg": header(),
        "sec-links.svg": section("cat ./contact", "get in touch"),
        "sec-stats.svg": section("git log --stat", "activity"),
        "sec-projects.svg": section("ls ./projects", "selected work"),
        "sec-stack.svg": section("cat stack.yml", "tools I use"),
        "stats.svg": stats(d),
        "city.svg": city(d),
        "stack.svg": stack(),
        "footer.svg": footer(d),
        "links/skolia.svg": button("Skolia", "live demo", "#f5c518"),
        "links/lendwell.svg": button("LendWell", "live demo", GREEN),
        "links/ats.svg": button("ATS Generator", "open-source repo", "#a78bfa"),
    }
    if EMAIL:
        files["links/email.svg"] = button("Email", "get in touch", TEAL)
    if LINKEDIN:
        files["links/linkedin.svg"] = button("LinkedIn", "connect", "#0a66c2")
    for p in PROJECTS:
        files[f"card-{p['slug']}.svg"] = card(p)
    for name, content in files.items():
        (ASSETS / name).write_text(content, encoding="utf-8", newline="\n")
    (ROOT / "README.md").write_text(readme(d), encoding="utf-8", newline="\n")
    print(f"rendered {len(files)} SVGs + README.md")


if __name__ == "__main__":
    main()
