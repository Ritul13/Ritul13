from collections import deque
import json
import math
import os
import sys
import urllib.request
import numpy as np
from PIL import Image, ImageDraw

SHEET_PATH = "goblin_sheet.png"
OUTPUT_PATH = "goblin_heist.gif"
USERNAME = os.environ.get("GITHUB_USERNAME", "Ritul13")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

W, H = 800, 280

# Magma Pixel HUD Palette (locked to build_trigun.py)
BG_TOP = (10, 8, 10)
BG_BOT = (30, 10, 12)
PANEL_BG = (16, 10, 12)
GRID_LINE = (24, 13, 15)
BORDER_EMBER = (148, 48, 32)
BORDER_DIM = (78, 26, 20)
MAGMA_CRIMSON = (212, 42, 34)
SOLAR_ORANGE = (255, 106, 26)
GOLD_BRIGHT = (255, 213, 107)
WHITE_HOT = (255, 248, 224)
TEXT_MUTED = (168, 146, 138)
TEXT_BRIGHT = (238, 224, 214)
DUST_LIGHT = (192, 174, 156)
DUST_MID = (126, 104, 92)
DUST_DARK = (66, 48, 44)
GREEN_OK = (106, 212, 132)

# Extended 5x7 Pixel Font (matches Trigun HUD + CLI symbols)
FONT_5X7 = {
    "A": ["01110","10001","10001","11111","10001","10001","10001"],
    "B": ["11110","10001","10001","11110","10001","10001","11110"],
    "C": ["01110","10001","10000","10000","10000","10001","01110"],
    "D": ["11100","10010","10001","10001","10001","10010","11100"],
    "E": ["11111","10000","10000","11110","10000","10000","11111"],
    "F": ["11111","10000","10000","11110","10000","10000","00000"],
    "G": ["01110","10001","10000","10111","10001","10001","01110"],
    "H": ["10001","10001","10001","11111","10001","10001","10001"],
    "I": ["01110","00100","00100","00100","00100","00100","01110"],
    "J": ["00111","00010","00010","00010","10010","10010","01100"],
    "K": ["10001","10010","10100","11000","10100","10010","10001"],
    "L": ["10000","10000","10000","10000","10000","10000","11111"],
    "M": ["10001","11011","10101","10101","10001","10001","10001"],
    "N": ["10001","11001","10101","10011","10001","10001","10001"],
    "O": ["01110","10001","10001","10001","10001","10001","01110"],
    "P": ["11110","10001","10001","11110","10000","10000","00000"],
    "Q": ["01110","10001","10001","10001","10101","10010","01101"],
    "R": ["11110","10001","10001","11110","10100","10010","10001"],
    "S": ["01111","10000","10000","01110","00001","00001","11110"],
    "T": ["11111","00100","00100","00100","00100","00100","00100"],
    "U": ["10001","10001","10001","10001","10001","10001","01110"],
    "V": ["10001","10001","10001","10001","10001","01010","00100"],
    "W": ["10001","10001","10001","10101","10101","11011","10001"],
    "X": ["10001","10001","01010","00100","01010","10001","10001"],
    "Y": ["10001","10001","01010","00100","00100","00100","00100"],
    "Z": ["11111","00001","00010","00100","01000","10000","11111"],
    "0": ["01110","10011","10101","10101","11001","10001","01110"],
    "1": ["00100","01100","00100","00100","00100","00100","01110"],
    "2": ["01110","10001","00001","00110","01000","10000","11111"],
    "3": ["11110","00001","00001","01110","00001","00001","11110"],
    "4": ["00010","00110","01010","10010","11111","00010","00010"],
    "5": ["11111","10000","11110","00001","00001","10001","01110"],
    "6": ["01110","10000","11110","10001","10001","10001","01110"],
    "7": ["11111","00001","00010","00100","01000","01000","01000"],
    "8": ["01110","10001","10001","01110","10001","10001","01110"],
    "9": ["01110","10001","10001","01111","00001","00010","01100"],
    "/": ["00001","00010","00010","00100","01000","01000","10000"],
    ":": ["00000","00100","00100","00000","00100","00100","00000"],
    "-": ["00000","00000","00000","11111","00000","00000","00000"],
    ".": ["00000","00000","00000","00000","00000","01100","01100"],
    "!": ["00100","00100","00100","00100","00100","00000","00100"],
    "[": ["01110","01000","01000","01000","01000","01000","01110"],
    "]": ["01110","00010","00010","00010","00010","00010","01110"],
    "~": ["00000","01001","10110","00000","00000","00000","00000"],
    "$": ["00100","01111","10100","01110","00101","11110","00100"],
    "@": ["01110","10001","10111","10101","10111","10000","01110"],
    "_": ["00000","00000","00000","00000","00000","00000","11111"],
    "|": ["00100","00100","00100","00100","00100","00100","00100"],
    "+": ["00000","00100","00100","11111","00100","00100","00000"],
    " ": ["00000","00000","00000","00000","00000","00000","00000"],
}


