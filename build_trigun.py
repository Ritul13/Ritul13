from collections import deque
import json
import math
import os
import sys
import urllib.request
import numpy as np
from PIL import Image, ImageDraw

BASE_IMG_PATH = "trigun_base.png"
OUTPUT_PATH = "trigun_contrib.gif"
USERNAME = os.environ.get("GITHUB_USERNAME", "Ritul13")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

W, H = 800, 450
WEEKS = 30
ROWS = 7

# Magma Pixel HUD Palette
BG_TOP = (10, 8, 10)
BG_BOT = (34, 11, 13)
GRID_LINE = (28, 15, 17)
BORDER_EMBER = (148, 48, 32)
BORDER_DIM = (82, 28, 22)
TILE_EMPTY = (24, 12, 14)
TILE_BORDER = (58, 24, 20)
BLEAK_PULSE = (92, 26, 24)
MAGMA_CRIMSON = (205, 42, 34)
SOLAR_ORANGE = (255, 106, 26)
GOLD_BRIGHT = (255, 213, 107)
WHITE_HOT = (255, 248, 224)
SMOKE_LIGHT = (188, 174, 166)
SMOKE_DARK = (72, 58, 56)

# Crisp 5x7 Pixel Font (zero external font dependencies)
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
    " ": ["00000","00000","00000","00000","00000","00000","00000"],
}


def draw_pixel_text(draw, x, y, text, color, scale=2, align="left"):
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
                    draw.rectangle([px, py, px + scale - 1, py + scale - 1], fill=color)


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def fetch_github_stats(username, token):
    """Fetch real nightly contribution calendar via GitHub GraphQL API."""
    if not token:
        print("No GITHUB_TOKEN found — using local preview data.")
        rng = np.random.default_rng(13)
        grid = np.zeros((WEEKS, ROWS), dtype=int)
        for c in range(WEEKS):
            for r in range(ROWS):
                if rng.random() < 0.28:
                    grid[c, r] = int(rng.choice([1, 2, 3, 5, 8, 12]))
        grid[24, 2] = 20
        return grid, int(grid.sum()), 20, 3

    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                date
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
            "User-Agent": "Ritul13-Trigun-HUD",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = int(cal["totalContributions"])
    all_weeks = cal["weeks"]

    all_days = [d["contributionCount"] for w in all_weeks for d in w["contributionDays"]]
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

    recent = all_weeks[-WEEKS:]
    grid = np.zeros((WEEKS, ROWS), dtype=int)
    for c, week in enumerate(recent):
        for r, day in enumerate(week["contributionDays"][:ROWS]):
            grid[c, r] = int(day["contributionCount"])

    return grid, total, peak, streak


def build_base_canvas():
    """Create the dark obsidian-to-crimson vertical gradient HUD card."""
    y_grad = np.linspace(0.0, 1.0, H)[:, None, None]
    top = np.array(BG_TOP, dtype=float)
    bot = np.array(BG_BOT, dtype=float)
    bg_arr = (top * (1.0 - y_grad) + bot * y_grad).astype(np.uint8)
    bg_arr = np.broadcast_to(bg_arr, (H, W, 3)).copy()

    img = Image.fromarray(bg_arr, mode="RGB")
    draw = ImageDraw.Draw(img)

    # Subtle pixel grid backdrop
    for gx in range(0, W, 16):
        draw.line([(gx, 0), (gx, H)], fill=GRID_LINE)
    for gy in range(0, H, 16):
        draw.line([(0, gy), (W, gy)], fill=GRID_LINE)

    # Outer tactical double-border frame
    draw.rounded_rectangle([12, 16, W - 12, H - 14], radius=10, outline=BORDER_DIM, width=2)
    draw.rounded_rectangle([24, 52, W - 24, H - 24], radius=6, outline=BORDER_EMBER, width=2)

    # Corner tactical ticks inside border
    for cx, cy, dx, dy in [(32, 60, 8, 8), (W - 32, 60, -8, 8), (32, H - 32, 8, -8), (W - 32, H - 32, -8, -8)]:
        draw.line([(cx, cy), (cx + dx, cy)], fill=SOLAR_ORANGE, width=1)
        draw.line([(cx, cy), (cx, cy + dy)], fill=SOLAR_ORANGE, width=1)

    # Top-left header tab
    draw.rectangle([30, 44, 558, 86], fill=(24, 11, 12), outline=BORDER_EMBER, width=2)
    draw_pixel_text(draw, 46, 58, "OPTION 03 // TARGET LOCK PRECISION CANNON", GOLD_BRIGHT, scale=2)

    # Subtitle handle
    draw_pixel_text(draw, 46, 98, "RITUL13 // 6REBEL SINNER9", SOLAR_ORANGE, scale=2)
    return img


