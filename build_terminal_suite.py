import html
import json
import math
import os
import urllib.request
import base64
from io import BytesIO
from pathlib import Path
import numpy as np
from PIL import Image


def encode_bg_slice(slice_name, w, h, quality=74):
    sp = Path("bg_slices") / slice_name
    if not sp.exists():
        return None
    arr = np.array(Image.open(sp).convert("RGB").resize((w, h), Image.Resampling.LANCZOS), dtype=np.float32)
    arr = np.power(np.clip(arr / 255.0, 0.0, 1.0), 1.18) * 255.0
    arr *= np.array([1.03, 0.87, 0.89], dtype=np.float32)[None, None, :]
    arr = np.clip(arr * 0.72, 0, 255).astype(np.uint8)
    buf = BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="JPEG", quality=quality, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

USERNAME = os.environ.get("GITHUB_USERNAME", "Ritul13")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

MONO_FONT = "'JetBrains Mono', 'Fira Code', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

TIER_COLORS = [
    ("#FFD56B", "#FF9A3C"),  # Tier 0: Incandescent Gold
    ("#FF6A1A", "#C92822"),  # Tier 1: Solar Orange
    ("#C92822", "#7A1816"),  # Tier 2: Magma Crimson
    ("#7A2B1D", "#3F1512"),  # Tier 3: Deep Ember
]


