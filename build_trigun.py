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
WINK_DX = int(os.environ.get("WINK_DX", "0"))
WINK_DY = int(os.environ.get("WINK_DY", "0"))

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
SMOKE_LIGHT = (196, 182, 174)
SMOKE_MID = (128, 110, 106)
SMOKE_DARK = (64, 48, 46)

# Crisp 5x7 Pixel Font (zero external font dependencies)
FONT_5X7 = {
    "A": ["01110","10001","10001","11111","10001","10001","10001"],
    "B": ["11110","10001","10001","11110","10001","10001","11110"],
    "C": ["01110","10001","10000","10000","10000","10001","01110"],
    "D": ["11100","10010","10001","10001","10001","10010","11100"],
    "E": ["11111","10000","10000","11110","10000","10000","11111"],
    "F": ["11111","10000","10000","11110","10000","10000","10000"],
    "G": ["01110","10001","10000","10111","10001","10001","01110"],
    "H": ["10001","10001","10001","11111","10001","10001","10001"],
    "I": ["01110","00100","00100","00100","00100","00100","01110"],
    "J": ["00111","00010","00010","00010","10010","10010","01100"],
    "K": ["10001","10010","10100","11000","10100","10010","10001"],
    "L": ["10000","10000","10000","10000","10000","10000","11111"],
    "M": ["10001","11011","10101","10101","10001","10001","10001"],
    "N": ["10001","11001","10101","10011","10001","10001","10001"],
    "O": ["01110","10001","10001","10001","10001","10001","01110"],
    "P": ["11110","10001","10001","11110","10000","10000","10000"],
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


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 1.85


def fetch_github_stats(username, token):
    """Fetch real nightly contribution calendar via GitHub GraphQL API."""
    if not token:
        print("No GITHUB_TOKEN found — using local preview data.")
        rng = np.random.default_rng(34)
        grid = np.zeros((WEEKS, ROWS), dtype=int)
        # Cluster preview commits in the right third like the live profile
        for c in range(21, WEEKS):
            for r in range(ROWS):
                if rng.random() < 0.35:
                    grid[c, r] = int(rng.choice([1, 2, 4, 6]))
        grid[25, 2] = 20
        return grid, 34, 20, 4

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

    # Chamfered tactical top-left header tab
    tab_pts = [(30, 44), (492, 44), (504, 56), (504, 86), (30, 86)]
    draw.polygon(tab_pts, fill=(24, 11, 12), outline=BORDER_EMBER)
    draw.line([(31, 45), (491, 45), (503, 57), (503, 85), (31, 85), (31, 45)], fill=BORDER_EMBER, width=2)
    draw.rectangle([35, 51, 39, 79], fill=SOLAR_ORANGE)
    draw.line([(46, 81), (494, 81)], fill=BORDER_DIM, width=1)
    draw.line([(510, 67), (718, 67)], fill=BORDER_DIM, width=1)
    draw.rectangle([510, 65, 514, 69], fill=BORDER_EMBER)
    draw_pixel_text(draw, 48, 58, "TARGET LOCK // LIVE CONTRIBUTION HUD", GOLD_BRIGHT, scale=2)

    # Subtitle handle with glowing ember marker
    draw.rectangle([35, 102, 41, 108], fill=MAGMA_CRIMSON, outline=SOLAR_ORANGE)
    draw_pixel_text(draw, 48, 98, "RITUL13 // 6REBEL SINNER9", SOLAR_ORANGE, scale=2)
    return img


def extract_gunslinger(base_path):
    """
    Extract kneeling Trigun sprite cleanly via border flood-fill, surgical masks,
    and connected-component cleanup (removes stray floating grid squares/dashes).
    Also locks onto the front yellow glasses lens below the hair bangs.
    """
    if not os.path.exists(base_path):
        sys.exit(f"Error: '{base_path}' not found. Save your Option 3 image as '{base_path}' first.")

    src = Image.open(base_path).convert("RGB").resize((W, H), Image.Resampling.NEAREST)
    SPR_X0, SPR_Y0, SPR_X1, SPR_Y1 = 42, 158, 378, 400
    crop = src.crop((SPR_X0, SPR_Y0, SPR_X1, SPR_Y1))
    arr = np.array(crop, dtype=np.uint8)
    ch, cw = arr.shape[:2]

    r = arr[:, :, 0].astype(int)
    g = arr[:, :, 1].astype(int)
    b = arr[:, :, 2].astype(int)

    # Known external artifact zones (clear of Trigun, scope & rifle)
    forced_bg = np.zeros((ch, cw), dtype=bool)
    forced_bg[0:54, 240:] = True          # Static smoke & brass casing above barrel
    forced_bg[0:38, 195:] = True          # Upper-right smoke wisp above scope
    forced_bg[83:178, 228:] = True        # Floating diagonal orange telemetry line & dashes
    forced_bg[83:, 254:] = True           # Open space right of front boot

    # Border flood-fill candidate colors (dark obsidian + dim reddish-brown grid lines)
    bg_cand = forced_bg | ((r < 88) & (g < 42) & (b < 42)) | ((r < 52) & (g < 46) & (b < 46))
    # Slightly broader dim-grid threshold only in the upper-left open area behind hair/shoulder
    upper_left = np.zeros((ch, cw), dtype=bool)
    upper_left[0:105, 0:110] = True
    bg_cand |= upper_left & (r < 112) & (g < 62) & (b < 60) & (np.abs(r - g) < 58)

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

    is_bg |= forced_bg

    # Connected-component filter: drop detached ghost grid squares, smoke specks & dashes
    fg = ~is_bg
    visited = np.zeros((ch, cw), dtype=bool)
    clean_fg = np.zeros((ch, cw), dtype=bool)
    kept_sizes = []
    for sy in range(ch):
        for sx in range(cw):
            if fg[sy, sx] and not visited[sy, sx]:
                comp = []
                cq = deque([(sy, sx)])
                visited[sy, sx] = True
                while cq:
                    cy, cx = cq.popleft()
                    comp.append((cy, cx))
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < ch and 0 <= nx < cw and fg[ny, nx] and not visited[ny, nx]:
                            visited[ny, nx] = True
                            cq.append((ny, nx))
                if len(comp) >= 350:
                    kept_sizes.append(len(comp))
                    for cy, cx in comp:
                        clean_fg[cy, cx] = True

    alpha = np.where(clean_fg, 255, 0).astype(np.uint8)

    # Auto-detect exact rifle barrel centerline Y at rightmost barrel edge
    barrel_ys = np.where(alpha[:, -12:] > 0)[0]
    barrel_local_y = int(np.median(barrel_ys)) if len(barrel_ys) > 0 else 66

    # Auto-detect front yellow glasses lens STRICTLY below the blond hair bangs
    fy0, fy1, fx0, fx1 = 44, 62, 122, 158
    face_r = r[fy0:fy1, fx0:fx1]
    face_g = g[fy0:fy1, fx0:fx1]
    face_b = b[fy0:fy1, fx0:fx1]
    face_a = alpha[fy0:fy1, fx0:fx1]
    lens_mask = (
        (face_r > 175)
        & (face_g > 115)
        & (face_b < 88)
        & ((face_r - face_b) > 110)
        & (face_a > 0)
    )
    ys, xs = np.where(lens_mask)
    if len(xs) > 3:
        # Cluster into rightmost lens (front eye facing the rifle)
        max_x = xs.max()
        front = xs >= (max_x - 8)
        eye_local_x = int(round(fx0 + xs[front].mean())) + WINK_DX
        eye_local_y = int(round(fy0 + ys[front].mean())) + WINK_DY
    else:
        eye_local_x = 143 + WINK_DX
        eye_local_y = 51 + WINK_DY

    print(
        f"Sprite extracted: kept {len(kept_sizes)} component(s) {kept_sizes} | "
        f"barrel_y={SPR_Y0 + barrel_local_y} | eye_global=({SPR_X0 + eye_local_x}, {SPR_Y0 + eye_local_y})"
    )

    rgba = np.dstack([arr, alpha])
    return Image.fromarray(rgba, mode="RGBA"), SPR_X0, SPR_Y0, barrel_local_y, (eye_local_x, eye_local_y)


def build_materialize_map(h, w, block=8):
    """Deterministic 8x8 pixel-block scatter map for crisp teleport-in / dissolve-out."""
    rng = np.random.default_rng(69)
    bh = (h + block - 1) // block
    bw = (w + block - 1) // block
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


def draw_classic_anime_wink(draw, ex, ey, wink_prog):
    """
    Big classic 90s anime post-shot wink + oversized 4-point white-gold star flash.
    Uses a snappy double-peak flash curve so it reads unmistakably even at thumbnail size.
    """
    # Closed front lens: warm cheek skin + bold curved smirk/wink lash + subtle back lens glint
    draw.rectangle([ex - 6, ey - 4, ex + 6, ey + 4], fill=(236, 186, 132))
    draw.rectangle([ex - 5, ey + 1, ex + 5, ey + 4], fill=(202, 138, 92))
    draw.line(
        [(ex - 6, ey + 2), (ex - 3, ey - 2), (ex + 2, ey - 2), (ex + 6, ey + 1)],
        fill=(18, 9, 9),
        width=3,
    )
    draw.rectangle([ex - 3, ey + 2, ex + 2, ey + 2], fill=(252, 224, 184))

    # Quick subtle diagonal gleam across the back yellow lens (about 11px left)
    if 0.18 < wink_prog < 0.72:
        bx = ex - 12
        draw.line([(bx - 2, ey + 3), (bx + 2, ey - 3)], fill=WHITE_HOT, width=1)

    # Double-peak anime flash envelope (big pop -> quick dip -> big shimmer -> crisp taper)
    primary = math.sin(min(1.0, max(0.0, wink_prog)) * math.pi)
    shimmer = 0.25 * max(0.0, math.sin(wink_prog * math.pi * 3.0))
    strength = min(1.0, primary * 1.15 + shimmer)

    if strength > 0.14:
        gx, gy = ex + 5, ey - 4
        arm = max(6, int(round(32 * strength)))
        thick = max(2, int(round(4.5 * strength)))
        diag = max(4, int(round(14 * strength)))

        # Crisp thin outer halo ring around the flash center (classic anime ping)
        if 0.15 < wink_prog < 0.65:
            halo_r = int(8 + (wink_prog - 0.15) * 34)
            halo_c = lerp_color(GOLD_BRIGHT, SOLAR_ORANGE, (wink_prog - 0.15) / 0.50)
            draw.ellipse([gx - halo_r, gy - halo_r, gx + halo_r, gy + halo_r], outline=halo_c, width=1)

        # Diagonal secondary rays
        draw.line([(gx - diag, gy - diag), (gx + diag, gy + diag)], fill=SOLAR_ORANGE, width=2)
        draw.line([(gx - diag, gy + diag), (gx + diag, gy - diag)], fill=SOLAR_ORANGE, width=2)
        d_in = max(2, diag // 2)
        draw.line([(gx - d_in, gy - d_in), (gx + d_in, gy + d_in)], fill=GOLD_BRIGHT, width=1)
        draw.line([(gx - d_in, gy + d_in), (gx + d_in, gy - d_in)], fill=GOLD_BRIGHT, width=1)

        # Oversized tapered 4-point star (gold outer diamond rays)
        draw.polygon([(gx - arm, gy), (gx, gy - thick), (gx + arm, gy), (gx, gy + thick)], fill=GOLD_BRIGHT)
        draw.polygon([(gx, gy - arm), (gx + thick, gy), (gx, gy + arm), (gx - thick, gy)], fill=GOLD_BRIGHT)

        # Bright white-hot inner 4-point star core
        c_arm = max(4, int(arm * 0.62))
        c_thick = max(1, thick // 2 + 1)
        draw.polygon([(gx - c_arm, gy), (gx, gy - c_thick), (gx + c_arm, gy), (gx, gy + c_thick)], fill=WHITE_HOT)
        draw.polygon([(gx, gy - c_arm), (gx + c_thick, gy), (gx, gy + c_arm), (gx - c_thick, gy)], fill=WHITE_HOT)
        draw.rectangle([gx - 2, gy - 2, gx + 2, gy + 2], fill=WHITE_HOT)


def tile_color_for_count(count, peak):
    if count <= 0:
        return TILE_EMPTY
    ratio = count / max(peak, 1)
    if ratio < 0.28:
        return MAGMA_CRIMSON
    if ratio < 0.65:
        return SOLAR_ORANGE
    return GOLD_BRIGHT


def build_shock_x_mask():
    """Precompute horizontal fade mask so shockwave never washes behind Trigun's torso."""
    xs = np.arange(W, dtype=np.float32)
    mask = np.clip((xs - 345.0) / 70.0, 0.0, 1.0)
    return np.broadcast_to(mask[None, :], (H, W)).copy()


def main():
    grid, total_commits, peak_day, streak_days = fetch_github_stats(USERNAME, TOKEN)
    base_hud = build_base_canvas()
    gunslinger, SPR_X0, SPR_Y0, barrel_local_y, (eye_lx, eye_ly) = extract_gunslinger(BASE_IMG_PATH)
    mat_map = build_materialize_map(gunslinger.height, gunslinger.width, block=8)
    shock_x_mask = build_shock_x_mask()

    # Fixed radial spark angles emitted from bullet impact
    spark_specs = [
        (0.28, 52), (0.82, 44), (1.35, 38), (1.92, 46),
        (2.45, 55), (2.98, 42), (-0.34, 54), (-0.88, 48),
        (-1.42, 40), (-2.05, 50), (-2.62, 46), (0.04, 62),
    ]

    # Padded 30-week grid geometry inside inner border (24..776)
    CELL = 16
    GAP = 4
    PITCH = CELL + GAP
    GRID_X0 = 100

    # Pick peak commit strictly in front of the rifle barrel (col >= 16 => x >= 420)
    right_slice = grid[16:, :]
    if right_slice.max() > 0:
        rc, rr = np.unravel_index(np.argmax(right_slice), right_slice.shape)
        peak_c, peak_r = int(rc + 16), int(rr)
    else:
        peak_c, peak_r = WEEKS - 5, 3

    # Vertically center grid row around Trigun's barrel so barrel_y == target_y dead-level
    natural_barrel_y = SPR_Y0 + barrel_local_y
    ideal_grid_y0 = natural_barrel_y - (peak_r * PITCH + CELL // 2)
    GRID_Y0 = max(124, min(194, ideal_grid_y0))

    target_x = GRID_X0 + peak_c * PITCH + CELL // 2
    target_y = GRID_Y0 + peak_r * PITCH + CELL // 2
    target_aim_dy = max(-22, min(26, target_y - natural_barrel_y))
    barrel_x_base = SPR_X0 + gunslinger.width

    raw_frames = []
    durations = []
    peak_shock_idx = 0
    peak_wink_idx = 0
    debug_clean_frame = None
    debug_wink_frame = None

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
        shock_t=-1.0,
        heatmap_alpha=0.0,
        hold_pulse=0.0,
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

        # Current circular shockwave radii (for radial commit-grid flare)
        r1 = 10.0 + ease_out(shock_t) * 240.0 if 0.0 <= shock_t <= 1.0 else -1.0
        r2 = 8.0 + ease_out((shock_t - 0.16) / 0.84) * 185.0 if 0.16 < shock_t <= 1.0 else -1.0

        # Draw padded 30-week contribution grid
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

                # Beat 2: Full-deck tile wave ripple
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

                # Beat 4: Radial reveal & live commit heatmap (masked clear of Trigun's torso)
                d_imp = math.hypot(cx - target_x, cy - target_y)
                if count > 0:
                    rev = heatmap_alpha
                    if r1 > 0.0 and d_imp <= r1 + 14.0:
                        rev = max(rev, 1.0)
                    if rev > 0.0:
                        commit_col = tile_color_for_count(count, peak_day)
                        if hold_pulse > 0.0:
                            shimmer = 0.5 + 0.5 * math.sin(hold_pulse * 4.0 + c * 0.5 + r * 0.8)
                            commit_col = lerp_color(commit_col, GOLD_BRIGHT, shimmer * 0.18)
                        fill_col = lerp_color(fill_col, commit_col, rev)
                        border_col = lerp_color(border_col, GOLD_BRIGHT, rev * 0.72)

                # Radial circular shockwave tile flare (strictly crimson/orange/gold, fades before torso)
                if r1 > 0.0 and cx >= 360:
                    x_fade = min(1.0, (cx - 360.0) / 55.0)
                    ring_env = max(0.0, 1.0 - abs(d_imp - r1) / 28.0) * (1.0 - shock_t * 0.65) * x_fade
                    if ring_env > 0.05:
                        if ring_env > 0.55:
                            pad_grow = max(pad_grow, 2)
                        elif ring_env > 0.25:
                            pad_grow = max(pad_grow, 1)
                        flare_c = lerp_color(MAGMA_CRIMSON, SOLAR_ORANGE, ring_env)
                        fill_col = lerp_color(fill_col, flare_c, ring_env * 0.85)
                        border_col = lerp_color(border_col, GOLD_BRIGHT, ring_env)

                half = CELL // 2 + pad_grow
                draw.rectangle([cx - half, cy - half, cx + half, cy + half], fill=fill_col, outline=border_col)

        # Gentle ambient ember highlight on the peak commit tile during hold
        if hold_pulse > 0.0:
            glow_a = 0.45 + 0.35 * math.sin(hold_pulse * 3.5)
            gr = 14 + int(glow_a * 4)
            gc = lerp_color(BG_BOT, SOLAR_ORANGE, glow_a * 0.65)
            draw.ellipse([target_x - gr, target_y - gr, target_x + gr, target_y + gr], outline=gc, width=1)

        # Draw circular shockwave ring(s) & radial impact sparks on a masked RGBA overlay
        if 0.0 <= shock_t <= 1.0:
            shock_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd = ImageDraw.Draw(shock_layer)

            # Primary expanding shockwave ring (crimson/orange/gold — never washes background white)
            a1 = int(max(0, min(255, round(240 * (1.0 - shock_t * 0.92)))))
            if a1 > 10 and r1 > 0:
                ri = int(r1)
                outer_w = max(2, int(round(5 * (1.0 - shock_t * 0.6))))
                inner_w = max(1, int(round(2 * (1.0 - shock_t * 0.5))))
                c_out = MAGMA_CRIMSON if shock_t > 0.55 else SOLAR_ORANGE
                c_in = GOLD_BRIGHT if shock_t > 0.14 else WHITE_HOT
                sd.ellipse([target_x - ri, target_y - ri, target_x + ri, target_y + ri], outline=(*c_out, a1), width=outer_w)
                if ri > 4:
                    sd.ellipse([target_x - ri + 2, target_y - ri + 2, target_x + ri - 2, target_y + ri - 2], outline=(*c_in, a1), width=inner_w)

            # Secondary lagging ripple ring
            if r2 > 0:
                t2 = (shock_t - 0.16) / 0.84
                a2 = int(max(0, min(255, round(185 * (1.0 - t2)))))
                if a2 > 12:
                    ri2 = int(r2)
                    sd.ellipse([target_x - ri2, target_y - ri2, target_x + ri2, target_y + ri2], outline=(*MAGMA_CRIMSON, a2), width=2)

            # Crisp diagonal impact sparks shooting off peak tile
            if shock_t < 0.62:
                sp_u = shock_t / 0.62
                sp_a = int(round(255 * (1.0 - sp_u)))
                sp_col = WHITE_HOT if sp_u < 0.25 else (GOLD_BRIGHT if sp_u < 0.6 else SOLAR_ORANGE)
                for ang, speed in spark_specs:
                    d0 = 6.0 + ease_out(sp_u) * speed
                    d1 = d0 + max(3.0, 11.0 * (1.0 - sp_u))
                    x0, y0 = target_x + math.cos(ang) * d0, target_y + math.sin(ang) * d0
                    x1, y1 = target_x + math.cos(ang) * d1, target_y + math.sin(ang) * d1
                    sd.line([(x0, y0), (x1, y1)], fill=(*sp_col, sp_a), width=2 if sp_u < 0.4 else 1)

            # Clip smoothly before Trigun's torso so he stays razor-sharp against dark obsidian
            sa = np.array(shock_layer, dtype=np.float32)
            sa[:, :, 3] *= shock_x_mask
            shock_layer = Image.fromarray(sa.astype(np.uint8), mode="RGBA")
            frame.paste(shock_layer, (0, 0), shock_layer)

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

        # Composite Trigun sprite
        if mat_prog > 0.0:
            spr = apply_sprite_fx(gunslinger, t_global * 5.2, mat_map, mat_prog=mat_prog)
            frame.paste(spr, (spr_x, spr_y), spr)

            # Post-shot wink + big classic anime star flash
            if 0.0 <= wink_prog <= 1.0:
                draw_classic_anime_wink(draw, spr_x + eye_lx, spr_y + eye_ly, wink_prog)

        # High-arcing outlined spinning brass shell casing (pops clearly in obsidian space above head)
        if 0.0 <= casing_t <= 1.0:
            cx = int(spr_x + 196 - casing_t * 98)
            cy = int(barrel_y - 10 - 76 * math.sin(casing_t * math.pi) + casing_t * 62)
            if int(casing_t * 18) % 2 == 0:
                draw.rectangle([cx - 1, cy - 1, cx + 6, cy + 3], fill=(14, 8, 8))
                draw.rectangle([cx, cy, cx + 5, cy + 2], fill=GOLD_BRIGHT)
                draw.line([(cx + 1, cy), (cx + 4, cy)], fill=WHITE_HOT, width=1)
            else:
                draw.rectangle([cx - 1, cy - 1, cx + 3, cy + 6], fill=(14, 8, 8))
                draw.rectangle([cx, cy, cx + 2, cy + 5], fill=SOLAR_ORANGE)
                draw.point((cx + 1, cy + 1), fill=WHITE_HOT)

        # Target-lock reticle + telemetry callout bracket
        if reticle_alpha > 0.05:
            r_out = int(30 * reticle_scale)
            r_in = int(14 * reticle_scale)
            r_col = lerp_color(BG_TOP, SOLAR_ORANGE, reticle_alpha)
            g_col = lerp_color(BG_TOP, GOLD_BRIGHT, reticle_alpha)
            draw.ellipse([target_x - r_out, target_y - r_out, target_x + r_out, target_y + r_out], outline=r_col, width=2)
            draw.ellipse([target_x - r_in, target_y - r_in, target_x + r_in, target_y + r_in], outline=g_col, width=2)
            draw.line([(target_x - r_out - 10, target_y), (target_x + r_out + 10, target_y)], fill=r_col, width=1)
            draw.line([(target_x, target_y - r_out - 10), (target_x, target_y + r_out + 10)], fill=r_col, width=1)
            bx = max(410, target_x - 120)
            by = 114
            draw.line([(target_x - 20, target_y - 20), (bx + 42, by + 10), (bx + 24, by + 10)], fill=r_col, width=1)
            draw.rectangle([bx, by, bx + 20, by + 20], outline=g_col, width=1)
            draw.line([(bx + 10, by + 5), (bx + 10, by + 15)], fill=g_col, width=1)
            draw.line([(bx + 5, by + 10), (bx + 15, by + 10)], fill=g_col, width=1)

        # Beat 4: Dead-straight horizontal bullet & magma tracer beam (barrel_y == target_y)
        if beam_alpha > 0.05 and bullet_prog > 0.0:
            shot_y = barrel_y
            head_x = int(barrel_x + (target_x - barrel_x) * min(1.0, bullet_prog))
            outer_c = lerp_color(BG_TOP, SOLAR_ORANGE, beam_alpha)
            mid_c = lerp_color(BG_TOP, GOLD_BRIGHT, beam_alpha)
            core_c = lerp_color(BG_TOP, WHITE_HOT, beam_alpha)

            draw.line([(barrel_x, shot_y), (head_x, shot_y)], fill=outer_c, width=7)
            draw.line([(barrel_x, shot_y), (head_x, shot_y)], fill=mid_c, width=4)
            draw.line([(barrel_x, shot_y), (head_x, shot_y)], fill=core_c, width=2)

            if bullet_prog < 1.0:
                draw.rectangle([head_x - 10, shot_y - 3, head_x + 4, shot_y + 3], fill=WHITE_HOT, outline=GOLD_BRIGHT)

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

        # Wide curling pixel barrel smoke (organic multi-lobe S-curve puffs, never a stiff vertical bar)
        if smoke_t > 0.0:
            for p in range(7):
                pt = smoke_t - p * 0.13
                if 0.0 < pt < 1.0:
                    fade = 1.0 - max(0.0, (pt - 0.55) / 0.45)
                    if fade <= 0.08:
                        continue
                    drift_x = math.sin(pt * 7.2 + p * 1.15) * (9.0 + pt * 15.0) + pt * 24.0
                    sx = int(barrel_x + 3 + drift_x)
                    sy = int(barrel_y - 5 - pt * 62)
                    sr = 2 + int(pt * 4)
                    base_sc = SMOKE_LIGHT if pt < 0.28 else (SMOKE_MID if pt < 0.62 else SMOKE_DARK)
                    sc = lerp_color(BG_TOP, base_sc, fade)
                    # Layered offset pixel cluster for curling cloud shape
                    draw.rectangle([sx - sr, sy - max(1, sr - 1), sx + sr, sy + max(1, sr - 1)], fill=sc)
                    draw.rectangle([sx - sr + 2, sy - sr, sx + sr + 2, sy], fill=lerp_color(BG_TOP, SMOKE_MID, fade * 0.85))
                    if pt < 0.22:
                        ember_c = lerp_color(GOLD_BRIGHT, SMOKE_LIGHT, pt / 0.22)
                        draw.rectangle([sx - 1, sy - 1, sx + 1, sy + 1], fill=ember_c)

        # Bottom-right live HUD readouts
        if hud_alpha > 0.05:
            h_col = lerp_color(BG_BOT, GOLD_BRIGHT, hud_alpha)
            s_col = lerp_color(BG_BOT, SOLAR_ORANGE, hud_alpha)
            draw_pixel_text(draw, W - 38, 350, f"TOTAL COMMITS: {total_commits}", h_col, scale=2, align="right")
            draw_pixel_text(draw, W - 38, 374, f"PEAK DAY: {peak_day}", s_col, scale=2, align="right")
            draw_pixel_text(draw, W - 38, 398, f"STREAK: {streak_days} DAYS", h_col, scale=2, align="right")

        raw_frames.append(np.array(frame, dtype=np.uint8))
        durations.append(ms)
        return frame

    t = 0.0

    # BEAT 1 [00:00-00:02.1]: Flat dim surface -> bleak pulsating activation wave
    for k in range(28):
        u = k / 27.0
        wave = (u * 1.6) % 1.2 - 0.1
        render_frame(t, status_label="BOOTING", boot_wave=wave, ms=75)
        t += 0.075

    # BEAT 2 [00:02.1-00:04.35]: Full-deck tile wave ripple
    for k in range(30):
        u = k / 29.0
        render_frame(t, status_label="SCANNING", ripple_wave=-0.15 + u * 1.35, ms=75)
        t += 0.075

    # BEAT 3A [00:04.35-00:05.4]: Pixelated Trigun materializes on the far left
    for k in range(15):
        u = (k + 1) / 15.0
        render_frame(t, status_label="DEPLOYING", mat_prog=u, aim_dy=0.0, ms=70)
        t += 0.070

    # BEAT 3B [00:05.4-00:07.35]: Wider aim-scan sweep -> locks dead-level on target_y
    for k in range(26):
        u = k / 25.0
        scan_osc = math.sin(u * math.pi * 2.5) * 18.0 * (1.0 - u)
        cur_dy = max(-22.0, min(26.0, target_aim_dy * min(1.0, u * 1.3) + scan_osc))
        locked = u >= 0.62
        ret_a = 0.0
        ret_s = 1.5
        if locked:
            lu = (u - 0.62) / 0.38
            blink = 1.0 if int(lu * 8) not in (2, 5) else 0.35
            ret_a = blink
            ret_s = 1.65 - 0.65 * lu
        fr = render_frame(
            t,
            status_label="LOCKED" if locked else "AIMING",
            mat_prog=1.0,
            aim_dy=cur_dy,
            scan_laser_alpha=0.85,
            reticle_alpha=ret_a,
            reticle_scale=ret_s,
            ms=75,
        )
        if k == 25:
            debug_clean_frame = fr
        t += 0.075

    # BEAT 4A [00:07.35-00:07.94]: Dead-straight horizontal bullet shot, recoil & high shell casing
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
            shock_t=max(-1.0, (u - 0.42) * 0.32) if u >= 0.42 else -1.0,
            heatmap_alpha=max(0.0, (u - 0.55) * 0.5),
            casing_t=u * 0.46,
            ms=65,
        )
        t += 0.065

    # BEAT 4B [00:07.94-00:09.52]: Circular shockwave ring, sparks & live commit reveal
    for k in range(21):
        u = (k + 1) / 21.0
        if k == 4:
            peak_shock_idx = len(raw_frames)
        render_frame(
            t,
            status_label="ACTIVE",
            mat_prog=1.0,
            aim_dy=target_aim_dy,
            reticle_alpha=max(0.28, 1.0 - u * 0.72),
            bullet_prog=1.0,
            beam_alpha=max(0.0, 1.0 - u * 2.8),
            shock_t=0.18 + u * 0.82,
            heatmap_alpha=min(1.0, 0.25 + u * 1.1),
            hud_alpha=min(1.0, u * 1.5),
            smoke_t=u * 0.36,
            casing_t=0.46 + u * 0.62,
            ms=75,
        )
        t += 0.075

    # BEAT 4C [00:09.52-00:11.32]: Wide curling barrel smoke + BIG CLASSIC ANIME WINK FLASH
    for k in range(24):
        u = (k + 1) / 24.0
        w_prog = (k - 2) / 16.0 if 2 <= k <= 18 else -1.0
        if k == 10:
            peak_wink_idx = len(raw_frames)
        fr = render_frame(
            t,
            status_label="ACTIVE",
            mat_prog=1.0,
            aim_dy=target_aim_dy,
            reticle_alpha=0.26,
            heatmap_alpha=1.0,
            hud_alpha=1.0,
            smoke_t=0.36 + u * 1.15,
            wink_prog=w_prog,
            ms=75,
        )
        if k == 10:
            debug_wink_frame = fr
        t += 0.075

    # BEAT 5A [00:11.32-00:13.4]: Live breathing readable hold on real stats & heatmap
    for k in range(16):
        u = k / 15.0
        render_frame(
            t,
            status_label="ACTIVE",
            mat_prog=1.0,
            aim_dy=target_aim_dy,
            reticle_alpha=0.26,
            heatmap_alpha=1.0,
            hold_pulse=u * math.pi,
            hud_alpha=1.0,
            ms=130,
        )
        t += 0.130

    # BEAT 5B [00:13.4-00:14.4]: Smooth fade & clean pixel dissolve back to dim surface
    for k in range(14):
        rem = 1.0 - (k + 1) / 14.0
        render_frame(
            t,
            status_label="STANDBY",
            mat_prog=rem,
            aim_dy=target_aim_dy,
            reticle_alpha=0.26 * rem,
            heatmap_alpha=rem,
            hud_alpha=rem,
            ms=70,
        )
        t += 0.070

    # Hold 0.4s on clean dark frame for a crisp loop seam
    render_frame(t, status_label="STANDBY", ms=400)

    # Save zoomed side-by-side face verification image on local runs only
    if not TOKEN and debug_clean_frame is not None and debug_wink_frame is not None:
        gx = SPR_X0 + eye_lx
        gy = SPR_Y0 + eye_ly + int(round(target_aim_dy))
        box = (max(0, gx - 34), max(0, gy - 32), min(W, gx + 40), min(H, gy + 28))
        c1 = debug_clean_frame.crop(box).resize(((box[2] - box[0]) * 6, (box[3] - box[1]) * 6), Image.Resampling.NEAREST)
        c2 = debug_wink_frame.crop(box).resize(((box[2] - box[0]) * 6, (box[3] - box[1]) * 6), Image.Resampling.NEAREST)
        dbg = Image.new("RGB", (c1.width + c2.width + 6, c1.height), (255, 255, 255))
        dbg.paste(c1, (0, 0))
        dbg.paste(c2, (c1.width + 6, 0))
        dbg.save("debug_wink.png")
        print("Saved debug_wink.png (6x zoomed before/after wink check — do not commit).")

    # Shared 256-color master palette explicitly including peak shockwave & anime wink frames
    sample_idxs = sorted(set(list(np.linspace(0, len(raw_frames) - 1, 14, dtype=int)) + [peak_shock_idx, peak_wink_idx]))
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