def extract_gunslinger(base_path):
    """
    Extract kneeling Trigun sprite cleanly via border flood-fill + surgical artifact masks.
    Removes static muzzle flare, static smoke/casing, floating orange HUD line, and dim grid outlines.
    Also auto-detects exact barrel Y and front yellow glasses center for zero-drift alignment.
    """
    if not os.path.exists(base_path):
        sys.exit(f"Error: '{base_path}' not found. Save your Option 3 image as '{base_path}' first.")

    src = Image.open(base_path).convert("RGB").resize((W, H), Image.Resampling.NEAREST)
    # Crop stops at x=378 (just left of the baked-in orange muzzle flash)
    SPR_X0, SPR_Y0, SPR_X1, SPR_Y1 = 42, 158, 378, 400
    crop = src.crop((SPR_X0, SPR_Y0, SPR_X1, SPR_Y1))
    arr = np.array(crop, dtype=np.uint8)
    ch, cw = arr.shape[:2]

    r = arr[:, :, 0].astype(int)
    g = arr[:, :, 1].astype(int)
    b = arr[:, :, 2].astype(int)

    # Known external artifact zones (zero overlap with Trigun or rifle)
    forced_bg = np.zeros((ch, cw), dtype=bool)
    forced_bg[0:54, 240:] = True          # Static smoke & brass casing above barrel
    forced_bg[0:38, 195:] = True          # Upper-right smoke wisp above scope
    forced_bg[83:178, 228:] = True        # Floating diagonal orange telemetry line & dashes
    forced_bg[83:, 254:] = True           # Open area right of front boot

    # Dark obsidian + dim reddish grid outlines
    bg_cand = forced_bg | ((r < 84) & (g < 40) & (b < 38)) | ((r < 54) & (g < 50) & (b < 50))

    # Flood-fill from outer crop edges so inner dark pixels (boots/pants/shadows) stay 100% solid
    is_bg = np.zeros((ch, cw), dtype=bool)
    q = deque()
    for x in range(cw):
        for y in (0, ch - 1):
            if bg_cand[y, x] and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))
    for y in range(ch):
        for x in (0, cw - 1):
            if bg_cand[y, x] and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < ch and 0 <= nx < cw and not is_bg[ny, nx] and bg_cand[ny, nx]:
                is_bg[ny, nx] = True
                q.append((ny, nx))

    # Also enforce forced_bg masks even if disconnected
    is_bg |= forced_bg
    alpha = np.where(is_bg, 0, 255).astype(np.uint8)

    # Auto-detect exact rifle barrel centerline Y at rightmost barrel edge
    barrel_ys = np.where(alpha[:, -12:] > 0)[0]
    barrel_local_y = int(np.median(barrel_ys)) if len(barrel_ys) > 0 else 66

    # Auto-detect front yellow glasses lens center in face region
    fy0, fy1, fx0, fx1 = 42, 68, 126, 162
    face_r = r[fy0:fy1, fx0:fx1]
    face_g = g[fy0:fy1, fx0:fx1]
    face_b = b[fy0:fy1, fx0:fx1]
    face_a = alpha[fy0:fy1, fx0:fx1]
    yellow_mask = (face_r > 180) & (face_g > 130) & (face_b < 95) & (face_a > 0)
    ys, xs = np.where(yellow_mask)
    if len(xs) > 4:
        max_x = xs.max()
        front = xs >= (max_x - 8)
        eye_local_x = int(round(fx0 + xs[front].mean()))
        eye_local_y = int(round(fy0 + ys[front].mean()))
    else:
        eye_local_x, eye_local_y = 145, 55

    rgba = np.dstack([arr, alpha])
    return Image.fromarray(rgba, mode="RGBA"), SPR_X0, SPR_Y0, barrel_local_y, (eye_local_x, eye_local_y)


