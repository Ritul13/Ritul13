from collections import deque
import datetime
import json
import math
import os
import re
import sys
import urllib.request
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

GITHUB_USER = os.environ.get("GITHUB_USER", "Ritul13")
AIM_PATH = "sniper_aim.png"
FIRE_PATH = "sniper_fire.png"
COOLDOWN_PATH = "sniper_cooldown.png"
OUTPUT_PATH = "trigun_contrib.gif"

W, H = 800, 280
TILE = 5  # 800x280 -> exact 160x56 5x5 tactical LED grid matching header_unified.gif

# Full-Crimson Wasteland HUD Palette (matched framing to header_unified.gif)
OBSIDIAN = (10, 8, 10)
BG_TOP = (10, 8, 10)
BG_BOT = (22, 9, 12)
PANEL_BG = (11, 8, 10)
GRID_LINE = (20, 11, 14)
BORDER_DIM = (72, 26, 20)
BORDER_EMBER = (148, 48, 30)
DEEP_CRIMSON = (112, 18, 24)
MAGMA_CRIMSON = (212, 36, 34)
SOLAR_ORANGE = (255, 104, 28)
GOLD_BRIGHT = (255, 214, 106)
WHITE_HOT = (255, 248, 224)
TEXT_MUTED = (212, 182, 166)
HUD_LABEL = (176, 122, 106)

# Full-Crimson LED Heatmap Ramp: Empty -> L1 -> L2 -> L3 -> L4 -> Peak Day
HEAT_COLORS = {
    0: (24, 12, 16),     # Obsidian-burgundy empty cell
    1: (106, 18, 24),    # Deep blood crimson
    2: (188, 32, 32),    # Bright magma crimson
    3: (248, 92, 28),    # Solar crimson-orange
    4: (255, 192, 62),   # Molten gold
    5: (255, 246, 218),  # White-hot Peak Day core
}

# Crisp 5x7 micro-pixel font (identical to header_unified.gif)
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
    "[": ["01110","01000","01000","01000","01000","01000","01110"],
    "]": ["01110","00010","00010","00010","00010","00010","01110"],
    "-": ["00000","00000","00000","11111","00000","00000","00000"],
    ".": ["00000","00000","00000","00000","00000","00000","00100"],
    " ": ["00000","00000","00000","00000","00000","00000","00000"],
}


def m3(mask_2d):
    """Strict (H, W, 1) broadcast guard to guarantee zero numpy shape errors."""
    assert mask_2d.ndim == 2, f"Expected 2D mask, got shape {mask_2d.shape}"
    return mask_2d[:, :, None]


