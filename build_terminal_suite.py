import html
import json
import os
import urllib.request
from pathlib import Path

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
    """Fetch real language byte ratios across owned non-fork repos via GitHub GraphQL."""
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


def build_arsenal_svg():
    """Module 1: Tactical Arsenal // CLI Loadout Cartridges (800x154)."""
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
                f'<rect x="{x+5}" y="{y+2}" width="11" height="8" rx="3" fill="#FFD56B"/>'
                f'<rect x="{x+2}" y="{y+8}" width="11" height="8" rx="3" fill="#FF6A1A"/>'
                f'<rect x="{x+7}" y="{y+4}" width="2" height="2" fill="#120B0C"/>'
                f'<rect x="{x+9}" y="{y+12}" width="2" height="2" fill="#120B0C"/>'
            )
        if kind == "arch":
            return (
                f'<polygon points="{x+9},{y+1} {x+17},{y+17} {x+12},{y+17} {x+9},{y+11} {x+6},{y+17} {x+1},{y+17}" fill="#FF6A1A"/>'
                f'<polygon points="{x+9},{y+4} {x+11},{y+9} {x+7},{y+9}" fill="#FFD56B"/>'
            )
        if kind == "bash":
            return (
                f'<rect x="{x+1}" y="{y+2}" width="16" height="14" rx="2" fill="none" stroke="#FFD56B" stroke-width="1.5"/>'
                f'<polyline points="{x+4},{y+6} {x+8},{y+9} {x+4},{y+12}" fill="none" stroke="#FF6A1A" stroke-width="1.8"/>'
                f'<line x1="{x+9}" y1="{y+12}" x2="{x+14}" y2="{y+12}" stroke="#FFD56B" stroke-width="1.8"/>'
            )
        if kind == "sql":
            return (
                f'<ellipse cx="{x+9}" cy="{y+4}" rx="7" ry="2.6" fill="#FFD56B"/>'
                f'<path d="M{x+2},{y+4} v9 c0,1.5 3.1,2.6 7,2.6 s7,-1.1 7,-2.6 v-9" fill="none" stroke="#FF6A1A" stroke-width="1.5"/>'
                f'<path d="M{x+2},{y+8.5} c0,1.5 3.1,2.6 7,2.6 s7,-1.1 7,-2.6" fill="none" stroke="#FFD56B" stroke-width="1.2"/>'
            )
        return (
            f'<polygon points="{x+9},{y+1} {x+17},{y+9} {x+9},{y+17} {x+1},{y+9}" fill="#C92822" stroke="#FF6A1A" stroke-width="1.2"/>'
            f'<circle cx="{x+9}" cy="{y+6}" r="1.7" fill="#FFD56B"/>'
            f'<circle cx="{x+9}" cy="{y+12}" r="1.7" fill="#FFD56B"/>'
            f'<circle cx="{x+13}" cy="{y+9}" r="1.5" fill="#FFF8E0"/>'
            f'<line x1="{x+9}" y1="{y+6}" x2="{x+9}" y2="{y+12}" stroke="#FFD56B" stroke-width="1.2"/>'
        )

    cards = []
    cw, gap, x0 = 142, 10, 26
    for idx, (name, role, level, status, dot_col, kind) in enumerate(items):
        cx = x0 + idx * (cw + gap)
        cy = 50
        delay = f"{idx * 0.14:.2f}s"
        pts = f"{cx+8},{cy} {cx+cw},{cy} {cx+cw},{cy+78} {cx+cw-8},{cy+86} {cx},{cy+86} {cx},{cy+8}"
        bars = []
        for b in range(5):
            bx = cx + 14 + b * 14
            by = cy + 48
            fill = "#FFD56B" if b < level and b >= 3 else ("#FF6A1A" if b < level else "#2D1618")
            bars.append(f'<rect x="{bx}" y="{by}" width="10" height="7" rx="1" fill="{fill}"/>')
        cards.append(f"""
        <g class="cart" style="animation-delay:{delay}">
          <polygon points="{pts}" fill="#170E10" stroke="#7E2A20" stroke-width="1.4"/>
          <line x1="{cx+10}" y1="{cy+1}" x2="{cx+46}" y2="{cy+1}" stroke="#FF6A1A" stroke-width="2"/>
          {icon_svg(kind, cx + 12, cy + 12)}
          <text x="{cx+35}" y="{cy+22}" fill="#FFF2DC" font-size="11.5" font-weight="700" font-family="{MONO_FONT}">{html.escape(name)}</text>
          <text x="{cx+35}" y="{cy+35}" fill="#B8897A" font-size="8.5" font-family="{MONO_FONT}">{html.escape(role)}</text>
          <text x="{cx+10}" y="{cy+55}" fill="#8F3B2E" font-size="9" font-family="{MONO_FONT}">[</text>
          {''.join(bars)}
          <text x="{cx+84}" y="{cy+55}" fill="#8F3B2E" font-size="9" font-family="{MONO_FONT}">]</text>
          <line x1="{cx+10}" y1="{cy+64}" x2="{cx+cw-10}" y2="{cy+64}" stroke="#351618" stroke-width="1"/>
          <circle cx="{cx+16}" cy="{cy+75}" r="3" fill="{dot_col}" class="led" style="animation-delay:{delay}"/>
          <text x="{cx+25}" y="{cy+78.5}" fill="{dot_col}" font-size="9" font-weight="700" font-family="{MONO_FONT}">{html.escape(status)}</text>
        </g>""")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="154" viewBox="0 0 800 154">
  <defs>
    <linearGradient id="bgA" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0B080A"/>
      <stop offset="100%" stop-color="#1D0B0D"/>
    </linearGradient>
    <linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FF6A1A" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFD56B" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#FF6A1A" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="clipA"><rect x="14" y="10" width="772" height="134" rx="8"/></clipPath>
    <style>
      @keyframes popIn {{ 0% {{ opacity: 0; transform: translateY(6px); }} 100% {{ opacity: 1; transform: translateY(0); }} }}
      @keyframes pulseLed {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
      @keyframes scanX {{ 0% {{ transform: translateX(-180px); }} 100% {{ transform: translateX(920px); }} }}
      .cart {{ opacity: 0; animation: popIn 0.5s ease-out forwards; }}
      .led {{ animation: pulseLed 2.4s ease-in-out infinite; }}
      .beam {{ animation: scanX 5.5s linear infinite; }}
    </style>
  </defs>
  <rect width="800" height="154" fill="url(#bgA)" rx="10"/>
  <rect x="12" y="8" width="776" height="138" rx="8" fill="none" stroke="#541C17" stroke-width="1.5"/>
  <rect x="18" y="14" width="764" height="126" rx="6" fill="#120A0C" stroke="#943020" stroke-width="1.5"/>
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
    """Module 2: 100-Node Pixel Waffle Matrix (25x4 = 100 squares, 1 sq = 1%)."""
    nodes = []
    for tier_idx, (name, pct) in enumerate(langs):
        c_fill, c_stroke = TIER_COLORS[min(tier_idx, len(TIER_COLORS) - 1)]
        for _ in range(pct):
            nodes.append((c_fill, c_stroke))
    nodes = (nodes + [("#241214", "#481C18")] * 100)[:100]

    COLS, ROWS = 25, 4
    CELL, GAP = 24, 5
    X0, Y0 = 38, 49

    rects = []
    for i, (fill, stroke) in enumerate(nodes):
        col = i // ROWS
        row = i % ROWS
        rx = X0 + col * (CELL + GAP)
        ry = Y0 + row * (CELL + GAP)
        delay = f"{(col * 0.035 + row * 0.045):.3f}s"
        rects.append(
            f'<rect class="sq" x="{rx}" y="{ry}" width="{CELL}" height="{CELL}" rx="3" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.2" style="animation-delay:{delay}"/>'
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

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="196" viewBox="0 0 800 196">
  <defs>
    <linearGradient id="bgL" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0B080A"/>
      <stop offset="100%" stop-color="#1E0B0D"/>
    </linearGradient>
    <style>
      @keyframes lit {{ 0% {{ opacity: 0.12; }} 60% {{ opacity: 1; }} 100% {{ opacity: 0.94; }} }}
      .sq {{ opacity: 0.12; animation: lit 0.55s ease-out forwards; }}
    </style>
  </defs>
  <rect width="800" height="196" fill="url(#bgL)" rx="10"/>
  <rect x="12" y="8" width="776" height="180" rx="8" fill="none" stroke="#541C17" stroke-width="1.5"/>
  <rect x="18" y="14" width="764" height="168" rx="6" fill="#120A0C" stroke="#943020" stroke-width="1.5"/>
  <rect x="26" y="22" width="4" height="16" fill="#FFD56B"/>
  <text x="38" y="34" fill="#FFD56B" font-size="12.5" font-weight="700" letter-spacing="1" font-family="{MONO_FONT}">LANGUAGES // 100-NODE PIXEL MATRIX (1 SQ = 1%)</text>
  <text x="770" y="34" text-anchor="end" fill="#FF6A1A" font-size="10" font-weight="700" font-family="{MONO_FONT}">LIVE TELEMETRY // {repo_count} PUBLIC REPOS</text>
  <line x1="26" y1="42" x2="774" y2="42" stroke="#3B1816" stroke-width="1"/>
  {''.join(rects)}
  {''.join(legend)}
</svg>
"""
    Path("language_matrix.svg").write_text(svg)
    print(f"Saved language_matrix.svg ({langs})")


def build_footer_svg():
    """Module 3: Animated $ git push origin main Magma Terminal Sign-Off (800x56)."""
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

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="56" viewBox="0 0 800 56">
  <defs>
    <style>
      @keyframes fillStep {{ 0%, 12% {{ opacity: 0.14; }} 24%, 85% {{ opacity: 1; }} 100% {{ opacity: 0.14; }} }}
      @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
      .blk {{ opacity: 0.14; animation: fillStep 3.6s ease-in-out infinite; }}
      .cur {{ animation: blink 1s step-end infinite; }}
    </style>
  </defs>
  <rect width="800" height="56" fill="#0B080A" rx="8"/>
  <rect x="12" y="6" width="776" height="44" rx="6" fill="#130A0C" stroke="#943020" stroke-width="1.5"/>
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