def build_materialize_map(h, w, block=8):
    """Deterministic 8x8 pixel-block scatter map for crisp teleport-in / dissolve-out."""
    rng = np.random.default_rng(69)
    bh = (h + block - 1) // block
    bw = (w + block - 1) // block
    # Slight vertical + horizontal wave mixed with crisp scatter
    yy, xx = np.mgrid[0:bh, 0:bw]
    base = 0.35 * (1.0 - yy / max(bh - 1, 1)) + 0.25 * (xx / max(bw - 1, 1))
    noise = rng.random((bh, bw)) * 0.65
    grid = base + noise
    grid = (grid - grid.min()) / max(grid.max() - grid.min(), 1e-6)
    return np.repeat(np.repeat(grid, block, axis=0), block, axis=1)[:h, :w]


def apply_sprite_fx(sprite_rgba, phase, mat_map, mat_prog=1.0):
    """Coat breeze ripple + 8x8 pixel-block materialize/dissolve with solar-gold edge flash."""
    arr = np.array(sprite_rgba)
    out = arr.copy()

    # Subtle 1-2px wind ripple along lower-left trailing crimson coat
    shift = int(round(math.sin(phase) * 1.5))
    if shift != 0:
        y0, y1 = 165, 232
        x0, x1 = 4, 96
        out[y0:y1, x0:x1] = np.roll(arr[y0:y1, x0:x1], shift, axis=1)

    if mat_prog < 1.0:
        if mat_prog <= 0.0:
            out[:, :, 3] = 0
        else:
            opaque = out[:, :, 3] > 0
            hide = mat_map > mat_prog
            edge = opaque & (~hide) & (mat_map > mat_prog - 0.12)
            out[hide, 3] = 0
            out[edge, 0] = 255
            out[edge, 1] = 155
            out[edge, 2] = 55

    return Image.fromarray(out, mode="RGBA")


