from collections import deque
import json
import math
import os
import sys
import urllib.request
import numpy as np
from PIL import Image, ImageDraw

SHEET1_PATH = "goblin_v3_sheet1.png"
SHEET2_PATH = "goblin_v3_sheet2.png"
BOLT_B_PATH = "goblin_v3_bolt_b.png"
OUTPUT_PATH = "goblin_heist.gif"
USERNAME = os.environ.get("GITHUB_USERNAME", "Ritul13")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

W, H = 800, 280
FLOOR_Y = 234
SCOPE_GAP_X = 358  # Open gap between PEAK value and "| STREAK:"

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

# Extended 5x7 Pixel Font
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
    '"': ["01010","01010","00000","00000","00000","00000","00000"],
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


def smoothstep(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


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
            "User-Agent": "Ritul13-Goblin-Daemon-v3",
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


def clean_sprite_region(rgba_arr, target_h):
    """
    Extract one crisp rugged-cute goblin pose from a quadrant or single image.
    Supports native PNG alpha OR flattened white backgrounds, punching enclosed
    pure-white gaps between limbs/sack while keeping goggle glass & eye catchlights.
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
        bg_cand = dist < 36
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

        # Remove enclosed pure-white background cavities (>=80px) between arms/sack
        rgb = arr[:, :, :3]
        pure_w = fg & (rgb.min(axis=2) >= 246) & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 8)
        wvis = np.zeros((qh, qw), dtype=bool)
        for sy in range(qh):
            for sx in range(qw):
                if pure_w[sy, sx] and not wvis[sy, sx]:
                    comp = []
                    cq = deque([(sy, sx)])
                    wvis[sy, sx] = True
                    while cq:
                        cy, cx = cq.popleft()
                        comp.append((cy, cx))
                        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                            if 0 <= ny < qh and 0 <= nx < qw and pure_w[ny, nx] and not wvis[ny, nx]:
                                wvis[ny, nx] = True
                                cq.append((ny, nx))
                    if len(comp) >= 80:
                        for cy, cx in comp:
                            fg[cy, cx] = False

    # Keep genuine sprite elements (>=45px, preserves flying coins), drop tiny specks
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
                if len(comp) >= 45:
                    for cy, cx in comp:
                        clean_fg[cy, cx] = True

    ys, xs = np.where(clean_fg)
    if len(xs) == 0:
        raise RuntimeError("Empty sprite region detected — verify all 3 v3 goblin PNG files.")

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


def load_all_goblin_poses():
    for p in (SHEET1_PATH, SHEET2_PATH, BOLT_B_PATH):
        if not os.path.exists(p):
            sys.exit(f"Error: '{p}' not found at repo root. Save all 3 v3 goblin PNGs first.")

    a1 = np.array(Image.open(SHEET1_PATH).convert("RGBA"), dtype=np.uint8)
    h1, w1 = a1.shape[:2]
    mx1, my1 = w1 // 2, h1 // 2

    a2 = np.array(Image.open(SHEET2_PATH).convert("RGBA"), dtype=np.uint8)
    h2, w2 = a2.shape[:2]
    mx2, my2 = w2 // 2, h2 // 2

    ab = np.array(Image.open(BOLT_B_PATH).convert("RGBA"), dtype=np.uint8)

    # Mapped exactly to the new red-bandana v3 sheets:
    #   sheet1: TL=peek_l, TR=snatch, BL=proud, BR=sneak
    #   sheet2: TL=trip,   TR=glance, BL=windup, BR=bolt_a
    #   bolt_b: standalone high-knee passing stride
    peek_l = clean_sprite_region(a1[0:my1, 0:mx1], target_h=64)
    poses = {
        "peek_l": peek_l,
        "peek_r": peek_l.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        "snatch": clean_sprite_region(a1[0:my1, mx1:w1], target_h=106),
        "proud":  clean_sprite_region(a1[my1:h1, 0:mx1], target_h=96),
        "sneak":  clean_sprite_region(a1[my1:h1, mx1:w1], target_h=102),
        "trip":   clean_sprite_region(a2[0:my2, 0:mx2], target_h=106),
        "glance": clean_sprite_region(a2[0:my2, mx2:w2], target_h=98),
        "windup": clean_sprite_region(a2[my2:h2, 0:mx2], target_h=102),
        "bolt_a": clean_sprite_region(a2[my2:h2, mx2:w2], target_h=106),
        "bolt_b": clean_sprite_region(ab, target_h=106),
    }
    print("Extracted 9 rugged-cute v3 goblin poses:", {k: v.size for k, v in poses.items() if k != "peek_r"})
    return poses


def transform_sprite(spr_rgba, sx=1.0, sy=1.0, angle_deg=0.0):
    """Apply smooth squash/stretch & tilt while preserving crisp dark pixel outlines."""
    if abs(sx - 1.0) < 0.01 and abs(sy - 1.0) < 0.01 and abs(angle_deg) < 0.25:
        return spr_rgba
    w = max(1, int(round(spr_rgba.width * sx)))
    h = max(1, int(round(spr_rgba.height * sy)))
    out = spr_rgba.resize((w, h), Image.Resampling.BILINEAR) if (w != spr_rgba.width or h != spr_rgba.height) else spr_rgba
    if abs(angle_deg) >= 0.25:
        out = out.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
    arr = np.array(out, dtype=np.uint8)
    arr[:, :, 3] = np.where(arr[:, :, 3] >= 120, 255, 0).astype(np.uint8)
    out = Image.fromarray(arr, mode="RGBA")
    bbox = out.getbbox()
    return out.crop(bbox) if bbox else out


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

    draw.rounded_rectangle([12, 10, W - 12, H - 10], radius=8, outline=BORDER_DIM, width=2)
    draw.rounded_rectangle([22, 20, W - 22, H - 20], radius=6, fill=PANEL_BG, outline=BORDER_EMBER, width=2)

    draw.rectangle([24, 22, W - 24, 48], fill=(26, 12, 14))
    draw.line([(24, 48), (W - 24, 48)], fill=BORDER_EMBER, width=1)

    draw.ellipse([36, 30, 46, 40], fill=MAGMA_CRIMSON)
    draw.ellipse([52, 30, 62, 40], fill=SOLAR_ORANGE)
    draw.ellipse([68, 30, 78, 40], fill=GOLD_BRIGHT)

    draw_pixel_text(draw, 92, 31, "RITUL13@6REBELSINNER9 : ~/STATS", GOLD_BRIGHT, scale=1)
    draw_pixel_text(draw, W - 36, 31, "DAEMON // GOBLIN_HEIST", SOLAR_ORANGE, scale=1, align="right")

    draw.line([(36, FLOOR_Y), (W - 36, FLOOR_Y)], fill=BORDER_DIM, width=1)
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


def draw_left_entry_pulse(draw, sy, pulse_prog):
    """Faint red warning pulse on the left border during the 1-second travel beat."""
    if not (0.0 <= pulse_prog <= 1.0):
        return
    env = math.sin(pulse_prog * math.pi)
    c_out = lerp_color(PANEL_BG, MAGMA_CRIMSON, env)
    c_in = lerp_color(PANEL_BG, WHITE_HOT, env)
    h = int(7 + env * 12)
    draw.line([(22, sy - h), (22, sy + h)], fill=c_out, width=3)
    draw.rectangle([20, sy - 2, 24, sy + 2], fill=c_in)
    draw.line([(25, sy), (25 + int(env * 28), sy)], fill=c_out, width=2)




def draw_straight_scope_lock(frame, draw, scope_x, scope_y, lock_prog, t_global):
    """Dead-flat horizontal sniper laser entering from the left border (x=22)."""
    fade = 1.0 if lock_prog < 0.85 else max(0.0, (1.0 - lock_prog) / 0.15)
    if fade <= 0.04:
        return

    src_x = 22
    sweep_u = min(1.0, lock_prog / 0.16)
    cur_x = int(src_x + (scope_x - src_x) * sweep_u)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.line([(src_x, scope_y), (cur_x, scope_y)], fill=(255, 48, 36, int(105 * fade)), width=7)
    ld.line([(src_x, scope_y), (cur_x, scope_y)], fill=(255, 110, 48, int(205 * fade)), width=3)
    ld.line([(src_x, scope_y), (cur_x, scope_y)], fill=(255, 244, 220, int(245 * fade)), width=1)

    if lock_prog >= 0.15:
        lu = (lock_prog - 0.15) / 0.85
        scale = 1.38 - 0.38 * min(1.0, lu * 3.2)
        r_scope = int(32 * scale)
        ld.ellipse(
            [scope_x - r_scope - 5, scope_y - r_scope - 5, scope_x + r_scope + 5, scope_y + r_scope + 5],
            outline=(8, 3, 4, int(155 * fade)),
            width=5,
        )
        ld.ellipse(
            [scope_x - r_scope, scope_y - r_scope, scope_x + r_scope, scope_y + r_scope],
            fill=(220, 48, 36, int(26 * fade)),
        )
    frame.paste(layer, (0, 0), layer)

    if fade > 0.25:
        draw.rectangle([src_x - 1, scope_y - 4, src_x + 4, scope_y + 4], fill=lerp_color(PANEL_BG, SOLAR_ORANGE, fade))
        draw.rectangle([src_x, scope_y - 2, src_x + 2, scope_y + 2], fill=lerp_color(PANEL_BG, WHITE_HOT, fade))

    if lock_prog >= 0.15 and fade > 0.15:
        lu = (lock_prog - 0.15) / 0.85
        scale = 1.38 - 0.38 * min(1.0, lu * 3.2)
        blink = (1.0 if int(t_global * 14) % 4 != 0 else 0.55) * fade
        r_scope = int(32 * scale)
        r_inner = int(11 * scale)
        c_out = lerp_color(PANEL_BG, MAGMA_CRIMSON, blink)
        c_gold = lerp_color(PANEL_BG, GOLD_BRIGHT, blink)

        draw.ellipse([scope_x - r_scope, scope_y - r_scope, scope_x + r_scope, scope_y + r_scope], outline=c_out, width=2)
        draw.ellipse([scope_x - r_inner, scope_y - r_inner, scope_x + r_inner, scope_y + r_inner], outline=c_gold, width=1)

        draw.line([(scope_x - r_scope - 8, scope_y), (scope_x - 5, scope_y)], fill=c_out, width=1)
        draw.line([(scope_x + 5, scope_y), (scope_x + r_scope + 8, scope_y)], fill=c_out, width=1)
        draw.line([(scope_x, scope_y - r_scope - 5), (scope_x, scope_y - 5)], fill=c_out, width=1)
        draw.line([(scope_x, scope_y + 5), (scope_x, scope_y + r_scope + 6)], fill=c_out, width=1)
        for step in (14, 24):
            if step < r_scope:
                draw.line([(scope_x - step, scope_y - 2), (scope_x - step, scope_y + 2)], fill=c_gold, width=1)
                draw.line([(scope_x + step, scope_y - 2), (scope_x + step, scope_y + 2)], fill=c_gold, width=1)
                draw.line([(scope_x - 2, scope_y + step), (scope_x + 2, scope_y + step)], fill=c_gold, width=1)

        draw.rectangle([scope_x - 2, scope_y - 2, scope_x + 2, scope_y + 2], fill=lerp_color(PANEL_BG, WHITE_HOT, fade))

        # Tactical badge above the horizontal beam on the left
        bx, by = 64, 132
        bw, bh = 151, 17
        draw.line(
            [(bx + bw, by + bh // 2), (scope_x - int(r_scope * 0.78), scope_y - int(r_scope * 0.50))],
            fill=c_out,
            width=1,
        )
        tag_fg = lerp_color(PANEL_BG, WHITE_HOT if int(t_global * 10) % 2 == 0 else GOLD_BRIGHT, fade)
        tag_bd = lerp_color(PANEL_BG, SOLAR_ORANGE if int(t_global * 10) % 2 == 0 else MAGMA_CRIMSON, fade)
        draw.rectangle([bx, by, bx + bw, by + bh], fill=(32, 11, 13), outline=tag_bd, width=1)
        draw_pixel_text(draw, bx + 7, by + 5, "[LOCK // GOBLIN_DAEMON]", tag_fg, scale=1)

        # Harmless grazing spark exiting right past his hood
        if 0.58 <= lu <= 0.86:
            su = (lu - 0.58) / 0.28
            px, py = scope_x + 28 + int(su * 16), scope_y - 4
            tail_x = max(scope_x + 12, px - 22)
            draw.line([(tail_x, py), (px, py)], fill=GOLD_BRIGHT if su < 0.55 else SOLAR_ORANGE, width=1)
            rad = int(4 + su * 11)
            scol = WHITE_HOT if su < 0.35 else (GOLD_BRIGHT if su < 0.7 else SOLAR_ORANGE)
            for ang in (0.2, 1.3, 2.5, 3.8, 5.1):
                x0, y0 = px + math.cos(ang) * (rad * 0.35), py + math.sin(ang) * (rad * 0.35)
                x1, y1 = px + math.cos(ang) * rad, py + math.sin(ang) * rad
                draw.line([(x0, y0), (x1, y1)], fill=scol, width=2 if su < 0.4 else 1)
            if su < 0.45:
                draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=WHITE_HOT, outline=GOLD_BRIGHT)




def main():
    total_commits, peak_day, streak_days = fetch_github_stats(USERNAME, TOKEN)
    poses = load_all_goblin_poses()
    base_term = build_base_terminal()

    if not TOKEN:
        names = ["peek_l", "snatch", "proud", "sneak", "trip", "glance", "windup", "bolt_a", "bolt_b"]
        total_w = sum(poses[n].width + 10 for n in names) + 10
        dbg = Image.new("RGB", (total_w, 132), (24, 38, 46))
        dd = ImageDraw.Draw(dbg)
        for y in range(0, 132, 10):
            for x in range(0, total_w, 10):
                if ((x // 10) + (y // 10)) % 2 == 0:
                    dd.rectangle([x, y, x + 9, y + 9], fill=(34, 52, 62))
        ox = 10
        for n in names:
            sp = poses[n]
            dbg.paste(sp, (ox, 122 - sp.height), sp)
            ox += sp.width + 10
        dbg.save("debug_goblin_v3_poses.png")
        print("Saved debug_goblin_v3_poses.png (local 9-pose verify — do not commit).")

    raw_frames = []
    durations = []
    key_indices = []

    def render_frame(
        t_global,
        streak_state="ok",
        footer_log="",
        footer_col=TEXT_MUTED,
        pose_name=None,
        gob_cx=286,
        gob_y_off=0,
        sx=1.0,
        sy=1.0,
        angle=0.0,
        clip_floor=False,
        flame_pos=None,
        coin_pos=None,
        oof_pos=None,
        entry_pulse=-1.0,
        scope_prog=-1.0,
        scope_center=(SCOPE_GAP_X, 165),
        dust_list=(),
        sparks=(),
        ms=80,
    ):
        frame = base_term.copy()
        draw = ImageDraw.Draw(frame)

        draw_pixel_text(draw, 40, 62, "$ CAT ~/STATS --LIVE", SOLAR_ORANGE, scale=2)
        if int(t_global * 3.0) % 2 == 0:
            draw.rectangle([288, 62, 297, 75], fill=GOLD_BRIGHT)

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

        draw.line([(36, 114), (W - 36, 114)], fill=BORDER_DIM, width=1)

        for dx, dy, dp in dust_list:
            draw_dust_cloud(draw, int(dx), int(dy), dp)

        if coin_pos is not None:
            cx, cy, sp = coin_pos
            draw_pixel_coin(draw, int(cx), int(cy), sp)

        if pose_name is not None:
            spr = transform_sprite(poses[pose_name], sx=sx, sy=sy, angle_deg=angle)
            px = int(round(gob_cx - spr.width / 2.0))
            py = int(round(FLOOR_Y - spr.height + gob_y_off))

            if (not clip_floor) and -40 < px < W - 30:
                sw_half = max(16, int(poses[pose_name].width * sx * 0.34))
                scx = int(round(gob_cx))
                draw.ellipse([scx - sw_half, FLOOR_Y - 4, scx + sw_half, FLOOR_Y + 2], fill=(9, 5, 6))

            stage = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            stage.paste(spr, (px, py), spr)
            stage_arr = np.array(stage)
            stage_arr[:, :24, 3] = 0
            stage_arr[:, W - 24:, 3] = 0
            if clip_floor:
                stage_arr[FLOOR_Y + 1:, :, 3] = 0
            stage = Image.fromarray(stage_arr, mode="RGBA")
            frame.paste(stage, (0, 0), stage)

        if clip_floor:
            draw.line([(36, FLOOR_Y), (W - 36, FLOOR_Y)], fill=BORDER_EMBER, width=1)

        if flame_pos is not None:
            fx, fy, fsc, show_tag = flame_pos
            draw_pixel_flame(draw, int(fx), int(fy), t_global, scale=fsc)
            if show_tag:
                draw_pixel_text(draw, int(fx) + 12, int(fy) - 4, f"{streak_days}D", GOLD_BRIGHT, scale=1, shadow=(10, 5, 6))

        if oof_pos is not None:
            ox, oy, oa = oof_pos
            if oa > 0.05:
                ocol = lerp_color(PANEL_BG, GOLD_BRIGHT, oa)
                draw_pixel_text(draw, int(ox), int(oy), "OOF!", ocol, scale=2, shadow=(12, 6, 8))

        for spx, spy, scol in sparks:
            if 26 < spx < W - 26 and 52 < spy < FLOOR_Y:
                draw.rectangle([int(spx), int(spy), int(spx) + 2, int(spy) + 2], fill=scol)

        if 0.0 <= entry_pulse <= 1.0:
            draw_left_entry_pulse(draw, 165, entry_pulse)

        if 0.0 <= scope_prog <= 1.0:
            draw_straight_scope_lock(frame, draw, int(scope_center[0]), int(scope_center[1]), scope_prog, t_global)

        if footer_log:
            draw_pixel_text(draw, 40, 243, footer_log, footer_col, scale=1)
        draw_pixel_text(draw, W - 40, 243, "PID:1337 // ARCH LINUX", BORDER_EMBER, scale=1, align="right")

        raw_frames.append(np.array(frame, dtype=np.uint8))
        durations.append(ms)

    t = 0.0

    # =========================================================================
    # TOTAL = 15,380 ms (exact 10ms multiples matching trigun_contrib.gif!)
    # Trigun fires at 7,800 ms -> Straight scope locks at 8,800 ms (+1.00s!)
    # =========================================================================

    # STEP 0 [0.00-1.40s] (14 x 100ms = 1400ms): Clean readable live stats hold
    for _ in range(14):
        render_frame(
            t,
            streak_state="ok",
            footer_log="[+] SYSTEM NOMINAL // STREAK_DAEMON ACTIVE",
            footer_col=GREEN_OK,
            ms=100,
        )
        t += 0.100

    # STEP 1 [1.40-3.64s] (28 x 80ms = 2240ms): Sneaky peek & double-take + squash coil
    for k in range(28):
        if k == 9:
            key_indices.append(len(raw_frames))
        if k < 6:
            eu = smoothstep(k / 5.0)
            y_off = int(round((1.0 - eu) * 58))
            pose, sx, sy = "peek_l", 1.0, 1.0
        elif k < 11:
            y_off, pose, sx, sy = 2, "peek_l", 1.0, 1.0
        elif k < 15:
            du = (k - 11) / 3.0
            y_off = int(round(2 + math.sin(du * math.pi) * 28))
            pose, sx, sy = "peek_l", 1.04, 0.94
        elif k < 23:
            eu = smoothstep(min(1.0, (k - 15) / 2.0))
            y_off = int(round(16 * (1.0 - eu)))
            pose, sx, sy = "peek_r", 1.0, 1.0
        else:
            wu = (k - 23) / 4.0
            y_off = int(round(4 * math.sin(wu * math.pi)))
            pose, sx, sy = "peek_r", 1.0 + 0.08 * math.sin(wu * math.pi), 1.0 - 0.10 * math.sin(wu * math.pi)
        render_frame(
            t,
            streak_state="ok",
            footer_log="[!] MOTION DETECTED BELOW ~/STATS...",
            footer_col=SOLAR_ORANGE,
            pose_name=pose,
            gob_cx=286,
            gob_y_off=y_off,
            sx=sx,
            sy=sy,
            clip_floor=True,
            ms=80,
        )
        t += 0.080

    # STEP 2 [3.64-4.20s] (8 x 70ms = 560ms): Hop stretch onto stage + landing squash & dust
    for k in range(8):
        if k < 5:
            hu = k / 4.0
            y_off = int(round(-22 * math.sin(hu * math.pi)))
            sx, sy, dust = 0.92, 1.09, ()
        else:
            su = (k - 5) / 2.0
            y_off = 0
            squash = math.sin(su * math.pi)
            sx, sy = 1.0 + 0.10 * squash, 1.0 - 0.11 * squash
            dust = [(258 - k * 3, FLOOR_Y - 3, 0.28 + su * 0.45), (316 + k * 3, FLOOR_Y - 3, 0.28 + su * 0.45)]
        render_frame(
            t,
            streak_state="ok",
            footer_log="[!] UNKNOWN PROCESS BREACHING ~/STATS...",
            footer_col=SOLAR_ORANGE,
            pose_name="snatch",
            gob_cx=286,
            gob_y_off=y_off,
            sx=sx,
            sy=sy,
            dust_list=dust,
            ms=70,
        )
        t += 0.070

    # STEP 3 [4.20-5.00s] (10 x 80ms = 800ms): The Yoink into the open sack
    for k in range(10):
        u = k / 9.0
        if k == 4:
            key_indices.append(len(raw_frames))
        fx = 512 + (322 - 512) * (u ** 0.85)
        fy = 108 + (136 - 108) * (u ** 1.10) + 12 * math.sin(u * math.pi)
        spks = [
            (fx + math.cos(a + k) * (8 + u * 12), fy + math.sin(a + k) * (8 + u * 10), GOLD_BRIGHT if i % 2 == 0 else SOLAR_ORANGE)
            for i, a in enumerate([0.4, 2.0, 3.6, 5.1])
        ]
        hop = -4 if 2 <= k <= 5 else 0
        recoil = 0.06 if k >= 8 else 0.0
        render_frame(
            t,
            streak_state="snatched",
            footer_log="[!] KERNEL HOOK: GOBLIN_DAEMON HIJACKING STREAK.DAT",
            footer_col=MAGMA_CRIMSON,
            pose_name="snatch",
            gob_cx=286 + int(u * 10),
            gob_y_off=hop,
            sx=1.0 + recoil,
            sy=1.0 - recoil,
            flame_pos=(fx, fy, 1.0, True),
            sparks=spks,
            ms=80,
        )
        t += 0.080

    # STEP 4 [5.00-6.20s] (15 x 80ms = 1200ms): Proud cheer with flame hovering cleanly above hood -> stash
    for k in range(15):
        if k == 6:
            key_indices.append(len(raw_frames))
        if k < 11:
            pu = k / 10.0
            bounce = abs(math.sin(pu * math.pi * 2.0))
            hop = int(round(-4 * bounce))
            sx = 1.0 - 0.04 * bounce if bounce > 0.35 else 1.04
            sy = 1.0 + 0.05 * bounce if bounce > 0.35 else 0.96
            fx, fy = 290, 128 + hop
            spks = [
                (fx + math.cos(a + pu * 5.0) * 18, fy + math.sin(a + pu * 5.0) * 8, WHITE_HOT if i == 0 else GOLD_BRIGHT)
                for i, a in enumerate([0.2, 1.8, 3.4, 4.9])
            ]
            render_frame(
                t,
                streak_state="stolen",
                footer_log="[!] LOOT ACQUIRED // GOBLIN_DAEMON FLEXING YOUR STREAK",
                footer_col=GOLD_BRIGHT,
                pose_name="proud",
                gob_cx=296,
                gob_y_off=hop,
                sx=sx,
                sy=sy,
                flame_pos=(fx, fy, 0.92, True),
                sparks=spks,
                ms=80,
            )
        else:
            su = (k - 11) / 3.0
            fx = 290 + (322 - 290) * su
            fy = 128 + (176 - 128) * su
            render_frame(
                t,
                streak_state="stolen",
                footer_log="[!] STASHING STREAK.DAT INTO BURLAP SACK...",
                footer_col=SOLAR_ORANGE,
                pose_name="snatch",
                gob_cx=296 + int(su * 10),
                sx=1.05 - 0.05 * su,
                sy=0.95 + 0.05 * su,
                flame_pos=(fx, fy, max(0.45, 0.92 - su * 0.48), False) if su < 0.85 else None,
                ms=80,
            )
        t += 0.080

    # STEP 5 [6.20-6.76s] (8 x 70ms = 560ms): Sneaky tiptoe start
    for k in range(8):
        u = k / 7.0
        step_bob = -4 if k in (1, 2, 5, 6) else 0
        tilt = -3.0 if k in (1, 2, 5, 6) else 1.5
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] GOBLIN_DAEMON TIPTOEING AWAY...",
            footer_col=SOLAR_ORANGE,
            pose_name="sneak",
            gob_cx=306 + int(smoothstep(u) * 14),
            gob_y_off=step_bob,
            angle=tilt,
            ms=70,
        )
        t += 0.070

    # STEP 6 [6.76-7.80s] (13 x 80ms = 1040ms): Skid, forward tilt & coin double-bounce (OOF!)
    for k in range(13):
        u = k / 12.0
        if k == 6:
            key_indices.append(len(raw_frames))
        gcx = 320 + smoothstep(u) * 26
        stumble_y = int(round(-13 * math.sin(u * math.pi)))
        tilt = -12.0 * math.sin(u * math.pi) - 2.0
        cx = 398 + u * 52
        if u < 0.56:
            bu = u / 0.56
            cy = (FLOOR_Y - 11) - 38 * math.sin(bu * math.pi)
        else:
            bu = (u - 0.56) / 0.44
            cy = (FLOOR_Y - 10) - 14 * math.sin(bu * math.pi)
        dust = [(gcx - 38 - i * 16, FLOOR_Y - 3, min(0.95, u * 0.9 + i * 0.16)) for i in range(3)]
        oof_a = math.sin(u * math.pi) if u > 0.08 else 0.0
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] WARNING: 1 STAT STOLEN BY GOBLIN_DAEMON (PID 1337)",
            footer_col=MAGMA_CRIMSON,
            pose_name="trip",
            gob_cx=gcx,
            gob_y_off=stumble_y,
            angle=tilt,
            coin_pos=(cx, cy, u * 11.0),
            oof_pos=(gcx + 56, 128, oof_a),
            dust_list=dust,
            ms=80,
        )
        t += 0.080

    # STEP 7 [7.80-8.80s] (10 x 100ms = 1000ms): Settle bounce + EXACT 1.00s TRAVEL BEAT
    for k in range(10):
        u = k / 9.0
        ep = (u - 0.32) / 0.68 if u >= 0.32 else -1.0
        settle = math.sin((k / 2.0) * math.pi) if k < 2 else 0.0
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] GOBLIN_DAEMON FROZEN // INCOMING SIGNAL FROM TOP HUD...",
            footer_col=SOLAR_ORANGE,
            pose_name="glance",
            gob_cx=346,
            gob_y_off=0,
            sx=1.0 + 0.08 * settle,
            sy=1.0 - 0.09 * settle,
            coin_pos=(450, FLOOR_Y - 9, 0.25 + math.sin(u * 4.0) * 0.25),
            entry_pulse=ep,
            ms=100,
        )
        t += 0.100

    # STEP 8 [8.80-10.60s] (20 x 90ms = 1800ms): Straight-on scope lock (+1.00s after Trigun shot)
    for k in range(20):
        u = k / 19.0
        if k == 11:
            key_indices.append(len(raw_frames))
        shiver_x = (1 if k % 2 == 0 else -1) if (0.18 < u < 0.85) else 0
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!!] TRIGUN OVERRIDE: HORIZONTAL LOCK ON GOBLIN_DAEMON",
            footer_col=WHITE_HOT if 0.16 < u < 0.88 else SOLAR_ORANGE,
            pose_name="glance",
            gob_cx=346 + shiver_x,
            coin_pos=(450, FLOOR_Y - 9, 0.25),
            scope_prog=u,
            scope_center=(SCOPE_GAP_X, 165),
            ms=90,
        )
        t += 0.090

    # STEP 9 [10.60-11.40s] (10 x 80ms = 800ms): Determined smirk & sprinter coil wind-up
    for k in range(10):
        if k == 5:
            key_indices.append(len(raw_frames))
        if k < 6:
            cu = smoothstep(k / 5.0)
            gcx = 346 - int(cu * 10)
            sx, sy, tilt = 1.0 + 0.09 * cu, 1.0 - 0.10 * cu, 4.0 * cu
        else:
            lu = (k - 6) / 3.0
            gcx = 336 + int(lu * 28)
            sx, sy, tilt = 1.09 - 0.14 * lu, 0.90 + 0.14 * lu, 4.0 - 11.0 * lu
        render_frame(
            t,
            streak_state="stolen",
            footer_log='[!] GOBLIN_DAEMON: "YEAH... STILL TAKING IT."',
            footer_col=GOLD_BRIGHT,
            pose_name="windup",
            gob_cx=gcx,
            sx=sx,
            sy=sy,
            angle=tilt,
            coin_pos=(450, FLOOR_Y - 9, 0.25) if k < 2 else None,
            ms=80,
        )
        t += 0.080

    # STEP 10 [11.40-13.08s] (24 x 70ms = 1680ms): Panicked wide-eyed 2-frame leg-cycle dash
    for k in range(24):
        u = k / 23.0
        if k == 8:
            key_indices.append(len(raw_frames))
        gcx = 368 + (u ** 1.24) * 505
        phase = (k // 2) % 2
        if phase == 0:
            run_pose, bob, sx, sy, tilt = "bolt_a", -2, 1.03, 0.97, -5.0
        else:
            run_pose, bob, sx, sy, tilt = "bolt_b", -9, 0.97, 1.04, 2.0
        dust = [
            (gcx - 42 - i * 24, FLOOR_Y - 4 - (i % 2) * 4, min(0.95, (k * 0.12 + i * 0.25) % 1.0))
            for i in range(4)
        ]
        spks = [
            (gcx - 24 - i * 14, 152 + ((k * 7 + i * 13) % 24), GOLD_BRIGHT if i % 2 == 0 else SOLAR_ORANGE)
            for i in range(5)
        ]
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] STREAK LOOTED // GOBLIN_DAEMON SPRINTING AT 2X SPEED...",
            footer_col=SOLAR_ORANGE,
            pose_name=run_pose,
            gob_cx=gcx,
            gob_y_off=bob,
            sx=sx,
            sy=sy,
            angle=tilt,
            dust_list=dust,
            sparks=spks,
            ms=70,
        )
        t += 0.070

    # STEP 11 [13.08-13.88s] (8 x 100ms = 800ms): Daemon restart countdown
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

    # STEP 12 [13.88-14.96s] (12 x 90ms = 1080ms): Streak restored flash + hold
    for k in range(12):
        render_frame(
            t,
            streak_state="restored" if k < 5 else "ok",
            footer_log="[+] STREAK_DAEMON RESTORED // ALL TELEMETRY VERIFIED",
            footer_col=GREEN_OK,
            ms=90,
        )
        t += 0.090

    # STEP 13 [14.96-15.38s] (1 x 420ms = 420ms): Crisp loop seam matching Trigun
    render_frame(
        t,
        streak_state="ok",
        footer_log="[+] SYSTEM NOMINAL // STREAK_DAEMON ACTIVE",
        footer_col=GREEN_OK,
        ms=420,
    )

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
