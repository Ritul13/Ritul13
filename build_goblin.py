from collections import deque
import json
import math
import os
import sys
import urllib.request
import numpy as np
from PIL import Image, ImageDraw

SHEET1_PATH = "goblin_sheet.png"
SHEET2_PATH = "goblin_sheet_2.png"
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
            "User-Agent": "Ritul13-Goblin-Daemon-v2",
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
    Extract one crisp pixel-art goblin pose from a 2x2 sheet quadrant.
    Handles native PNG alpha OR flattened white/solid backgrounds cleanly.
    """
    arr = rgba_arr.copy()
    qh, qw = arr.shape[:2]
    edge_a = np.concatenate([arr[0, :, 3], arr[-1, :, 3], arr[:, 0, 3], arr[:, -1, 3]])
    has_alpha = (edge_a < 40).mean() > 0.65

    if has_alpha:
        fg = arr[:, :, 3] >= 120
    else:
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

    # Keep all genuine sprite parts (>=40px), drop stray dust noise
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
        raise RuntimeError("Empty quadrant detected in goblin sprite sheet.")

    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1

    cropped = arr[y0:y1, x0:x1].copy()
    cropped[:, :, 3] = np.where(clean_fg[y0:y1, x0:x1], 255, 0).astype(np.uint8)

    pil = Image.fromarray(cropped, mode="RGBA")
    scale = target_h / max(pil.height, 1)
    new_w = max(1, int(round(pil.width * scale)))
    resized = pil.resize((new_w, target_h), Image.Resampling.BOX)
    ra = np.array(resized, dtype=np.uint8)
    ra[:, :, 3] = np.where(ra[:, :, 3] >= 115, 255, 0).astype(np.uint8)
    return Image.fromarray(ra, mode="RGBA")


def load_all_goblin_poses(sheet1_path, sheet2_path):
    for p in (sheet1_path, sheet2_path):
        if not os.path.exists(p):
            sys.exit(f"Error: '{p}' not found at repo root. Save both goblin sheets first.")

    a1 = np.array(Image.open(sheet1_path).convert("RGBA"), dtype=np.uint8)
    h1, w1 = a1.shape[:2]
    mx1, my1 = w1 // 2, h1 // 2

    a2 = np.array(Image.open(sheet2_path).convert("RGBA"), dtype=np.uint8)
    h2, w2 = a2.shape[:2]
    mx2, my2 = w2 // 2, h2 // 2

    peek_l = clean_quadrant(a2[0:my2, 0:mx2], target_h=62)
    poses = {
        # Sheet 1 (original 4)
        "snatch": clean_quadrant(a1[0:my1, 0:mx1], target_h=108),
        "trip":   clean_quadrant(a1[0:my1, mx1:w1], target_h=106),
        "glance": clean_quadrant(a1[my1:h1, 0:mx1], target_h=96),
        "bolt_a": clean_quadrant(a1[my1:h1, mx1:w1], target_h=108),
        # Sheet 2 (new expansion 4 + horizontal flip for right-scan peek)
        "peek_l": peek_l,
        "peek_r": peek_l.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        "proud":  clean_quadrant(a2[0:my2, mx2:w2], target_h=104),
        "smirk":  clean_quadrant(a2[my2:h2, 0:mx2], target_h=102),
        "bolt_b": clean_quadrant(a2[my2:h2, mx2:w2], target_h=108),
    }
    print("Extracted 8 goblin poses:", {k: v.size for k, v in poses.items() if k != "peek_r"})
    return poses


def build_base_terminal():
    """Chamfered Magma Terminal window matching Trigun's dark obsidian-to-crimson HUD."""
    y_grad = np.linspace(0.0, 1.0, H)[:, None, None]
    top = np.array(BG_TOP, dtype=float)
    bot = np.array(BG_BOT, dtype=float)
    bg_arr = np.broadcast_to((top * (1.0 - y_grad) + bot * y_grad).astype(np.uint8), (H, W, 3)).copy()

    img = Image.fromarray(bg_arr, mode="RGB")
    draw = ImageDraw.Draw(img)

    for gx in range(0, W, 16):
        draw.line([(gx, 0), (gx, H)], fill=GRID_LINE)
    for gy in range(0, H, 16):
        draw.line([(0, gy), (W, gy)], fill=GRID_LINE)

    # Double tactical frame
    draw.rounded_rectangle([12, 10, W - 12, H - 10], radius=8, outline=BORDER_DIM, width=2)
    draw.rounded_rectangle([22, 20, W - 22, H - 20], radius=6, fill=PANEL_BG, outline=BORDER_EMBER, width=2)

    # Title bar
    draw.rectangle([24, 22, W - 24, 48], fill=(26, 12, 14))
    draw.line([(24, 48), (W - 24, 48)], fill=BORDER_EMBER, width=1)

    draw.ellipse([36, 30, 46, 40], fill=MAGMA_CRIMSON)
    draw.ellipse([52, 30, 62, 40], fill=SOLAR_ORANGE)
    draw.ellipse([68, 30, 78, 40], fill=GOLD_BRIGHT)

    draw_pixel_text(draw, 92, 31, "RITUL13@6REBELSINNER9 : ~/STATS", GOLD_BRIGHT, scale=1)
    draw_pixel_text(draw, W - 36, 31, "DAEMON // GOBLIN_HEIST", SOLAR_ORANGE, scale=1, align="right")

    # Floor stage rim (goblin peeks cleanly up from beneath y=234!)
    draw.line([(36, 234), (W - 36, 234)], fill=BORDER_DIM, width=1)
    for cx, cy, dx, dy in [(30, 56, 7, 7), (W - 30, 56, -7, 7), (30, H - 28, 7, -7), (W - 30, H - 28, -7, -7)]:
        draw.line([(cx, cy), (cx + dx, cy)], fill=SOLAR_ORANGE, width=1)
        draw.line([(cx, cy), (cx, cy + dy)], fill=SOLAR_ORANGE, width=1)

    return img