def draw_pixel_text(draw, x, y, text, color, scale=2, align="left", shadow=None):
    text = text.upper()
    char_w = 6 * scale
    total_w = len(text) * char_w - scale
    if align == "right":
        x -= total_w
    elif align == "center":
        x -= total_w // 2
    for idx, ch in enumerate(text):
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        cx = x + idx * char_w
        for row_i, row in enumerate(glyph):
            for col_i, bit in enumerate(row):
                if bit == "1":
                    px = cx + col_i * scale
                    py = y + row_i * scale
                    if shadow is not None:
                        draw.rectangle([px + 1, py + 1, px + scale, py + scale], fill=shadow)
                    draw.rectangle([px, py, px + scale - 1, py + scale - 1], fill=color)
    return total_w


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def fetch_github_stats(username, token):
    """Pull real live commits, peak day & streak via GitHub GraphQL API."""
    if not token:
        print("No GITHUB_TOKEN found — using local preview stats (40 / 20 / 4).")
        return 40, 20, 4

    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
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
            "User-Agent": "Ritul13-Goblin-Daemon",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = int(cal["totalContributions"])
    all_days = [d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]]
    peak = max(all_days) if all_days else 0

    streak = 0
    for count in reversed(all_days):
        if count > 0:
            streak += 1
        elif streak > 0:
            break
    if streak == 0:
        cur = best = 0
        for count in all_days:
            cur = cur + 1 if count > 0 else 0
            best = max(best, cur)
        streak = best

    return total, peak, streak


def clean_quadrant(rgba_arr, target_h):
    """
    Extract one crisp pixel-art goblin pose from a quadrant.
    Handles native PNG alpha OR flattened white/solid backgrounds cleanly.
    """
    arr = rgba_arr.copy()
    qh, qw = arr.shape[:2]
    edge_a = np.concatenate([arr[0, :, 3], arr[-1, :, 3], arr[:, 0, 3], arr[:, -1, 3]])
    has_alpha = (edge_a < 40).mean() > 0.65

    if has_alpha:
        fg = arr[:, :, 3] >= 120
    else:
        # Border flood-fill fallback if sheet was saved without alpha
        corners = np.array([arr[0, 0, :3], arr[0, -1, :3], arr[-1, 0, :3], arr[-1, -1, :3]], dtype=float)
        bg_rgb = np.median(corners, axis=0)
        dist = np.abs(arr[:, :, :3].astype(float) - bg_rgb).max(axis=2)
        bg_cand = dist < 34
        is_bg = np.zeros((qh, qw), dtype=bool)
        q = deque()
        for x in range(qw):
            for y in (0, qh - 1):
                if bg_cand[y, x] and not is_bg[y, x]:
                    is_bg[y, x] = True
                    q.append((y, x))
        for y in range(qh):
            for x in (0, qw - 1):
                if bg_cand[y, x] and not is_bg[y, x]:
                    is_bg[y, x] = True
                    q.append((y, x))
        while q:
            cy, cx = q.popleft()
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < qh and 0 <= nx < qw and not is_bg[ny, nx] and bg_cand[ny, nx]:
                    is_bg[ny, nx] = True
                    q.append((ny, nx))
        fg = ~is_bg

    # Drop tiny noise specks (<60px) while keeping all genuine sprite elements (flying sack, sparks)
    visited = np.zeros((qh, qw), dtype=bool)
    clean_fg = np.zeros((qh, qw), dtype=bool)
    for sy in range(qh):
        for sx in range(qw):
            if fg[sy, sx] and not visited[sy, sx]:
                comp = []
                cq = deque([(sy, sx)])
                visited[sy, sx] = True
                while cq:
                    cy, cx = cq.popleft()
                    comp.append((cy, cx))
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < qh and 0 <= nx < qw and fg[ny, nx] and not visited[ny, nx]:
                            visited[ny, nx] = True
                            cq.append((ny, nx))
                if len(comp) >= 40:
                    for cy, cx in comp:
                        clean_fg[cy, cx] = True

    ys, xs = np.where(clean_fg)
    if len(xs) == 0:
        raise RuntimeError("Empty quadrant detected in goblin_sheet.png — verify the 2x2 sprite sheet.")

    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1

    cropped = arr[y0:y1, x0:x1].copy()
    cropped[:, :, 3] = np.where(clean_fg[y0:y1, x0:x1], 255, 0).astype(np.uint8)

    pil = Image.fromarray(cropped, mode="RGBA")
    scale = target_h / max(pil.height, 1)
    new_w = max(1, int(round(pil.width * scale)))
    # Crisp pixel downscale (BOX for clean anti-aliased outlines -> hard alpha cutoff)
    resized = pil.resize((new_w, target_h), Image.Resampling.BOX)
    ra = np.array(resized, dtype=np.uint8)
    ra[:, :, 3] = np.where(ra[:, :, 3] >= 115, 255, 0).astype(np.uint8)
    return Image.fromarray(ra, mode="RGBA")


