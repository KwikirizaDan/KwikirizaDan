"""Profile generator for github.com/KwikirizaDan.

Fetches GitHub data, then renders the animated SVGs in assets/ that README.md shows.
GitHub strips JavaScript from READMEs, so every animation here is CSS inside SVG.
The SVGs stack into one continuous terminal "screen": every image draws its own slice
of the frame (side borders, grid, corner brackets), so they line up edge to edge.

Usage:  python tools/profile/generate.py            (fetch + render)
        python tools/profile/generate.py --offline  (render from saved data)

Settings (environment variables; in GitHub: Settings > Secrets and variables > Actions):
  PROFILE_EMAIL     variable: contact email shown on the profile (optional)
  PROFILE_LINKEDIN  variable: full LinkedIn URL (optional)
  PROFILE_TOKEN     secret: token with read access, to count private work (optional)
"""
from __future__ import annotations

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

# ── Content (edit here) ──────────────────────────────────────────────────────
LOGIN = "KwikirizaDan"
NAME = "KWIKIRIZA DAN"
NODE = "SYS://BINARYLABS // NODE:DAN"
STATUS = "ONLINE · OPEN TO REMOTE WORK"
INTRO = [
    ("full-stack engineer · health data & biometric identity", ""),
    ("openmrs · fhir r4 · next.js · fastapi · postgresql", ""),
    ("hospital emr @ ", "GLOBAL SURGICAL INITIATIVES"),
]
EMAIL = os.environ.get("PROFILE_EMAIL", "").strip()
LINKEDIN = os.environ.get("PROFILE_LINKEDIN", "").strip()

PROJECTS = [
    {"slug": "skolia", "title": "Skolia", "badge": "LIVE", "url": "https://skolia-omega.vercel.app",
     "desc": "School management system: 15+ modules, parent portal, generated report cards and a WhatsApp AI assistant.",
     "tech": "Next.js · TypeScript · PostgreSQL", "note": "live demo"},
    {"slug": "lendwell", "title": "LendWell", "badge": "LIVE · 5 SACCOS", "url": "https://lendwel.vercel.app",
     "desc": "SACCO savings and loans with MTN MoMo / Airtel Money and an audit trail on every ledger change.",
     "tech": "Next.js · Electron · SQLite", "note": "live demo"},
    {"slug": "emr", "title": "Hospital EMR", "badge": "PRODUCTION", "url": "",
     "desc": "6 service points, 8 custom OpenMRS modules (theatre, consent, fingerprint ID, audit), FHIR gateway, SSO.",
     "tech": "OpenMRS · Java · Next.js · FastAPI", "note": "private"},
    {"slug": "ats", "title": "ATS Docs Generator", "badge": "OPEN SOURCE",
     "url": "https://github.com/KwikirizaDan/ats-docs-generator",
     "desc": "CV data to ATS-friendly PDF/DOCX. Gemini CV extraction, tailored cover letters, Telegram bot wizard.",
     "tech": "Next.js · Gemini · Puppeteer", "note": "repo"},
    {"slug": "disastermap", "title": "DisasterMap API", "badge": "PRODUCTION", "url": "",
     "desc": "Weather and humanitarian alerts (ReliefWeb, WHO, FAO) served to partners, with SMS, USSD and WhatsApp.",
     "tech": "FastAPI · PostGIS · Redis", "note": "private"},
    {"slug": "biometric", "title": "biometric-bridge", "badge": "BUILDING", "url": "",
     "desc": "Fingerprint 1:1 / 1:N and face recognition toolkit: mock scanner, liveness, score fusion, privacy docs.",
     "tech": "SourceAFIS · pgvector · Next.js", "note": "coming soon"},
]

STACK = [
    ("languages", ["TypeScript", "JavaScript", "Python", "Java", "C#", "PHP"]),
    ("frameworks", ["Next.js", "React", "FastAPI", "Flask", "Spring Boot", "Electron"]),
    ("databases", ["PostgreSQL", "MySQL", "SQLite", "Redis", "PostGIS", "Supabase"]),
    ("devops", ["Docker", "Kubernetes", "GitHub Actions", "Linux", "Prometheus", "Grafana"]),
    ("deploy", ["Dokploy", "Coolify", "Portainer", "Docker Compose", "Vercel", "Linux VPS"]),
    ("health / id", ["OpenMRS", "FHIR R4", "Keycloak", "OAuth / OIDC", "SourceAFIS"]),
    ("data / ai", ["Metabase", "SQL reporting", "n8n", "Gemini API", "Claude Code"]),
]