def draw_pixel_flame(draw, cx, cy, phase, scale=1.0):
    flick = int(round(math.sin(phase * 10.0) * 1.5))
    r = max(3, int(round(7 * scale)))
    draw.polygon([
        (cx, cy - r - 4 + flick),
        (cx + r, cy + 1),
        (cx + r - 2, cy + r),
        (cx - r + 2, cy + r),
        (cx - r, cy + 1),
    ], fill=SOLAR_ORANGE)
    ri = max(2, r - 3)
    draw.polygon([
        (cx, cy - ri - 1 - flick // 2),
        (cx + ri, cy + 2),
        (cx, cy + ri + 1),
        (cx - ri, cy + 2),
    ], fill=GOLD_BRIGHT)
    draw.rectangle([cx - 1, cy + 1, cx + 1, cy + 3], fill=WHITE_HOT)


def draw_pixel_coin(draw, cx, cy, spin_phase):
    w = max(3, int(round(6 + 2 * math.cos(spin_phase))))
    h = 7
    draw.ellipse([cx - w - 2, cy - h - 2, cx + w + 2, cy + h + 2], outline=SOLAR_ORANGE, width=1)
    draw.ellipse([cx - w, cy - h, cx + w, cy + h], fill=GOLD_BRIGHT, outline=(120, 62, 16), width=2)
    draw.rectangle([cx - max(1, w // 3), cy - 3, cx + max(1, w // 3), cy + 2], fill=WHITE_HOT)


def draw_dust_cloud(draw, x, y, prog):
    if not (0.0 < prog < 1.0):
        return
    fade = 1.0 - prog
    col = lerp_color(PANEL_BG, DUST_LIGHT if prog < 0.35 else (DUST_MID if prog < 0.7 else DUST_DARK), fade)
    r = 3 + int(prog * 6)
    draw.rectangle([x - r, y - r + 2, x + r, y + 3], fill=col)
    draw.rectangle([x - r + 3, y - r - 1, x + r - 2, y + 1], fill=col)


def draw_top_entry_pulse(draw, sx, pulse_prog):
    """Faint red warning pulse right at the top border during the 1-second travel beat."""
    if not (0.0 <= pulse_prog <= 1.0):
        return
    env = math.sin(pulse_prog * math.pi)
    c_out = lerp_color(PANEL_BG, MAGMA_CRIMSON, env)
    c_in = lerp_color(PANEL_BG, WHITE_HOT, env)
    w = int(6 + env * 12)
    draw.line([(sx - w, 20), (sx + w, 20)], fill=c_out, width=3)
    draw.rectangle([sx - 2, 19, sx + 2, 23], fill=c_in)
    # Tiny vertical hint tick dropping toward the empty gap
    draw.line([(sx, 24), (sx, 24 + int(env * 14))], fill=c_out, width=1)


def draw_straight_scope_lock(frame, draw, scope_x, scope_y, lock_prog, t_global):
    """
    Dead-straight vertical Trigun sniper scope dropping cleanly at x=scope_x
    through the empty gap between PEAK and | STREAK: (zero text overlap!).
    Includes mil-dot reticle, focal rim ring, harmless warning spark pop, and clean HUD callout.
    """
    src_y = 20
    sweep_u = min(1.0, lock_prog / 0.16)
    cur_y = int(src_y + (scope_y - src_y) * sweep_u)

    # Translucent vertical sniper sight beam + subtle dark scope focal ring
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.line([(scope_x, src_y), (scope_x, cur_y)], fill=(255, 48, 36, 90), width=5)
    ld.line([(scope_x, src_y), (scope_x, cur_y)], fill=(255, 110, 48, 185), width=2)
    ld.line([(scope_x, src_y), (scope_x, cur_y)], fill=(255, 244, 220, 230), width=1)

    if lock_prog >= 0.15:
        lu = (lock_prog - 0.15) / 0.85
        scale = 1.75 - 0.75 * min(1.0, lu * 3.2)
        r_scope = int(34 * scale)
        # Subtle dark scope vignette collar right outside the lens glass
        ld.ellipse(
            [scope_x - r_scope - 6, scope_y - r_scope - 6, scope_x + r_scope + 6, scope_y + r_scope + 6],
            outline=(8, 3, 4, 155),
            width=7,
        )
        # Warm crimson-tinted lens glass wash
        ld.ellipse(
            [scope_x - r_scope, scope_y - r_scope, scope_x + r_scope, scope_y + r_scope],
            fill=(220, 48, 36, 26),
        )
    frame.paste(layer, (0, 0), layer)

    # Top-border entry glint
    draw.rectangle([scope_x - 3, src_y - 1, scope_x + 3, src_y + 3], fill=SOLAR_ORANGE)
    draw.rectangle([scope_x - 1, src_y, scope_x + 1, src_y + 2], fill=WHITE_HOT)

    if lock_prog >= 0.15:
        lu = (lock_prog - 0.15) / 0.85
        scale = 1.75 - 0.75 * min(1.0, lu * 3.2)
        blink = 1.0 if int(t_global * 14) % 4 != 0 else 0.50
        r_scope = int(34 * scale)
        r_inner = int(12 * scale)
        c_out = lerp_color(PANEL_BG, MAGMA_CRIMSON, blink)
        c_gold = lerp_color(PANEL_BG, GOLD_BRIGHT, blink)

        # Outer scope ring + inner precision circle
        draw.ellipse([scope_x - r_scope, scope_y - r_scope, scope_x + r_scope, scope_y + r_scope], outline=c_out, width=2)
        draw.ellipse([scope_x - r_inner, scope_y - r_inner, scope_x + r_inner, scope_y + r_inner], outline=c_gold, width=1)

        # Crosshairs with mil-dot ticks
        draw.line([(scope_x - r_scope - 8, scope_y), (scope_x - 5, scope_y)], fill=c_out, width=1)
        draw.line([(scope_x + 5, scope_y), (scope_x + r_scope + 8, scope_y)], fill=c_out, width=1)
        draw.line([(scope_x, scope_y - r_scope - 6), (scope_x, scope_y - 5)], fill=c_out, width=1)
        draw.line([(scope_x, scope_y + 5), (scope_x, scope_y + r_scope + 8)], fill=c_out, width=1)
        for step in (14, 24):
            if step < r_scope:
                draw.line([(scope_x - step, scope_y - 2), (scope_x - step, scope_y + 2)], fill=c_gold, width=1)
                draw.line([(scope_x + step, scope_y - 2), (scope_x + step, scope_y + 2)], fill=c_gold, width=1)
                draw.line([(scope_x - 2, scope_y + step), (scope_x + 2, scope_y + step)], fill=c_gold, width=1)

        # Center laser dot
        draw.rectangle([scope_x - 2, scope_y - 2, scope_x + 2, scope_y + 2], fill=WHITE_HOT)

        # HUD lock badge placed cleanly to the RIGHT of the scope, strictly below y=114 separator!
        bx = scope_x + r_scope + 14
        by = 132
        draw.line([(scope_x + int(r_scope * 0.72), scope_y - int(r_scope * 0.55)), (bx, by + 8)], fill=MAGMA_CRIMSON, width=1)
        tag_col = WHITE_HOT if int(t_global * 10) % 2 == 0 else GOLD_BRIGHT
        draw.rectangle([bx, by, bx + 186, by + 17], fill=(28, 10, 12), outline=MAGMA_CRIMSON)
        draw_pixel_text(draw, bx + 6, by + 5, "[LOCK // GOBLIN_DAEMON]", tag_col, scale=1)

        # Harmless Vash-style warning spark pop right beside his hood ear at lu in [0.64..0.92]
        if 0.64 <= lu <= 0.92:
            su = (lu - 0.64) / 0.28
            px, py = scope_x + 24, scope_y - 16
            rad = int(4 + su * 13)
            scol = WHITE_HOT if su < 0.35 else (GOLD_BRIGHT if su < 0.7 else SOLAR_ORANGE)
            for ang in (0.2, 1.3, 2.5, 3.8, 5.1):
                x0, y0 = px + math.cos(ang) * (rad * 0.35), py + math.sin(ang) * (rad * 0.35)
                x1, y1 = px + math.cos(ang) * rad, py + math.sin(ang) * rad
                draw.line([(x0, y0), (x1, y1)], fill=scol, width=2 if su < 0.4 else 1)
            if su < 0.45:
                draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=WHITE_HOT, outline=GOLD_BRIGHT)


def main():
    total_commits, peak_day, streak_days = fetch_github_stats(USERNAME, TOKEN)
    poses = load_all_goblin_poses(SHEET1_PATH, SHEET2_PATH)
    base_term = build_base_terminal()

    # Save local 8-pose extraction debug check (never on GitHub Actions)
    if not TOKEN:
        names = ["peek_l", "snatch", "proud", "trip", "glance", "smirk", "bolt_a", "bolt_b"]
        total_w = sum(poses[n].width + 12 for n in names) + 12
        dbg = Image.new("RGB", (total_w, 130), (24, 38, 46))
        dd = ImageDraw.Draw(dbg)
        for y in range(0, 130, 10):
            for x in range(0, total_w, 10):
                if ((x // 10) + (y // 10)) % 2 == 0:
                    dd.rectangle([x, y, x + 9, y + 9], fill=(34, 52, 62))
        ox = 12
        for n in names:
            sp = poses[n]
            dbg.paste(sp, (ox, 120 - sp.height), sp)
            ox += sp.width + 12
        dbg.save("debug_goblin_v2_poses.png")
        print("Saved debug_goblin_v2_poses.png (local 8-pose verify — do not commit).")

    FLOOR_Y = 234
    SCOPE_GAP_X = 358  # Dead-center in open gap between PEAK value and "| STREAK:"!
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
        clip_floor=False,          # True during bottom-rim peek so he emerges cleanly from below y=234!
        flame_pos=None,            # (x, y, scale, show_tag)
        coin_pos=None,             # (x, y, spin)
        oof_pos=None,              # (x, y, alpha) strictly below y=114 separator
        entry_pulse=-1.0,
        scope_prog=-1.0,
        scope_center=(SCOPE_GAP_X, 174),
        dust_list=(),
        sparks=(),
        ms=80,
    ):
        frame = base_term.copy()
        draw = ImageDraw.Draw(frame)

        # CLI prompt line
        draw_pixel_text(draw, 40, 62, "$ CAT ~/STATS --LIVE", SOLAR_ORANGE, scale=2)
        if int(t_global * 3.0) % 2 == 0:
            draw.rectangle([288, 62, 297, 75], fill=GOLD_BRIGHT)

        # Live stats bar spaced so x=338..384 is a clean open channel for the vertical scope!
        y_stat = 90
        draw_pixel_text(draw, 40, y_stat, "COMMITS:", TEXT_MUTED, scale=2)
        draw_pixel_text(draw, 142, y_stat, f"{total_commits}", WHITE_HOT, scale=2)
        draw_pixel_text(draw, 198, y_stat, "| PEAK:", TEXT_MUTED, scale=2)
        draw_pixel_text(draw, 290, y_stat, f"{peak_day}", GOLD_BRIGHT, scale=2)
        draw_pixel_text(draw, 386, y_stat, "| STREAK:", TEXT_MUTED, scale=2)

        sx_val = 504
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

        # Separator line under stats (goblin stage is strictly y=115..234)
        draw.line([(36, 114), (W - 36, 114)], fill=BORDER_DIM, width=1)

        # Dust puffs behind feet
        for dx, dy, dp in dust_list:
            draw_dust_cloud(draw, int(dx), int(dy), dp)

        # Dropped bouncing gold coin
        if coin_pos is not None:
            cx, cy, sp = coin_pos
            draw_pixel_coin(draw, int(cx), int(cy), sp)

        # Composite baby goblin sprite cleanly clipped to inner terminal stage
        if pose_name is not None:
            spr = poses[pose_name]
            px = int(round(gob_x))
            py = int(round(FLOOR_Y - spr.height + gob_y_off))

            if (not clip_floor) and -40 < px < W - 30:
                sw_half = max(14, spr.width // 3)
                scx = px + spr.width // 2
                draw.ellipse([scx - sw_half, FLOOR_Y - 4, scx + sw_half, FLOOR_Y + 2], fill=(9, 5, 6))

            stage = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            stage.paste(spr, (px, py), spr)
            stage_arr = np.array(stage)
            stage_arr[:, :24, 3] = 0
            stage_arr[:, W - 24:, 3] = 0
            if clip_floor:
                # Hide everything below the floor line so he genuinely peeks up over the rim
                stage_arr[FLOOR_Y + 1:, :, 3] = 0
            stage = Image.fromarray(stage_arr, mode="RGBA")
            frame.paste(stage, (0, 0), stage)

        # Re-draw crisp floor rim over the bottom edge of peeking fingers
        if clip_floor:
            draw.line([(36, FLOOR_Y), (W - 36, FLOOR_Y)], fill=BORDER_EMBER, width=1)

        # Stolen streak flame (either arcing into hands or held proudly overhead below y=114!)
        if flame_pos is not None:
            fx, fy, fsc, show_tag = flame_pos
            draw_pixel_flame(draw, int(fx), int(fy), t_global, scale=fsc)
            if show_tag:
                draw_pixel_text(draw, int(fx) + 12, int(fy) - 5, f"{streak_days}D", GOLD_BRIGHT, scale=1, shadow=(10, 5, 6))

        # Comic pixel "OOF!" strictly inside stage space (y >= 122, zero stats collision!)
        if oof_pos is not None:
            ox, oy, oa = oof_pos
            if oa > 0.05:
                ocol = lerp_color(PANEL_BG, GOLD_BRIGHT, oa)
                draw_pixel_text(draw, int(ox), int(oy), "OOF!", ocol, scale=2, shadow=(12, 6, 8))

        # Gold loot sparks
        for spx, spy, scol in sparks:
            if 26 < spx < W - 26 and 52 < spy < FLOOR_Y:
                draw.rectangle([int(spx), int(spy), int(spx) + 2, int(spy) + 2], fill=scol)

        # Faint top-border pulse during the 1-second travel beat
        if 0.0 <= entry_pulse <= 1.0:
            draw_top_entry_pulse(draw, SCOPE_GAP_X, entry_pulse)

        # Straight-on Trigun vertical sniper scope lock!
        if 0.0 <= scope_prog <= 1.0:
            draw_straight_scope_lock(frame, draw, int(scope_center[0]), int(scope_center[1]), scope_prog, t_global)

        # Bottom terminal status log line
        if footer_log:
            draw_pixel_text(draw, 40, 243, footer_log, footer_col, scale=1)
        draw_pixel_text(draw, W - 40, 243, "PID:1337 // ARCH LINUX", BORDER_EMBER, scale=1, align="right")

        raw_frames.append(np.array(frame, dtype=np.uint8))
        durations.append(ms)

    t = 0.0

    # =========================================================================
    # TOTAL DURATION = 15,380 ms (exact 10ms-tick match to trigun_contrib.gif!)
    # Trigun fires upstairs at 7,800 ms -> Scope snaps in here at 8,820 ms (+1.02s!)
    # =========================================================================

    # BEAT 0 [0.00-1.50s] (15 x 100ms = 1500ms): Clean readable live stats hold
    for _ in range(15):
        render_frame(
            t,
            streak_state="ok",
            footer_log="[+] SYSTEM NOMINAL // STREAK_DAEMON ACTIVE",
            footer_col=GREEN_OK,
            ms=100,
        )
        t += 0.100

    # BEAT 1 [1.50-3.90s] (30 x 80ms = 2400ms): Peek up from bottom rim, duck, scan left & right!
    for k in range(30):
        u = k / 29.0
        if k == 10:
            key_indices.append(len(raw_frames))
        if k < 6:
            # Ease slowly up over bottom rim
            eu = k / 5.0
            y_off = int(round((1.0 - (1.0 - (1.0 - eu) ** 2)) * 58))
            pose = "peek_l"
        elif k < 11:
            # Hold wide-eyed glancing left
            y_off = 2
            pose = "peek_l"
        elif k < 15:
            # Playful quick duck back down
            du = (k - 11) / 3.0
            y_off = int(round(2 + math.sin(du * math.pi) * 28))
            pose = "peek_l"
        elif k < 23:
            # Pop back up higher & flip right to scan the other way
            y_off = 0 if k >= 17 else 14
            pose = "peek_r"
        else:
            # Quick hop onto the stage ready to snatch!
            hu = (k - 23) / 6.0
            y_off = int(round(-16 * math.sin(hu * math.pi)))
            pose = "snatch"
        render_frame(
            t,
            streak_state="ok",
            footer_log="[!] MOTION DETECTED BELOW ~/STATS...",
            footer_col=SOLAR_ORANGE,
            pose_name=pose,
            gob_x=228,
            gob_y_off=y_off,
            clip_floor=(k < 23),
            ms=80,
        )
        t += 0.080

    # BEAT 2 [3.90-6.22s] (29 x 80ms = 2320ms): Snatch streak flame + PROUD OVERHEAD HOLD!
    for k in range(29):
        if k == 16:
            key_indices.append(len(raw_frames))
        if k < 11:
            # Yoink streak flame from (512, 96) down to goblin at x=232
            u = k / 10.0
            fx = 512 + (286 - 512) * (u ** 0.85)
            fy = 96 + (134 - 96) * (u ** 1.15) - 18 * math.sin(u * math.pi)
            spks = [
                (fx + math.cos(a + k) * (8 + u * 12), fy + math.sin(a + k) * (8 + u * 10), GOLD_BRIGHT if i % 2 == 0 else SOLAR_ORANGE)
                for i, a in enumerate([0.4, 2.0, 3.6, 5.1])
            ]
            render_frame(
                t,
                streak_state="snatched",
                footer_log="[!] KERNEL HOOK: GOBLIN_DAEMON HIJACKING STREAK.DAT",
                footer_col=MAGMA_CRIMSON,
                pose_name="snatch",
                gob_x=232 + int(u * 12),
                gob_y_off=-4 if 3 <= k <= 7 else 0,
                flame_pos=(fx, fy, 1.05, True),
                sparks=spks,
                ms=80,
            )
        elif k < 24:
            # PROUD HOLD! Arms raised wide open, streak flame floating cleanly between hands (y=128 > 114!)
            pu = (k - 11) / 12.0
            hop = -3 if (k % 6) in (1, 2) else 0
            fx, fy = 294, 128 + hop
            spks = [
                (fx + math.cos(a + pu * 5.0) * 20, fy + math.sin(a + pu * 5.0) * 10, WHITE_HOT if i == 0 else GOLD_BRIGHT)
                for i, a in enumerate([0.2, 1.8, 3.4, 4.9])
            ]
            render_frame(
                t,
                streak_state="stolen",
                footer_log="[!] LOOT ACQUIRED // GOBLIN_DAEMON FLEXING YOUR STREAK",
                footer_col=GOLD_BRIGHT,
                pose_name="proud",
                gob_x=244,
                gob_y_off=hop,
                flame_pos=(fx, fy, 1.15, True),
                sparks=spks,
                ms=80,
            )
        else:
            # Stuff flame quickly into burlap sack
            su = (k - 24) / 4.0
            fx = 294 + (318 - 294) * su
            fy = 128 + (182 - 128) * su
            render_frame(
                t,
                streak_state="stolen",
                footer_log="[!] STASHING STREAK.DAT INTO BURLAP SACK...",
                footer_col=SOLAR_ORANGE,
                pose_name="snatch",
                gob_x=244 + int(su * 16),
                flame_pos=(fx, fy, max(0.45, 1.0 - su * 0.55), False) if su < 0.85 else None,
                ms=80,
            )
        t += 0.080

    # BEAT 3 [6.22-7.82s] (20 x 80ms = 1600ms): THE SLIP & STAGGER (OOF! cleanly below y=114!)
    for k in range(20):
        u = k / 19.0
        if k == 9:
            key_indices.append(len(raw_frames))
        # Ends at gob_x=304 -> kneeling center lands DEAD-ON SCOPE_GAP_X (358)!
        gx = 258 + u * 46
        stumble_y = -11 * math.sin(u * math.pi)
        cx = gx + 96 + u * 62
        if u < 0.55:
            bu = u / 0.55
            cy = (FLOOR_Y - 11) - 38 * math.sin(bu * math.pi)
        else:
            bu = (u - 0.55) / 0.45
            cy = (FLOOR_Y - 10) - 14 * math.sin(bu * math.pi)
        dust = [
            (gx + 10 - i * 15, FLOOR_Y - 3, min(0.95, u * 0.9 + i * 0.16))
            for i in range(3)
        ]
        oof_a = math.sin(u * math.pi) if u > 0.08 else 0.0
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] WARNING: 1 STAT STOLEN BY GOBLIN_DAEMON (PID 1337)",
            footer_col=MAGMA_CRIMSON,
            pose_name="trip",
            gob_x=gx,
            gob_y_off=stumble_y,
            coin_pos=(cx, cy, u * 11.0),
            oof_pos=(gx + 108, 128, oof_a),
            dust_list=dust,
            ms=80,
        )
        t += 0.080

    # BEAT 4 [7.82-8.82s] (10 x 100ms = 1000ms): THE 1-SECOND TRAVEL BEAT!
    # Trigun fires at 7.80s upstairs -> goblin freezes looking straight up as red glint pulses at top!
    for k in range(10):
        u = k / 9.0
        ep = (u - 0.35) / 0.65 if u >= 0.35 else -1.0
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] GOBLIN_DAEMON FROZEN // INCOMING SIGNAL FROM TOP HUD...",
            footer_col=SOLAR_ORANGE,
            pose_name="glance",
            gob_x=296,
            gob_y_off=0,
            coin_pos=(462, FLOOR_Y - 9, 0.25 + math.sin(u * 4.0) * 0.3),
            entry_pulse=ep,
            ms=100,
        )
        t += 0.100

    # BEAT 5 [8.82-10.62s] (20 x 90ms = 1800ms): STRAIGHT-ON TRIGUN SNIPER SCOPE LOCK!
    # Hits at 8.82s (+1.02s after Trigun shot) dead-center through x=358 gap -> harmless warning spark!
    for k in range(20):
        u = k / 19.0
        if k == 12:
            key_indices.append(len(raw_frames))
        shiver_x = (1 if k % 2 == 0 else -1) if u > 0.18 else 0
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!!] TOP-HUD OVERRIDE: STRAIGHT-ON SCOPE LOCK ON GOBLIN_DAEMON",
            footer_col=WHITE_HOT if u > 0.16 else SOLAR_ORANGE,
            pose_name="glance",
            gob_x=296 + shiver_x,
            gob_y_off=0,
            coin_pos=(462, FLOOR_Y - 9, 0.25),
            scope_prog=u,
            scope_center=(SCOPE_GAP_X, 174),
            ms=90,
        )
        t += 0.090

    # BEAT 6 [10.62-11.42s] (10 x 80ms = 800ms): DETERMINED CHEEKY SMIRK ("still taking it!")
    for k in range(10):
        u = k / 9.0
        if k == 4:
            key_indices.append(len(raw_frames))
        # Scoops coin & leans forward into focused crouch
        gx = 310 + int(u * 26)
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] GOBLIN_DAEMON: \"YEAH... STILL TAKING IT.\"",
            footer_col=GOLD_BRIGHT,
            pose_name="smirk",
            gob_x=gx,
            gob_y_off=-2 if k in (2, 3) else 0,
            coin_pos=(462, FLOOR_Y - 9, 0.25) if k < 2 else None,
            ms=80,
        )
        t += 0.080

    # BEAT 7 [11.42-13.10s] (24 x 70ms = 1680ms): RAPID 2-FRAME LEG-CYCLE SPRINT OUT OF FRAME!
    for k in range(24):
        u = k / 23.0
        if k == 8:
            key_indices.append(len(raw_frames))
        gx = 338 + (u ** 1.22) * 485
        # Alternating bolt_a / bolt_b every 2 frames = lively pumping legs!
        run_pose = "bolt_a" if (k // 2) % 2 == 0 else "bolt_b"
        bob = -8 if (k // 2) % 2 == 1 else 0
        dust = [
            (gx - 8 - i * 24, FLOOR_Y - 4 - (i % 2) * 4, min(0.95, (k * 0.12 + i * 0.25) % 1.0))
            for i in range(4)
        ]
        spks = [
            (gx + 10 - i * 14, 152 + ((k * 7 + i * 13) % 24), GOLD_BRIGHT if i % 2 == 0 else SOLAR_ORANGE)
            for i in range(5)
        ]
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] STREAK LOOTED // GOBLIN_DAEMON SPRINTING AT 2X SPEED...",
            footer_col=SOLAR_ORANGE,
            pose_name=run_pose,
            gob_x=gx,
            gob_y_off=bob,
            dust_list=dust,
            sparks=spks,
            ms=70,
        )
        t += 0.070

    # BEAT 8 [13.10-13.90s] (8 x 100ms = 800ms): Daemon restart countdown
    for k in range(8):
        dots = "." * ((k % 3) + 1)
        render_frame(
            t,
            streak_state="stolen",
            footer_log=f"$ CROND: RESTARTING STREAK_DAEMON{dots}",
            footer_col=GOLD_BRIGHT,
            ms=100,
        )
        t += 0.100

    # BEAT 9 [13.90-14.98s] (12 x 90ms = 1080ms): Streak restored + clean hold
    for k in range(12):
        render_frame(
            t,
            streak_state="restored" if k < 5 else "ok",
            footer_log="[+] STREAK_DAEMON RESTORED // ALL TELEMETRY VERIFIED",
            footer_col=GREEN_OK,
            ms=90,
        )
        t += 0.090

    # BEAT 10 [14.98-15.38s] (1 x 400ms = 400ms): Crisp loop seam matching Trigun's 400ms seam
    render_frame(
        t,
        streak_state="ok",
        footer_log="[+] SYSTEM NOMINAL // STREAK_DAEMON ACTIVE",
        footer_col=GREEN_OK,
        ms=400,
    )

    # Shared 256-color master palette locking key peek, proud-hold, scope & sprint frames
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