def draw_tweaked_wink(draw, ex, ey, wink_prog):
    """
    Unmistakable post-shot Trigun wink with warm cheek lift, bold curved lash,
    and an animated 4-point white-hot & incandescent gold anime star glint.
    """
    # Close front lens with warm skin cheek push + subtle lid highlight
    draw.rectangle([ex - 5, ey - 3, ex + 5, ey + 3], fill=(236, 188, 134))
    draw.rectangle([ex - 4, ey + 1, ex + 4, ey + 3], fill=(208, 146, 98))
    # Bold curved closed-eye arc (happy/cocky Trigun squint)
    draw.line([(ex - 5, ey + 1), (ex - 2, ey - 1), (ex + 2, ey - 1), (ex + 5, ey + 1)], fill=(20, 10, 10), width=2)
    # Tiny bright cheek gleam underneath
    draw.rectangle([ex - 2, ey + 2, ex + 1, ey + 2], fill=(252, 224, 184))

    # Animated 4-point star glint peaking in the middle of the wink
    glint_strength = math.sin(wink_prog * math.pi)
    if glint_strength > 0.18:
        gx, gy = ex + 6, ey - 5
        arm = max(3, int(round(12 * glint_strength)))
        diag = max(2, int(round(5 * glint_strength)))
        # Outer solar-orange/gold rays
        draw.line([(gx - arm, gy), (gx + arm, gy)], fill=GOLD_BRIGHT, width=2)
        draw.line([(gx, gy - arm), (gx, gy + arm)], fill=GOLD_BRIGHT, width=2)
        draw.line([(gx - diag, gy - diag), (gx + diag, gy + diag)], fill=SOLAR_ORANGE, width=1)
        draw.line([(gx - diag, gy + diag), (gx + diag, gy - diag)], fill=SOLAR_ORANGE, width=1)
        # Crisp white-hot core
        c_arm = max(2, arm // 2)
        draw.line([(gx - c_arm, gy), (gx + c_arm, gy)], fill=WHITE_HOT, width=1)
        draw.line([(gx, gy - c_arm), (gx, gy + c_arm)], fill=WHITE_HOT, width=1)
        draw.rectangle([gx - 1, gy - 1, gx + 1, gy + 1], fill=WHITE_HOT)


def tile_color_for_count(count, peak):
    if count <= 0:
        return TILE_EMPTY
    ratio = count / max(peak, 1)
    if ratio < 0.28:
        return MAGMA_CRIMSON
    if ratio < 0.65:
        return SOLAR_ORANGE
    return GOLD_BRIGHT


def main():
    grid, total_commits, peak_day, streak_days = fetch_github_stats(USERNAME, TOKEN)
    base_hud = build_base_canvas()
    gunslinger, SPR_X0, SPR_Y0, barrel_local_y, (eye_lx, eye_ly) = extract_gunslinger(BASE_IMG_PATH)
    mat_map = build_materialize_map(gunslinger.height, gunslinger.width, block=8)

    # Padded 30-week grid geometry (generous left & right margins inside inner border)
    CELL = 16
    GAP = 4
    PITCH = CELL + GAP
    GRID_X0 = 100  # Spans x=100..696 inside border 24..776 -> reticle never clips!

    # Pick peak commit strictly in front of the rifle barrel (col >= 16, i.e. x >= 420)
    right_slice = grid[16:, :]
    if right_slice.max() > 0:
        rc, rr = np.unravel_index(np.argmax(right_slice), right_slice.shape)
        peak_c, peak_r = int(rc + 16), int(rr)
    else:
        peak_c, peak_r = WEEKS - 5, 3

    # Dynamically place GRID_Y0 so Trigun's slight aim shift aligns barrel_y == target_y DEAD HORIZONTAL
    natural_barrel_y = SPR_Y0 + barrel_local_y  # ~224
    ideal_grid_y0 = natural_barrel_y - (peak_r * PITCH + CELL // 2)
    GRID_Y0 = max(122, min(196, ideal_grid_y0))

    target_x = GRID_X0 + peak_c * PITCH + CELL // 2
    target_y = GRID_Y0 + peak_r * PITCH + CELL // 2

    # Exact vertical shift so barrel_y == target_y on lock & shot (clamped cleanly inside frame)
    target_aim_dy = max(-22, min(26, target_y - natural_barrel_y))
    barrel_x_base = SPR_X0 + gunslinger.width  # Exact barrel tip x (~378)

    raw_frames = []
    durations = []

    def render_frame(
        t_global,
        status_label="STANDBY",
        boot_wave=-1.0,
        ripple_wave=-1.0,
        mat_prog=0.0,
        aim_dy=0.0,
        recoil_x=0,
        scan_laser_alpha=0.0,
        reticle_alpha=0.0,
        reticle_scale=1.0,
        bullet_prog=-1.0,
        beam_alpha=0.0,
        surge_t=-1.0,
        heatmap_alpha=0.0,
        hud_alpha=0.0,
        smoke_t=0.0,
        casing_t=-1.0,
        wink_prog=-1.0,
        ms=75,
    ):
        frame = base_hud.copy()
        draw = ImageDraw.Draw(frame)

        # Top-right live status label & 3 pulsing indicator squares
        draw_pixel_text(draw, W - 36, 42, f"STATUS // {status_label}", GOLD_BRIGHT, scale=1, align="right")
        active_sq = int(t_global * 3.5) % 3
        for i in range(3):
            sx = W - 72 + i * 12
            sy = 64
            col = SOLAR_ORANGE if i == active_sq else BORDER_EMBER
            draw.rectangle([sx, sy, sx + 6, sy + 6], fill=col)

        # Draw padded 30-week contribution grid with activation wave, tile ripple, waveform surge & live commits
        for c in range(WEEKS):
            for r in range(ROWS):
                cx = GRID_X0 + c * PITCH + CELL // 2
                cy = GRID_Y0 + r * PITCH + CELL // 2
                count = int(grid[c, r])

                fill_col = TILE_EMPTY
                border_col = TILE_BORDER
                pad_grow = 0

                # Beat 1: Bleak pulsating activation wave
                if boot_wave >= 0.0:
                    w_dist = abs((c / max(WEEKS - 1, 1)) - boot_wave)
                    pulse = max(0.0, 1.0 - w_dist * 4.5)
                    fill_col = lerp_color(fill_col, BLEAK_PULSE, pulse * 0.85)
                    border_col = lerp_color(border_col, BORDER_EMBER, pulse)

                # Beat 2: Vibrant full-deck tile ripple (physical tile swell + magma crest)
                if ripple_wave >= 0.0:
                    diag = (c / max(WEEKS - 1, 1)) * 0.82 + (r / max(ROWS - 1, 1)) * 0.18
                    r_dist = abs(diag - ripple_wave)
                    crest = max(0.0, 1.0 - r_dist * 5.2)
                    if crest > 0.45:
                        pad_grow = 2
                    elif crest > 0.18:
                        pad_grow = 1
                    wave_col = lerp_color(MAGMA_CRIMSON, SOLAR_ORANGE, crest)
                    fill_col = lerp_color(fill_col, wave_col, crest * 0.9)
                    border_col = lerp_color(border_col, GOLD_BRIGHT, crest * 0.85)

                # Beat 4: Real commit heatmap + post-impact waveform energy surge
                if heatmap_alpha > 0.0 and count > 0:
                    commit_col = tile_color_for_count(count, peak_day)
                    fill_col = lerp_color(fill_col, commit_col, heatmap_alpha)
                    border_col = lerp_color(border_col, GOLD_BRIGHT, heatmap_alpha * 0.7)

                if surge_t >= 0.0:
                    # Waveform radiating outward from impact column peak_c
                    col_dist = abs(c - peak_c) / 14.0
                    wave_front = surge_t * 2.2 - col_dist
                    if 0.0 < wave_front < 1.0:
                        amp = math.sin(wave_front * math.pi)
                        # Column equalizer wave height (stronger on middle rows, flares outward)
                        row_env = math.exp(-((r - peak_r) ** 2) / (2.5 + 8.0 * amp))
                        s_int = amp * row_env
                        if s_int > 0.42:
                            pad_grow = max(pad_grow, 2)
                        elif s_int > 0.15:
                            pad_grow = max(pad_grow, 1)
                        surge_col = lerp_color(SOLAR_ORANGE, WHITE_HOT, min(1.0, s_int * 1.25))
                        fill_col = lerp_color(fill_col, surge_col, min(1.0, s_int * 0.95))
                        border_col = lerp_color(border_col, WHITE_HOT, min(1.0, s_int))

                half = CELL // 2 + pad_grow
                draw.rectangle([cx - half, cy - half, cx + half, cy + half], fill=fill_col, outline=border_col)

        # Compute Trigun's current aim position
        dy_int = int(round(aim_dy))
        spr_x = SPR_X0 + recoil_x
        spr_y = SPR_Y0 + dy_int
        barrel_x = barrel_x_base + recoil_x
        barrel_y = SPR_Y0 + barrel_local_y + dy_int

        # Beat 3: Thin crimson horizontal laser sight during aim scan
        if scan_laser_alpha > 0.05:
            laser_c = lerp_color(BG_TOP, MAGMA_CRIMSON, scan_laser_alpha)
            dot_c = lerp_color(BG_TOP, GOLD_BRIGHT, scan_laser_alpha)
            draw.line([(barrel_x, barrel_y), (target_x, barrel_y)], fill=laser_c, width=1)
            draw.rectangle([target_x - 2, barrel_y - 2, target_x + 2, barrel_y + 2], fill=dot_c)

        # Composite Trigun sprite (with pixel-block materialize / dissolve & coat breeze)
        if mat_prog > 0.0:
            spr = apply_sprite_fx(gunslinger, t_global * 5.2, mat_map, mat_prog=mat_prog)
            frame.paste(spr, (spr_x, spr_y), spr)

            # Tweaked post-shot wink & 4-point anime star glint (strictly after the shot!)
            if 0.0 <= wink_prog <= 1.0:
                draw_tweaked_wink(draw, spr_x + eye_lx, spr_y + eye_ly, wink_prog)

        # Outlined spinning brass shell casing (pops clearly against the dark grid)
        if 0.0 <= casing_t <= 1.0:
            cx = int(spr_x + 204 - casing_t * 68)
            cy = int(barrel_y - 6 - 52 * math.sin(casing_t * math.pi) + casing_t * 96)
            if int(casing_t * 18) % 2 == 0:
                draw.rectangle([cx - 1, cy - 1, cx + 6, cy + 3], fill=(18, 10, 10))
                draw.rectangle([cx, cy, cx + 5, cy + 2], fill=GOLD_BRIGHT)
                draw.line([(cx + 1, cy), (cx + 4, cy)], fill=WHITE_HOT, width=1)
            else:
                draw.rectangle([cx - 1, cy - 1, cx + 3, cy + 6], fill=(18, 10, 10))
                draw.rectangle([cx, cy, cx + 2, cy + 5], fill=SOLAR_ORANGE)
                draw.point((cx + 1, cy + 1), fill=WHITE_HOT)

        # Target-lock reticle + telemetry callout bracket (stays cleanly inside borders)
        if reticle_alpha > 0.05:
            r_out = int(30 * reticle_scale)
            r_in = int(14 * reticle_scale)
            r_col = lerp_color(BG_TOP, SOLAR_ORANGE, reticle_alpha)
            g_col = lerp_color(BG_TOP, GOLD_BRIGHT, reticle_alpha)
            draw.ellipse([target_x - r_out, target_y - r_out, target_x + r_out, target_y + r_out], outline=r_col, width=2)
            draw.ellipse([target_x - r_in, target_y - r_in, target_x + r_in, target_y + r_in], outline=g_col, width=2)
            draw.line([(target_x - r_out - 10, target_y), (target_x + r_out + 10, target_y)], fill=r_col, width=1)
            draw.line([(target_x, target_y - r_out - 10), (target_x, target_y + r_out + 10)], fill=r_col, width=1)
            # Telemetry callout box cleanly above left of target
            bx = max(410, target_x - 120)
            by = 114
            draw.line([(target_x - 20, target_y - 20), (bx + 42, by + 10), (bx + 24, by + 10)], fill=r_col, width=1)
            draw.rectangle([bx, by, bx + 20, by + 20], outline=g_col, width=1)
            draw.line([(bx + 10, by + 5), (bx + 10, by + 15)], fill=g_col, width=1)
            draw.line([(bx + 5, by + 10), (bx + 15, by + 10)], fill=g_col, width=1)

        # Beat 4: Dead-straight horizontal bullet & magma tracer beam (barrel_y == target_y!)
        if beam_alpha > 0.05 and bullet_prog > 0.0:
            shot_y = barrel_y  # Guaranteed straight horizontal line!
            head_x = int(barrel_x + (target_x - barrel_x) * min(1.0, bullet_prog))
            outer_c = lerp_color(BG_TOP, SOLAR_ORANGE, beam_alpha)
            mid_c = lerp_color(BG_TOP, GOLD_BRIGHT, beam_alpha)
            core_c = lerp_color(BG_TOP, WHITE_HOT, beam_alpha)

            draw.line([(barrel_x, shot_y), (head_x, shot_y)], fill=outer_c, width=7)
            draw.line([(barrel_x, shot_y), (head_x, shot_y)], fill=mid_c, width=4)
            draw.line([(barrel_x, shot_y), (head_x, shot_y)], fill=core_c, width=2)

            # High-velocity bullet slug tip racing along the horizontal line
            if bullet_prog < 1.0:
                draw.rectangle([head_x - 10, shot_y - 3, head_x + 4, shot_y + 3], fill=WHITE_HOT, outline=GOLD_BRIGHT)

            # Sharp horizontal muzzle flash burst
            if beam_alpha > 0.45:
                mf = int(14 * beam_alpha)
                draw.polygon(
                    [
                        (barrel_x, shot_y - mf // 2),
                        (barrel_x + mf * 2, shot_y),
                        (barrel_x, shot_y + mf // 2),
                    ],
                    fill=core_c,
                    outline=outer_c,
                )
                draw.line([(barrel_x, shot_y), (barrel_x + mf, shot_y - mf)], fill=mid_c, width=2)
                draw.line([(barrel_x, shot_y), (barrel_x + mf, shot_y + mf)], fill=mid_c, width=2)

            # Impact shockwave ring right as the bullet hits target_x
            if bullet_prog >= 0.95:
                imp_r = int(12 + (1.0 - beam_alpha) * 38)
                draw.ellipse([target_x - imp_r, shot_y - imp_r, target_x + imp_r, shot_y + imp_r], outline=core_c, width=2)

        # Layered curling pixel smoke rising from the hot barrel tip
        if smoke_t > 0.0:
            for p in range(9):
                pt = smoke_t - p * 0.09
                if 0.0 < pt < 1.0:
                    curl = math.sin(pt * 8.5 + p * 0.9) * (6.0 + pt * 8.0)
                    sx = int(barrel_x + 3 + curl + pt * 14)
                    sy = int(barrel_y - 4 - pt * 68)
                    sr = 2 + int(pt * 5)
                    sc = lerp_color(SMOKE_LIGHT, SMOKE_DARK, min(1.0, pt * 1.15))
                    sc = lerp_color(sc, BG_TOP, max(0.0, (pt - 0.65) / 0.35))
                    draw.rectangle([sx - sr, sy - sr, sx + sr, sy + sr], fill=sc)
                    if pt < 0.35:
                        draw.rectangle([sx - 1, sy - 1, sx + 1, sy + 1], fill=WHITE_HOT if pt < 0.15 else SMOKE_LIGHT)

        # Bottom-right live HUD readouts
        if hud_alpha > 0.05:
            h_col = lerp_color(BG_BOT, GOLD_BRIGHT, hud_alpha)
            s_col = lerp_color(BG_BOT, SOLAR_ORANGE, hud_alpha)
            draw_pixel_text(draw, W - 38, 350, f"TOTAL COMMITS: {total_commits}", h_col, scale=2, align="right")
            draw_pixel_text(draw, W - 38, 374, f"PEAK DAY: {peak_day}", s_col, scale=2, align="right")
            draw_pixel_text(draw, W - 38, 398, f"STREAK: {streak_days} DAYS", h_col, scale=2, align="right")

        raw_frames.append(np.array(frame, dtype=np.uint8))
        durations.append(ms)

    t = 0.0

    # BEAT 1 [00:00-00:02.2]: Flat dim surface -> bleak pulsating activation wave
    for k in range(28):
        u = k / 27.0
        wave = (u * 1.6) % 1.2 - 0.1
        render_frame(t, status_label="BOOTING", boot_wave=wave, ms=75)
        t += 0.075

    # BEAT 2 [00:02.2-00:04.5]: Full-deck tile wave ripple
    for k in range(30):
        u = k / 29.0
        render_frame(t, status_label="SCANNING", ripple_wave=-0.15 + u * 1.35, ms=75)
        t += 0.075

    # BEAT 3A [00:04.5-00:05.6]: Pixelated Trigun materializes on the far left
    for k in range(15):
        u = (k + 1) / 15.0
        render_frame(t, status_label="DEPLOYING", mat_prog=u, aim_dy=0.0, ms=70)
        t += 0.070

    # BEAT 3B [00:05.6-00:07.6]: Trigun shifts aim smoothly up/down scanning & locks dead-level on target_y
    for k in range(26):
        u = k / 25.0
        # Smooth scanning sweep that settles straight onto target_aim_dy
        scan_osc = math.sin(u * math.pi * 2.2) * 10.0 * (1.0 - u)
        cur_dy = target_aim_dy * min(1.0, u * 1.35) + scan_osc
        locked = u >= 0.62
        ret_a = 0.0
        ret_s = 1.5
        if locked:
            lu = (u - 0.62) / 0.38
            blink = 1.0 if int(lu * 8) not in (2, 5) else 0.35
            ret_a = blink
            ret_s = 1.65 - 0.65 * lu
        render_frame(
            t,
            status_label="LOCKED" if locked else "AIMING",
            mat_prog=1.0,
            aim_dy=cur_dy,
            scan_laser_alpha=0.85,
            reticle_alpha=ret_a,
            reticle_scale=ret_s,
            ms=75,
        )
        t += 0.075

    # BEAT 4A [00:07.6-00:08.2]: Straight horizontal bullet shot, recoil & shell casing
    for k in range(9):
        u = (k + 1) / 9.0
        rec = -6 if k < 3 else (-3 if k < 6 else 0)
        render_frame(
            t,
            status_label="FIRING",
            mat_prog=1.0,
            aim_dy=target_aim_dy,
            recoil_x=rec,
            reticle_alpha=1.0,
            bullet_prog=min(1.0, u * 2.2),
            beam_alpha=1.0,
            surge_t=max(-1.0, (u - 0.45) * 0.45) if u >= 0.45 else -1.0,
            heatmap_alpha=max(0.0, (u - 0.5) * 0.8),
            casing_t=u * 0.52,
            ms=65,
        )
        t += 0.065

    # BEAT 4B [00:08.2-00:09.5]: Waveform energy surge & live commit heatmap + HUD snap-in
    for k in range(17):
        u = (k + 1) / 17.0
        render_frame(
            t,
            status_label="ACTIVE",
            mat_prog=1.0,
            aim_dy=target_aim_dy,
            reticle_alpha=max(0.3, 1.0 - u * 0.65),
            bullet_prog=1.0,
            beam_alpha=max(0.0, 1.0 - u * 2.2),
            surge_t=0.25 + u * 0.95,
            heatmap_alpha=min(1.0, 0.4 + u * 0.85),
            hud_alpha=min(1.0, u * 1.4),
            smoke_t=u * 0.42,
            casing_t=0.52 + u * 0.65,
            ms=75,
        )
        t += 0.075

    # BEAT 4C [00:09.5-00:11.2]: Curling barrel smoke + TWEAKED POST-SHOT WINK & 4-pt star glint
    for k in range(22):
        u = (k + 1) / 22.0
        # Wink runs cleanly across frames 3..17 while smoke curls — impossible to miss!
        w_prog = (k - 3) / 14.0 if 3 <= k <= 17 else -1.0
        render_frame(
            t,
            status_label="ACTIVE",
            mat_prog=1.0,
            aim_dy=target_aim_dy,
            reticle_alpha=0.28,
            heatmap_alpha=1.0,
            hud_alpha=1.0,
            smoke_t=0.42 + u * 1.05,
            wink_prog=w_prog,
            ms=75,
        )
        t += 0.075

    # BEAT 5A [00:11.2-00:13.2]: Crisp readable hold on real live stats & heatmap
    render_frame(
        t,
        status_label="ACTIVE",
        mat_prog=1.0,
        aim_dy=target_aim_dy,
        reticle_alpha=0.24,
        heatmap_alpha=1.0,
        hud_alpha=1.0,
        ms=2000,
    )
    t += 2.0

    # BEAT 5B [00:13.2-00:14.2]: Smooth fade & clean pixel dissolve back to dim surface
    for k in range(14):
        rem = 1.0 - (k + 1) / 14.0
        render_frame(
            t,
            status_label="STANDBY",
            mat_prog=rem,
            aim_dy=target_aim_dy,
            reticle_alpha=0.24 * rem,
            heatmap_alpha=rem,
            hud_alpha=rem,
            ms=70,
        )
        t += 0.070

    # Hold 0.4s on clean dark frame for a crisp loop seam
    render_frame(t, status_label="STANDBY", ms=400)

    # Shared 256-color master palette sampled across every animation beat
    sample_idxs = np.linspace(0, len(raw_frames) - 1, 14, dtype=int)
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
