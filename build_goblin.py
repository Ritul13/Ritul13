from collections import deque
import json
import math
import os
import re
import sys
import urllib.request
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SHEET1_PATH = "goblin_v3_sheet1.png"
SHEET2_PATH = "goblin_v3_sheet2.png"
BOLT_B_PATH = "goblin_v3_bolt_b.png"
BG_IMAGE_PATH = os.path.join("bg_slices", "03_goblin_heist.png")
OUTPUT_PATH = "goblin_heist.gif"
USERNAME = os.environ.get("GITHUB_USERNAME", "Ritul13")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

W, H = 800, 280
FLOOR_Y = 234
STAGE_X0, STAGE_Y0 = 24, 48
STAGE_X1, STAGE_Y1 = W - 24, FLOOR_Y
STAGE_W, STAGE_H = STAGE_X1 - STAGE_X0, STAGE_Y1 - STAGE_Y0  # 752 x 186

SCOPE_GAP_X = 358  # Open gap between PEAK value and "| STREAK:"
STREAK_FLAME_XY = (512, 96)

# Magma Pixel HUD Palette (matched to header_unified.gif & trigun_contrib.gif)
BG_TOP = (10, 8, 10)
BG_BOT = (30, 10, 12)
PANEL_BG = (16, 10, 12)
GRID_LINE = (24, 13, 15)
BORDER_EMBER = (148, 48, 32)
BORDER_DIM = (78, 26, 20)
MAGMA_CRIMSON = (212, 42, 34)
TEXT_ALERT = (252, 96, 76)
SOLAR_ORANGE = (255, 106, 26)
GOLD_BRIGHT = (255, 213, 107)
WHITE_HOT = (255, 248, 224)
TEXT_MUTED = (196, 174, 164)
DUST_LIGHT = (192, 174, 156)
DUST_MID = (126, 104, 92)
DUST_DARK = (66, 48, 44)
GREEN_OK = (118, 224, 142)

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
    "Q": ["01110","10001","10001","01111","00101","00010","00001"],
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


def apply_shake(arr, dx, dy):
    dx, dy = int(round(dx)), int(round(dy))
    if dx == 0 and dy == 0:
        return arr
    out = np.empty_like(arr)
    out[:] = BG_TOP
    h, w = arr.shape[:2]
    sy0, sy1 = max(0, -dy), min(h, h - dy)
    sx0, sx1 = max(0, -dx), min(w, w - dx)
    dy0, dx0 = max(0, dy), max(0, dx)
    out[dy0 : dy0 + (sy1 - sy0), dx0 : dx0 + (sx1 - sx0)] = arr[sy0:sy1, sx0:sx1]
    return out


# =============================================================================
# DYSTOPIAN BACKDROP LOADER + SEAMLESS FOG & LANDMARK MAPPING
# =============================================================================