# ── Design system ────────────────────────────────────────────────────────────
FONT = "'JetBrains Mono','Cascadia Code','Fira Code',Consolas,Menlo,'DejaVu Sans Mono',monospace"
BG, GRID = "#05090f", "#0b1722"
ACC, ACC_HI, ACC_LO = "#22d3ee", "#a5f3fc", "#0e7490"
TEXT, DIM, FAINT = "#d7e3ea", "#7b8d9c", "#344453"
GREEN, PINK, AMBER = "#4ade80", "#f472b6", "#fbbf24"
W = 880
BL, BR = 12, W - 12          # frame border x (global)
CL, CR = 40, W - 40          # content edges (global)

BASE_CSS = (f"text{{font-family:{FONT};}}"
            ".cur{animation:blink 1s step-end infinite;}@keyframes blink{50%{opacity:0}}"
            "@media (prefers-reduced-motion: reduce){*{animation:none!important;}}")


def svg(width: int, height: int, body: str, css: str = "", title: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img"><title>{escape(title)}</title>'
            f"<style>{BASE_CSS}{css}</style>{body}</svg>\n")


def frame(width: int, height: int, x0: int = 0, top: bool = False, bottom: bool = False) -> str:
    """Background, grid and this slice of the frame. x0 = slice's global x offset."""
    off = -(x0 % 24)
    out = [f'<defs><pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse" '
           f'patternTransform="translate({off} 0)"><path d="M24 0H0V24" fill="none" stroke="{GRID}" stroke-width="1"/></pattern>'
           f'<filter id="fglow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2"/></filter></defs>',
           f'<rect width="{width}" height="{height}" fill="{BG}"/>',
           f'<rect width="{width}" height="{height}" fill="url(#grid)" opacity=".55"/>']
    y1 = 12 if top else 0
    y2 = height - 12 if bottom else height
    for gx in (BL, BR):
        lx = gx - x0
        if 0 <= lx <= width:
            out.append(f'<line x1="{lx}" y1="{y1}" x2="{lx}" y2="{y2}" stroke="{ACC}" stroke-width="2" opacity=".35" filter="url(#fglow)"/>'
                       f'<line x1="{lx}" y1="{y1}" x2="{lx}" y2="{y2}" stroke="{ACC_LO}" stroke-width="1.2"/>')
    for flag, y, d in ((top, 12, 1), (bottom, height - 12, -1)):
        if not flag:
            continue
        out.append(f'<line x1="{BL - x0}" y1="{y}" x2="{BR - x0}" y2="{y}" stroke="{ACC_LO}" stroke-width="1.2"/>')
        yb = y - d * 8
        for gx, sx in ((BL - 8, 1), (BR + 8, -1)):
            lx = gx - x0
            out.append(f'<path d="M{lx},{yb + d * 22} V{yb} H{lx + sx * 22}" fill="none" stroke="{ACC}" stroke-width="2"/>')
    return "".join(out)


def notched(x: float, y: float, w: float, h: float, c: float = 10, stroke: str = ACC_LO, fill: str = "#071119") -> str:
    """Sharp box with the top-right corner cut, plus a bright accent on that corner."""
    return (f'<path d="M{x},{y} H{x+w-c} L{x+w},{y+c} V{y+h} H{x} Z" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
            f'<path d="M{x+w-c-6},{y} H{x+w-c} L{x+w},{y+c} V{y+c+6}" fill="none" stroke="{ACC}" stroke-width="1.6"/>')