def smoothstep(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def smoothstep_arr(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def hash_f(n):
    x = math.sin(n * 127.1 + 311.7) * 43758.5453123
    return (x - math.floor(x)) * 2.0 - 1.0


def draw_pixel_text(draw, x, y, text, color, scale=1, letter_gap=2, align="left"):
    text = text.upper()
    char_w = (5 + letter_gap) * scale
    total_w = len(text) * char_w - letter_gap * scale
    if align == "center":
        x -= total_w // 2
    elif align == "right":
        x -= total_w
    for idx, ch in enumerate(text):
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        cx = x + idx * char_w
        for r_i, row in enumerate(glyph):
            for c_i, bit in enumerate(row):
                if bit == "1":
                    px, py = cx + c_i * scale, y + r_i * scale
                    draw.rectangle([px, py, px + scale - 1, py + scale - 1], fill=color)
    return total_w


def apply_shake(arr, dx, dy):
    dx, dy = int(round(dx)), int(round(dy))
    if dx == 0 and dy == 0:
        return arr
    out = np.empty_like(arr)
    out[:] = OBSIDIAN
    h, w = arr.shape[:2]
    sy0, sy1 = max(0, -dy), min(h, h - dy)
    sx0, sx1 = max(0, -dx), min(w, w - dx)
    dy0, dx0 = max(0, dy), max(0, dx)
    out[dy0 : dy0 + (sy1 - sy0), dx0 : dx0 + (sx1 - sx0)] = arr[sy0:sy1, sx0:sx1]
    return out


# =============================================================================
# LIVE GITHUB CONTRIBUTION DATA FETCHER (GraphQL -> Public Scrape -> Fallback)
# =============================================================================

def fetch_github_contributions(username, num_weeks=31):
    """
    Returns dict:
      grid: list of num_weeks columns, each 7 dicts {date, count, level}
      total_commits, peak_count, peak_date, streak_days, peak_col, peak_row
    """
    days = []
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    # 1. GitHub GraphQL API (if token present, e.g. GitHub Actions)
    if token:
        try:
            query = """
            query($login: String!) {
              user(login: $login) {
                contributionsCollection {
                  contributionCalendar {
                    totalContributions
                    weeks {
                      contributionDays { date contributionCount contributionLevel }
                    }
                  }
                }
              }
            }
            """
            req = urllib.request.Request(
                "https://api.github.com/graphql",
                data=json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "User-Agent": "Ritul13-Trigun-HUD",
                },
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            lvl_map = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
            cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            for wk in cal["weeks"]:
                for d in wk["contributionDays"]:
                    days.append({
                        "date": d["date"],
                        "count": int(d["contributionCount"]),
                        "level": lvl_map.get(d["contributionLevel"], 0),
                    })
            print(f"Fetched {len(days)} live contribution days via GitHub GraphQL for '{username}'.")
        except Exception as exc:
            print(f"GraphQL fetch skipped ({exc}); trying public GitHub calendar...")

    # 2. Public GitHub contributions calendar HTML (zero external libraries!)
    if not days:
        try:
            req = urllib.request.Request(
                f"https://github.com/users/{username}/contributions",
                headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Ritul13-HUD"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="ignore")

            tip_counts = {}
            for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>(.*?)</tool-tip>', html, re.S):
                tid, txt = m.group(1), m.group(2).strip()
                cm = re.search(r"(\d+)\s+contribution", txt)
                tip_counts[tid] = int(cm.group(1)) if cm else 0

            for m in re.finditer(r"<td\b([^>]+)>", html):
                attrs = m.group(1)
                dm = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', attrs)
                lm = re.search(r'data-level="([0-4])"', attrs)
                im = re.search(r'id="([^"]+)"', attrs)
                if dm and lm:
                    date_str = dm.group(1)
                    lvl = int(lm.group(1))
                    cnt = tip_counts.get(im.group(1), lvl * 2 if lvl > 0 else 0) if im else (lvl * 2 if lvl > 0 else 0)
                    days.append({"date": date_str, "count": cnt, "level": lvl})

            days.sort(key=lambda x: x["date"])
            if days:
                print(f"Scraped {len(days)} live contribution days from github.com/users/{username}/contributions.")
        except Exception as exc:
            print(f"Public GitHub scrape unavailable ({exc}); using offline fallback matrix.")

    # 3. Deterministic offline fallback if no network
    if len(days) < num_weeks * 7:
        today = datetime.date.today()
        total_days = num_weeks * 7
        start = today - datetime.timedelta(days=total_days - 1)
        rng_fb = np.random.default_rng(13)
        days = []
        peak_idx = total_days - 26
        for i in range(total_days):
            dt = start + datetime.timedelta(days=i)
            cnt = 0
            if i == peak_idx:
                cnt = 20
            elif peak_idx - 4 <= i <= peak_idx:
                cnt = int(rng_fb.integers(1, 5))
            elif rng_fb.random() < 0.08:
                cnt = int(rng_fb.integers(1, 4))
            lvl = 0 if cnt == 0 else (1 if cnt <= 2 else (2 if cnt <= 5 else (3 if cnt <= 11 else 4)))
            days.append({"date": dt.isoformat(), "count": cnt, "level": lvl})

    # Compute full-year stats cleanly
    total_commits = sum(d["count"] for d in days)
    peak_day_all = max(days, key=lambda d: d["count"])
    peak_count = peak_day_all["count"]

    cur_s, max_s = 0, 0
    for d in days:
        if d["count"] > 0:
            cur_s += 1
            max_s = max(max_s, cur_s)
        else:
            cur_s = 0
    # Active tail streak (allowing today to still be 0 if yesterday was active)
    tail_s = 0
    idx_tail = len(days) - 1
    if idx_tail >= 0 and days[idx_tail]["count"] == 0:
        idx_tail -= 1
    while idx_tail >= 0 and days[idx_tail]["count"] > 0:
        tail_s += 1
        idx_tail -= 1
    streak_days = tail_s if tail_s > 0 else max_s

    # Group into exact Sunday..Saturday columns
    day_map = {d["date"]: d for d in days}
    last_dt = datetime.date.fromisoformat(days[-1]["date"])
    # Align end of last week to Saturday (weekday: Mon=0..Sun=6 -> Sun=0..Sat=6 via (wd+1)%7)
    last_dow = (last_dt.weekday() + 1) % 7
    grid_end = last_dt + datetime.timedelta(days=(6 - last_dow))
    grid_start = grid_end - datetime.timedelta(days=num_weeks * 7 - 1)

    def build_window(start_dt):
        cols = []
        for c in range(num_weeks):
            col = []
            for r in range(7):
                dt = start_dt + datetime.timedelta(days=c * 7 + r)
                iso = dt.isoformat()
                col.append(day_map.get(iso, {"date": iso, "count": 0, "level": 0}))
            cols.append(col)
        return cols

    grid = build_window(grid_start)

    # Find highest peak day inside visible window (if visible window is empty, shift to include yearly peak!)
    best_c, best_r, best_cnt = num_weeks - 6, 3, -1
    for c in range(num_weeks):
        for r in range(7):
            if grid[c][r]["count"] > best_cnt:
                best_cnt = grid[c][r]["count"]
                best_c, best_r = c, r

    if best_cnt <= 0 and peak_count > 0:
        pk_dt = datetime.date.fromisoformat(peak_day_all["date"])
        pk_dow = (pk_dt.weekday() + 1) % 7
        shifted_end = pk_dt + datetime.timedelta(days=(6 - pk_dow) + 21)
        grid = build_window(shifted_end - datetime.timedelta(days=num_weeks * 7 - 1))
        best_cnt = -1
        for c in range(num_weeks):
            for r in range(7):
                if grid[c][r]["count"] > best_cnt:
                    best_cnt = grid[c][r]["count"]
                    best_c, best_r = c, r

    peak_cell = grid[best_c][best_r]
    print(
        f"Stats ({username}): COMMITS={total_commits}, PEAK={peak_count} "
        f"(target cell W{best_c+1}:D{best_r+1} on {peak_cell['date']} with {peak_cell['count']}), STREAK={streak_days}D."
    )
    return {
        "grid": grid,
        "num_weeks": num_weeks,
        "total_commits": total_commits,
        "peak_count": peak_count,
        "peak_date": peak_cell["date"],
        "peak_cell_count": peak_cell["count"],
        "streak_days": streak_days,
        "peak_col": best_c,
        "peak_row": best_r,
    }


# =============================================================================
# SMART 3-POSE SNIPER LOADER (White/Dark/Transparent BG + Beam Trim + Alignment)
# =============================================================================

def remove_sprite_background(arr_rgba):
    """
    Cleanly removes solid white, solid dark, or already-transparent backgrounds,
    clears enclosed white pockets (legs/trigger) WITHOUT touching warm muzzle flash,
    wipes corner watermarks, and de-fringes edge pixels for pure obsidian compositing.
    """
    arr = arr_rgba.copy()
    h, w = arr.shape[:2]
    corners_a = [arr[3, 3, 3], arr[3, -4, 3], arr[-4, 3, 3], arr[-4, -4, 3]]

    # Case A: Already transparent PNG
    if np.median(corners_a) < 40:
        is_bg = arr[:, :, 3] < 24
        return arr, is_bg, False

    corners_rgb = np.array([arr[3, 3, :3], arr[3, -4, :3], arr[-4, 3, :3]], dtype=float)
    bg_rgb = np.median(corners_rgb, axis=0)
    bg_lum = float(bg_rgb.mean())
    is_light_bg = bg_lum > 180.0

    rgb = arr[:, :, :3].astype(float)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    lum = rgb.mean(axis=2)

    if is_light_bg:
        bg_cand = (rgb.min(axis=2) > 224.0) & (sat < 26.0)
    else:
        dist = np.abs(rgb - bg_rgb).max(axis=2)
        bg_cand = (dist < 24.0) & (sat < 22.0) & (rgb.max(axis=2) < 52.0)

    # Border flood-fill
    is_bg = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if bg_cand[y, x] and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if bg_cand[y, x] and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not is_bg[ny, nx] and bg_cand[ny, nx]:
                is_bg[ny, nx] = True
                q.append((ny, nx))

    # Wipe isolated bottom-right watermark star if disconnected from main sprite
    y_wm, x_wm = int(h * 0.84), int(w * 0.84)
    wm_cand = (~is_bg) & (sat < 24.0)
    wm_cand[:y_wm, :] = False
    wm_cand[:, :x_wm] = False
    if wm_cand.any():
        is_bg[wm_cand] = True

    # For white backgrounds: also remove enclosed pure-white gaps (between boots/arms/trigger)
    # ONLY if their boundary neighbors are dark outlines, NOT warm orange/yellow muzzle flash!
    if is_light_bg:
        pure_white = (~is_bg) & (rgb.min(axis=2) > 243.0) & (sat < 8.0)
        visited = np.zeros((h, w), dtype=bool)
        ys_w, xs_w = np.where(pure_white)
        for y0, x0 in zip(ys_w, xs_w):
            if visited[y0, x0]:
                continue
            comp = []
            border_r, border_lum = [], []
            dq = deque([(int(y0), int(x0))])
            visited[y0, x0] = True
            while dq:
                cy, cx = dq.popleft()
                comp.append((cy, cx))
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < h and 0 <= nx < w:
                        if pure_white[ny, nx] and not visited[ny, nx]:
                            visited[ny, nx] = True
                            dq.append((ny, nx))
                        elif not pure_white[ny, nx] and not is_bg[ny, nx]:
                            border_r.append(rgb[ny, nx, 0])
                            border_lum.append(lum[ny, nx])
            # Enclosed white cavity surrounded by dark coat/armor outlines -> transparent!
            if border_lum and (np.mean(border_lum) < 150.0) and (np.mean(border_r) < 175.0):
                for py, px in comp:
                    is_bg[py, px] = True

    alpha = np.where(is_bg, 0, 255).astype(np.uint8)

    # Anti-white-halo de-fringe: darken 1-2px bright desaturated border ring touching white BG!
    if is_light_bg:
        bg_dil = np.array(
            Image.fromarray(np.where(is_bg, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.MaxFilter(5)),
            dtype=np.uint8,
        ) > 0
        fringe = (~is_bg) & bg_dil & (lum > 165.0) & (sat < 38.0)
        # Keep bright warm fire/muzzle intact; only strip pale neutral white fringe
        arr[:, :, :3][fringe] = (arr[:, :, :3][fringe].astype(float) * 0.22).astype(np.uint8)
        alpha[fringe & (lum > 205.0)] = 0

    a_soft = np.array(
        Image.fromarray(alpha, mode="L").filter(ImageFilter.GaussianBlur(radius=0.6)),
        dtype=np.uint8,
    )
    arr[:, :, 3] = np.where(alpha == 0, np.minimum(a_soft, 32), np.maximum(a_soft, 238))
    return arr, is_bg, is_light_bg


def trim_fire_beam_tail(arr_rgba):
    """
    If sniper_fire.png includes a thin baked horizontal beam stretching to the far-right edge,
    cleanly fade/trim only that thin ribbon after the muzzle flash so Python aims dynamically at Peak Day!
    """
    out = arr_rgba.copy()
    h, w = out.shape[:2]
    opaque = out[:, :, 3] > 35
    if not opaque.any():
        return out

    col_counts = opaque.sum(axis=0)
    # Check if the rightmost 4% of columns have a thin horizontal ribbon (< 8% of image height)
    right_strip = col_counts[int(w * 0.94) :]
    if right_strip.max() > 0 and np.median(right_strip[right_strip > 0]) < h * 0.08:
        # Walk left from right edge while column height stays thin (beam tail, before wide muzzle flash burst)
        cut_x = w - 1
        while cut_x > int(w * 0.65) and col_counts[cut_x] < h * 0.11:
            cut_x -= 1
        if cut_x < w - 20:
            fade_w = 24
            x_start = max(int(w * 0.68), cut_x)
            x_end = min(w, x_start + fade_w)
            ramp = np.linspace(1.0, 0.0, max(1, x_end - x_start))[None, :]
            out[:, x_start:x_end, 3] = (out[:, x_start:x_end, 3].astype(float) * ramp).astype(np.uint8)
            out[:, x_end:, 3] = 0
            print(f"Trimmed baked horizontal beam tail in '{FIRE_PATH}' cleanly at x={x_start}px.")
    return out


def load_and_align_sniper_poses():
    """
    Loads sniper_aim.png, sniper_fire.png, and sniper_cooldown.png, normalizes their body height
    (ignoring floating smoke/shells/muzzle flash), bolts their kneeling base to identical screen
    coordinates, and auto-detects the rifle muzzle tip & glowing red nodes for live animation!
    """
    paths = {"aim": AIM_PATH, "fire": FIRE_PATH, "cooldown": COOLDOWN_PATH}
    for key, p in paths.items():
        if not os.path.exists(p):
            sys.exit(
                f"Error: '{p}' not found in {os.getcwd()}.\n"
                f"Expected all 3 poses in ~/Ritul13: {AIM_PATH}, {FIRE_PATH}, {COOLDOWN_PATH}"
            )

    processed = {}
    for key, p in paths.items():
        raw = np.array(Image.open(p).convert("RGBA"), dtype=np.uint8)
        clean, _, _ = remove_sprite_background(raw)
        if key == "fire":
            clean = trim_fire_beam_tail(clean)

        # Measure solid kneeling body metrics (ignore thin wisps of smoke or far-right muzzle flash)
        a_mask = clean[:, :, 3] > 90
        rgb = clean[:, :, :3].astype(float)
        # Smoke / light muzzle sparks are bright/low-density; solid character pixels have strong row width
        row_w = a_mask.sum(axis=1)
        max_rw = max(1, int(row_w.max()))
        solid_rows = np.where(row_w >= max(10, int(max_rw * 0.14)))[0]
        if len(solid_rows) < 20:
            ys_all = np.where(a_mask)[0]
            y_top, y_bot = int(ys_all.min()), int(ys_all.max())
        else:
            y_top, y_bot = int(solid_rows.min()), int(solid_rows.max())
        body_h = max(40, y_bot - y_top + 1)

        # Horizontal kneeling anchor: median X of lower 42% of solid body (knees + boots don't shift!)
        y_low_start = y_top + int(body_h * 0.56)
        low_mask = a_mask[y_low_start : y_bot + 1, :]
        _, low_xs = np.where(low_mask)
        base_cx = float(np.median(low_xs)) if len(low_xs) > 20 else clean.shape[1] * 0.42

        # Crop tightly to all non-zero alpha (keep smoke/muzzle flash intact for rendering!)
        ys_a, xs_a = np.where(clean[:, :, 3] > 10)
        cy0, cy1 = max(0, int(ys_a.min()) - 2), min(clean.shape[0], int(ys_a.max()) + 3)
        cx0, cx1 = max(0, int(xs_a.min()) - 2), min(clean.shape[1], int(xs_a.max()) + 3)
        crop = clean[cy0:cy1, cx0:cx1]

        processed[key] = {
            "crop": crop,
            "body_h": body_h,
            "y_bot_rel": (y_bot - cy0),
            "base_cx_rel": (base_cx - cx0),
        }

    # Choose uniform scale so sniper body fits cleanly at ~204px height AND aim muzzle sits cleanly left of heatmap (x<=304)
    target_body_h = 204.0
    floor_y = H - 18  # y = 262
    anchor_x = 126.0  # kneeling base center X

    # Pre-check aim pose right extent so rifle barrel tip doesn't collide with matrix box at x=312
    aim_info = processed["aim"]
    aim_scale = target_body_h / aim_info["body_h"]
    aim_crop = aim_info["crop"]
    aim_right_stage = anchor_x + (aim_crop.shape[1] - aim_info["base_cx_rel"]) * aim_scale
    if aim_right_stage > 304.0:
        # Gently pull left first, then scale slightly if needed
        shift_left = min(20.0, aim_right_stage - 300.0)
        anchor_x -= shift_left
        aim_right_stage -= shift_left
        if aim_right_stage > 306.0:
            shrink = (304.0 - anchor_x) / max(1.0, (aim_crop.shape[1] - aim_info["base_cx_rel"]) * aim_scale)
            target_body_h *= shrink

    aligned = {}
    for key, info in processed.items():
        scale = target_body_h / info["body_h"]
        crop_pil = Image.fromarray(info["crop"], mode="RGBA")
        nw = max(1, int(round(crop_pil.width * scale)))
        nh = max(1, int(round(crop_pil.height * scale)))
        res = crop_pil.resize((nw, nh), Image.Resampling.LANCZOS)

        # Crisp micro-pixel sharpening on RGB channels only (preserves 5x5 grid & armor detail!)
        r_c, g_c, b_c, a_c = res.split()
        rgb_sharp = Image.merge("RGB", (r_c, g_c, b_c)).filter(
            ImageFilter.UnsharpMask(radius=0.75, percent=52, threshold=2)
        )
        sr, sg, sb = rgb_sharp.split()
        res = Image.merge("RGBA", (sr, sg, sb, a_c))

        px = int(round(anchor_x - info["base_cx_rel"] * scale))
        py = int(round(floor_y - info["y_bot_rel"] * scale))
        # Clamp left edge inside inner HUD border
        if key == "aim" and px < 16:
            px = 16

        arr_res = np.array(res, dtype=np.uint8)
        # Isolate glowing crimson/orange weapon/visor nodes for living pulsing light!
        rr = arr_res[:, :, 0].astype(float)
        gg = arr_res[:, :, 1].astype(float)
        bb = arr_res[:, :, 2].astype(float)
        aa = arr_res[:, :, 3]
        glow_raw = (aa > 120) & (rr > 185) & ((rr - bb) > 85) & (gg < 185)
        glow_mask = np.array(
            Image.fromarray(np.where(glow_raw, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=1.2)),
            dtype=float,
        ) / 255.0

        aligned[key] = {
            "pil": res,
            "rgba_f": arr_res.astype(float),
            "glow_mask": glow_mask,
            "px": px,
            "py": py,
        }

    # Auto-detect exact rifle muzzle tip from sniper_aim.png (rightmost solid barrel pixels!)
    aim_arr = np.array(aligned["aim"]["pil"], dtype=np.uint8)
    ah, aw = aim_arr.shape[:2]
    barrel_band = (aim_arr[:, :, 3] > 100)
    # Search rightmost 8% of aim sprite
    ys_m, xs_m = np.where(barrel_band[:, max(0, aw - 12) :])
    if len(xs_m) > 0:
        mx_local = max(0, aw - 12) + float(np.percentile(xs_m, 95))
        my_local = float(np.median(ys_m))
    else:
        mx_local, my_local = aw - 2.0, ah * 0.34

    muzzle_stage = (
        aligned["aim"]["px"] + mx_local,
        aligned["aim"]["py"] + my_local,
    )
    print(
        f"Aligned 3 sniper poses (body_h={target_body_h:.0f}px): "
        f"aim={aligned['aim']['pil'].size}@({aligned['aim']['px']},{aligned['aim']['py']}), "
        f"fire={aligned['fire']['pil'].size}@({aligned['fire']['px']},{aligned['fire']['py']}), "
        f"cooldown={aligned['cooldown']['pil'].size}@({aligned['cooldown']['px']},{aligned['cooldown']['py']}) | "
        f"muzzle=({muzzle_stage[0]:.1f},{muzzle_stage[1]:.1f})"
    )
    return aligned, muzzle_stage


def render_sniper_sprite(pose_info, glow_boost=0.0):
    if glow_boost <= 0.01:
        return pose_info["pil"]
    arr = pose_info["rgba_f"].copy()
    gm = m3(pose_info["glow_mask"] * glow_boost)
    arr[:, :, :3] = np.clip(
        arr[:, :, :3] + gm * np.array([210.0, 96.0, 32.0])[None, None, :],
        0, 255,
    )
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


# =============================================================================
# HUD BASE FRAME, CRIMSON BEAM, TARGET RETICLE & IMPACT SHOCKWAVE
# =============================================================================

def build_base_hud():
    """Unified chamfered Magma Wasteland HUD matching header_unified.gif framing."""
    y_grad = np.linspace(0.0, 1.0, H)[:, None, None]
    top = np.array(BG_TOP, dtype=float)
    bot = np.array(BG_BOT, dtype=float)
    bg_arr = np.broadcast_to((top * (1.0 - y_grad) + bot * y_grad).astype(np.uint8), (H, W, 3)).copy()

    img = Image.fromarray(bg_arr, mode="RGB")
    draw = ImageDraw.Draw(img)

    for gx in range(0, W, 20):
        draw.line([(gx, 0), (gx, H)], fill=GRID_LINE)
    for gy in range(0, H, 20):
        draw.line([(0, gy), (W, gy)], fill=GRID_LINE)

    # Outer double chamfered HUD border (identical dimensions to header_unified.gif!)
    draw.rounded_rectangle([6, 6, W - 7, H - 7], radius=8, outline=BORDER_DIM, width=2)
    draw.rounded_rectangle([12, 12, W - 13, H - 13], radius=6, fill=PANEL_BG, outline=BORDER_EMBER, width=2)

    for gx in range(20, W - 16, 20):
        draw.line([(gx, 16), (gx, H - 16)], fill=(17, 10, 12))
    for gy in range(20, H - 16, 20):
        draw.line([(16, gy), (W - 16, gy)], fill=(17, 10, 12))

    # Corner tactical brackets
    for cx, cy, dx, dy in [(20, 20, 12, 12), (W - 21, 20, -12, 12), (20, H - 21, 12, -12), (W - 21, H - 21, -12, -12)]:
        draw.line([(cx, cy), (cx + dx, cy)], fill=SOLAR_ORANGE, width=2)
        draw.line([(cx, cy), (cx, cy + dy)], fill=SOLAR_ORANGE, width=2)

    # Top-left modern HUD subtitle rail (NO duplicate banner title!)
    draw.rectangle([26, 7, 256, 17], fill=(16, 9, 11), outline=BORDER_DIM, width=1)
    draw_pixel_text(draw, 42, 9, "CONTRIBUTION HUD // SECTOR-13", HUD_LABEL, scale=1, letter_gap=2, align="left")

    # Bottom-left 4-swatch crimson ramp notches
    for i, col in enumerate((DEEP_CRIMSON, MAGMA_CRIMSON, SOLAR_ORANGE, GOLD_BRIGHT)):
        draw.rectangle([32 + i * 9, H - 15, 37 + i * 9, H - 11], fill=col)

    return np.array(img, dtype=np.uint8)


def draw_laser_additive(frame_rgb, p0, p1, intensity=1.0, locked=False, t_global=0.0):
    if intensity <= 0.02:
        return frame_rgb
    m_outer = Image.new("L", (W, H), 0)
    m_core = Image.new("L", (W, H), 0)
    do = ImageDraw.Draw(m_outer)
    dc = ImageDraw.Draw(m_core)

    x0, y0 = p0
    x1, y1 = p1
    do.line([(x0, y0), (x1, y1)], fill=int(215 * intensity), width=3)
    dc.line([(x0, y0), (x1, y1)], fill=int(248 * intensity), width=1)

    # Subtle traveling pulse bead along the targeting laser
    u_bead = (t_global * 2.4) % 1.0
    bx = x0 + (x1 - x0) * u_bead
    by = y0 + (y1 - y0) * u_bead
    do.ellipse([bx - 3, by - 3, bx + 3, by + 3], fill=int(240 * intensity))
    dc.rectangle([int(bx) - 1, int(by) - 1, int(bx) + 1, int(by) + 1], fill=255)

    of = m3(np.array(m_outer.filter(ImageFilter.GaussianBlur(radius=1.4)), dtype=float) / 255.0)
    cf = m3(np.array(m_core, dtype=float) / 255.0)
    arr = frame_rgb.astype(float)
    outer_col = np.array([255.0, 128.0, 32.0]) if locked else np.array([235.0, 38.0, 34.0])
    core_col = np.array([255.0, 242.0, 198.0]) if locked else np.array([255.0, 180.0, 120.0])
    arr += of * outer_col[None, None, :] * 0.90
    arr += cf * core_col[None, None, :] * 0.95
    return np.clip(arr, 0, 255).astype(np.uint8)


def draw_target_reticle_additive(frame_rgb, cx, cy, prog, locked=False, t_global=0.0):
    if prog <= 0.0:
        return frame_rgb
    m_main = Image.new("L", (W, H), 0)
    m_core = Image.new("L", (W, H), 0)
    dm = ImageDraw.Draw(m_main)
    dc = ImageDraw.Draw(m_core)

    rad = int(34 - 20 * smoothstep(min(1.0, prog)))
    if locked:
        rad = 13 + int(round(math.sin(t_global * 24.0) * 1.0))
    arm = 7
    fade = smoothstep(min(1.0, prog * 2.5))

    val_m = int(235 * fade)
    val_c = int(252 * fade)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x0, y0 = cx + sx * rad, cy + sy * rad
            dm.line([(x0, y0), (x0 - sx * arm, y0)], fill=val_m, width=2)
            dm.line([(x0, y0), (x0, y0 - sy * arm)], fill=val_m, width=2)
            dc.rectangle([x0 - 1, y0 - 1, x0 + 1, y0 + 1], fill=val_c)

    # Outer tactical ticks
    dm.line([(cx - rad - 7, cy), (cx - rad + 2, cy)], fill=val_m, width=1)
    dm.line([(cx + rad - 2, cy), (cx + rad + 7, cy)], fill=val_m, width=1)
    dm.line([(cx, cy - rad - 7), (cx, cy - rad + 2)], fill=val_m, width=1)
    dm.line([(cx, cy + rad - 2), (cx, cy + rad + 7)], fill=val_m, width=1)

    if locked:
        dc.rectangle([cx - 6, cy - 6, cx + 6, cy + 6], outline=val_c, width=1)

    mf = m3(np.array(m_main.filter(ImageFilter.GaussianBlur(radius=0.85)), dtype=float) / 255.0)
    cf = m3(np.array(m_core, dtype=float) / 255.0)
    col_m = np.array([255.0, 174.0, 48.0]) if locked else np.array([235.0, 46.0, 38.0])
    arr = frame_rgb.astype(float)
    arr += mf * col_m[None, None, :] * 0.95
    arr += cf * np.array([255.0, 248.0, 224.0])[None, None, :] * 0.98
    return np.clip(arr, 0, 255).astype(np.uint8)


def draw_sniper_beam_additive(frame_rgb, p0, p1, prog):
    """High-energy tapered full-crimson -> molten gold -> white-hot railgun shot with pixel shards."""
    if not (0.0 <= prog <= 1.0):
        return frame_rgb
    fade = 1.0 if prog < 0.30 else max(0.0, (1.0 - (prog - 0.30) / 0.70) ** 1.25)
    if fade <= 0.03:
        return frame_rgb

    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    blen = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / blen, dx / blen

    # Beam zips instantaneously to target in first 2 frames then dissipates with shards
    head = min(1.0, smoothstep(min(1.0, prog / 0.18)))
    ex = x0 + dx * head
    ey = y0 + dy * head

    m_crim = Image.new("L", (W, H), 0)
    m_gold = Image.new("L", (W, H), 0)
    m_hot = Image.new("L", (W, H), 0)
    dcr = ImageDraw.Draw(m_crim)
    dgd = ImageDraw.Draw(m_gold)
    dht = ImageDraw.Draw(m_hot)

    w_cr = max(3, int(round(13 * fade)))
    w_gd = max(2, int(round(6 * fade)))
    w_ht = max(1, int(round(3 * fade)))
    dcr.line([(x0, y0), (ex, ey)], fill=int(240 * fade), width=w_cr)
    dgd.line([(x0, y0), (ex, ey)], fill=int(250 * fade), width=w_gd)
    dht.line([(x0, y0), (ex, ey)], fill=int(255 * fade), width=w_ht)

    # Muzzle flash starburst
    mf_r = int(18 * fade)
    if mf_r > 2:
        dcr.ellipse([x0 - mf_r, y0 - mf_r, x0 + mf_r, y0 + mf_r], fill=int(235 * fade))
        dgd.ellipse([x0 - mf_r // 2, y0 - mf_r // 2, x0 + mf_r // 2, y0 + mf_r // 2], fill=int(250 * fade))
        dht.ellipse([x0 - max(2, mf_r // 4), y0 - max(2, mf_r // 4), x0 + max(2, mf_r // 4), y0 + max(2, mf_r // 4)], fill=255)

    # Impact flash & flying square crimson/gold pixel shards at Peak Day cell
    if head > 0.92:
        imp_r = int(22 * fade)
        dcr.ellipse([x1 - imp_r, y1 - imp_r, x1 + imp_r, y1 + imp_r], fill=int(240 * fade))
        dht.ellipse([x1 - max(2, imp_r // 3), y1 - max(2, imp_r // 3), x1 + max(2, imp_r // 3), y1 + max(2, imp_r // 3)], fill=255)
        for k in range(18):
            ang = k * (2.0 * math.pi / 18.0) + 0.35 * (k % 3)
            dist = (8.0 + (k % 5) * 6.0) + prog * (42.0 + (k % 4) * 18.0)
            sx = int((x1 + math.cos(ang) * dist) // 3) * 3
            sy = int((y1 + math.sin(ang) * dist) // 3) * 3
            if 16 < sx < W - 16 and 16 < sy < H - 16:
                if k % 2 == 0:
                    dgd.rectangle([sx, sy, sx + 2, sy + 2], fill=int(245 * fade))
                else:
                    dcr.rectangle([sx, sy, sx + 3, sy + 3], fill=int(235 * fade))
                if k % 3 == 0:
                    dht.rectangle([sx, sy, sx + 1, sy + 1], fill=int(240 * fade))

    # Detached square pixel sparks peeling off beam wake
    for s in range(14):
        u_s = (s + 0.5) / 14.0
        if u_s <= head:
            side = 1.0 if s % 2 == 0 else -1.0
            off = side * (4.0 + (s % 4) * 4.0 + prog * 14.0)
            sx = int((x0 + dx * u_s + nx * off) // 3) * 3
            sy = int((y0 + dy * u_s + ny * off - prog * 6.0) // 3) * 3
            if 16 < sx < W - 16 and 16 < sy < H - 16:
                dgd.rectangle([sx, sy, sx + 2, sy + 2], fill=int(235 * fade))

    cr_f = m3(np.array(m_crim.filter(ImageFilter.GaussianBlur(radius=3.2)), dtype=float) / 255.0)
    gd_f = m3(np.array(m_gold.filter(ImageFilter.GaussianBlur(radius=1.0)), dtype=float) / 255.0)
    ht_f = m3(np.array(m_hot, dtype=float) / 255.0)

    arr = frame_rgb.astype(float)
    arr += cr_f * np.array([235.0, 42.0, 26.0])[None, None, :] * 0.92
    arr += gd_f * np.array([255.0, 178.0, 46.0])[None, None, :] * 0.96
    arr += ht_f * np.array([255.0, 248.0, 224.0])[None, None, :] * 1.08
    return np.clip(arr, 0, 255).astype(np.uint8)


def draw_shockwave_ring_additive(frame_rgb, cx, cy, prog):
    if not (0.0 <= prog <= 1.0):
        return frame_rgb
    fade = (1.0 - smoothstep(prog)) ** 1.1
    if fade <= 0.03:
        return frame_rgb
    rad = int(10 + smoothstep(prog) * 235)
    m_ring = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m_ring).ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=int(240 * fade), width=3)
    rf = m3(np.array(m_ring.filter(ImageFilter.GaussianBlur(radius=1.5)), dtype=float) / 255.0)
    arr = frame_rgb.astype(float) + rf * np.array([255.0, 132.0, 42.0])[None, None, :] * 0.85
    return np.clip(arr, 0, 255).astype(np.uint8)


def draw_barrel_smoke(draw, mx, my, t_global, intensity=1.0):
    """Crisp pixel-stepped rising heat smoke wisps venting off the rifle barrel during COOLDOWN & ACTIVE."""
    if intensity <= 0.05:
        return
    for i in range(9):
        u = (t_global * 0.85 + i * 0.115) % 1.0
        sy = my - 4.0 - u * 54.0
        sx = mx - 6.0 + math.sin(u * 5.5 + i * 1.7 + t_global * 2.2) * (5.0 + u * 8.0) + u * 10.0
        fade = math.sin(u * math.pi) * intensity
        if fade > 0.12 and 20 < sy < H - 20 and 20 < sx < W - 20:
            sz = 3 if u < 0.45 else 4
            col = lerp_color(PANEL_BG, (132, 86, 78) if i % 3 else (196, 98, 56), fade * 0.72)
            px, py = int(sx // 2) * 2, int(sy // 2) * 2
            draw.rectangle([px, py, px + sz - 1, py + sz - 1], fill=col)


def make_palette_anchor(width):
    ramps = [
        [(10, 8, 10), (24, 12, 16), (62, 14, 18), (112, 18, 24), (178, 28, 30), (226, 44, 34), (255, 102, 28), (255, 188, 58), (255, 228, 128), (255, 248, 224)],
        [(34, 36, 42), (62, 66, 76), (98, 104, 118), (142, 150, 166), (188, 196, 212)],
        [(92, 62, 34), (154, 106, 48), (208, 158, 72), (246, 206, 112), (255, 234, 168)],
    ]
    strip = np.zeros((30, width, 3), dtype=np.uint8)
    for r_i, ramp in enumerate(ramps):
        n = len(ramp) - 1
        y0, y1 = r_i * 10, (r_i + 1) * 10
        for x in range(width):
            t = (x / max(1, width - 1)) * n
            i = min(n - 1, int(t))
            strip[y0:y1, x] = lerp_color(ramp[i], ramp[i + 1], t - i)
    return strip


def main():
    contrib = fetch_github_contributions(GITHUB_USER, num_weeks=31)
    poses, muzzle_aim = load_and_align_sniper_poses()
    base_hud = build_base_hud()

    grid = contrib["grid"]
    num_weeks = contrib["num_weeks"]
    peak_c, peak_r = contrib["peak_col"], contrib["peak_row"]

    # Contribution matrix geometry (31 weeks x 7 days of crisp 12x12 rounded glowing LED tiles)
    box_x0, box_y0, box_x1, box_y1 = 312, 34, 780, 218
    gx0, gy0 = 336, 72
    cell_sz, cell_gap = 12, 2
    cell_step = cell_sz + cell_gap

    def cell_center(c, r):
        return (
            gx0 + c * cell_step + cell_sz // 2,
            gy0 + r * cell_step + cell_sz // 2,
        )

    peak_x, peak_y = cell_center(peak_c, peak_r)

    # Precompute month labels along top of visible 31-week grid
    month_names = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    month_ticks = []
    last_m = None
    last_x = -999
    for c in range(num_weeks):
        dt = datetime.date.fromisoformat(grid[c][0]["date"])
        if dt.month != last_m:
            mx_pos = gx0 + c * cell_step
            if mx_pos - last_x >= 34 and mx_pos <= box_x1 - 26:
                month_ticks.append((mx_pos, month_names[dt.month - 1]))
                last_x = mx_pos
            last_m = dt.month

    # Precompute 5x5 tactical tile scatter fields for DEPLOYING & STANDBY dissolve
    yy, xx = np.mgrid[0:H, 0:W]
    tx_grid = (xx // TILE) * TILE + TILE // 2
    ty_grid = (yy // TILE) * TILE + TILE // 2
    rng = np.random.default_rng(1337)
    tile_noise_s = rng.random((H // TILE, W // TILE))
    tile_noise = np.repeat(np.repeat(tile_noise_s, TILE, axis=0), TILE, axis=1)

    # Deploy wave sweeps diagonally left-to-right across sniper sprite
    sniper_deploy_field = (tx_grid / 315.0) * 0.52 + ((H - ty_grid) / H) * 0.16 + tile_noise * 0.32
    dissolve_field = (tx_grid / W) * 0.44 + ((H - ty_grid) / H) * 0.24 + tile_noise * 0.32

    # Two-layer rising wasteland ashes:
    #   Layer 1 (background): 38 subtle charcoal-crimson ash flecks drifting diagonally upward across HUD
    #   Layer 2 (foreground embers): 22 brighter crimson/solar/gold square embers rising off active nodes & barrel
    bg_ashes = [
        (
            float(rng.uniform(18, W - 18)),
            float(rng.uniform(22, H - 18)),
            float(rng.uniform(10.0, 24.0)),
            float(rng.uniform(4.0, 12.0)),
            float(rng.uniform(0.0, 6.28)),
            int(rng.integers(2, 4)),
            i % 3 == 0,
        )
        for i in range(38)
    ]
    hot_embers = [
        (
            float(rng.uniform(gx0 - 40, box_x1 - 12)),
            float(rng.uniform(gy0, box_y1 - 8)),
            float(rng.uniform(20.0, 44.0)),
            float(rng.uniform(0.0, 6.28)),
            int(rng.integers(2, 4)),
            i % 4 == 0,
        )
        for i in range(22)
    ]

    # Precompute active cell list for sweeping laser targets during AIMING
    active_cells = [
        (c, r) for c in range(num_weeks) for r in range(7) if grid[c][r]["count"] > 0
    ]
    if not active_cells:
        active_cells = [(peak_c, peak_r)]

    def compose_frame(
        status_label="BOOTING",
        scan_prog=0.0,          # 0..1 diagonal sweep revealing matrix cells & subpanel
        ignite_rad=-1.0,        # >=0 radial shockwave distance from Peak Day igniting heatmap
        heatmap_lit=0.0,        # 0..1 global heat intensity multiplier
        pose_key=None,          # "aim" | "fire" | "cooldown" | None
        pose_deploy=1.0,        # 0..1 5x5 pixel-scatter materialization of sniper
        pose_dx=0.0,
        pose_dy=0.0,
        glow_boost=0.0,
        laser_target=None,      # (x, y)
        laser_locked=False,
        reticle_prog=0.0,
        beam_prog=-1.0,
        shock_prog=-1.0,
        smoke_lvl=0.0,
        stats_prog=0.0,         # 0..1 count-up reveal of COMMITS / PEAK / STREAK
        shimmer_u=-1.0,         # 0..1.3 diagonal shimmer wave over lit crimson tiles
        coord_text=None,
        t_global=0.0,
        show_hot_embers=False,
    ):
        pil = Image.fromarray(base_hud.copy(), mode="RGB")
        draw = ImageDraw.Draw(pil)

        # 1. Background Layer 1: Subtle rising wasteland ash flecks behind matrix & sniper
        for ax0, ay0, v_up, v_dx, ph, sz, is_crim in bg_ashes:
            ay = 20 + ((ay0 - t_global * v_up) % (H - 40))
            ax = 18 + ((ax0 + t_global * v_dx + math.sin(t_global * 1.4 + ph) * 6.0) % (W - 36))
            flick = 0.55 + 0.45 * math.sin(t_global * 3.2 + ph)
            col = lerp_color(PANEL_BG, (148, 36, 30) if is_crim else (76, 46, 48), flick * 0.65)
            draw.rectangle([int(ax), int(ay), int(ax) + sz - 1, int(ay) + sz - 1], fill=col)

        # 2. Top-right live status rail pill + top-left blinking status pip
        top_pip = GOLD_BRIGHT if (laser_locked or status_label == "FIRING") else (
            SOLAR_ORANGE if math.sin(t_global * 5.6) > 0.0 else MAGMA_CRIMSON
        )
        draw.rectangle([32, 10, 36, 14], fill=top_pip)

        draw.rectangle([602, 7, 774, 17], fill=(16, 9, 11), outline=BORDER_EMBER if status_label in ("LOCKED", "FIRING") else BORDER_DIM, width=1)
        st_col = WHITE_HOT if status_label == "FIRING" else (
            GOLD_BRIGHT if status_label in ("LOCKED", "ACTIVE") else (SOLAR_ORANGE if status_label in ("AIMING", "COOLDOWN") else TEXT_MUTED)
        )
        draw_pixel_text(draw, 766, 9, f"SYS: [{status_label}]", st_col, scale=1, letter_gap=2, align="right")

        # 3. Contribution Matrix Sub-Panel
        panel_a = smoothstep(min(1.0, scan_prog * 2.2))
        if panel_a > 0.05:
            p_bg = lerp_color(PANEL_BG, (14, 8, 11), panel_a)
            p_bd = lerp_color(PANEL_BG, BORDER_DIM, panel_a)
            draw.rounded_rectangle([box_x0, box_y0, box_x1, box_y1], radius=4, fill=p_bg, outline=p_bd, width=1)
            # Sub-panel header line
            draw.line([(box_x0 + 8, box_y0 + 18), (box_x1 - 8, box_y0 + 18)], fill=lerp_color(PANEL_BG, (44, 18, 20), panel_a))
            draw_pixel_text(
                draw, box_x0 + 10, box_y0 + 6,
                f"MATRIX // {num_weeks}W LIVE GRID",
                lerp_color(PANEL_BG, HUD_LABEL, panel_a), scale=1, letter_gap=2, align="left",
            )
            if laser_locked or heatmap_lit > 0.1:
                hdr_r = f"TARGET: {contrib['peak_date']}"
                hdr_c = GOLD_BRIGHT if laser_locked else SOLAR_ORANGE
            else:
                hdr_r = "SCANNING SECTOR..."
                hdr_c = lerp_color(PANEL_BG, (132, 74, 68), panel_a)
            draw_pixel_text(draw, box_x1 - 10, box_y0 + 6, hdr_r, hdr_c, scale=1, letter_gap=2, align="right")

            # Month & weekday ticks
            lbl_col = lerp_color(PANEL_BG, (124, 82, 78), panel_a)
            for mx_pos, m_str in month_ticks:
                draw_pixel_text(draw, mx_pos, 59, m_str, lbl_col, scale=1, letter_gap=1, align="left")
            for row_i, wd in ((1, "M"), (3, "W"), (5, "F")):
                draw_pixel_text(draw, 322, gy0 + row_i * cell_step + 2, wd, lbl_col, scale=1, letter_gap=1, align="left")

        # 4. Full-Crimson Rounded LED Heatmap Tiles + Bloom Mask
        bloom_m = Image.new("L", (W, H), 0)
        bloom_d = ImageDraw.Draw(bloom_m)

        # Ambient subtle radar scan column ticking across unlit grid during ACTIVE/AIMING
        radar_col = (t_global * 4.5) % (num_weeks + 6)

        for c in range(num_weeks):
            for r in range(7):
                cell = grid[c][r]
                cx, cy = cell_center(c, r)
                x0, y0 = gx0 + c * cell_step, gy0 + r * cell_step
                x1, y1 = x0 + cell_sz - 1, y0 + cell_sz - 1

                # Diagonal scan wave reveal during BOOTING/SCANNING
                diag_u = (c / max(1, num_weeks - 1)) * 0.72 + (r / 6.0) * 0.28
                cell_vis = smoothstep((scan_prog * 1.32 - diag_u) / 0.22)
                if cell_vis <= 0.02:
                    continue

                scan_flash = math.exp(-(((scan_prog * 1.32 - diag_u) / 0.075) ** 2)) if scan_prog < 0.99 else 0.0

                # Determine whether this cell has been ignited by the Peak Day shockwave!
                dist_peak = math.hypot(cx - peak_x, cy - peak_y)
                is_peak = (c == peak_c and r == peak_r and cell["count"] > 0)
                if ignite_rad >= 0.0:
                    cell_ign = smoothstep((ignite_rad - dist_peak + 18.0) / 36.0) * heatmap_lit
                    wave_ring = math.exp(-(((dist_peak - ignite_rad) / 14.0) ** 2))
                else:
                    cell_ign = 0.0
                    wave_ring = 0.0

                # Base obsidian-burgundy LED tile
                base_col = HEAT_COLORS[0]
                if abs(c - radar_col) < 1.3 and scan_prog >= 0.95:
                    r_t = 1.0 - abs(c - radar_col) / 1.3
                    base_col = lerp_color(base_col, (56, 20, 24), r_t * 0.55)

                lvl = 5 if is_peak else cell["level"]
                lit_col = HEAT_COLORS[lvl]

                # Before ignition, give active cells a very subtle dark-crimson silhouette pulse so the grid feels readable
                pre_hint = 0.16 * cell_vis if cell["count"] > 0 else 0.0
                mix_t = max(pre_hint, cell_ign)
                col = lerp_color(base_col, lit_col, mix_t)

                # Living shimmer wave gliding across lit crimson cells during ACTIVE!
                if shimmer_u >= 0.0 and cell["count"] > 0 and cell_ign > 0.5:
                    band = (c / max(1, num_weeks - 1)) * 0.78 + (r / 6.0) * 0.22
                    sh = math.exp(-(((band - (shimmer_u - 0.10)) / 0.085) ** 2))
                    col = lerp_color(col, WHITE_HOT if is_peak else GOLD_BRIGHT, sh * 0.62)

                # Peak Day breathing white-hot core pulse
                if is_peak and cell_ign > 0.5:
                    pk_p = 0.5 + 0.5 * math.sin(t_global * 6.4)
                    col = lerp_color(GOLD_BRIGHT, WHITE_HOT, 0.58 + 0.42 * pk_p)

                # Opening scan highlight or shockwave rim highlight
                if scan_flash > 0.05:
                    col = lerp_color(col, SOLAR_ORANGE if cell["count"] > 0 else MAGMA_CRIMSON, scan_flash * 0.68)
                if wave_ring > 0.08:
                    col = lerp_color(col, GOLD_BRIGHT if cell["count"] > 0 else MAGMA_CRIMSON, wave_ring * 0.52)

                col = lerp_color(PANEL_BG, col, cell_vis)
                # Crisp rounded LED square with subtle inner top-left specular pixel!
                draw.rounded_rectangle([x0, y0, x1, y1], radius=2, fill=col)
                if (cell["count"] > 0 and cell_ign > 0.4) or scan_flash > 0.45:
                    hi_col = lerp_color(col, WHITE_HOT, 0.55 if is_peak else 0.28)
                    draw.rectangle([x0 + 2, y0 + 2, x0 + 3, y0 + 3], fill=hi_col)

                # Add soft additive bloom for hot lit crimson/gold/white-hot nodes
                if cell["count"] > 0 and cell_ign > 0.45:
                    b_val = 235 if is_peak else (155 if lvl >= 4 else (110 if lvl == 3 else 65))
                    bloom_d.rectangle([x0, y0, x1, y1], fill=int(b_val * cell_ign))

        # 5. Sub-panel footer: Full-crimson LED legend + live coordinate readout
        if panel_a > 0.05:
            fy = 192
            draw_pixel_text(draw, box_x0 + 10, fy + 1, "SCALE:", lerp_color(PANEL_BG, (138, 88, 82), panel_a), scale=1, letter_gap=2, align="left")
            for li in range(6):
                lx = box_x0 + 62 + li * 13
                lc = lerp_color(PANEL_BG, HEAT_COLORS[li], panel_a)
                draw.rounded_rectangle([lx, fy, lx + 9, fy + 9], radius=2, fill=lc)
            if coord_text:
                c_col = GOLD_BRIGHT if laser_locked else (TEXT_MUTED if heatmap_lit > 0.3 else SOLAR_ORANGE)
                draw_pixel_text(draw, box_x1 - 10, fy + 1, coord_text, lerp_color(PANEL_BG, c_col, panel_a), scale=1, letter_gap=2, align="right")

        # 6. Bottom-Right Modern Telemetry Plate (COMMITS / PEAK / STREAK + live 6-bar micro-equalizer!)
        tb_x0, tb_y0, tb_x1, tb_y1 = 312, 228, 780, 258
        if panel_a > 0.05:
            draw.rounded_rectangle([tb_x0, tb_y0, tb_x1, tb_y1], radius=3, fill=(16, 9, 11), outline=BORDER_EMBER if stats_prog > 0.5 else BORDER_DIM, width=1)
            draw.rectangle([tb_x0, tb_y0 + 2, tb_x0 + 3, tb_y1 - 2], fill=SOLAR_ORANGE)
            draw.rectangle([tb_x1 - 3, tb_y0 + 2, tb_x1, tb_y1 - 2], fill=GOLD_BRIGHT if stats_prog > 0.8 else MAGMA_CRIMSON)

            sp = smoothstep(stats_prog)
            disp_c = int(round(contrib["total_commits"] * sp))
            disp_p = int(round(contrib["peak_count"] * sp))
            disp_s = int(round(contrib["streak_days"] * sp))
            stat_line = f"COMMITS: {disp_c} // PEAK: {disp_p} // STREAK: {disp_s}D"
            stat_col = lerp_color((110, 62, 58), GOLD_BRIGHT, sp) if sp > 0.02 else (96, 54, 52)
            draw_pixel_text(draw, tb_x0 + 14, tb_y0 + 12, stat_line, stat_col, scale=1, letter_gap=2, align="left")

            # Live 6-bar micro-signal equalizer matching header_unified.gif!
            for bi in range(6):
                lvl_b = int(3 + 10 * (0.5 + 0.5 * math.sin(t_global * (4.6 + bi * 1.15) + bi * 1.35)) * (0.45 + 0.55 * max(panel_a, sp)))
                bx_bar = tb_x1 - 48 + bi * 6
                col_bar = WHITE_HOT if (bi == 5 and lvl_b >= 11) else (GOLD_BRIGHT if bi >= 4 else (SOLAR_ORANGE if bi >= 2 else MAGMA_CRIMSON))
                draw.rectangle([bx_bar, tb_y1 - 6 - lvl_b, bx_bar + 3, tb_y1 - 6], fill=col_bar)

        # 7. Barrel heat-smoke wisps (drawn behind/around muzzle during COOLDOWN & ACTIVE)
        if smoke_lvl > 0.05:
            draw_barrel_smoke(draw, muzzle_aim[0] + pose_dx, muzzle_aim[1] + pose_dy, t_global, intensity=smoke_lvl)

        # 8. Foreground Layer 2: Bright square crimson/solar/gold embers lifting off lit heatmap!
        if show_hot_embers:
            for ex0, ey0, spd, ph, sz, is_gold in hot_embers:
                ey = 24 + ((ey0 - t_global * spd) % (H - 46))
                ex = ex0 + math.sin(t_global * 2.1 + ph) * 8.0 + (H - ey) * 0.08
                if 20 < ex < W - 20 and 22 < ey < H - 20:
                    br = 0.5 + 0.5 * math.sin(t_global * 5.0 + ph)
                    col = WHITE_HOT if (is_gold and br > 0.80) else (GOLD_BRIGHT if br > 0.65 else (SOLAR_ORANGE if br > 0.35 else MAGMA_CRIMSON))
                    draw.rectangle([int(ex), int(ey), int(ex) + sz - 1, int(ey) + sz - 1], fill=col)

        # Apply additive LED heatmap bloom cleanly before sniper composite
        out_arr = np.array(pil, dtype=float)
        bf = m3(np.array(bloom_m.filter(ImageFilter.GaussianBlur(radius=3.8)), dtype=float) / 255.0)
        out_arr += bf * np.array([255.0, 96.0, 34.0])[None, None, :] * 0.55

        # 9. Sniper 3-pose composite + 5x5 pixel-scatter materialization wave during DEPLOYING!
        if pose_key is not None and pose_deploy > 0.01:
            pinfo = poses[pose_key]
            spr = render_sniper_sprite(pinfo, glow_boost=glow_boost)
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            layer.paste(spr, (pinfo["px"] + int(round(pose_dx)), pinfo["py"] + int(round(pose_dy))), spr)
            la = np.array(layer, dtype=float)
            spr_rgb = la[:, :, :3]
            spr_a = la[:, :, 3] / 255.0

            if pose_deploy < 0.995:
                thresh = smoothstep(pose_deploy) * 1.18 - 0.08
                vis_m = smoothstep_arr((thresh - sniper_deploy_field) / 0.14)
                spark_edge = (np.exp(-(((sniper_deploy_field - thresh) / 0.045) ** 2)) ** 1.5) * (spr_a > 0.15)
                eff_a = m3(spr_a * vis_m)
                out_arr = out_arr * (1.0 - eff_a) + spr_rgb * eff_a
                out_arr += m3(spark_edge) * np.array([255.0, 148.0, 42.0])[None, None, :] * 1.15
            else:
                eff_a = m3(spr_a)
                out_arr = out_arr * (1.0 - eff_a) + spr_rgb * eff_a

        frame_u8 = np.clip(out_arr, 0, 255).astype(np.uint8)

        # 10. Additive Combat HUD FX: crimson laser, target lock reticle, firing plasma beam, radial shockwave
        if laser_target is not None:
            m_pt = (muzzle_aim[0] + pose_dx, muzzle_aim[1] + pose_dy)
            frame_u8 = draw_laser_additive(frame_u8, m_pt, laser_target, intensity=1.0, locked=laser_locked, t_global=t_global)
        if reticle_prog > 0.0:
            frame_u8 = draw_target_reticle_additive(frame_u8, peak_x, peak_y, reticle_prog, locked=laser_locked, t_global=t_global)
        if 0.0 <= beam_prog <= 1.0:
            m_pt = (muzzle_aim[0] + pose_dx + 2.0, muzzle_aim[1] + pose_dy)
            frame_u8 = draw_sniper_beam_additive(frame_u8, m_pt, (peak_x, peak_y), beam_prog)
        if 0.0 <= shock_prog <= 1.0:
            frame_u8 = draw_shockwave_ring_additive(frame_u8, peak_x, peak_y, shock_prog)

        return frame_u8

    obsidian_canvas = np.full((H, W, 3), OBSIDIAN, dtype=np.uint8)
    raw_frames = []
    durations = []
    key_indices = []
    t = 0.0

    # =========================================================================
    # EXACT 15,380 ms TIMELINE (Synced 1:1 with header_unified.gif!)
    # =========================================================================

    # PHASE 1 [0.00-2.40s] (48 x 50ms = 2400ms): BOOTING -> SCANNING (diagonal magma sweep across LED grid)
    diag_scan_idx = 28
    for k in range(48):
        u = k / 47.0
        if k in (12, 30):
            key_indices.append(len(raw_frames))
        st = "BOOTING" if u < 0.28 else "SCANNING"
        frame = compose_frame(
            status_label=st,
            scan_prog=smoothstep(u),
            pose_key=None,
            coord_text=f"SCAN: [{int(u * 100):02d}%]",
            t_global=t,
        )
        raw_frames.append(frame)
        durations.append(50)
        t += 0.050

    # PHASE 2 [2.40-3.80s] (35 x 40ms = 1400ms, 25fps): DEPLOYING (5x5 pixel-scatter wave assembles sniper_aim.png)
    diag_deploy_idx = len(raw_frames) + 17
    for k in range(35):
        u = k / 34.0
        if k == 17:
            key_indices.append(len(raw_frames))
        frame = compose_frame(
            status_label="DEPLOYING",
            scan_prog=1.0,
            pose_key="aim",
            pose_deploy=u,
            glow_boost=0.25 * u,
            coord_text="UNIT: DEPLOYING",
            t_global=t,
        )
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 3 [3.80-5.80s] (40 x 50ms = 2000ms, 20fps): AIMING (sweeping crimson laser scans grid -> homes onto Peak Day)
    sweep_pts = [
        cell_center(max(2, peak_c - 10), 1),
        cell_center(min(num_weeks - 2, peak_c + 6), 5),
        cell_center(max(1, peak_c - 4), 2),
        (peak_x, peak_y),
    ]
    for k in range(40):
        u = k / 39.0
        if k == 24:
            key_indices.append(len(raw_frames))
        seg_f = u * (len(sweep_pts) - 1)
        si = min(len(sweep_pts) - 2, int(seg_f))
        st_u = smoothstep(seg_f - si)
        lx = sweep_pts[si][0] + (sweep_pts[si + 1][0] - sweep_pts[si][0]) * st_u
        ly = sweep_pts[si][1] + (sweep_pts[si + 1][1] - sweep_pts[si][1]) * st_u
        wc = max(1, min(num_weeks, int((lx - gx0) // cell_step) + 1))
        dr = max(1, min(7, int((ly - gy0) // cell_step) + 1))
        breath = math.sin(u * math.pi * 2.0) * 0.8
        frame = compose_frame(
            status_label="AIMING",
            scan_prog=1.0,
            pose_key="aim",
            pose_dy=breath,
            glow_boost=0.25 + 0.25 * u,
            laser_target=(lx, ly),
            laser_locked=False,
            reticle_prog=max(0.0, (u - 0.65) / 0.35) * 0.55,
            coord_text=f"AIM: [W{wc:02d}:D{dr}]",
            t_global=t,
        )
        raw_frames.append(frame)
        durations.append(50)
        t += 0.050

    # PHASE 4 [5.80-7.00s] (24 x 50ms = 1200ms, 20fps): LOCKED (target reticle snaps hot gold-white + barrel capacitor surge)
    diag_locked_idx = len(raw_frames) + 18
    for k in range(24):
        u = k / 23.0
        if k == 16:
            key_indices.append(len(raw_frames))
        surge = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(u * math.pi * 5.0))
        frame = compose_frame(
            status_label="LOCKED",
            scan_prog=1.0,
            pose_key="aim",
            glow_boost=surge,
            laser_target=(peak_x, peak_y),
            laser_locked=True,
            reticle_prog=0.55 + 0.45 * u,
            coord_text=f"LOCK: [W{peak_c+1:02d}:D{peak_r+1}]",
            t_global=t,
        )
        raw_frames.append(frame)
        durations.append(50)
        t += 0.050

    # PHASE 5 [7.00-7.72s] (18 x 40ms = 720ms, 25fps): FIRING (sniper_fire.png + beam + radial shockwave + micro-recoil!)
    diag_fire_idx = len(raw_frames) + 3
    shakes = [(-3, 1), (-2, -1), (2, 1), (-1, 1), (1, 0), (-1, 0)] + [(0, 0)] * 12
    for k in range(18):
        u = k / 17.0
        if k in (1, 4, 10):
            key_indices.append(len(raw_frames))
        # Crisp shoulder recoil kickback settling back
        recoil_dx = -6.0 * math.sin(min(1.0, u * 1.4) * math.pi)
        recoil_dy = -1.5 * math.sin(min(1.0, u * 1.4) * math.pi)
        ign_r = max(0.0, (u - 0.08) / 0.92) * 480.0
        frame = compose_frame(
            status_label="FIRING",
            scan_prog=1.0,
            ignite_rad=ign_r,
            heatmap_lit=1.0,
            pose_key="fire",
            pose_dx=recoil_dx,
            pose_dy=recoil_dy,
            glow_boost=1.0 - 0.4 * u,
            beam_prog=u,
            shock_prog=max(-1.0, (u - 0.10) / 0.90) if u >= 0.10 else -1.0,
            smoke_lvl=max(0.0, (u - 0.45) / 0.55) * 0.65,
            stats_prog=u * 0.45,
            coord_text=f"HIT: {contrib['peak_cell_count']} COMMITS",
            t_global=t,
            show_hot_embers=(u >= 0.20),
        )
        frame = apply_shake(frame, shakes[k][0], shakes[k][1])
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 6 [7.72-9.32s] (32 x 50ms = 1600ms, 20fps): COOLDOWN (sniper_cooldown.png + rising barrel smoke + telemetry count-up)
    diag_cool_idx = len(raw_frames) + 16
    for k in range(32):
        u = k / 31.0
        if k == 16:
            key_indices.append(len(raw_frames))
        breath = math.sin(u * math.pi * 2.0) * 0.8
        frame = compose_frame(
            status_label="COOLDOWN",
            scan_prog=1.0,
            ignite_rad=600.0,
            heatmap_lit=1.0,
            pose_key="cooldown",
            pose_dy=breath,
            glow_boost=0.55 * (1.0 - 0.5 * u),
            smoke_lvl=1.0 - 0.25 * u,
            stats_prog=0.45 + 0.55 * u,
            coord_text=f"NODE: [W{peak_c+1:02d}:D{peak_r+1}] // {contrib['peak_cell_count']} HIT",
            t_global=t,
            show_hot_embers=True,
        )
        raw_frames.append(frame)
        durations.append(50)
        t += 0.050

    # PHASE 7 [9.32-13.98s] (66 x 70ms + 1 x 40ms = 4660ms): ZERO-STATIC ACTIVE HOLD (ashes + embers + shimmer + smoke + pulse)
    diag_active_idx = len(raw_frames) + 28
    active_durs = [70] * 66 + [40]
    for k, ms in enumerate(active_durs):
        u = k / (len(active_durs) - 1)
        if k in (16, 40, 58):
            key_indices.append(len(raw_frames))
        breath = math.sin(u * math.pi * 4.0) * 1.0
        # Two smooth crimson-gold heat shimmer waves across lit contribution cells during hold!
        sh_u = -1.0
        if 0.10 <= u <= 0.44:
            sh_u = (u - 0.10) / 0.34 * 1.25
        elif 0.58 <= u <= 0.90:
            sh_u = (u - 0.58) / 0.32 * 1.25

        glow_b = 0.18 + 0.22 * (0.5 + 0.5 * math.sin(u * math.pi * 6.0))
        frame = compose_frame(
            status_label="ACTIVE",
            scan_prog=1.0,
            ignite_rad=600.0,
            heatmap_lit=1.0,
            pose_key="cooldown",
            pose_dy=breath,
            glow_boost=glow_b,
            smoke_lvl=0.68 - 0.20 * u,
            stats_prog=1.0,
            shimmer_u=sh_u,
            coord_text=f"NODE: [W{peak_c+1:02d}:D{peak_r+1}] // {contrib['peak_cell_count']} HIT",
            t_global=t,
            show_hot_embers=True,
        )
        raw_frames.append(frame)
        durations.append(ms)
        t += ms / 1000.0

    # PHASE 8 [13.98-15.38s] (35 x 40ms = 1400ms, 25fps): STANDBY (clean reverse 5x5 tile dissolve back to obsidian)
    end_clean = compose_frame(
        status_label="STANDBY",
        scan_prog=1.0,
        ignite_rad=600.0,
        heatmap_lit=1.0,
        pose_key="cooldown",
        glow_boost=0.20,
        smoke_lvl=0.35,
        stats_prog=1.0,
        coord_text="SYS // STANDBY",
        t_global=t,
        show_hot_embers=True,
    ).astype(float)

    for k in range(35):
        u = k / 34.0
        if k == 16:
            key_indices.append(len(raw_frames))
        thresh = smoothstep(u) * 1.22 - 0.08
        keep = m3(smoothstep_arr((dissolve_field - thresh) / 0.14))
        ember_edge = m3((np.exp(-(((dissolve_field - thresh) / 0.042) ** 2)) ** 1.5) * (1.0 - u) * 0.78)
        frame = obsidian_canvas.astype(float) * (1.0 - keep) + end_clean * keep
        frame += ember_edge * np.array([255.0, 118.0, 32.0])[None, None, :]
        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(40)
        t += 0.040

    assert sum(durations) == 15380, f"Timeline mismatch: {sum(durations)} ms != 15380 ms"

    sample_idxs = sorted(set(list(np.linspace(0, len(raw_frames) - 1, 16, dtype=int)) + key_indices))
    anchor = make_palette_anchor(W)
    strip = np.vstack([raw_frames[i] for i in sample_idxs] + [anchor, anchor, anchor])
    pal = Image.fromarray(strip, mode="RGB").quantize(colors=256, method=Image.Quantize.FASTOCTREE)
    q_frames = [
        Image.fromarray(arr, mode="RGB").quantize(palette=pal, dither=Image.Dither.NONE)
        for arr in raw_frames
    ]

    # Save 6-row quantized precision check sheet (do not commit)
    diag = np.vstack([
        np.array(q_frames[diag_scan_idx].convert("RGB")),
        np.array(q_frames[diag_deploy_idx].convert("RGB")),
        np.array(q_frames[diag_locked_idx].convert("RGB")),
        np.array(q_frames[diag_fire_idx].convert("RGB")),
        np.array(q_frames[diag_cool_idx].convert("RGB")),
        np.array(q_frames[diag_active_idx].convert("RGB")),
    ])
    Image.fromarray(diag, mode="RGB").save("debug_contrib_check.png")
    print("Saved debug_contrib_check.png (6-row check: scan / deploy / lock / fire / cooldown / active).")

    q_frames[0].save(
        OUTPUT_PATH,
        save_all=True,
        append_images=q_frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    mb = os.path.getsize(OUTPUT_PATH) / (1024 * 1024)
    print(f"Done! Saved {OUTPUT_PATH} ({W}x{H}px, {len(q_frames)} frames, {sum(durations)/1000:.2f}s, {mb:.2f} MB)")


if __name__ == "__main__":
    main()