def fetch_language_percentages(username, token):
    if not token:
        print("No GITHUB_TOKEN found — using preview language matrix (72/18/6/4).")
        return [("PYTHON", 72), ("HTML/CSS", 18), ("BASH", 6), ("SQL", 4)], 6

    query = """
    query($login: String!) {
      user(login: $login) {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
          totalCount
          nodes {
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "Ritul13-Magma-Terminal-Suite",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    repos = data["data"]["user"]["repositories"]
    repo_count = int(repos["totalCount"])
    totals = {}
    for node in repos["nodes"]:
        for edge in node["languages"]["edges"]:
            name = edge["node"]["name"].upper()
            if name in ("SHELL", "BASH"):
                name = "BASH"
            elif name in ("HTML", "CSS"):
                name = "HTML/CSS"
            totals[name] = totals.get(name, 0) + int(edge["size"])

    if not totals:
        return [("PYTHON", 100)], repo_count

    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    if len(ranked) > 4:
        top3 = ranked[:3]
        other_bytes = sum(v for _, v in ranked[3:])
        ranked = top3 + [("OTHER", other_bytes)]

    grand = sum(v for _, v in ranked)
    exact = [(name, (val / grand) * 100.0) for name, val in ranked]

    floored = [(name, int(pct), pct - int(pct)) for name, pct in exact]
    rem = 100 - sum(c for _, c, _ in floored)
    order = sorted(range(len(floored)), key=lambda i: floored[i][2], reverse=True)
    counts = [c for _, c, _ in floored]
    for i in order[:rem]:
        counts[i] += 1

    result = [(floored[i][0], counts[i]) for i in range(len(floored)) if counts[i] > 0]
    return result, repo_count


def hex_lerp(h1, h2, t):
    t = max(0.0, min(1.0, t))
    c1 = tuple(int(h1[i:i + 2], 16) for i in (1, 3, 5))
    c2 = tuple(int(h2[i:i + 2], 16) for i in (1, 3, 5))
    out = tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))
    return f"#{out[0]:02X}{out[1]:02X}{out[2]:02X}"


def magma_gradient(u):
    stops = [
        (0.00, "#1D0F11"),
        (0.24, "#5E1716"),
        (0.48, "#C92822"),
        (0.70, "#FF6A1A"),
        (0.88, "#FFD56B"),
        (1.00, "#FFF2CE"),
    ]
    u = max(0.0, min(1.0, u))
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if u <= p1:
            return hex_lerp(c0, c1, (u - p0) / max(p1 - p0, 1e-6))
    return stops[-1][1]


def build_arsenal_svg():
    items = [
        ("PYTHON",     "DATA // CORE",  5, "READY",   "#5CE08A", "py"),
        ("ARCH LINUX", "OS // DAILY",   5, "ACTIVE",  "#5CE08A", "arch"),
        ("GNU BASH",   "SHELL // OPS",  4, "MOUNTED", "#5CE08A", "bash"),
        ("SQL",        "DB // QUERY",   4, "ONLINE",  "#5CE08A", "sql"),
        ("GIT",        "VC // COMMITS", 5, "PUSHED",  "#FF6A1A", "git"),
    ]

    def icon_svg(kind, x, y):
        if kind == "py":
            return (
                f'<g class="py-top">'
                f'<rect x="{x+5}" y="{y+2}" width="11" height="8" rx="3" fill="#FFD56B"/>'
                f'<rect class="py-eye-a" x="{x+7}" y="{y+4}" width="2" height="2" fill="#120B0C"/>'
                f'</g>'
                f'<g class="py-bot">'
                f'<rect x="{x+2}" y="{y+8}" width="11" height="8" rx="3" fill="#FF6A1A"/>'
                f'<rect class="py-eye-b" x="{x+9}" y="{y+12}" width="2" height="2" fill="#120B0C"/>'
                f'</g>'
            )
        if kind == "arch":
            return (
                f'<polygon class="arch-peak" points="{x+9},{y+1} {x+17},{y+17} {x+12},{y+17} {x+9},{y+11} {x+6},{y+17} {x+1},{y+17}" fill="#FF6A1A"/>'
                f'<polygon points="{x+9},{y+4} {x+11},{y+9} {x+7},{y+9}" fill="#FFD56B"/>'
                f'<circle class="arch-spark" cx="{x+4}" cy="{y+15}" r="1.4" fill="#FFF2CE"/>'
            )
        if kind == "bash":
            return (
                f'<rect x="{x+1}" y="{y+2}" width="16" height="14" rx="2" fill="none" stroke="#FFD56B" stroke-width="1.5"/>'
                f'<polyline class="bash-chev" points="{x+4},{y+6} {x+8},{y+9} {x+4},{y+12}" fill="none" stroke="#FF6A1A" stroke-width="1.8"/>'
                f'<line class="bash-cur" x1="{x+9}" y1="{y+12}" x2="{x+14}" y2="{y+12}" stroke="#FFD56B" stroke-width="1.8"/>'
            )
        if kind == "sql":
            return (
                f'<ellipse class="sql-t1" cx="{x+9}" cy="{y+4}" rx="7" ry="2.6" fill="#FFD56B"/>'
                f'<path class="sql-t2" d="M{x+2},{y+4} v4.5 c0,1.5 3.1,2.6 7,2.6 s7,-1.1 7,-2.6 v-4.5" fill="none" stroke="#FF6A1A" stroke-width="1.5"/>'
                f'<path class="sql-t3" d="M{x+2},{y+8.5} v4.5 c0,1.5 3.1,2.6 7,2.6 s7,-1.1 7,-2.6 v-4.5" fill="none" stroke="#FFD56B" stroke-width="1.4"/>'
            )
        return (
            f'<polygon points="{x+9},{y+1} {x+17},{y+9} {x+9},{y+17} {x+1},{y+9}" fill="#8E1F1B" stroke="#FF6A1A" stroke-width="1.2"/>'
            f'<line x1="{x+9}" y1="{y+6}" x2="{x+9}" y2="{y+12}" stroke="#FFD56B" stroke-width="1.2"/>'
            f'<line x1="{x+9}" y1="{y+12}" x2="{x+13}" y2="{y+9}" stroke="#FF9A3C" stroke-width="1.0"/>'
            f'<circle cx="{x+9}" cy="{y+6}" r="1.6" fill="#FFD56B"/>'
            f'<circle cx="{x+9}" cy="{y+12}" r="1.6" fill="#FFD56B"/>'
            f'<circle cx="{x+13}" cy="{y+9}" r="1.5" fill="#FFD56B"/>'
            f'<circle class="git-pkt" cx="{x+9}" cy="{y+12}" r="1.6" fill="#FFF8E0"/>'
        )

    cards = []
    cw, gap, x0 = 142, 10, 26
    for idx, (name, role, level, status, dot_col, kind) in enumerate(items):
        cx = x0 + idx * (cw + gap)
        cy = 50
        tile_delay = f"{idx * 2.0:.2f}s"
        led_delay = f"{idx * 0.45:.2f}s"
        pts = f"{cx+8},{cy} {cx+cw},{cy} {cx+cw},{cy+78} {cx+cw-8},{cy+86} {cx},{cy+86} {cx},{cy+8}"

        bars = []
        for b in range(5):
            bx = cx + 14 + b * 14
            by = cy + 48
            if b < level:
                fill = "#FFD56B" if b >= 3 else "#FF6A1A"
                cell_delay = f"{(idx * 0.55 + b * 0.22):.2f}s"
                bars.append(
                    f'<rect class="ecell" x="{bx}" y="{by}" width="10" height="7" rx="1" fill="{fill}" style="animation-delay:{cell_delay}"/>'
                )
            else:
                bars.append(f'<rect x="{bx}" y="{by}" width="10" height="7" rx="1" fill="#2A1416"/>')

        cards.append(f"""
        <g>
          <polygon class="tile-shell" points="{pts}" fill="#140B0D" fill-opacity="0.80" stroke="#7A2A20" stroke-width="1.3" style="animation-delay:{tile_delay}"/>
          <line class="tile-lip" x1="{cx+10}" y1="{cy+1}" x2="{cx+54}" y2="{cy+1}" stroke="#FF6A1A" stroke-width="2" style="animation-delay:{tile_delay}"/>
          {icon_svg(kind, cx + 12, cy + 12)}
          <text x="{cx+35}" y="{cy+22}" fill="#FFF2DC" font-size="11.5" font-weight="700" font-family="{MONO_FONT}">{html.escape(name)}</text>
          <text x="{cx+35}" y="{cy+35}" fill="#B8897A" font-size="8.5" font-family="{MONO_FONT}">{html.escape(role)}</text>
          <text x="{cx+10}" y="{cy+55}" fill="#8F3B2E" font-size="9" font-family="{MONO_FONT}">[</text>
          {''.join(bars)}
          <text x="{cx+84}" y="{cy+55}" fill="#8F3B2E" font-size="9" font-family="{MONO_FONT}">]</text>
          <line x1="{cx+10}" y1="{cy+64}" x2="{cx+cw-10}" y2="{cy+64}" stroke="#351618" stroke-width="1"/>
          <circle cx="{cx+16}" cy="{cy+75}" r="3" fill="{dot_col}" class="led" style="animation-delay:{led_delay}"/>
          <text x="{cx+25}" y="{cy+78.5}" fill="{dot_col}" font-size="9" font-weight="700" font-family="{MONO_FONT}">{html.escape(status)}</text>
        </g>""")

    bg_uri = encode_bg_slice("04_arsenal_loadout.png", 800, 154)
    bg_el = f'<image href="{bg_uri}" x="0" y="0" width="800" height="154" preserveAspectRatio="none"/>' if bg_uri else '<rect width="800" height="154" fill="url(#bgA)"/>'
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="154" viewBox="0 0 800 154">
  <defs>
    <linearGradient id="bgA" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0B080A"/>
      <stop offset="100%" stop-color="#1D0B0D"/>
    </linearGradient>
    <linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FF6A1A" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFD56B" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#FF6A1A" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="clipA"><rect x="14" y="10" width="772" height="134" rx="8"/></clipPath>
    <style>
      @keyframes rackShell {{ 0%, 100% {{ stroke: #6F251C; }} 8%, 18% {{ stroke: #FF8A34; }} 28% {{ stroke: #6F251C; }} }}
      @keyframes rackLip {{ 0%, 100% {{ stroke: #B84222; opacity: 0.72; }} 8%, 18% {{ stroke: #FFD56B; opacity: 1; }} 28% {{ stroke: #B84222; opacity: 0.72; }} }}
      @keyframes cellWave {{ 0%, 55%, 100% {{ opacity: 0.78; }} 18% {{ opacity: 1; }} 32% {{ opacity: 0.42; }} }}
      @keyframes pulseLed {{ 0%, 100% {{ opacity: 0.96; }} 50% {{ opacity: 0.36; }} }}
      @keyframes scanX {{ 0% {{ transform: translateX(-180px); }} 100% {{ transform: translateX(920px); }} }}
      @keyframes pyTop {{ 0%, 100% {{ transform: translate(0px, 0px); }} 50% {{ transform: translate(0px, -1px); }} }}
      @keyframes pyBot {{ 0%, 100% {{ transform: translate(0px, 0px); }} 50% {{ transform: translate(0px, 1px); }} }}
      @keyframes pyEyeA {{ 0%, 45% {{ fill: #120B0C; }} 50%, 60% {{ fill: #FFF8E0; }} 65%, 100% {{ fill: #120B0C; }} }}
      @keyframes pyEyeB {{ 0%, 82% {{ fill: #120B0C; }} 86%, 94% {{ fill: #FFF8E0; }} 100% {{ fill: #120B0C; }} }}
      @keyframes archGlow {{ 0%, 100% {{ fill: #E65C1C; }} 50% {{ fill: #FF8D33; }} }}
      @keyframes archSpark {{ 0% {{ transform: translate(0px, 0px); opacity: 0; }} 18% {{ opacity: 0.95; }} 72% {{ transform: translate(5px, -12px); opacity: 0.85; }} 100% {{ transform: translate(5px, -14px); opacity: 0; }} }}
      @keyframes bashCur {{ 0%, 52% {{ opacity: 1; }} 53%, 100% {{ opacity: 0; }} }}
      @keyframes bashChev {{ 0%, 76%, 100% {{ transform: translateX(0px); }} 82%, 88% {{ transform: translateX(1.3px); }} }}
      @keyframes sqlRing1 {{ 0%, 18% {{ fill: #FFF2CE; }} 30%, 100% {{ fill: #E0A84E; }} }}
      @keyframes sqlRing2 {{ 0%, 26% {{ stroke: #C9521E; }} 38%, 54% {{ stroke: #FFD56B; }} 68%, 100% {{ stroke: #C9521E; }} }}
      @keyframes sqlRing3 {{ 0%, 54% {{ stroke: #A86B32; }} 66%, 82% {{ stroke: #FFF2CE; }} 94%, 100% {{ stroke: #A86B32; }} }}
      @keyframes gitPacket {{ 0% {{ transform: translate(0px, 0px); opacity: 0.2; }} 15% {{ transform: translate(0px, 0px); opacity: 1; }} 46% {{ transform: translate(0px, -6px); opacity: 1; }} 62% {{ transform: translate(0px, 0px); opacity: 0.8; }} 88% {{ transform: translate(4px, -3px); opacity: 1; }} 100% {{ transform: translate(4px, -3px); opacity: 0; }} }}

      .tile-shell {{ animation: rackShell 10s ease-in-out infinite; }}
      .tile-lip {{ animation: rackLip 10s ease-in-out infinite; }}
      .ecell {{ animation: cellWave 8s ease-in-out infinite; }}
      .led {{ animation: pulseLed 3.2s ease-in-out infinite; }}
      .beam {{ animation: scanX 9s linear infinite; }}
      .py-top {{ animation: pyTop 6s ease-in-out infinite; }}
      .py-bot {{ animation: pyBot 6s ease-in-out infinite; }}
      .py-eye-a {{ animation: pyEyeA 6.4s ease-in-out infinite; }}
      .py-eye-b {{ animation: pyEyeB 6.4s ease-in-out infinite; }}
      .arch-peak {{ animation: archGlow 5.5s ease-in-out infinite; }}
      .arch-spark {{ animation: archSpark 7s ease-in-out infinite; }}
      .bash-cur {{ animation: bashCur 1.4s step-end infinite; }}
      .bash-chev {{ animation: bashChev 6s ease-in-out infinite; }}
      .sql-t1 {{ animation: sqlRing1 5.4s ease-in-out infinite; }}
      .sql-t2 {{ animation: sqlRing2 5.4s ease-in-out infinite; }}
      .sql-t3 {{ animation: sqlRing3 5.4s ease-in-out infinite; }}
      .git-pkt {{ animation: gitPacket 6.5s ease-in-out infinite; }}
    </style>
  </defs>
  {bg_el}
  <rect x="12" y="8" width="776" height="138" rx="8" fill="none" stroke="#541C17" stroke-width="1.5"/>
  <rect x="18" y="14" width="764" height="126" rx="6" fill="#10080A" fill-opacity="0.68" stroke="#943020" stroke-width="1.5"/>
  <rect x="26" y="22" width="4" height="16" fill="#FF6A1A"/>
  <text x="38" y="34" fill="#FFD56B" font-size="12.5" font-weight="700" letter-spacing="1" font-family="{MONO_FONT}">TACTICAL ARSENAL // CLI LOADOUT CARTRIDGES</text>
  <text x="770" y="34" text-anchor="end" fill="#A86B5E" font-size="10" font-family="{MONO_FONT}">LS ~/ARSENAL [5 LOADED]</text>
  <line x1="26" y1="43" x2="774" y2="43" stroke="#3B1816" stroke-width="1"/>
  {''.join(cards)}
  <g clip-path="url(#clipA)">
    <rect class="beam" x="0" y="44" width="120" height="96" fill="url(#sweep)"/>
  </g>
</svg>
"""
    Path("arsenal_loadout.svg").write_text(svg)
    print("Saved arsenal_loadout.svg")