def load_dystopian_backdrop(path):
    if not os.path.exists(path):
        sys.exit(f"Error: '{path}' not found. Run 'python3 slice_dystopian.py' first.")

    raw = Image.open(path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    full_arr = np.array(raw, dtype=np.float32)
    full_arr = np.power(np.clip(full_arr / 255.0, 0.0, 1.0), 1.18) * 255.0
    full_arr *= np.array([1.03, 0.87, 0.89], dtype=np.float32)[None, None, :]

    # Exact matching viewport slice (24, 48 .. 776, 234) so outer bezel & glass align 1:1
    arr = full_arr[STAGE_Y0:STAGE_Y1, STAGE_X0:STAGE_X1].copy()

    ys = np.arange(STAGE_H, dtype=np.float32)
    scrim_y = np.empty(STAGE_H, dtype=np.float32)
    for i, yi in enumerate(ys):
        if yi < 64:
            scrim_y[i] = 0.34 + 0.12 * smoothstep(yi / 64.0)
        elif yi < 82:
            scrim_y[i] = 0.46 + 0.24 * smoothstep((yi - 64.0) / 18.0)
        elif yi < 156:
            scrim_y[i] = 0.68 - 0.04 * ((yi - 82.0) / 74.0)
        else:
            scrim_y[i] = 0.64 - 0.24 * smoothstep((yi - 156.0) / 30.0)

    xs = np.linspace(-1.0, 1.0, STAGE_W, dtype=np.float32)
    vig_x = 1.0 - 0.30 * (np.abs(xs) ** 3.2)
    arr *= (scrim_y[:, None] * vig_x[None, :])[:, :, None]
    arr[::3, :, :] *= 0.89

    # Landmarks aligned to slice 03 (canyon refinery, satellite dish, twin stacks & cliff towers)
    landmarks = {
        "beam_left": (90, 96),
        "beam_right": (668, 28),
        "smokestack_1": (456, 36),
        "smokestack_2": (494, 40),
        "beacons": [
            (90, 96),
            (378, 86),
            (456, 36),
            (668, 28),
        ],
    }
    print(f"Loaded exact slice '{path}' ({W}x{H}) -> stage ({STAGE_W}x{STAGE_H}).")
    return np.clip(arr, 0, 255).astype(np.float32), landmarks


def build_seamless_fog(h, w, seed=7):
    """Horizontally seamless organic haze mask in [0, 1] using exact periodic harmonics."""
    rng = np.random.default_rng(seed)
    x = np.linspace(0.0, 2.0 * math.pi, w, endpoint=False, dtype=np.float32)
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    field = np.zeros((h, w), dtype=np.float32)

    for k, amp in ((1, 0.35), (2, 0.28), (3, 0.20), (5, 0.12), (7, 0.08)):
        ph = float(rng.uniform(0.0, 2.0 * math.pi))
        yw = 1.0 + float(rng.uniform(0.6, 2.2))
        yph = float(rng.uniform(0.0, 2.0 * math.pi))
        wave = 0.5 + 0.5 * np.sin(k * x[None, :] + ph + np.sin(y * math.pi * yw + yph) * 0.9)
        field += wave * amp

    field /= field.max() + 1e-6
    # Smooth top & bottom envelope so ribbons never show hard horizontal seams
    env_y = np.maximum(0.0, np.sin(np.linspace(0.0, math.pi, h, dtype=np.float32))) ** 1.35
    return (field ** 1.45) * env_y[:, None]


def draw_dystopian_fx(stage_arr, landmarks, fog_mid, fog_low, t_global):
    """Composite scrolling wasteland fog, pulsing smokestacks, sweeping searchlights & beacons."""
    out = stage_arr.copy()

    # 1. Slow seamless drifting haze ribbons (mid-sky smoke left, ground mist right)
    shift_mid = int(-t_global * 11.0) % STAGE_W
    fm = np.roll(fog_mid, shift_mid, axis=1)[:, :, None] * 0.19
    col_mid = np.array([78.0, 28.0, 32.0], dtype=np.float32)[None, None, :]
    out[68:130] = out[68:130] * (1.0 - fm) + col_mid * fm

    shift_low = int(t_global * 17.0) % STAGE_W
    fl = np.roll(fog_low, shift_low, axis=1)[:, :, None] * 0.28
    col_low = np.array([128.0, 44.0, 34.0], dtype=np.float32)[None, None, :]
    out[STAGE_H - 48 : STAGE_H] = out[STAGE_H - 48 : STAGE_H] * (1.0 - fl) + col_low * fl

    # 2. Clipped RGBA overlay for volumetric searchlights, smokestack pulse & aviation beacons
    ov = Image.new("RGBA", (STAGE_W, STAGE_H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)

    # Pulsing orange-crimson glow on the two burning cooling towers
    for idx, key in enumerate(("smokestack_1", "smokestack_2")):
        sx, sy = landmarks[key]
        if 0 <= sx < STAGE_W and 0 <= sy < STAGE_H:
            p = 0.55 + 0.45 * math.sin(t_global * (3.1 + idx * 1.3) + idx * 2.0)
            rad = 22 if idx == 0 else 16
            od.ellipse([sx - rad, sy - rad, sx + rad, sy + rad], fill=(235, 86, 26, int(36 * p)))
            od.ellipse([sx - rad // 2, sy - rad // 2, sx + rad // 2, sy + rad // 2], fill=(255, 148, 48, int(48 * p)))

    # Sweeping crimson searchlights from left-mid & far-right towers
    def draw_cone(origin, base_deg, swing_deg, speed, phase, length, spread_rad, strength):
        ox, oy = origin
        ang = math.radians(base_deg + swing_deg * math.sin(t_global * speed + phase))
        p_out1 = (ox + math.cos(ang - spread_rad) * length, oy + math.sin(ang - spread_rad) * length)
        p_out2 = (ox + math.cos(ang + spread_rad) * length, oy + math.sin(ang + spread_rad) * length)
        sp_in = spread_rad * 0.44
        p_in1 = (ox + math.cos(ang - sp_in) * length, oy + math.sin(ang - sp_in) * length)
        p_in2 = (ox + math.cos(ang + sp_in) * length, oy + math.sin(ang + sp_in) * length)
        p_end = (ox + math.cos(ang) * length, oy + math.sin(ang) * length)
        od.polygon([(ox, oy), p_out1, p_out2], fill=(224, 48, 40, int(32 * strength)))
        od.polygon([(ox, oy), p_in1, p_in2], fill=(255, 114, 72, int(46 * strength)))
        od.line([(ox, oy), p_end], fill=(255, 212, 184, int(52 * strength)), width=1)
        od.ellipse([ox - 3, oy - 3, ox + 3, oy + 3], fill=(255, 198, 168, int(130 * strength)))

    draw_cone(landmarks["beam_left"],  26.0, 14.0, 0.72, 0.0, 320.0, 0.072, 1.0)
    draw_cone(landmarks["beam_right"], 149.0, 13.0, 0.58, 1.4, 300.0, 0.068, 0.95)

    # Phase-shifted red aviation warning beacons (dimmer above stats header y=66 so text stays sharp)
    for idx, (bx, by) in enumerate(landmarks["beacons"]):
        if 0 <= bx < STAGE_W and 0 <= by < STAGE_H:
            on = 0.25 + 0.75 * max(0.0, math.sin(t_global * (2.6 + idx * 0.45) + idx * 1.7)) ** 2.4
            dim = 0.35 if by < 68 else 1.0
            a = on * dim
            od.ellipse([bx - 5, by - 5, bx + 5, by + 5], fill=(228, 42, 34, int(92 * a)))
            od.rectangle([bx - 1, by - 1, bx + 1, by + 1], fill=(255, 196, 160, int(235 * a)))

    # Soft additive-style alpha composite onto stage slice
    base_rgba = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    return Image.alpha_composite(base_rgba, ov).convert("RGB")


# =============================================================================
# GITHUB LIVE STATS FETCHER
# =============================================================================

def fetch_github_stats(username, token):
    if token:
        try:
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
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            total = int(cal["totalContributions"])
            all_days = [int(d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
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
            print(f"Fetched live stats via GraphQL ({username}): COMMITS={total}, PEAK={peak}, STREAK={streak}D")
            return total, peak, streak
        except Exception as exc:
            print(f"GraphQL fetch skipped ({exc}); trying public GitHub contributions page...")

    try:
        req = urllib.request.Request(
            f"https://github.com/users/{username}/contributions",
            headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Ritul13-Goblin-HUD"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        tip_counts = {}
        for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>(.*?)</tool-tip>', html, re.S):
            tid, txt = m.group(1), m.group(2).strip()
            cm = re.search(r"(\d+)\s+contribution", txt)
            tip_counts[tid] = int(cm.group(1)) if cm else 0

        rows = []
        for m in re.finditer(r"<td\b([^>]+)>", html):
            attrs = m.group(1)
            dm = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', attrs)
            lm = re.search(r'data-level="([0-4])"', attrs)
            im = re.search(r'id="([^"]+)"', attrs)
            if dm and lm:
                lvl = int(lm.group(1))
                cnt = tip_counts.get(im.group(1), lvl * 2 if lvl > 0 else 0) if im else (lvl * 2 if lvl > 0 else 0)
                rows.append((dm.group(1), cnt))

        rows.sort(key=lambda x: x[0])
        if rows:
            all_days = [c for _, c in rows]
            total = sum(all_days)
            peak = max(all_days)
            streak = 0
            idx = len(all_days) - 1
            if idx >= 0 and all_days[idx] == 0:
                idx -= 1
            while idx >= 0 and all_days[idx] > 0:
                streak += 1
                idx -= 1
            if streak == 0:
                cur = best = 0
                for count in all_days:
                    cur = cur + 1 if count > 0 else 0
                    best = max(best, cur)
                streak = best
            print(f"Scraped live stats ({username}): COMMITS={total}, PEAK={peak}, STREAK={streak}D")
            return total, peak, streak
    except Exception as exc:
        print(f"Public scrape unavailable ({exc}); using offline preview stats (35 / 20 / 5).")

    return 35, 20, 5


# =============================================================================
# GOBLIN 9-POSE EXTRACTOR & SKIN-TONE EQUALIZER
# =============================================================================

def clean_sprite_region(rgba_arr, target_h):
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


def match_goblin_green_tones(poses):
    pose_keys = ["peek_l", "snatch", "proud", "sneak", "trip", "glance", "windup", "bolt_a", "bolt_b"]
    ref_keys = ["snatch", "sneak", "glance", "bolt_a", "peek_l"]
    stats = {}

    for k in pose_keys:
        arr = np.array(poses[k], dtype=np.uint8)
        r = arr[:, :, 0].astype(float)
        g = arr[:, :, 1].astype(float)
        b = arr[:, :, 2].astype(float)
        a = arr[:, :, 3] > 200
        skin = a & (g > r * 1.07) & (g > b * 1.14) & (g > 40.0)
        if skin.sum() >= 50:
            lum = 0.299 * r[skin] + 0.587 * g[skin] + 0.114 * b[skin]
            stats[k] = (float(np.median(lum)), skin)

    ref_lums = [stats[k][0] for k in ref_keys if k in stats]
    if not ref_lums:
        return poses
    target_lum = float(np.median(ref_lums))

    report = []
    for k in pose_keys:
        if k not in stats:
            continue
        cur_lum, skin = stats[k]
        gain = float(np.clip(target_lum / max(cur_lum, 1.0), 0.88, 1.38))
        if abs(gain - 1.0) > 0.04:
            arr = np.array(poses[k], dtype=np.uint8)
            w = np.array(
                Image.fromarray(np.where(skin, 255, 0).astype(np.uint8), mode="L").filter(
                    ImageFilter.GaussianBlur(radius=0.8)
                ),
                dtype=float,
            ) / 255.0
            rgb_f = arr[:, :, :3].astype(float)
            scale_m = 1.0 + (gain - 1.0) * w[:, :, None]
            arr[:, :, :3] = np.clip(rgb_f * scale_m, 0, 255).astype(np.uint8)
            poses[k] = Image.fromarray(arr, mode="RGBA")
            report.append(f"{k}:{cur_lum:.0f}->{cur_lum*gain:.0f}(x{gain:.2f})")
        else:
            report.append(f"{k}:{cur_lum:.0f}(ok)")

    poses["peek_r"] = poses["peek_l"].transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    print(f"Skin-tone balance (target lum={target_lum:.0f}): " + ", ".join(report))
    return poses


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
    poses = match_goblin_green_tones(poses)
    print("Extracted 9 rugged-cute v3 goblin poses:", {k: v.size for k, v in poses.items() if k != "peek_r"})
    return poses


def transform_sprite(spr_rgba, sx=1.0, sy=1.0, angle_deg=0.0):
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
    if os.path.exists(BG_IMAGE_PATH):
        raw = np.array(Image.open(BG_IMAGE_PATH).convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
        raw = np.power(np.clip(raw / 255.0, 0.0, 1.0), 1.18) * 255.0
        raw *= np.array([1.03, 0.87, 0.89], dtype=np.float32)[None, None, :]
        outer_arr = np.clip(raw * 0.72, 0, 255).astype(np.uint8)
        bar_arr = np.clip(raw * 0.34, 0, 255).astype(np.uint8)
        img = Image.fromarray(outer_arr, mode="RGB")
        # Translucent dark glass for top title bar & footer log strip so outer slice stays continuous
        bar_mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(bar_mask).rounded_rectangle([22, 20, W - 22, H - 20], radius=6, fill=255)
        img.paste(Image.fromarray(bar_arr, mode="RGB"), (0, 0), bar_mask)
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([12, 10, W - 12, H - 10], radius=8, outline=BORDER_DIM, width=2)
        draw.rounded_rectangle([22, 20, W - 22, H - 20], radius=6, outline=BORDER_EMBER, width=2)
        draw.line([(24, 48), (W - 24, 48)], fill=BORDER_EMBER, width=1)
    else:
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

    draw_pixel_text(draw, 92, 31, "RITUL13@6REBELSINNER9 : ~/STATS", GOLD_BRIGHT, scale=1, shadow=(9, 4, 5))
    draw_pixel_text(draw, W - 36, 31, "DAEMON // GOBLIN_HEIST", SOLAR_ORANGE, scale=1, align="right", shadow=(9, 4, 5))

    draw.line([(36, FLOOR_Y), (W - 36, FLOOR_Y)], fill=BORDER_DIM, width=1)
    for nx in range(44, W - 40, 24):
        draw.line([(nx, FLOOR_Y + 1), (nx + 5, FLOOR_Y + 1)], fill=(42, 18, 17), width=1)

    return img


def draw_frame_chrome(draw):
    """Draw foreground corner brackets & floor ledge above the backdrop window."""
    draw.line([(24, 48), (W - 24, 48)], fill=BORDER_EMBER, width=1)
    draw.line([(24, FLOOR_Y), (W - 24, FLOOR_Y)], fill=BORDER_EMBER, width=1)
    for cx, cy, dx, dy in [(30, 56, 7, 7), (W - 30, 56, -7, 7), (30, H - 28, 7, -7), (W - 30, H - 28, -7, -7)]:
        draw.line([(cx, cy), (cx + dx, cy)], fill=SOLAR_ORANGE, width=1)
        draw.line([(cx, cy), (cx, cy + dy)], fill=SOLAR_ORANGE, width=1)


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


def draw_flame_glow(frame, cx, cy, scale=1.0, strength=1.0, t_global=0.0):
    if strength <= 0.04:
        return
    pulse = 0.88 + 0.12 * math.sin(t_global * 14.0)
    st = strength * pulse
    r_out = max(14, int(round(26 * scale)))
    r_mid = max(9, int(round(16 * scale)))
    r_in = max(5, int(round(9 * scale)))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], fill=(212, 42, 34, int(min(255, 92 * st))))
    ld.ellipse([cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid], fill=(255, 118, 30, int(min(255, 128 * st))))
    ld.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=(255, 224, 122, int(min(255, 152 * st))))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=4.5))
    frame.paste(layer, (0, 0), layer)


def draw_pixel_coin(draw, cx, cy, spin_phase):
    w = max(3, int(round(6 + 2 * math.cos(spin_phase))))
    h = 7
    draw.ellipse([cx - w - 2, cy - h - 2, cx + w + 2, cy + h + 2], outline=SOLAR_ORANGE, width=1)
    draw.ellipse([cx - w, cy - h, cx + w, cy + h], fill=GOLD_BRIGHT, outline=(120, 62, 16), width=2)
    draw.rectangle([cx - max(1, w // 3), cy - 3, cx + max(1, w // 3), cy + 2], fill=WHITE_HOT)


def draw_dust_cloud(draw, x, y, prog, scale=1.0):
    if not (0.0 < prog < 1.0):
        return
    fade = 1.0 - prog
    col = lerp_color(PANEL_BG, DUST_LIGHT if prog < 0.35 else (DUST_MID if prog < 0.7 else DUST_DARK), fade)
    r = max(2, int(round((3 + prog * 6) * scale)))
    draw.rectangle([x - r, y - r + 2, x + r, y + 3], fill=col)
    draw.rectangle([x - r + 3, y - r - 1, x + r - 2, y + 1], fill=col)


def draw_impact_slash(frame, draw, cx, cy, stage):
    if stage in (0, 1):
        fl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fl)
        fr = 34 if stage == 0 else 28
        fd.ellipse([cx - fr, cy - fr, cx + fr, cy + fr], fill=(212, 42, 34, 96 if stage == 0 else 64))
        fd.ellipse([cx - fr // 2, cy - fr // 2, cx + fr // 2, cy + fr // 2], fill=(255, 174, 58, 132 if stage == 0 else 88))
        fl = fl.filter(ImageFilter.GaussianBlur(radius=3.5))
        frame.paste(fl, (0, 0), fl)

    if stage == 0:
        draw.line([(cx - 38, cy - 32), (cx + 36, cy + 28)], fill=MAGMA_CRIMSON, width=9)
        draw.line([(cx - 36, cy - 30), (cx + 34, cy + 26)], fill=SOLAR_ORANGE, width=5)
        draw.line([(cx - 32, cy - 26), (cx + 30, cy + 22)], fill=WHITE_HOT, width=3)
        for ang, ln in ((0.2, 26), (1.1, 22), (2.2, 24), (3.4, 28), (4.5, 21), (5.5, 25)):
            draw.line([
                (cx + math.cos(ang) * 6, cy + math.sin(ang) * 6),
                (cx + math.cos(ang) * ln, cy + math.sin(ang) * ln),
            ], fill=GOLD_BRIGHT if ln > 24 else SOLAR_ORANGE, width=2)
        draw.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=WHITE_HOT, outline=GOLD_BRIGHT)
    elif stage == 1:
        draw.line([(cx - 42, cy - 35), (cx + 40, cy + 31)], fill=MAGMA_CRIMSON, width=8)
        draw.line([(cx - 39, cy - 32), (cx + 37, cy + 28)], fill=SOLAR_ORANGE, width=5)
        draw.line([(cx - 34, cy - 28), (cx + 32, cy + 24)], fill=WHITE_HOT, width=2)
        draw.line([(cx - 22, cy + 16), (cx + 22, cy - 18)], fill=GOLD_BRIGHT, width=3)
        draw.line([(cx - 18, cy + 13), (cx + 18, cy - 15)], fill=WHITE_HOT, width=1)
        for ang, ln in ((0.35, 34), (1.35, 27), (2.45, 31), (3.65, 33), (4.85, 28), (5.75, 30)):
            draw.line([
                (cx + math.cos(ang) * 10, cy + math.sin(ang) * 10),
                (cx + math.cos(ang) * ln, cy + math.sin(ang) * ln),
            ], fill=WHITE_HOT if ln >= 32 else GOLD_BRIGHT, width=2)
    elif stage == 2:
        draw.line([(cx - 40, cy - 33), (cx + 42, cy + 32)], fill=MAGMA_CRIMSON, width=6)
        draw.line([(cx - 35, cy - 29), (cx + 38, cy + 28)], fill=GOLD_BRIGHT, width=3)
        draw.line([(cx - 28, cy - 23), (cx + 30, cy + 22)], fill=WHITE_HOT, width=1)
        for ang, ln in ((0.4, 36), (1.5, 29), (2.7, 33), (3.9, 34), (5.0, 29)):
            x0, y0 = cx + math.cos(ang) * 16, cy + math.sin(ang) * 16
            x1, y1 = cx + math.cos(ang) * ln, cy + math.sin(ang) * ln
            draw.line([(x0, y0), (x1, y1)], fill=SOLAR_ORANGE, width=2)
    elif stage == 3:
        draw.line([(cx - 32, cy - 26), (cx + 38, cy + 30)], fill=MAGMA_CRIMSON, width=3)
        draw.line([(cx - 24, cy - 20), (cx + 32, cy + 25)], fill=SOLAR_ORANGE, width=1)
        for ang, rad in ((0.35, 36), (1.45, 30), (2.65, 38), (3.85, 34), (4.95, 35), (5.8, 30)):
            sx, sy = int(cx + math.cos(ang) * rad), int(cy + math.sin(ang) * rad)
            draw.rectangle([sx - 1, sy - 1, sx + 1, sy + 1], fill=GOLD_BRIGHT if rad >= 35 else SOLAR_ORANGE)
    elif stage == 4:
        for ang, rad in ((0.3, 40), (1.5, 34), (2.6, 42), (3.9, 38), (5.1, 39), (5.8, 33)):
            sx, sy = int(cx + math.cos(ang) * rad), int(cy + math.sin(ang) * rad)
            draw.rectangle([sx, sy, sx + 1, sy + 1], fill=SOLAR_ORANGE if rad >= 38 else MAGMA_CRIMSON)


def draw_speech_tag(draw, x, y, text, fade=1.0):
    if fade <= 0.08:
        return
    pad_x, pad_y = 6, 4
    tw = len(text) * 12 - 2
    bw, bh = tw + pad_x * 2, 14 + pad_y * 2
    x = max(38, min(W - 38 - bw, int(x)))
    y = max(128, min(FLOOR_Y - bh - 12, int(y)))

    bg = lerp_color(PANEL_BG, (36, 13, 16), fade)
    bd = lerp_color(PANEL_BG, GOLD_BRIGHT, fade)
    fg = lerp_color(PANEL_BG, WHITE_HOT, fade)
    sh = lerp_color(PANEL_BG, (14, 6, 8), fade)

    draw.rectangle([x, y, x + bw, y + bh], fill=bg, outline=bd, width=1)
    draw.polygon([(x + 4, y + bh), (x + 14, y + bh), (x - 8, y + bh + 8)], fill=bg)
    draw.line([(x + 5, y + bh), (x + 13, y + bh)], fill=bg, width=1)
    draw.line([(x + 4, y + bh), (x - 8, y + bh + 8)], fill=bd, width=1)
    draw.line([(x + 14, y + bh), (x - 8, y + bh + 8)], fill=bd, width=1)
    draw_pixel_text(draw, x + pad_x, y + pad_y, text, fg, scale=2, shadow=sh)


def draw_left_entry_pulse(draw, sy, pulse_prog):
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


def make_palette_anchor(width):
    """Tiny color anchor guaranteeing crisp HUD greens, gold, red, and dystopian crimson sky."""
    ramps = [
        [(10, 8, 10), (28, 11, 14), (58, 22, 24), (108, 32, 28), (168, 46, 36), (224, 68, 42), (255, 134, 52), (255, 214, 107), (255, 248, 224)],
        [(36, 62, 34), (62, 104, 54), (94, 148, 72), (118, 224, 142), (168, 152, 128), (126, 104, 92), (72, 48, 42)],
    ]
    strip = np.zeros((16, width, 3), dtype=np.uint8)
    for r_i, ramp in enumerate(ramps):
        n = len(ramp) - 1
        y0, y1 = r_i * 8, (r_i + 1) * 8
        for x in range(width):
            t = (x / max(1, width - 1)) * n
            i = min(n - 1, int(t))
            strip[y0:y1, x] = lerp_color(ramp[i], ramp[i + 1], t - i)
    return strip


def main():
    total_commits, peak_day, streak_days = fetch_github_stats(USERNAME, TOKEN)
    poses = load_all_goblin_poses()
    base_term = build_base_terminal()
    stage_bg, landmarks = load_dystopian_backdrop(BG_IMAGE_PATH)
    fog_mid = build_seamless_fog(62, STAGE_W, seed=11)
    fog_low = build_seamless_fog(48, STAGE_W, seed=29)

    rng = np.random.default_rng(2027)
    embers = []
    for i in range(40):
        x0 = float(rng.uniform(360, W - 36) if i < 24 else rng.uniform(34, 380))
        y0 = float(rng.uniform(118, FLOOR_Y - 6))
        v_up = float(rng.uniform(9.0, 22.0))
        v_dx = float(rng.uniform(-4.0, 8.0))
        ph = float(rng.uniform(0.0, 6.28))
        sz = int(rng.integers(2, 4))
        kind = i % 3
        embers.append((x0, y0, v_up, v_dx, ph, sz, kind))

    raw_frames = []
    durations = []
    key_indices = []
    polish_idxs = {}
    TXT_SH = (9, 4, 5)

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
        flame_glow=0.0,
        flame_trail=(),
        coin_pos=None,
        oof_pos=None,
        speech_pos=None,
        slash_stage=-1,
        slash_pos=(0, 0),
        entry_pulse=-1.0,
        scope_prog=-1.0,
        scope_center=(SCOPE_GAP_X, 165),
        dust_list=(),
        sparks=(),
        shake=(0, 0),
        ms=80,
    ):
        frame = base_term.copy()

        # Paste animated dystopian viewport strictly inside the terminal glass (24,48..776,234)
        stage_img = draw_dystopian_fx(stage_bg, landmarks, fog_mid, fog_low, t_global)
        frame.paste(stage_img, (STAGE_X0, STAGE_Y0))

        draw = ImageDraw.Draw(frame)
        draw_frame_chrome(draw)

        # Foreground rising embers synced to header_unified & trigun_contrib
        for ex0, ey0, v_up, v_dx, ph, sz, kind in embers:
            span_y = FLOOR_Y - 122
            ey = 118 + ((ey0 - 118 - t_global * v_up) % span_y)
            ex = 32 + ((ex0 - 32 + t_global * v_dx + math.sin(t_global * 1.6 + ph) * 5.0) % (W - 64))
            flick = 0.50 + 0.50 * math.sin(t_global * 3.8 + ph)
            target_c = (212, 68, 46) if kind == 0 else ((248, 126, 52) if kind == 1 else (158, 98, 92))
            col = lerp_color((24, 12, 14), target_c, flick * 0.85)
            draw.rectangle([int(ex), int(ey), int(ex) + sz - 1, int(ey) + sz - 1], fill=col)

        # Top command line + blinking cursor + right 6-bar equalizer (with crisp shadows over clouds)
        draw_pixel_text(draw, 40, 62, "$ CAT ~/STATS --LIVE", SOLAR_ORANGE, scale=2, shadow=TXT_SH)
        if int(t_global * 2.6) % 2 == 0:
            draw.rectangle([286, 62, 295, 75], fill=GOLD_BRIGHT)

        for bi in range(6):
            lvl_b = int(3 + 10 * (0.5 + 0.5 * math.sin(t_global * (4.4 + bi * 1.1) + bi * 1.3)))
            bx_bar = W - 74 + bi * 6
            cb = WHITE_HOT if (bi == 5 and lvl_b >= 11) else (GOLD_BRIGHT if bi >= 4 else (SOLAR_ORANGE if bi >= 2 else MAGMA_CRIMSON))
            draw.rectangle([bx_bar, 75 - lvl_b, bx_bar + 3, 75], fill=cb)

        y_stat = 90
        draw_pixel_text(draw, 40, y_stat, "COMMITS:", TEXT_MUTED, scale=2, shadow=TXT_SH)
        draw_pixel_text(draw, 142, y_stat, f"{total_commits}", WHITE_HOT, scale=2, shadow=TXT_SH)
        draw_pixel_text(draw, 198, y_stat, "| PEAK:", TEXT_MUTED, scale=2, shadow=TXT_SH)
        draw_pixel_text(draw, 290, y_stat, f"{peak_day}", GOLD_BRIGHT, scale=2, shadow=TXT_SH)
        draw_pixel_text(draw, 386, y_stat, "| STREAK:", TEXT_MUTED, scale=2, shadow=TXT_SH)

        sx_val = 504
        if streak_state == "ok":
            draw_pixel_flame(draw, STREAK_FLAME_XY[0], STREAK_FLAME_XY[1], t_global)
            draw_pixel_text(draw, sx_val + 24, y_stat, f"{streak_days} DAYS", GOLD_BRIGHT, scale=2, shadow=TXT_SH)
        elif streak_state == "restored":
            if flame_glow > 0.04:
                draw_flame_glow(frame, STREAK_FLAME_XY[0], STREAK_FLAME_XY[1], scale=1.35, strength=flame_glow, t_global=t_global)
            draw_pixel_flame(draw, STREAK_FLAME_XY[0], STREAK_FLAME_XY[1], t_global, scale=1.32)
            col = WHITE_HOT if int(t_global * 16) % 2 == 0 else GOLD_BRIGHT
            draw_pixel_text(draw, sx_val + 24, y_stat, f"{streak_days} DAYS", col, scale=2, shadow=TXT_SH)
        elif streak_state in ("snatched", "stolen"):
            col = TEXT_ALERT if int(t_global * 8) % 2 == 0 else SOLAR_ORANGE
            draw_pixel_text(draw, sx_val, y_stat, "[!] STOLEN!", col, scale=2, shadow=TXT_SH)

        draw.line([(36, 114), (W - 36, 114)], fill=BORDER_EMBER, width=1)

        for d_item in dust_list:
            if len(d_item) == 4:
                dx, dy, dp, dsc = d_item
            else:
                dx, dy, dp = d_item
                dsc = 1.0
            draw_dust_cloud(draw, int(dx), int(dy), dp, scale=dsc)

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
                draw.ellipse([scx - sw_half, FLOOR_Y - 4, scx + sw_half, FLOOR_Y + 2], fill=(8, 4, 5))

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
            draw.line([(24, FLOOR_Y), (W - 24, FLOOR_Y)], fill=BORDER_EMBER, width=1)

        for tx, ty, tsz, tcol in flame_trail:
            if 26 < tx < W - 26 and 52 < ty < FLOOR_Y:
                draw.rectangle([int(tx) - tsz // 2, int(ty) - tsz // 2, int(tx) + tsz // 2, int(ty) + tsz // 2], fill=tcol)

        if flame_pos is not None:
            fx, fy, fsc, show_tag = flame_pos
            if flame_glow > 0.04:
                draw_flame_glow(frame, int(fx), int(fy), scale=fsc, strength=flame_glow, t_global=t_global)
            draw_pixel_flame(draw, int(fx), int(fy), t_global, scale=fsc)
            if show_tag:
                draw_pixel_text(draw, int(fx) + 12, int(fy) - 4, f"{streak_days}D", GOLD_BRIGHT, scale=1, shadow=(10, 5, 6))

        if slash_stage >= 0:
            draw_impact_slash(frame, draw, int(slash_pos[0]), int(slash_pos[1]), slash_stage)

        if oof_pos is not None:
            ox, oy, oa = oof_pos
            if oa > 0.05:
                ocol = lerp_color(PANEL_BG, GOLD_BRIGHT, oa)
                draw_pixel_text(draw, int(ox), int(oy), "OOF!", ocol, scale=2, shadow=(12, 6, 8))

        if speech_pos is not None:
            spx_b, spy_b, stxt, sfade = speech_pos
            draw_speech_tag(draw, spx_b, spy_b, stxt, fade=sfade)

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

        arr = np.array(frame, dtype=np.uint8)
        if shake[0] != 0 or shake[1] != 0:
            arr = apply_shake(arr, shake[0], shake[1])
        raw_frames.append(arr)
        durations.append(ms)

    t = 0.0

    # =========================================================================
    # EXACT 15,380 ms TIMELINE (Synced 1:1 with header_unified & trigun_contrib)
    # =========================================================================

    # STEP 0 [0.00-1.40s] (14 x 100ms = 1400ms): Clean readable live stats hold
    for k in range(14):
        if k == 6:
            key_indices.append(len(raw_frames))
            polish_idxs["hold"] = len(raw_frames)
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

    # STEP 2 [3.64-4.20s] (8 x 70ms = 560ms): Smooth spring-hop out of peek ledge -> landing squash
    hop_plan = [
        (26,  0.88, 1.12, True,  ()),
        (5,   0.90, 1.10, True,  ()),
        (-22, 0.93, 1.08, False, ()),
        (-27, 0.96, 1.05, False, ()),
        (-12, 0.97, 1.04, False, ()),
        (0,   1.10, 0.89, False, [(252, FLOOR_Y - 3, 0.25), (320, FLOOR_Y - 3, 0.25)]),
        (0,   1.05, 0.95, False, [(244, FLOOR_Y - 3, 0.56), (328, FLOOR_Y - 3, 0.56)]),
        (0,   1.00, 1.00, False, [(238, FLOOR_Y - 3, 0.84), (334, FLOOR_Y - 3, 0.84)]),
    ]
    for y_off, sx, sy, cf, dust in hop_plan:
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
            clip_floor=cf,
            dust_list=dust,
            ms=70,
        )
        t += 0.070

    # STEP 3 [4.20-5.00s] (10 x 80ms = 800ms): Smooth yoink straight from STREAK slot into hands/sack
    for k in range(10):
        u = k / 9.0
        if k == 4:
            key_indices.append(len(raw_frames))
        fx = STREAK_FLAME_XY[0] + (328 - STREAK_FLAME_XY[0]) * (u ** 0.85)
        fy = STREAK_FLAME_XY[1] + (166 - STREAK_FLAME_XY[1]) * (u ** 1.08) + 14 * math.sin(u * math.pi)
        fsc = 1.02 - 0.20 * u
        spks = [
            (fx + math.cos(a + k) * (8 + u * 10), fy + math.sin(a + k) * (8 + u * 9), GOLD_BRIGHT if i % 2 == 0 else SOLAR_ORANGE)
            for i, a in enumerate([0.4, 2.0, 3.6, 5.1])
        ]
        hop = -4 if 2 <= k <= 5 else 0
        recoil = 0.06 if k >= 8 else 0.0
        render_frame(
            t,
            streak_state="snatched",
            footer_log="[!] KERNEL HOOK: GOBLIN_DAEMON HIJACKING STREAK.DAT",
            footer_col=TEXT_ALERT,
            pose_name="snatch",
            gob_cx=286 + int(u * 10),
            gob_y_off=hop,
            sx=1.0 + recoil,
            sy=1.0 - recoil,
            flame_pos=(fx, fy, fsc, True),
            sparks=spks,
            ms=80,
        )
        t += 0.080

    # STEP 4 [5.00-6.20s] (15 x 80ms = 1200ms): Proud bounce holding flame beside hands/sack -> stash
    for k in range(15):
        if k == 6:
            key_indices.append(len(raw_frames))
        if k < 11:
            pu = k / 10.0
            bounce = abs(math.sin(pu * math.pi * 2.0))
            hop = int(round(-4 * bounce))
            sx = 1.0 - 0.04 * bounce if bounce > 0.35 else 1.04
            sy = 1.0 + 0.05 * bounce if bounce > 0.35 else 0.96
            fx, fy = 330, 174 + hop
            spks = [
                (fx + math.cos(a + pu * 5.0) * 14, fy + math.sin(a + pu * 5.0) * 7, WHITE_HOT if i == 0 else GOLD_BRIGHT)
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
                flame_pos=(fx, fy, 0.80, True),
                sparks=spks,
                ms=80,
            )
        else:
            su = (k - 11) / 3.0
            fx = 330 + (322 - 330) * su
            fy = 174 + (186 - 174) * su
            render_frame(
                t,
                streak_state="stolen",
                footer_log="[!] STASHING STREAK.DAT INTO BURLAP SACK...",
                footer_col=SOLAR_ORANGE,
                pose_name="snatch",
                gob_cx=296 + int(su * 10),
                sx=1.05 - 0.05 * su,
                sy=0.95 + 0.05 * su,
                flame_pos=(fx, fy, max(0.40, 0.80 - su * 0.42), False) if su < 0.82 else None,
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
            gob_cx=306 + int(smoothstep(u) * 20),
            gob_y_off=step_bob,
            angle=tilt,
            ms=70,
        )
        t += 0.070

    # STEP 6 [6.76-7.80s] (13 x 80ms = 1040ms): Bold 5-frame slash hold + hit flash + punchier OOF!
    shakes = [(-4, 2), (3, -2), (-2, 1), (1, -1)] + [(0, 0)] * 9
    for k in range(13):
        u = k / 12.0
        if k in (0, 1, 2, 6):
            key_indices.append(len(raw_frames))
        if k == 1:
            polish_idxs["slash"] = len(raw_frames)
        gcx = 326 + smoothstep(u) * 24
        stumble_y = int(round(-13 * math.sin(u * math.pi)))
        tilt = -12.0 * math.sin(u * math.pi) - 2.0
        cx = 402 + u * 50
        if u < 0.56:
            bu = u / 0.56
            cy = (FLOOR_Y - 11) - 38 * math.sin(bu * math.pi)
        else:
            bu = (u - 0.56) / 0.44
            cy = (FLOOR_Y - 10) - 14 * math.sin(bu * math.pi)
        dust = [(gcx - 38 - i * 16, FLOOR_Y - 3, min(0.95, u * 0.9 + i * 0.16)) for i in range(3)]
        oof_a = 1.0 if 0.08 <= u <= 0.64 else (min(1.0, u / 0.08) if u < 0.08 else max(0.0, (1.0 - u) / 0.36))
        render_frame(
            t,
            streak_state="stolen",
            footer_log="[!] WARNING: 1 STAT STOLEN BY GOBLIN_DAEMON (PID 1337)",
            footer_col=TEXT_ALERT,
            pose_name="trip",
            gob_cx=gcx,
            gob_y_off=stumble_y,
            angle=tilt,
            coin_pos=(cx, cy, u * 11.0),
            oof_pos=(gcx + 56, 128, oof_a),
            slash_stage=k if k < 5 else -1,
            slash_pos=(gcx - 8, FLOOR_Y - 46),
            dust_list=dust,
            shake=shakes[k],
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
            gob_cx=350,
            gob_y_off=0,
            sx=1.0 + 0.08 * settle,
            sy=1.0 - 0.09 * settle,
            coin_pos=(452, FLOOR_Y - 9, 0.25 + math.sin(u * 4.0) * 0.25),
            entry_pulse=ep,
            ms=100,
        )
        t += 0.100

    # STEP 8 [8.80-10.60s] (20 x 90ms = 1800ms): Straight-on horizontal scope lock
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
            gob_cx=350 + shiver_x,
            coin_pos=(452, FLOOR_Y - 9, 0.25),
            scope_prog=u,
            scope_center=(SCOPE_GAP_X, 165),
            ms=90,
        )
        t += 0.090

    # STEP 9 [10.60-11.40s] (10 x 80ms = 800ms): Smirk, coil + "STILL TAKING IT." callout
    for k in range(10):
        if k == 5:
            key_indices.append(len(raw_frames))
            polish_idxs["speech"] = len(raw_frames)
        if k < 6:
            cu = smoothstep(k / 5.0)
            gcx = 350 - int(cu * 10)
            sx, sy, tilt = 1.0 + 0.09 * cu, 1.0 - 0.10 * cu, 4.0 * cu
        else:
            lu = (k - 6) / 3.0
            gcx = 340 + int(lu * 28)
            sx, sy, tilt = 1.09 - 0.14 * lu, 0.90 + 0.14 * lu, 4.0 - 11.0 * lu
        fade_sp = smoothstep(min(1.0, (k + 1) / 2.0))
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
            speech_pos=(min(560, max(424, int(gcx) + 66)), 134, "STILL TAKING IT.", fade_sp),
            coin_pos=(452, FLOOR_Y - 9, 0.25) if k < 2 else None,
            ms=80,
        )
        t += 0.080

    # STEP 10 [11.40-12.94s] (22 x 70ms = 1540ms): Panicked 2-frame leg-cycle dash off-screen right
    for k in range(22):
        u = k / 21.0
        if k == 8:
            key_indices.append(len(raw_frames))
        gcx = 368 + (u ** 1.18) * 510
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
        sp_tag = None
        if k < 4:
            sp_tag = (min(560, max(424, int(gcx) + 66)), 134, "STILL TAKING IT.", max(0.0, 1.0 - k / 3.5))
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
            speech_pos=sp_tag,
            dust_list=dust,
            sparks=spks,
            ms=70,
        )
        t += 0.070

    # STEP 11 [12.94-14.14s] (20 x 60ms = 1200ms): Bigger glowing flame bounces back into STREAK slot
    def flame_arc_xy(idx):
        if idx <= 6:
            hu = idx / 6.0
            x = 774 + (650 - 774) * hu
            y = 142 + (FLOOR_Y - 13 - 142) * (hu ** 1.75)
        elif idx <= 12:
            hu = (idx - 6) / 6.0
            x = 650 + (568 - 650) * hu
            y = (FLOOR_Y - 13) - 62 * math.sin(hu * math.pi)
        else:
            hu = (idx - 12) / 7.0
            x = 568 + (STREAK_FLAME_XY[0] - 568) * smoothstep(hu)
            y = (FLOOR_Y - 13) + (STREAK_FLAME_XY[1] - (FLOOR_Y - 13)) * smoothstep(hu) - 14 * math.sin(hu * math.pi)
        return x, y

    for k in range(20):
        if k in (2, 6, 9, 12, 16):
            key_indices.append(len(raw_frames))
        if k == 6:
            polish_idxs["bounce"] = len(raw_frames)
        fx, fy = flame_arc_xy(k)
        trail = []
        for back, sz, col in (
            (1, 7, WHITE_HOT),
            (2, 6, GOLD_BRIGHT),
            (3, 5, SOLAR_ORANGE),
            (4, 4, MAGMA_CRIMSON),
            (5, 3, (148, 36, 28)),
        ):
            if k - back >= 0:
                tx, ty = flame_arc_xy(k - back)
                trail.append((tx, ty, sz, col))

        dust = []
        if 6 <= k <= 11:
            dp = min(0.95, 0.16 + (k - 6) * 0.15)
            dust.extend([
                (638, FLOOR_Y - 3, dp, 1.35),
                (662, FLOOR_Y - 3, dp, 1.35),
                (650, FLOOR_Y - 6, max(0.05, dp - 0.12), 1.45),
            ])
        if 12 <= k <= 17:
            dp = min(0.95, 0.16 + (k - 12) * 0.15)
            dust.extend([
                (556, FLOOR_Y - 3, dp, 1.35),
                (580, FLOOR_Y - 3, dp, 1.35),
                (568, FLOOR_Y - 6, max(0.05, dp - 0.12), 1.45),
            ])

        spks = []
        if k in (6, 7, 8):
            r_s = 12 + (k - 6) * 10
            for ang in (2.05, 2.45, 2.85, 3.45, 3.85, 4.25):
                spks.append((
                    650 + math.cos(ang) * r_s,
                    FLOOR_Y - 9 - abs(math.sin(ang) * r_s),
                    WHITE_HOT if (k == 6 and ang in (2.45, 3.85)) else (GOLD_BRIGHT if ang < 3.2 else SOLAR_ORANGE),
                ))
        if k in (12, 13, 14):
            r_s = 12 + (k - 12) * 9
            for ang in (2.05, 2.45, 2.85, 3.45, 3.85, 4.25):
                spks.append((
                    568 + math.cos(ang) * r_s,
                    FLOOR_Y - 9 - abs(math.sin(ang) * r_s),
                    WHITE_HOT if (k == 12 and ang in (2.45, 3.85)) else (GOLD_BRIGHT if ang < 3.2 else SOLAR_ORANGE),
                ))

        if k in (6, 12):
            fsc = 1.70
        elif k in (7, 13):
            fsc = 1.58
        elif k > 13:
            lu = (k - 13) / 6.0
            fsc = 1.52 + 0.14 * math.sin(lu * math.pi) - 0.20 * lu
        else:
            fsc = 1.52

        fglow = 1.18 if k in (6, 7, 12, 13) else 0.88
        dots = "." * ((k // 3) % 3 + 1)
        render_frame(
            t,
            streak_state="stolen",
            footer_log=f"$ CROND: RECOVERING STREAK.DAT{dots}",
            footer_col=GOLD_BRIGHT,
            flame_pos=(fx, fy, fsc, False),
            flame_glow=fglow,
            flame_trail=trail,
            dust_list=dust,
            sparks=spks,
            ms=60,
        )
        t += 0.060

    # STEP 12 [14.14-14.94s] (10 x 80ms = 800ms): Streak restored flash + glowing spark ring
    for k in range(10):
        spks = []
        if k < 5:
            rad = 14 + k * 8
            for i in range(10):
                ang = i * (2.0 * math.pi / 10.0) + k * 0.16
                spks.append((
                    STREAK_FLAME_XY[0] + math.cos(ang) * rad,
                    STREAK_FLAME_XY[1] + math.sin(ang) * rad,
                    WHITE_HOT if i % 2 == 0 else GOLD_BRIGHT,
                ))
        render_frame(
            t,
            streak_state="restored" if k < 5 else "ok",
            footer_log="[+] STREAK_DAEMON RESTORED // ALL TELEMETRY VERIFIED",
            footer_col=GREEN_OK,
            flame_glow=(1.0 - k / 5.0) * 1.15 if k < 5 else 0.0,
            sparks=spks,
            ms=80,
        )
        t += 0.080

    # STEP 13 [14.94-15.38s] (4 x 110ms = 440ms): Smooth animated loop seam
    for _ in range(4):
        render_frame(
            t,
            streak_state="ok",
            footer_log="[+] SYSTEM NOMINAL // STREAK_DAEMON ACTIVE",
            footer_col=GREEN_OK,
            ms=110,
        )
        t += 0.110

    assert sum(durations) == 15380, f"Timeline mismatch: {sum(durations)} ms != 15380 ms"

    sample_idxs = sorted(set(list(np.linspace(0, len(raw_frames) - 1, 16, dtype=int)) + key_indices))
    anchor = make_palette_anchor(W)
    strip = np.vstack([raw_frames[idx] for idx in sample_idxs] + [anchor, anchor])
    master_palette = Image.fromarray(strip, mode="RGB").quantize(colors=256, method=Image.Quantize.FASTOCTREE)

    frames = [
        Image.fromarray(arr, mode="RGB").quantize(palette=master_palette, dither=Image.Dither.NONE)
        for arr in raw_frames
    ]

    if (not TOKEN or os.environ.get("DEBUG_GOBLIN") == "1") and all(k in polish_idxs for k in ("hold", "slash", "speech", "bounce")):
        dbg_p = np.vstack([
            np.array(frames[polish_idxs["hold"]].convert("RGB")),
            np.array(frames[polish_idxs["slash"]].convert("RGB")),
            np.array(frames[polish_idxs["speech"]].convert("RGB")),
            np.array(frames[polish_idxs["bounce"]].convert("RGB")),
        ])
        Image.fromarray(dbg_p, mode="RGB").save("debug_goblin_bg.png")
        print("Saved debug_goblin_bg.png (4-row check: backdrop hold / slash / speech / bounce — do not commit).")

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