def load_goblin_poses(sheet_path):
    if not os.path.exists(sheet_path):
        sys.exit(f"Error: '{sheet_path}' not found at repo root. Save the 4-pose sprite sheet as '{sheet_path}' first.")
    img = Image.open(sheet_path).convert("RGBA")
    arr = np.array(img, dtype=np.uint8)
    sh, sw = arr.shape[:2]
    mx, my = sw // 2, sh // 2

    poses = {
        "snatch": clean_quadrant(arr[0:my, 0:mx], target_h=116),
        "trip":   clean_quadrant(arr[0:my, mx:sw], target_h=114),
        "glance": clean_quadrant(arr[my:sh, 0:mx], target_h=102),
        "bolt":   clean_quadrant(arr[my:sh, mx:sw], target_h=116),
    }
    print("Extracted 4 goblin poses:", {k: v.size for k, v in poses.items()})
    return poses


def build_materialize_map(h, w, block=2):
    """Exact 2x2 razor-sharp micro-pixel scatter map (matching Trigun v4.1)."""
    rng = np.random.default_rng(1337)
    yi = (np.arange(h) // block).astype(int)
    xi = (np.arange(w) // block).astype(int)
    bh = int(yi.max()) + 1
    bw = int(xi.max()) + 1
    yy, xx = np.mgrid[0:bh, 0:bw]
    base = 0.40 * (1.0 - yy / max(bh - 1, 1)) + 0.15 * (xx / max(bw - 1, 1))
    noise = rng.random((bh, bw)) * 0.60
    g = base + noise
    g = (g - g.min()) / max(g.max() - g.min(), 1e-6)
    return g[yi[:, None], xi[None, :]]


def apply_2x2_materialize(sprite_rgba, mat_map, prog):
    if prog >= 1.0:
        return sprite_rgba
    arr = np.array(sprite_rgba)
    if prog <= 0.0:
        arr[:, :, 3] = 0
        return Image.fromarray(arr, mode="RGBA")
    opaque = arr[:, :, 3] > 0
    hide = mat_map > prog
    edge_warm = opaque & (~hide) & (mat_map > prog - 0.15)
    edge_hot = opaque & (~hide) & (mat_map > prog - 0.06)
    arr[hide, 3] = 0
    arr[edge_warm, 0], arr[edge_warm, 1], arr[edge_warm, 2] = 255, 145, 45
    arr[edge_hot, 0], arr[edge_hot, 1], arr[edge_hot, 2] = 255, 248, 224
    return Image.fromarray(arr, mode="RGBA")


def build_base_terminal():
    """Chamfered Magma Terminal window matching Trigun's dark obsidian-to-crimson HUD."""
    y_grad = np.linspace(0.0, 1.0, H)[:, None, None]
    top = np.array(BG_TOP, dtype=float)
    bot = np.array(BG_BOT, dtype=float)
    bg_arr = np.broadcast_to((top * (1.0 - y_grad) + bot * y_grad).astype(np.uint8), (H, W, 3)).copy()

    img = Image.fromarray(bg_arr, mode="RGB")
    draw = ImageDraw.Draw(img)

    # Subtle 16px background grid
    for gx in range(0, W, 16):
        draw.line([(gx, 0), (gx, H)], fill=GRID_LINE)
    for gy in range(0, H, 16):
        draw.line([(0, gy), (W, gy)], fill=GRID_LINE)

    # Outer double chamfered tactical frame
    draw.rounded_rectangle([12, 10, W - 12, H - 10], radius=8, outline=BORDER_DIM, width=2)
    draw.rounded_rectangle([22, 20, W - 22, H - 20], radius=6, fill=PANEL_BG, outline=BORDER_EMBER, width=2)

    # Terminal title bar
    draw.rectangle([24, 22, W - 24, 48], fill=(26, 12, 14))
    draw.line([(24, 48), (W - 24, 48)], fill=BORDER_EMBER, width=1)

    # Glowing magma window dots
    draw.ellipse([36, 30, 46, 40], fill=MAGMA_CRIMSON)
    draw.ellipse([52, 30, 62, 40], fill=SOLAR_ORANGE)
    draw.ellipse([68, 30, 78, 40], fill=GOLD_BRIGHT)

    # Window title & PID label
    draw_pixel_text(draw, 92, 31, "RITUL13@6REBELSINNER9 : ~/STATS", GOLD_BRIGHT, scale=1)
    draw_pixel_text(draw, W - 36, 31, "DAEMON // GOBLIN_HEIST", SOLAR_ORANGE, scale=1, align="right")

    # Floor stage line for the goblin chase
    draw.line([(36, 234), (W - 36, 234)], fill=BORDER_DIM, width=1)
    # Subtle stage corner ticks
    for cx, cy, dx, dy in [(30, 56, 7, 7), (W - 30, 56, -7, 7), (30, H - 28, 7, -7), (W - 30, H - 28, -7, -7)]:
        draw.line([(cx, cy), (cx + dx, cy)], fill=SOLAR_ORANGE, width=1)
        draw.line([(cx, cy), (cx, cy + dy)], fill=SOLAR_ORANGE, width=1)

    return img


def draw_pixel_flame(draw, cx, cy, phase, scale=1.0):
    """Crisp animated pixel streak flame."""
    flick = int(round(math.sin(phase * 10.0) * 1.5))
    r = max(3, int(round(7 * scale)))
    # Outer solar-orange teardrop
    draw.polygon([
        (cx, cy - r - 4 + flick),
        (cx + r, cy + 1),
        (cx + r - 2, cy + r),
        (cx - r + 2, cy + r),
        (cx - r, cy + 1),
    ], fill=SOLAR_ORANGE)
    # Inner gold core
    ri = max(2, r - 3)
    draw.polygon([
        (cx, cy - ri - 1 - flick // 2),
        (cx + ri, cy + 2),
        (cx, cy + ri + 1),
        (cx - ri, cy + 2),
    ], fill=GOLD_BRIGHT)
    draw.rectangle([cx - 1, cy + 1, cx + 1, cy + 3], fill=WHITE_HOT)


def draw_pixel_coin(draw, cx, cy, spin_phase):
    """Spinning glowing gold pixel coin."""
    w = max(3, int(round(6 + 2 * math.cos(spin_phase))))
    h = 7
    draw.ellipse([cx - w - 2, cy - h - 2, cx + w + 2, cy + h + 2], outline=SOLAR_ORANGE, width=1)
    draw.ellipse([cx - w, cy - h, cx + w, cy + h], fill=GOLD_BRIGHT, outline=(120, 62, 16), width=2)
    draw.rectangle([cx - max(1, w // 3), cy - 3, cx + max(1, w // 3), cy + 2], fill=WHITE_HOT)


def draw_dust_cloud(draw, x, y, prog):
    """Chunky pixel dust puff trail behind tripping/sprinting feet."""
    if not (0.0 < prog < 1.0):
        return
    fade = 1.0 - prog
    col = lerp_color(PANEL_BG, DUST_LIGHT if prog < 0.35 else (DUST_MID if prog < 0.7 else DUST_DARK), fade)
    r = 3 + int(prog * 6)
    draw.rectangle([x - r, y - r + 2, x + r, y + 3], fill=col)
    draw.rectangle([x - r + 3, y - r - 1, x + r - 2, y + 1], fill=col)


def draw_trigun_laser_cameo(frame, draw, target_x, target_y, lock_prog, t_global):
    """
    Trigun upstairs cameo: diagonal crimson sniper beam sweeping down from the top border,
    locking an animated orange-gold reticle onto the goblin with [LOCK // GOBLIN_DAEMON].
    """
    src_x = 185
    src_y = 20

    # Beam sweeps down quickly in the first 22% of lock_prog
    sweep_u = min(1.0, lock_prog / 0.22)
    cur_x = int(src_x + (target_x - src_x) * sweep_u)
    cur_y = int(src_y + (target_y - src_y) * sweep_u)

    # Translucent crimson outer beam + hot core
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.line([(src_x, src_y), (cur_x, cur_y)], fill=(255, 50, 38, 95), width=5)
    ld.line([(src_x, src_y), (cur_x, cur_y)], fill=(255, 110, 48, 195), width=2)
    ld.line([(src_x, src_y), (cur_x, cur_y)], fill=(255, 240, 210, 235), width=1)
    frame.paste(layer, (0, 0), layer)

    # Muzzle entry glow at top frame border
    draw.rectangle([src_x - 3, src_y - 1, src_x + 3, src_y + 3], fill=SOLAR_ORANGE)
    draw.rectangle([src_x - 1, src_y, src_x + 1, src_y + 2], fill=WHITE_HOT)

    # Reticle snaps onto goblin once laser lands
    if lock_prog >= 0.20:
        lu = (lock_prog - 0.20) / 0.80
        scale = 1.65 - 0.65 * min(1.0, lu * 2.8)
        blink = 1.0 if int(t_global * 14) % 4 != 0 else 0.45
        r_out = int(20 * scale)
        r_in = int(9 * scale)
        c_out = lerp_color(PANEL_BG, MAGMA_CRIMSON, blink)
        c_in = lerp_color(PANEL_BG, GOLD_BRIGHT, blink)

        draw.ellipse([target_x - r_out, target_y - r_out, target_x + r_out, target_y + r_out], outline=c_out, width=2)
        draw.ellipse([target_x - r_in, target_y - r_in, target_x + r_in, target_y + r_in], outline=c_in, width=1)
        draw.line([(target_x - r_out - 6, target_y), (target_x + r_out + 6, target_y)], fill=c_out, width=1)
        draw.line([(target_x, target_y - r_out - 6), (target_x, target_y + r_out + 6)], fill=c_out, width=1)
        draw.rectangle([target_x - 2, target_y - 2, target_x + 2, target_y + 2], fill=WHITE_HOT)

        # Flashing HUD lock callout above reticle
        tag_col = WHITE_HOT if int(t_global * 10) % 2 == 0 else MAGMA_CRIMSON
        draw.rectangle([target_x - 4, target_y - r_out - 24, target_x + 178, target_y - r_out - 8], fill=(28, 10, 12), outline=MAGMA_CRIMSON)
        draw_pixel_text(draw, target_x + 2, target_y - r_out - 19, "[LOCK // GOBLIN_DAEMON]", tag_col, scale=1)


def main():
    total_commits, peak_day, streak_days = fetch_github_stats(USERNAME, TOKEN)
    poses = load_goblin_poses(SHEET_PATH)
    base_term = build_base_terminal()
    snatch_map = build_materialize_map(poses["snatch"].height, poses["snatch"].width, block=2)

    # Save local pose extraction debug check (never on GitHub Actions)
    if not TOKEN:
        dbg = Image.new("RGB", (560, 140), (24, 38, 46))
        dd = ImageDraw.Draw(dbg)
        for y in range(0, 140, 10):
            for x in range(0, 560, 10):
                if ((x // 10) + (y // 10)) % 2 == 0:
                    dd.rectangle([x, y, x + 9, y + 9], fill=(34, 52, 62))
        ox = 14
        for name in ("snatch", "trip", "glance", "bolt"):
            sp = poses[name]
            dbg.paste(sp, (ox, 130 - sp.height), sp)
            ox += sp.width + 18
        dbg.save("debug_goblin_poses.png")
        print("Saved debug_goblin_poses.png (local sprite verify — do not commit).")

    FLOOR_Y = 234
    raw_frames = []
    durations = []
    key_indices = []

    def render_frame(
        t_global,
        streak_state="ok",         # ok | snatched | stolen | restored
        footer_log="",
        footer_col=TEXT_MUTED,
        pose_name=None,
        gob_x=260,
        gob_y_off=0,
        mat_prog=1.0,
        flame_pos=None,            # (x, y, scale) while flying into sack
        coin_pos=None,             # (x, y, spin)
        oof_alpha=0.0,
        laser_prog=-1.0,
        laser_target=(420, 165),
        dust_list=(),
        sparks=(),
        ms=75,
    ):
        frame = base_term.copy()
        draw = ImageDraw.Draw(frame)

        # CLI prompt line
        draw_pixel_text(draw, 40, 62, "$ CAT ~/STATS --LIVE", SOLAR_ORANGE, scale=2)
        if int(t_global * 3.0) % 2 == 0:
            draw.rectangle([288, 62, 297, 75], fill=GOLD_BRIGHT)

        # Live stats readout bar (always readable!)
        y_stat = 90
        draw_pixel_text(draw, 40, y_stat, "COMMITS:", TEXT_MUTED, scale=2)
        draw_pixel_text(draw, 144, y_stat, f"{total_commits}", WHITE_HOT, scale=2)
        draw_pixel_text(draw, 206, y_stat, "|  PEAK:", TEXT_MUTED, scale=2)
        draw_pixel_text(draw, 312, y_stat, f"{peak_day}", GOLD_BRIGHT, scale=2)
        draw_pixel_text(draw, 368, y_stat, "|  STREAK:", TEXT_MUTED, scale=2)

        sx_val = 498
        if streak_state == "ok":
            draw_pixel_flame(draw, sx_val + 8, y_stat + 6, t_global)
            draw_pixel_text(draw, sx_val + 24, y_stat, f"{streak_days} DAYS", GOLD_BRIGHT, scale=2)
        elif streak_state == "restored":
            draw_pixel_flame(draw, sx_val + 8, y_stat + 6, t_global, scale=1.15)
            col = WHITE_HOT if int(t_global * 16) % 2 == 0 else GOLD_BRIGHT
            draw_pixel_text(draw, sx_val + 24, y_stat, f"{streak_days} DAYS", col, scale=2)
        elif streak_state in ("snatched", "stolen"):
            col = MAGMA_CRIMSON if int(t_global * 8) % 2 == 0 else SOLAR_ORANGE
            draw_pixel_text(draw, sx_val, y_stat, "[!] STOLEN!", col, scale=2)

        # Thin separator under stats
        draw.line([(36, 114), (W - 36, 114)], fill=BORDER_DIM, width=1)

        # Dust puffs behind feet
        for dx, dy, dp in dust_list:
            draw_dust_cloud(draw, int(dx), int(dy), dp)

        # Dropped bouncing gold coin
        if coin_pos is not None:
            cx, cy, sp = coin_pos
            draw_pixel_coin(draw, int(cx), int(cy), sp)

        # Composite baby goblin sprite cleanly clipped inside panel bounds
        if pose_name is not None:
            spr = poses[pose_name]
            if pose_name == "snatch" and mat_prog < 1.0:
                spr = apply_2x2_materialize(spr, snatch_map, mat_prog)
            px = int(round(gob_x))
            py = int(round(FLOOR_Y - spr.height + gob_y_off))

            # Subtle grounded pixel shadow
            if mat_prog > 0.6 and -40 < px < W - 30:
                sw_half = max(14, spr.width // 3)
                scx = px + spr.width // 2
                draw.ellipse([scx - sw_half, FLOOR_Y - 4, scx + sw_half, FLOOR_Y + 2], fill=(9, 5, 6))

            # Paste clipped to inner terminal frame (24..W-24)
            stage = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            stage.paste(spr, (px, py), spr)
            stage_arr = np.array(stage)
            stage_arr[:, :24, 3] = 0
            stage_arr[:, W - 24:, 3] = 0
            stage = Image.fromarray(stage_arr, mode="RGBA")
            frame.paste(stage, (0, 0), stage)

            # Snatched streak flame flying into the open burlap sack
            if flame_pos is not None:
                fx, fy, fsc = flame_pos
                draw_pixel_flame(draw, int(fx), int(fy), t_global, scale=fsc)
                draw_pixel_text(draw, int(fx) + 12, int(fy) - 6, f"{streak_days}D", GOLD_BRIGHT, scale=1, shadow=(10, 5, 6))

            # Comic pixel "OOF!" burst above tripping goblin
            if oof_alpha > 0.05:
                ocol = lerp_color(PANEL_BG, GOLD_BRIGHT, oof_alpha)
                draw_pixel_text(draw, px + spr.width - 14, py - 14, "OOF!", ocol, scale=2, shadow=(12, 6, 8))

        # Gold loot sparks
        for spx, spy, scol in sparks:
            if 26 < spx < W - 26 and 52 < spy < FLOOR_Y:
                draw.rectangle([int(spx), int(spy), int(spx) + 2, int(spy) + 2], fill=scol)

        # Trigun sniper laser cameo sweeping down from top border
        if 0.0 <= laser_prog <= 1.0:
            draw_trigun_laser_cameo(frame, draw, int(laser_target[0]), int(laser_target[1]), laser_prog, t_global)

        # Bottom terminal status log line
        if footer_log:
            draw_pixel_text(draw, 40, 243, footer_log, footer_col, scale=1)
        draw_pixel_text(draw, W - 40, 243, "PID:1337 // ARCH LINUX", BORDER_EMBER, scale=1, align="right")

        raw_frames.append(np.array(frame, dtype=np.uint8))
        durations.append(ms)

    t = 0.0

    # BEAT 0 [0.00-1.50s]: Clean readable live stats hold
    for k in range(15):
        render_frame(
            t,
            streak_state="ok",
            footer_log="[+] SYSTEM NOMINAL // STREAK_DAEMON ACTIVE",
            footer_col=GREEN_OK,
            ms=100,
        )
        t += 0.100

    # BEAT 1 [1.50-2.55s]: 2x2 micro-pixel goblin materialize + sneaky pause
    for k in range(15):
        u = (k + 1) / 15.0
        render_frame(
            t,
            streak_state="ok",
            footer_log="[!] MOTION DETECTED NEAR ~/STATS...",
            footer_col=SOLAR_ORANGE,
            pose_name="snatch",
            gob_x=290,
            mat_prog=min(1.0, u * 1.45),
            ms=70,
        )
        t += 0.070

    # BEAT 2 [2.55-3.90s]: THE SNATCH — yanks the flaming streak badge into his burlap sack!
    for k in range(18):
        u = k / 17.0
        if k == 6:
            key_indices.append(len(raw_frames))
        # Flame arcs from (506, 96) down into the open sack around (384, 178)
        fx = 506 + (386 - 506) * (u ** 0.85)
        fy = 96 + (178 - 96) * (u ** 1.2) - 24 * math.sin(u * math.pi)
        fsc = max(0.35, 1.15 - 0.55 * u)
        spks = [
            (fx + math.cos(a + k) * (8 + u * 14), fy + math.sin(a + k) * (8 + u * 12), GOLD_BRIGHT if i % 2 == 0 else SOLAR_ORANGE)
            for i, a in enumerate([0.4, 1.9, 3.3, 4.8])
        ] if u < 0.85 else []
        hop = -4 if 4 <= k <= 9 else 0
        render_frame(
            t,
            streak_state="snatched",
            footer_log="[!] KERNEL HOOK: GOBLIN_DAEMON HIJACKING STREAK.DAT",
            footer_col=MAGMA_CRIMSON,
            pose_name="snatch",
            gob_x=290 + int(u * 14),
            gob_y_off=hop,
            flame_pos=(fx, fy, fsc) if u < 0.88 else None,
            sparks=spks,
            ms=75,
        )
        t += 0.075

    # BEAT 3 [3.90-4.95s]: THE TRIP (OOF!) — stumbles forward, gold coin bounces out!
    for k in range(15):
        u = k / 14.0
        if k == 7:
            key_indices.append(len(raw_frames))
        gx = 304 + u * 96
        stumble_y = -12 * math.sin(u * math.pi)
        # Coin pops out from sack and does two crisp little pixel bounces ahead
        cx = gx + 102 + u * 54
        if u < 0.55:
            bu = u / 0.55
            cy = (FLOOR_Y - 12) - 42 * math.sin(bu * math.pi)
        else:
            bu = (u - 0.55) / 0.45
            cy = (FLOOR_Y - 10) - 16 * math.sin(bu * math.pi)
        dust = [
            (gx + 14 - i * 16, FLOOR_Y - 3, min(0.95, u * 0.9 + i * 0.15))
            for i in range(3)
        ]
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] WARNING: 1 STAT STOLEN BY GOBLIN_DAEMON (PID 1337)",
            footer_col=MAGMA_CRIMSON,
            pose_name="trip",
            gob_x=gx,
            gob_y_off=stumble_y,
            coin_pos=(cx, cy, u * 10.0),
            oof_alpha=math.sin(u * math.pi) if u > 0.1 else 0.0,
            dust_list=dust,
            ms=70,
        )
        t += 0.070

    # BEAT 4 [4.95-7.05s]: GLANCE BACK + TRIGUN SNIPER LASER CAMEO!
    # Goblin freezes kneeling at gx=406, coin resting ahead at cx=554
    for k in range(28):
        u = k / 27.0
        if k == 14:
            key_indices.append(len(raw_frames))
        # Subtle nervous shiver once Trigun locks on
        laser_u = (u - 0.18) / 0.82 if u >= 0.18 else -1.0
        shiver_x = (1 if k % 2 == 0 else -1) if laser_u > 0.25 else 0
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!!] TOP-HUD OVERRIDE: TRIGUN TARGET LOCK ON GOBLIN_DAEMON" if laser_u >= 0 else "[!] GOBLIN_DAEMON FROZEN...",
            footer_col=WHITE_HOT if laser_u > 0.22 else SOLAR_ORANGE,
            pose_name="glance",
            gob_x=406 + shiver_x,
            gob_y_off=0,
            coin_pos=(556, FLOOR_Y - 9, 0.3 + math.sin(u * 6.0) * 0.4),
            laser_prog=laser_u,
            laser_target=(456, 166),
            ms=75,
        )
        t += 0.075

    # BEAT 5 [7.05-8.48s]: DOUBLE-SPEED PANIC BOLT OFF THE RIGHT EDGE!
    for k in range(22):
        u = k / 21.0
        if k == 8:
            key_indices.append(len(raw_frames))
        # Exponential burst acceleration rightwards
        gx = 418 + (u ** 1.25) * 410
        bob = -7 * abs(math.sin(k * 1.15))
        dust = [
            (gx - 8 - i * 24, FLOOR_Y - 4 - (i % 2) * 4, min(0.95, (k * 0.11 + i * 0.25) % 1.0))
            for i in range(4)
        ]
        spks = [
            (gx + 10 - i * 14, 152 + ((k * 7 + i * 13) % 24), GOLD_BRIGHT if i % 2 == 0 else SOLAR_ORANGE)
            for i in range(5)
        ]
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] STREAK LOOTED // GOBLIN_DAEMON ESCAPING AT 2X SPEED...",
            footer_col=SOLAR_ORANGE,
            pose_name="bolt",
            gob_x=gx,
            gob_y_off=bob,
            dust_list=dust,
            sparks=spks,
            ms=65,
        )
        t += 0.065

    # BEAT 6 [8.48-9.38s]: Recovery countdown
    for k in range(10):
        dots = "." * ((k % 3) + 1)
        render_frame(
            t,
            streak_state="stolen",
            footer_log=f"$ CROND: RESTARTING STREAK_DAEMON{dots}",
            footer_col=GOLD_BRIGHT,
            ms=90,
        )
        t += 0.090

    # BEAT 7 [9.38-11.98s]: Streak restored + clean readable hold
    for k in range(22):
        state = "restored" if k < 6 else "ok"
        render_frame(
            t,
            streak_state=state,
            footer_log="[+] STREAK_DAEMON RESTORED // ALL TELEMETRY VERIFIED",
            footer_col=GREEN_OK,
            ms=115,
        )
        t += 0.115

    # Shared 256-color master palette explicitly locking key heist & laser colors
    sample_idxs = sorted(set(list(np.linspace(0, len(raw_frames) - 1, 14, dtype=int)) + key_indices))
    strip = np.vstack([raw_frames[idx] for idx in sample_idxs])
    master_palette = Image.fromarray(strip, mode="RGB").quantize(colors=256, method=Image.Quantize.FASTOCTREE)

    frames = [
        Image.fromarray(arr, mode="RGB").quantize(palette=master_palette, dither=Image.Dither.NONE)
        for arr in raw_frames
    ]

    frames[0].save(
        OUTPUT_PATH,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    size_mb = os.path.getsize(OUTPUT_PATH) / (1024 * 1024)
    print(f"Done! Saved {OUTPUT_PATH} ({W}x{H}px, {len(frames)} frames, {sum(durations)/1000:.2f}s, {size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