def build_language_matrix_svg(langs, repo_count):
    live_nodes = []
    for tier_idx, (name, pct) in enumerate(langs):
        c_fill, c_stroke = TIER_COLORS[min(tier_idx, len(TIER_COLORS) - 1)]
        for _ in range(pct):
            live_nodes.append((c_fill, c_stroke))
    live_nodes = (live_nodes + [("#241214", "#481C18")] * 100)[:100]

    COLS, ROWS = 25, 4
    CELL, GAP = 24, 5
    X0, Y0 = 38, 49

    def eq_cell(col, row, phase):
        h = 2.25 + 1.40 * math.sin(col * 0.46 - phase) + 0.50 * math.sin(col * 0.92 + phase * 1.3)
        level = ROWS - row
        if h >= level:
            return {3: "#C92822", 2: "#FF6A1A", 1: "#FFAE42", 0: "#FFF2CE"}[row], "0.98"
        if h >= level - 0.55:
            return "#5A1715", "0.66"
        return "#1D0F11", "0.34"

    def bass_cell(col, row, ring_r):
        d = abs(col - 12.0) / 12.0
        closeness = max(0.0, 1.0 - abs(d - ring_r) / 0.30)
        row_bias = (row / 3.0) * 0.25 + 0.75
        u = min(1.0, closeness * row_bias)
        if u > 0.14:
            return magma_gradient(u), f"{0.45 + 0.53 * u:.2f}"
        return "#1D0F11", "0.34"

    kf_rules = []
    rects = []
    for i in range(100):
        col = i // ROWS
        row = i % ROWS
        rx = X0 + col * (CELL + GAP)
        ry = Y0 + row * (CELL + GAP)
        live_fill, _ = live_nodes[i]

        seed_val = (col * 17 + row * 31 + 7) % 13
        if seed_val == 0:
            b_fill, b_op = "#9E361E", "0.86"
        elif seed_val in (3, 8):
            b_fill, b_op = "#5E1816", "0.72"
        else:
            b_fill, b_op = "#1D0F11", "0.36"

        p_col = col / 24.0
        g24 = magma_gradient(max(0.0, min(1.0, 0.2 + 0.8 * math.sin((p_col * 1.4) * math.pi))))
        g31 = magma_gradient(max(0.0, min(1.0, 0.18 + 0.82 * (0.5 + 0.5 * math.sin(p_col * 5.0 - 1.4)))))
        g37 = magma_gradient(max(0.0, min(1.0, 0.22 + 0.78 * (0.5 + 0.5 * math.cos(p_col * 4.5 + row * 0.55)))))

        e45, o45 = eq_cell(col, row, 0.2)
        e52, o52 = eq_cell(col, row, 2.3)
        e59, o59 = eq_cell(col, row, 4.4)

        r66, ro66 = bass_cell(col, row, 0.06)
        r72, ro72 = bass_cell(col, row, 0.54)
        r77, ro77 = bass_cell(col, row, 0.96)

        if row <= 1:
            d96, do96 = "#231112", "0.44"
        elif row == 2:
            d96, do96 = "#561816", "0.62"
        else:
            d96, do96 = "#8A241A", "0.76"

        kf_rules.append(
            f"@keyframes m{i}{{"
            f"0%{{fill:#1D0F11;opacity:.40}}"
            f"9%{{fill:{b_fill};opacity:{b_op}}}"
            f"16%{{fill:#1D0F11;opacity:.40}}"
            f"24%{{fill:{g24};opacity:.90}}"
            f"31%{{fill:{g31};opacity:.92}}"
            f"37%{{fill:{g37};opacity:.94}}"
            f"45%{{fill:{e45};opacity:{o45}}}"
            f"52%{{fill:{e52};opacity:{o52}}}"
            f"59%{{fill:{e59};opacity:{o59}}}"
            f"66%{{fill:{r66};opacity:{ro66}}}"
            f"72%{{fill:{r72};opacity:{ro72}}}"
            f"77%{{fill:{r77};opacity:{ro77}}}"
            f"84%,91%{{fill:{live_fill};opacity:.95}}"
            f"96%{{fill:{d96};opacity:{do96}}}"
            f"100%{{fill:#1D0F11;opacity:.40}}"
            f"}}"
        )
        rects.append(
            f'<rect x="{rx}" y="{ry}" width="{CELL}" height="{CELL}" rx="3" '
            f'fill="#1D0F11" stroke="#361617" stroke-width="1.1" '
            f'style="animation:m{i} 12s ease-in-out infinite"/>'
        )

    legend = []
    lx = 38
    ly = 172
    for tier_idx, (name, pct) in enumerate(langs):
        c_fill, c_stroke = TIER_COLORS[min(tier_idx, len(TIER_COLORS) - 1)]
        label = f"{name} {pct}%"
        legend.append(
            f'<rect x="{lx}" y="{ly-10}" width="11" height="11" rx="2" fill="{c_fill}" stroke="{c_stroke}" stroke-width="1"/>'
            f'<text x="{lx+17}" y="{ly}" fill="#EFE0D4" font-size="11" font-weight="700" font-family="{MONO_FONT}">{html.escape(label)}</text>'
        )
        lx += 34 + len(label) * 7.8

    bg_uri = encode_bg_slice("05_language_matrix.png", 800, 196)
    bg_el = f'<image href="{bg_uri}" x="0" y="0" width="800" height="196" preserveAspectRatio="none"/>' if bg_uri else '<rect width="800" height="196" fill="url(#bgL)"/>'
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="196" viewBox="0 0 800 196">
  <defs>
    <linearGradient id="bgL" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0B080A"/>
      <stop offset="100%" stop-color="#1E0B0D"/>
    </linearGradient>
    <style>
      {''.join(kf_rules)}
    </style>
  </defs>
  {bg_el}
  <rect x="12" y="8" width="776" height="180" rx="8" fill="none" stroke="#541C17" stroke-width="1.5"/>
  <rect x="18" y="14" width="764" height="168" rx="6" fill="#10080A" fill-opacity="0.68" stroke="#943020" stroke-width="1.5"/>
  <rect x="26" y="22" width="4" height="16" fill="#FFD56B"/>
  <text x="38" y="34" fill="#FFD56B" font-size="12.5" font-weight="700" letter-spacing="1" font-family="{MONO_FONT}">LANGUAGES // 100-NODE MAGMA RIPPLE MATRIX (1 SQ = 1%)</text>
  <text x="770" y="34" text-anchor="end" fill="#FF6A1A" font-size="10" font-weight="700" font-family="{MONO_FONT}">LIVE TELEMETRY // {repo_count} PUBLIC REPOS</text>
  <line x1="26" y1="42" x2="774" y2="42" stroke="#3B1816" stroke-width="1"/>
  {''.join(rects)}
  {''.join(legend)}