def label(x: float, y: float, text: str, color: str = DIM, size: int = 9, anchor: str = "start") -> str:
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" letter-spacing="1.6" '
            f'text-anchor="{anchor}">{escape(text.upper())}</text>')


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
    langs: dict[str, list] = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]
            langs.setdefault(n["name"], [0, n["color"] or FAINT])[0] += e["size"]
    top = sorted(langs.items(), key=lambda kv: -kv[1][0])[:6]
    total = sum(v[0] for _, v in top) or 1
    data = {
        "updated": dt.date.today().isoformat(),
        "created": user["createdAt"][:10],
        "followers": user["followers"]["totalCount"],
        "prs": user["pullRequests"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "year_total": cal["totalContributions"],
        "langs": [{"name": k, "pct": round(v[0] * 100 / total, 1), "color": v[1]} for k, v in top],
        "weeks": cal["weeks"],
    }
    DATA.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return data


def derived(d: dict) -> dict:
    days = [x for w in d["weeks"] for x in w["contributionDays"]]
    longest = cur = 0
    for x in days:
        cur = cur + 1 if x["contributionCount"] else 0
        longest = max(longest, cur)
    current = 0
    for x in reversed(days):
        if x["contributionCount"]:
            current += 1
        elif current or x is not days[-1]:
            break
    busiest = max(days, key=lambda x: x["contributionCount"]) if days else {"date": "", "contributionCount": 0}
    created = d.get("created") or f'{d.get("since", "2023")}-01-01'
    return {"days": days, "longest": longest, "current": current, "busiest": busiest,
            "active": sum(1 for x in days if x["contributionCount"]),
            "since": dt.date.fromisoformat(created).strftime("%b %Y")}


# ── Header: system bar, whoami, face + fingerprint panels, ECG ───────────────
BEAT = [(0, 0), (120, 0), (128, -7), (136, 0), (156, 0), (164, 9), (174, -32), (184, 22),
        (192, 0), (216, 0), (230, -9), (246, 0), (300, 0)]


def ecg(x0: float, y0: float, repeats: int) -> str:
    pts = [(x0 + x + i * 300, y0 + y) for i in range(repeats) for x, y in BEAT]
    return "M" + " L".join(f"{x:.0f},{y:.0f}" for x, y in pts)


FACE_LM = [(-30, -20), (-31, -2), (-28, 16), (-21, 31), (-11, 41), (0, 44), (11, 41), (21, 31),
           (28, 16), (31, -2), (30, -20), (-17, -14), (-8, -14), (8, -14), (17, -14), (0, -2),
           (-6, 7), (6, 7), (-11, 21), (0, 24), (11, 21)]
FACE_MESH = [(0, 11), (11, 12), (12, 15), (15, 13), (13, 14), (14, 10), (12, 16), (16, 18), (18, 19),
             (19, 20), (20, 17), (17, 13), (16, 17), (15, 19), (3, 18), (7, 20), (1, 11), (9, 14), (5, 19)]


def scan_panel(cx: float, cy: float, title: str, inner: str, caption: str, clip: str) -> str:
    x, y, w, h = cx - 62, cy - 78, 124, 150
    return (f'<g>{notched(x, y, w, h)}'
            f'{label(x + 10, y + 16, title, ACC, 8)}'
            f'<clipPath id="{clip}"><rect x="{x+1}" y="{y+22}" width="{w-2}" height="{h-23}"/></clipPath>'
            f'<g clip-path="url(#{clip})"><g transform="translate({cx},{cy + 8})">{inner}</g>'
            f'<rect class="scan" x="{x}" y="{y + 22}" width="{w}" height="26" fill="url(#beam)"/></g>'
            f'{label(cx, y + h + 16, caption, DIM, 8, "middle")}</g>')


def header() -> str:
    H = 360
    css = (".type{animation:type 1.2s steps(8) .2s both;}@keyframes type{from{width:0}to{width:96px}}"
           ".f1{opacity:0;animation:fade .7s ease 1.4s forwards;}.f2{opacity:0;animation:fade .7s ease 1.9s forwards;}"
           ".f3{opacity:0;animation:fade .7s ease 2.3s forwards;}@keyframes fade{to{opacity:1}}"
           ".on{animation:on 1.6s ease-in-out infinite;}@keyframes on{50%{opacity:.3}}"
           ".scan{animation:scan 2.6s ease-in-out infinite alternate;}@keyframes scan{to{transform:translateY(100px)}}"
           ".lm{animation:lm 2.4s ease-in-out infinite;}@keyframes lm{0%,100%{opacity:.25}50%{opacity:1}}"
           ".mesh{stroke-dasharray:400;stroke-dashoffset:400;animation:mesh 4s ease-in-out infinite;}"
           "@keyframes mesh{50%,100%{stroke-dashoffset:0}}"
           ".ring{animation:ring 3s ease-in-out infinite;}@keyframes ring{50%{stroke-opacity:.25}}"
           ".ok{opacity:0;animation:ok 4s ease-in-out infinite;}@keyframes ok{0%,55%{opacity:0}65%,100%{opacity:1}}"
           ".ecg{stroke-dasharray:1100;stroke-dashoffset:1100;animation:beat 3.6s linear infinite;}"
           "@keyframes beat{to{stroke-dashoffset:-1100}}")
    mesh = " ".join(f"M{FACE_LM[a][0]},{FACE_LM[a][1]} L{FACE_LM[b][0]},{FACE_LM[b][1]}" for a, b in FACE_MESH)
    dots = "".join(f'<circle class="lm" style="animation-delay:{i*0.11:.2f}s" cx="{x}" cy="{y}" r="1.9" fill="{ACC}"/>'
                   for i, (x, y) in enumerate(FACE_LM))
    face = (f'<ellipse cx="0" cy="8" rx="33" ry="44" fill="none" stroke="{ACC}" stroke-opacity=".3" stroke-dasharray="3 4"/>'
            f'<path class="mesh" d="{mesh}" fill="none" stroke="{ACC}" stroke-opacity=".5" stroke-width="1"/>{dots}')
    ridges = "".join(
        f'<ellipse class="ring" style="animation-delay:{i*0.2:.1f}s" cx="0" cy="4" rx="{6+i*6}" ry="{9+i*7.5}" '
        f'fill="none" stroke="{ACC}" stroke-opacity="{0.95-i*0.09:.2f}" stroke-width="1.8" stroke-linecap="round" '
        f'stroke-dasharray="{24+i*17} {6+i*3}" transform="rotate({i*11} 0 4)"/>' for i in range(7))
    intro = "".join(
        f'<text x="{CL}" y="{196 + i*22}" font-size="13.5"><tspan fill="{ACC}">&gt;&gt; </tspan>'
        f'<tspan fill="{TEXT}">{escape(a)}</tspan><tspan fill="{ACC}" font-weight="700">{escape(b)}</tspan></text>'
        for i, (a, b) in enumerate(INTRO))
    body = f"""{frame(W, H, top=True)}
<defs>
 <linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACC}" stop-opacity="0"/><stop offset="1" stop-color="{ACC}" stop-opacity=".5"/></linearGradient>
 <filter id="nglow" x="-10%" y="-40%" width="120%" height="180%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
 <clipPath id="tc"><rect class="type" x="{CL}" y="74" width="0" height="24"/></clipPath>
 <clipPath id="ecgc"><rect x="{CL}" y="270" width="{CR-CL}" height="80"/></clipPath>
</defs>
<rect x="{BL+10}" y="22" width="{BR-BL-20}" height="26" fill="#071119" stroke="{FAINT}" stroke-width="1"/>
{label(BL+22, 39, NODE, ACC, 9)}
<circle class="on" cx="{BR-224}" cy="35" r="3.5" fill="{GREEN}"/>
{label(BR-22, 39, STATUS, DIM, 9, "end")}
<g clip-path="url(#tc)"><text x="{CL}" y="92" fill="{DIM}" font-size="14">$ whoami</text></g>
<text class="f1" x="{CL-2}" y="150" fill="{ACC_HI}" font-size="46" font-weight="800" letter-spacing="2" filter="url(#nglow)">{escape(NAME)}</text>
<g class="f2">{intro}</g>
<text class="f3" x="{CL}" y="284" fill="{ACC}" font-size="14">$ <tspan class="cur">█</tspan></text>
{scan_panel(652, 168, "face id", face, "", "fc")}
<text x="652" y="256" fill="{DIM}" font-size="8" letter-spacing="1.6" text-anchor="middle">LIVENESS <tspan class="ok" fill="{GREEN}">✓ PASS</tspan></text>
{scan_panel(786, 168, "fingerprint", ridges, "1:N MATCH", "fpc")}
<g clip-path="url(#ecgc)"><path class="ecg" d="{ecg(CL, 322, 3)}" fill="none" stroke="{ACC}" stroke-width="1.6" stroke-linejoin="round" opacity=".85"/></g>
"""
    return svg(W, H, body, css, f"{NAME}: full-stack engineer, health data and biometric identity")


# ── Section header: ~/name  // 0N  +  $ command ──────────────────────────────
def section(name: str, num: int, cmd: str, comment: str = "") -> str:
    H = 96
    note = f'<tspan fill="{FAINT}"> # {escape(comment)}</tspan>' if comment else ""
    body = (frame(W, H) +
            f'<defs><linearGradient id="ul" x1="0" x2="1"><stop offset="0" stop-color="{ACC}"/>'
            f'<stop offset=".35" stop-color="{ACC_LO}"/><stop offset="1" stop-color="{FAINT}"/></linearGradient></defs>'
            f'<text x="{CL}" y="42" font-size="17" font-weight="800"><tspan fill="{ACC}">~/</tspan>'
            f'<tspan fill="{TEXT}">{escape(name)}</tspan></text>'
            f'<text x="{CR}" y="42" fill="{FAINT}" font-size="11" text-anchor="end">// {num:02d}</text>'
            f'<rect x="{CL}" y="52" width="{CR-CL}" height="1.5" fill="url(#ul)"/>'
            f'<text x="{CL}" y="82" font-size="13"><tspan fill="{ACC}">$ </tspan>'
            f'<tspan fill="{TEXT}">{escape(cmd)}</tspan>{note}</text>')
    return svg(W, H, body, title=f"~/{name}")


# ── Links: five buttons, each its own image so each is clickable ─────────────
def link_buttons() -> list[tuple[str, str, str, str]]:
    items = []
    if EMAIL:
        items.append(("email", "Email", "say hi", f"mailto:{EMAIL}"))
    if LINKEDIN:
        items.append(("linkedin", "LinkedIn", "in/" + LINKEDIN.rstrip("/").split("/")[-1][:16], LINKEDIN))
    items += [("skolia", "Skolia", "live demo", "https://skolia-omega.vercel.app"),
              ("lendwell", "LendWell", "live demo", "https://lendwel.vercel.app"),
              ("ats", "ATS Gen", "open source", "https://github.com/KwikirizaDan/ats-docs-generator")]
    return items[:5]


def button(i: int, n: int, title: str, sub: str) -> str:
    sw, H = W / n, 74
    x0 = i * sw
    # boxes stay equal width and each sits inside its own slice (see README layout)
    gap = max(12.0, (CR - CL - n * (sw - CL)) / max(n - 1, 1) + 1)
    bw = (CR - CL - gap * (n - 1)) / n
    gx = CL + i * (bw + gap)
    x = gx - x0
    css = ".arr{animation:nudge 1.8s ease-in-out infinite;}@keyframes nudge{50%{transform:translate(2px,-2px)}}"
    body = (frame(int(sw), H, int(x0)) + notched(x, 10, bw, 48) +
            f'<text x="{x+12}" y="32" fill="{ACC}" font-size="12.5" font-weight="700">{escape(title)}</text>'
            f'<text x="{x+12}" y="48" fill="{DIM}" font-size="9.5">{escape(sub)}</text>'
            f'<text class="arr" x="{x+bw-14}" y="36" fill="{ACC}" font-size="12" text-anchor="end">↗</text>')
    return svg(int(sw), H, body, css, title)


# ── Stats ────────────────────────────────────────────────────────────────────
def stats(d: dict, x: dict) -> str:
    H = 262
    css = (".t{opacity:0;animation:up .5s ease forwards;}@keyframes up{from{opacity:0}to{opacity:1}}"
           ".bar{transform-box:fill-box;transform-origin:left;animation:grow 1.2s ease .5s both;}"
           "@keyframes grow{from{transform:scaleX(0)}}")
    tiles = [("contributions", str(d["year_total"]), "in the last 365 days"),
             ("repositories", str(d["repos"]), "public + private"),
             ("pull requests", str(d["prs"]), "all time"),
             ("current streak", f'{x["current"]}d', f'longest: {x["longest"]} days')]
    gap = 12
    tw = (CR - CL - gap * 3) / 4
    out = [frame(W, H)]
    for i, (lab, val, sub) in enumerate(tiles):
        tx = CL + i * (tw + gap)
        out.append(f'<g class="t" style="animation-delay:{i*0.1:.1f}s">{notched(tx, 4, tw, 74)}'
                   f'{label(tx+12, 20, lab)}'
                   f'<text x="{tx+12}" y="50" fill="{ACC}" font-size="24" font-weight="800">{escape(val)}</text>'
                   f'<text x="{tx+12}" y="67" fill="{FAINT}" font-size="9.5">{escape(sub)}</text></g>')
    # leader-dot facts
    lw = 330
    out.append(notched(CL, 90, lw, 140))
    facts = [("followers", str(d["followers"])), ("paying clients", "10"), ("live products", "2"),
             ("active days", str(x["active"])), ("member since", x["since"])]
    for i, (k, v) in enumerate(facts):
        dots = "." * max(2, 18 - len(k))
        out.append(f'<text x="{CL+14}" y="{116 + i*24}" font-size="12.5"><tspan fill="{ACC}">{escape(k)}</tspan>'
                   f'<tspan fill="{FAINT}">{dots} </tspan><tspan fill="{TEXT}">{escape(v)}</tspan></text>')
    # languages
    rx, rw = CL + lw + gap, CR - CL - lw - gap
    out.append(notched(rx, 90, rw, 140))
    out.append(label(rx + 14, 110, "top languages"))
    bx, bw = rx + 14, rw - 28
    out.append('<g class="bar">')
    for lang in d["langs"]:
        w = bw * lang["pct"] / 100
        out.append(f'<rect x="{bx:.1f}" y="120" width="{max(w-2, 1):.1f}" height="6" fill="{lang["color"]}"/>')
        bx += w
    out.append("</g>")
    for i, lang in enumerate(d["langs"][:6]):
        col, row = i % 2, i // 2
        lx = rx + 14 + col * (rw - 28) / 2
        ly = 152 + row * 24
        out.append(f'<rect x="{lx}" y="{ly-8}" width="8" height="8" fill="{lang["color"]}"/>'
                   f'<text x="{lx+16}" y="{ly}" fill="{TEXT}" font-size="11.5">{escape(lang["name"])}</text>'
                   f'<text x="{lx + (rw-28)/2 - 18}" y="{ly}" fill="{DIM}" font-size="11" text-anchor="end">{lang["pct"]:.1f}%</text>')
    out.append(f'<text x="{CR}" y="252" fill="{FAINT}" font-size="9.5" text-anchor="end">// last sync {d["updated"]}</text>')
    return svg(W, H, "".join(out), css, "Stats")


# ── Contribution city ────────────────────────────────────────────────────────
def city(d: dict, x: dict) -> str:
    H = 470
    weeks = d["weeks"]
    cells = [(wi, di, day["contributionCount"]) for wi, w in enumerate(weeks) for di, day in enumerate(w["contributionDays"])]
    peak = max((c for *_, c in cells), default=0) or 1
    s, cos, sin = 10.5, 0.866, 0.5
    hw, hh = s * cos, s * sin
    ox, oy = 150, 150
    css = (".b{transform-box:fill-box;transform-origin:50% 100%;animation:rise 1.1s cubic-bezier(.2,.8,.2,1) both;}"
           "@keyframes rise{from{transform:scaleY(0)}}"
           ".tw{animation:tw 3.2s ease-in-out infinite;}@keyframes tw{50%{opacity:.15}}")
    pal = [("#0d1a26", "#0a1520", "#08111a"), ("#1e3a8a", "#172e6e", "#102256"),
           ("#1d4ed8", "#1a40b0", "#14318a"), ("#0ea5e9", "#0b86bf", "#086794"), ("#22d3ee", "#12b3cc", "#0b8ea3")]
    rnd = random.Random(11)
    out = [frame(W, H)]
    for _ in range(70):
        out.append(f'<circle class="tw" cx="{rnd.randint(CL, CR)}" cy="{rnd.randint(16, 170)}" r="{rnd.choice([.6, .9, 1.1])}" '
                   f'fill="#cbd5e1" style="animation-delay:{rnd.random()*3:.1f}s"/>')
    out.append(f'<circle cx="{CR-46}" cy="54" r="16" fill="#f1f5f9" opacity=".95"/><circle cx="{CR-39}" cy="49" r="15" fill="{BG}"/>'
               f'<circle cx="{CR-46}" cy="54" r="26" fill="#f1f5f9" opacity=".05"/>')
    for wi, di, c in sorted(cells, key=lambda t: (t[0] + t[1], t[0])):
        lvl = 0 if c == 0 else min(4, 1 + int(3.2 * c / peak))
        top, left, right = pal[lvl]
        h = 2.0 if c == 0 else 8 + 88 * (c / peak) ** 0.6
        bx = ox + (wi - di + 6) * hw
        by = oy + (wi + di) * hh
        g = (f'<polygon points="{bx:.1f},{by-h:.1f} {bx+hw:.1f},{by+hh-h:.1f} {bx:.1f},{by+2*hh-h:.1f} {bx-hw:.1f},{by+hh-h:.1f}" fill="{top}"/>'
             f'<polygon points="{bx-hw:.1f},{by+hh-h:.1f} {bx:.1f},{by+2*hh-h:.1f} {bx:.1f},{by+2*hh:.1f} {bx-hw:.1f},{by+hh:.1f}" fill="{left}"/>'
             f'<polygon points="{bx:.1f},{by+2*hh-h:.1f} {bx+hw:.1f},{by+hh-h:.1f} {bx+hw:.1f},{by+hh:.1f} {bx:.1f},{by+2*hh:.1f}" fill="{right}"/>')
        for k in range(max(0, int(h // 9) - 1)):
            wy = by + 2 * hh - h + 6 + k * 8
            for side, sx in ((-1, bx - hw * .62), (1, bx + hw * .38)):
                if rnd.random() < .7:
                    g += (f'<rect class="tw" x="{sx:.1f}" y="{wy + (hh*.35 if side < 0 else 0):.1f}" width="1.8" height="2.2" '
                          f'fill="#a5f3fc" style="animation-delay:{rnd.random()*4:.1f}s"/>')
        out.append(f'<g class="b" style="animation-delay:{wi*0.025:.2f}s">{g}</g>')
    b = x["busiest"]
    bday = dt.date.fromisoformat(b["date"]).strftime("%b %d") if b["date"] else "-"
    out.append(f'<text x="{CR}" y="210" font-size="11" text-anchor="end"><tspan fill="{ACC}" font-weight="700">{d["year_total"]:,}</tspan>'
               f'<tspan fill="{DIM}"> contributions · last 365 days</tspan></text>'
               f'<text x="{CR}" y="228" font-size="11" text-anchor="end" fill="{DIM}">busiest day <tspan fill="{TEXT}">{bday}</tspan> · {b["contributionCount"]}</text>'
               f'<text x="{CR}" y="246" font-size="11" text-anchor="end" fill="{DIM}">{x["active"]} active days</text>')
    out.append(f'<text x="{CL}" y="{H-14}" fill="{DIM}" font-size="9.5">quiet</text>')
    for i, (top, _, _) in enumerate(pal):
        out.append(f'<rect x="{CL + 42 + i*12}" y="{H-23}" width="9" height="9" fill="{top}"/>')
    out.append(f'<text x="{CL + 108}" y="{H-14}" fill="{DIM}" font-size="9.5">skyscraper</text>')
    return svg(W, H, "".join(out), css, "Contribution city")


# ── Project cards (two per row, each its own image) ──────────────────────────
def card(i: int, p: dict) -> str:
    col = i % 2
    sw, H = W // 2, 172
    x0 = col * sw
    gap = 14
    cw = (CR - CL - gap) / 2
    x = CL + col * (cw + gap) - x0
    badge_col = {"LIVE": GREEN, "OPEN SOURCE": GREEN, "BUILDING": PINK}.get(p["badge"].split(" ")[0], ACC)
    if p["badge"].startswith("OPEN"):
        badge_col = GREEN
    bw = 14 + 6.2 * len(p["badge"])
    arrow = " ↗" if p["url"] else ""
    out = [frame(sw, H, x0), notched(x, 6, cw, 150, 12),
           f'<text x="{x+16}" y="32" fill="{ACC}" font-size="14" font-weight="800">{escape(p["title"])}{arrow}</text>',
           f'<rect x="{x+16}" y="42" width="{bw:.0f}" height="15" fill="none" stroke="{badge_col}" stroke-width="1"/>',
           f'<text x="{x+16+bw/2:.0f}" y="53" fill="{badge_col}" font-size="8.5" letter-spacing="1.4" text-anchor="middle">{escape(p["badge"])}</text>']
    for j, line in enumerate(wrap(p["desc"], 52)[:3]):
        out.append(f'<text x="{x+16}" y="{80 + j*17}" fill="{TEXT}" font-size="11.5">{escape(line)}</text>')
    out.append(f'<text x="{x+16}" y="142" fill="{DIM}" font-size="10">{escape(p["tech"])}</text>'
               f'<text x="{x+cw-14}" y="142" fill="{AMBER if p["note"] == "live demo" else FAINT}" font-size="10" text-anchor="end">'
               f'{"● " if p["note"] == "live demo" else ""}{escape(p["note"])}</text>')
    return svg(sw, H, "".join(out), title=p["title"])


# ── Stack ────────────────────────────────────────────────────────────────────
def stack() -> str:
    H = 24 + len(STACK) * 36
    out = [frame(W, H)]
    for i, (lab, items) in enumerate(STACK):
        y = 10 + i * 36
        out.append(f'<text x="{CL}" y="{y+18}" fill="{DIM}" font-size="11.5">{escape(lab)}</text>'
                   f'<text x="{CL+118}" y="{y+18}" fill="{ACC}" font-size="12">›</text>')
        cx = CL + 140.0
        for it in items:
            w = 16 + 7.2 * len(it)
            out.append(f'<rect x="{cx:.0f}" y="{y+3}" width="{w:.0f}" height="22" fill="#071119" stroke="{ACC_LO}"/>'
                       f'<text x="{cx+w/2:.0f}" y="{y+18}" fill="{ACC}" font-size="11" font-weight="700" text-anchor="middle">{escape(it)}</text>')
            cx += w + 8
    return svg(W, H, "".join(out), title="Stack")


# ── Footer ───────────────────────────────────────────────────────────────────
def footer(d: dict) -> str:
    H = 120
    css = (".ecg{stroke-dasharray:700;stroke-dashoffset:700;animation:beat 3.6s linear infinite;}"
           "@keyframes beat{to{stroke-dashoffset:-700}}")
    body = (frame(W, H, bottom=True) +
            f'<text x="{CL}" y="34" font-size="13"><tspan fill="{ACC}">$ </tspan><tspan fill="{TEXT}">exit</tspan></text>'
            f'<text x="{CL}" y="56" font-size="13" fill="{TEXT}">connection to <tspan fill="{ACC}">kwikirizadan</tspan> closed. '
            f'<tspan fill="{FAINT}">// EOF</tspan><tspan class="cur" fill="{ACC}"> █</tspan></text>'
            f'<path class="ecg" d="{ecg(CR - 300, 50, 1)}" fill="none" stroke="{ACC}" stroke-width="1.4" opacity=".7"/>')
    return svg(W, H, body, title="Connection closed")


# ── README ───────────────────────────────────────────────────────────────────
def readme(d: dict, x: dict, links: list) -> str:
    pct = f"{100 // len(links)}%"
    btns = "".join(f'<a href="{u}"><img src="./assets/links/{k}.svg" width="{pct}" align="top" alt="{t}: {s}"></a>'
                   for k, t, s, u in links)
    rows = []
    for i in range(0, len(PROJECTS), 2):
        row = ""
        for p in PROJECTS[i:i + 2]:
            img = f'<img src="./assets/card-{p["slug"]}.svg" width="50%" align="top" alt="{escape(p["title"])}: {escape(p["desc"])}">'
            row += f'<a href="{p["url"]}">{img}</a>' if p["url"] else img
        rows.append(row)
    nl = "\n"
    return f"""<p align="center">
<img src="./assets/header.svg" width="100%" align="top" alt="Kwikiriza Dan: full-stack engineer, health data and biometric identity. OpenMRS, FHIR R4, Next.js, FastAPI, PostgreSQL. Building hospital systems in Uganda at Global Surgical Initiatives.">
<img src="./assets/sec-links.svg" width="100%" align="top" alt="Links">
{btns}
<img src="./assets/sec-stats.svg" width="100%" align="top" alt="Stats">
<img src="./assets/stats.svg" width="100%" align="top" alt="{d['year_total']} contributions in the last year, {d['repos']} repositories, {d['prs']} pull requests, longest streak {x['longest']} days, 10 paying clients, member since {x['since']}.">
<img src="./assets/sec-city.svg" width="100%" align="top" alt="Contribution city">
<img src="./assets/city.svg" width="100%" align="top" alt="Contribution city: an isometric night skyline, one building per day of the last year.">
<img src="./assets/sec-projects.svg" width="100%" align="top" alt="Projects">
{nl.join(rows)}
<img src="./assets/sec-stack.svg" width="100%" align="top" alt="Stack">
<img src="./assets/stack.svg" width="100%" align="top" alt="Stack: TypeScript, Python, Java, Next.js, React, FastAPI, Spring Boot, PostgreSQL, Redis, Docker, Kubernetes, OpenMRS, FHIR R4, Keycloak, Metabase and more.">
<img src="./assets/footer.svg" width="100%" align="top" alt="Connection closed.">
</p>

<!-- Generated by tools/profile/generate.py: edit that file, not this one. -->
"""


def main() -> None:
    d = json.loads(DATA.read_text(encoding="utf-8")) if "--offline" in sys.argv else fetch()
    x = derived(d)
    links = link_buttons()
    (ASSETS / "links").mkdir(parents=True, exist_ok=True)
    for old in list(ASSETS.glob("*.svg")) + list((ASSETS / "links").glob("*.svg")):
        old.unlink()
    files = {
        "header.svg": header(),
        "sec-links.svg": section("links", 1, "ping kwikirizadan --all-channels"),
        "sec-stats.svg": section("stats", 2, "gh stats --user kwikirizadan"),
        "sec-city.svg": section("contribution-city", 3, "render-city --last 365d", "one building per day"),
        "sec-projects.svg": section("projects", 4, "ls -l ~/projects"),
        "sec-stack.svg": section("stack", 5, "scan --loadout --top-level"),
        "stats.svg": stats(d, x),
        "city.svg": city(d, x),
        "stack.svg": stack(),
        "footer.svg": footer(d),
    }
    for i, (k, t, s, _) in enumerate(links):
        files[f"links/{k}.svg"] = button(i, len(links), t, s)
    for i, p in enumerate(PROJECTS):
        files[f"card-{p['slug']}.svg"] = card(i, p)
    for name, content in files.items():
        (ASSETS / name).write_text(content, encoding="utf-8", newline="\n")
    (ROOT / "README.md").write_text(readme(d, x, links), encoding="utf-8", newline="\n")
    print(f"rendered {len(files)} SVGs + README.md")


if __name__ == "__main__":
    main()