</svg>
"""
    Path("language_matrix.svg").write_text(svg)
    size_kb = Path("language_matrix.svg").stat().st_size / 1024.0
    print(f"Saved language_matrix.svg ({langs}, {size_kb:.1f} KB)")


def build_footer_svg():
    blocks = []
    n_blocks = 18
    bx0 = 352
    for i in range(n_blocks):
        bx = bx0 + i * 10
        ratio = i / (n_blocks - 1)
        col = "#C92822" if ratio < 0.3 else ("#FF6A1A" if ratio < 0.72 else "#FFD56B")
        delay = f"{i * 0.08:.2f}s"
        blocks.append(
            f'<rect class="blk" x="{bx}" y="22" width="7" height="12" rx="1" fill="{col}" style="animation-delay:{delay}"/>'
        )

    bg_uri = encode_bg_slice("06_terminal_footer.png", 800, 56)
    bg_el = f'<image href="{bg_uri}" x="0" y="0" width="800" height="56" preserveAspectRatio="none"/>' if bg_uri else '<rect width="800" height="56" fill="#0B080A"/>'
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="56" viewBox="0 0 800 56">
  <defs>
    <style>
      @keyframes fillStep {{ 0%, 12% {{ opacity: 0.14; }} 24%, 85% {{ opacity: 1; }} 100% {{ opacity: 0.14; }} }}
      @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
      .blk {{ opacity: 0.14; animation: fillStep 3.6s ease-in-out infinite; }}
      .cur {{ animation: blink 1s step-end infinite; }}
    </style>
  </defs>
  {bg_el}
  <rect x="12" y="6" width="776" height="44" rx="6" fill="#10080A" fill-opacity="0.72" stroke="#943020" stroke-width="1.5"/>
  <text x="26" y="32" fill="#FF6A1A" font-size="11.5" font-weight="700" font-family="{MONO_FONT}">ritul13@6RebelSinner9</text>
  <text x="178" y="32" fill="#9E7E74" font-size="11.5" font-family="{MONO_FONT}">~ $</text>
  <text x="204" y="32" fill="#FFF2DC" font-size="11.5" font-weight="700" font-family="{MONO_FONT}">git push origin main</text>
  <rect x="346" y="19" width="190" height="18" rx="3" fill="#1B0D0F" stroke="#5A221C" stroke-width="1"/>
  {''.join(blocks)}
  <text x="544" y="32" fill="#FFD56B" font-size="11" font-weight="700" font-family="{MONO_FONT}">100%</text>
  <text x="766" y="32" text-anchor="end" fill="#5CE08A" font-size="10.5" font-weight="700" font-family="{MONO_FONT}">UP-TO-DATE // GITHUB.COM/RITUL13</text>
  <rect class="cur" x="772" y="22" width="6" height="12" fill="#FF6A1A"/>
</svg>
"""
    Path("terminal_footer.svg").write_text(svg)
    print("Saved terminal_footer.svg")


def main():
    langs, repo_count = fetch_language_percentages(USERNAME, TOKEN)
    build_arsenal_svg()
    build_language_matrix_svg(langs, repo_count)
    build_footer_svg()


if __name__ == "__main__":
    main()
