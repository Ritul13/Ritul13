import json
import math
import os
import sys
import urllib.request
from datetime import datetime, timezone
import numpy as np
from PIL import Image, ImageDraw

BASE_IMG_PATH = "trigun_base.png"
OUTPUT_PATH = "trigun_contrib.gif"
USERNAME = os.environ.get("GITHUB_USERNAME", "Ritul13")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

W, H = 800, 450
WEEKS = 36
ROWS = 7

# Magma Pixel HUD Palette
BG_DARK = (18, 11, 11)
GRID_LINE = (28, 17, 17)
BORDER_EMBER = (139, 46, 32)
TILE_EMPTY = (30, 17, 17)
TILE_BORDER = (62, 26, 20)
MAGMA_CRIMSON = (201, 40, 34)
SOLAR_ORANGE = (255, 106, 26)
GOLD_BRIGHT = (255, 213, 107)
WHITE_HOT = (255, 248, 224)
SMOKE_ASH = (135, 120, 115)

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


def fetch_github_stats(username, token):
    """Fetch real nightly contribution calendar via GitHub GraphQL API."""
    if not token:
        print("No GITHUB_TOKEN found — using local preview data.")
        rng = np.random.default_rng(13)
        grid = np.zeros((WEEKS, ROWS), dtype=int)
        for c in range(WEEKS):
            for r in range(ROWS):
                if rng.random() < 0.34:
                    grid[c, r] = int(rng.choice([1, 2, 3, 5, 8, 12]))
        grid[14, 3] = 22  # Peak day preview
        return grid, int(grid.sum()), 22, 14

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

    # Compute current/longest streak from all days
    all_days = [d["contributionCount"] for w in all_weeks for d in w["contributionDays"]]
    peak = max(all_days) if all_days else 0
    streak = 0
    for count in reversed(all_days):
        if count > 0:
            streak += 1
        elif streak > 0:
            break
    if streak == 0:
        # Fallback to longest streak if today has 0 commits yet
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
    """Create the clean dark obsidian HUD card background."""
    img = Image.new("RGB", (W, H), BG_DARK)
    draw = ImageDraw.Draw(img)
    # Subtle pixel grid backdrop
    for gx in range(0, W, 16):
        draw.line([(gx, 0), (gx, H)], fill=GRID_LINE)
    for gy in range(0, H, 16):
        draw.line([(0, gy), (W, gy)], fill=GRID_LINE)
    # Outer ember HUD frame
    draw.rounded_rectangle([14, 48, W - 14, H - 18], radius=8, outline=BORDER_EMBER, width=2)
    draw_pixel_text(draw, 32, 76, "RITUL13 // 6REBEL SINNER9", GOLD_BRIGHT, scale=3)
    return img


def extract_gunslinger(base_path):
    """Extract the kneeling Trigun gunslinger cleanly from the left side of trigun_base.png."""
    if not os.path.exists(base_path):
        sys.exit(f"Error: '{base_path}' not found. Save your Option 3 image as '{base_path}' first.")
    src = Image.open(base_path).convert("RGB").resize((W, H), Image.Resampling.NEAREST)
    # Left crop containing the kneeling gunslinger & full rifle barrel (stops cleanly before grid)
    crop = src.crop((20, 145, 392, 412))
    arr = np.array(crop, dtype=np.uint8)
    # Remove dark background pixels so we can composite with recoil & coat breeze
    dist_bg = np.sqrt(
        (arr[:, :, 0].astype(float) - 18.0) ** 2
        + (arr[:, :, 1].astype(float) - 11.0) ** 2
        + (arr[:, :, 2].astype(float) - 11.0) ** 2
    )
    alpha = np.where(dist_bg < 24.0, 0, 255).astype(np.uint8)
    rgba = np.dstack([arr, alpha])
    return Image.fromarray(rgba, mode="RGBA")


def apply_coat_ripple(sprite_rgba, phase):
    """Subtle 1-2px wind ripple along the bottom-left trailing crimson coat."""
    arr = np.array(sprite_rgba)
    out = arr.copy()
    shift = int(round(math.sin(phase) * 1.5))
    if shift != 0:
        # Lower-left coat tail zone
        y0, y1 = 185, 255
        x0, x1 = 5, 110
        out[y0:y1, x0:x1] = np.roll(arr[y0:y1, x0:x1], shift, axis=1)
    return Image.fromarray(out, mode="RGBA")


def draw_wink(draw, offset_x, offset_y, glint=False):
    """Draw a sharp horizontal pixel wink over the right-facing eye behind the yellow glasses."""
    ex = 172 + offset_x
    ey = 212 + offset_y
    # Warm skin/lens tone lid + crisp dark wink line
    draw.rectangle([ex - 5, ey - 3, ex + 5, ey + 2], fill=(230, 185, 95))
    draw.line([(ex - 5, ey), (ex + 5, ey)], fill=(25, 14, 14), width=2)
    if glint:
        # 1-pixel incandescent gold glint off the glasses corner
        draw.rectangle([ex + 4, ey - 4, ex + 6, ey - 2], fill=WHITE_HOT)
        draw.point((ex + 5, ey - 6), fill=GOLD_BRIGHT)
        draw.point((ex + 8, ey - 3), fill=GOLD_BRIGHT)


def tile_color_for_count(count, peak):
    if count <= 0:
        return TILE_EMPTY
    ratio = count / max(peak, 1)
    if ratio < 0.30:
        return MAGMA_CRIMSON
    if ratio < 0.68:
        return SOLAR_ORANGE
    return GOLD_BRIGHT


def main():
    grid, total_commits, peak_day, streak_days = fetch_github_stats(USERNAME, TOKEN)
    base_hud = build_base_canvas()
    gunslinger = extract_gunslinger(BASE_IMG_PATH)

    # Locate peak tile in front of the barrel (right half) so the shot always fires forward
    right_slice = grid[18:, :]
    if right_slice.max() > 0:
        rc, rr = np.unravel_index(np.argmax(right_slice), right_slice.shape)
        peak_c, peak_r = int(rc + 18), int(rr)
    else:
        peak_c, peak_r = WEEKS - 5, 3

    # Grid geometry (strictly to the right of the barrel tip, zero overlap)
    GRID_X0 = 42
    GRID_Y0 = 152
    CELL = 16
    GAP = 4
    PITCH = CELL + GAP

    barrel_x, barrel_y = 390, 224
    target_x = GRID_X0 + int(peak_c) * PITCH + CELL // 2
    target_y = GRID_Y0 + int(peak_r) * PITCH + CELL // 2

    raw_frames = []
    durations = []

    def render_frame(
        t_global,
        recoil_x=0,
        beam_prog=0.0,
        beam_alpha=0.0,
        reticle_alpha=0.0,
        reticle_scale=1.0,
        ignite_prog=0.0,
        hud_alpha=0.0,
        smoke_t=0.0,
        casing_t=-1.0,
        is_winking=False,
        wink_glint=False,
        ms=75,
    ):
        frame = base_hud.copy()
        draw = ImageDraw.Draw(frame)

        # Top-right 3 status indicator squares pulsing left-to-right
        active_sq = int(t_global * 3.0) % 3
        for i in range(3):
            sx = W - 64 + i * 14
            sy = 64
            col = SOLAR_ORANGE if i == active_sq else BORDER_EMBER
            draw.rectangle([sx, sy, sx + 8, sy + 8], fill=col)

        # Draw contribution grid
        for c in range(WEEKS):
            for r in range(ROWS):
                x0 = GRID_X0 + c * PITCH
                y0 = GRID_Y0 + r * PITCH
                count = int(grid[c, r])
                # Shockwave distance from target reticle
                dist = math.hypot(c - peak_c, r - peak_r) / max(WEEKS, 1)
                lit = 0.0
                if ignite_prog > 0.0 and count > 0:
                    lit = max(0.0, min(1.0, (ignite_prog - dist * 0.75) * 4.0))

                base_col = tile_color_for_count(count, peak_day)
                fill_col = lerp_color(TILE_EMPTY, base_col, lit)
                border_col = lerp_color(TILE_BORDER, GOLD_BRIGHT, lit * 0.65)
                draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=fill_col, outline=border_col)

        # Composite gunslinger with subtle coat wind ripple & recoil
        spr = apply_coat_ripple(gunslinger, t_global * 5.0)
        frame.paste(spr, (20 + recoil_x, 145), spr)

        if is_winking:
            draw_wink(draw, recoil_x, 0, glint=wink_glint)

        # Ejected 3x1 brass shell casing arc
        if 0.0 <= casing_t <= 1.0:
            cx = int(205 - casing_t * 65)
            cy = int(222 - 48 * math.sin(casing_t * math.pi) + casing_t * 95)
            if int(casing_t * 16) % 2 == 0:
                draw.rectangle([cx, cy, cx + 4, cy + 1], fill=GOLD_BRIGHT)
            else:
                draw.rectangle([cx, cy, cx + 1, cy + 4], fill=SOLAR_ORANGE)

        # Target-lock reticle
        if reticle_alpha > 0.05:
            r_out = int(28 * reticle_scale)
            r_in = int(14 * reticle_scale)
            r_col = lerp_color(BG_DARK, SOLAR_ORANGE, reticle_alpha)
            g_col = lerp_color(BG_DARK, GOLD_BRIGHT, reticle_alpha)
            draw.ellipse([target_x - r_out, target_y - r_out, target_x + r_out, target_y + r_out], outline=r_col, width=2)
            draw.ellipse([target_x - r_in, target_y - r_in, target_x + r_in, target_y + r_in], outline=g_col, width=2)
            draw.line([(target_x - r_out - 10, target_y), (target_x + r_out + 10, target_y)], fill=r_col, width=1)
            draw.line([(target_x, target_y - r_out - 10), (target_x, target_y + r_out + 10)], fill=r_col, width=1)

        # Molten beam & muzzle flash
        if beam_alpha > 0.05 and beam_prog > 0.0:
            bx_end = int(barrel_x + (target_x - barrel_x) * beam_prog)
            by_end = int(barrel_y + (target_y - barrel_y) * beam_prog)
            outer_c = lerp_color(BG_DARK, SOLAR_ORANGE, beam_alpha)
            core_c = lerp_color(BG_DARK, WHITE_HOT, beam_alpha)
            draw.line([(barrel_x + recoil_x, barrel_y), (bx_end, by_end)], fill=outer_c, width=7)
            draw.line([(barrel_x + recoil_x, barrel_y), (bx_end, by_end)], fill=core_c, width=3)
            # Muzzle flash
            mf_r = int(12 * beam_alpha)
            draw.ellipse(
                [barrel_x + recoil_x - mf_r, barrel_y - mf_r, barrel_x + recoil_x + mf_r, barrel_y + mf_r],
                fill=core_c,
                outline=outer_c,
            )

        # Curling pixel barrel smoke after the shot
        if smoke_t > 0.0:
            for p in range(5):
                pt = smoke_t - p * 0.14
                if 0.0 < pt < 1.0:
                    sx = int(barrel_x + 4 + math.sin(pt * 7.0 + p) * 6 + pt * 10)
                    sy = int(barrel_y - 4 - pt * 46)
                    sr = 2 + int(pt * 4)
                    sc = lerp_color(SMOKE_ASH, BG_DARK, pt)
                    draw.rectangle([sx - sr, sy - sr, sx + sr, sy + sr], fill=sc)

        # Bottom-right live HUD readouts
        if hud_alpha > 0.05:
            h_col = lerp_color(BG_DARK, GOLD_BRIGHT, hud_alpha)
            s_col = lerp_color(BG_DARK, SOLAR_ORANGE, hud_alpha)
            draw_pixel_text(draw, W - 34, 344, f"TOTAL COMMITS: {total_commits}", h_col, scale=2, align="right")
            draw_pixel_text(draw, W - 34, 368, f"PEAK DAY: {peak_day}", s_col, scale=2, align="right")
            draw_pixel_text(draw, W - 34, 392, f"STREAK: {streak_days} DAYS", h_col, scale=2, align="right")

        raw_frames.append(np.array(frame, dtype=np.uint8))
        durations.append(ms)

    # BEAT 1: Quiet Aim (10 frames, ~0.85s)
    for k in range(10):
        render_frame(k * 0.085, ms=85)

    # BEAT 2: Target Lock double-blink & ring tighten (10 frames, ~0.80s)
    for k in range(10):
        u = k / 9.0
        blink = 1.0 if (k not in (3, 6)) else 0.35
        render_frame(0.85 + k * 0.08, reticle_alpha=blink, reticle_scale=1.6 - 0.6 * u, ms=80)

    # BEAT 3: The Shot, Recoil & Shell Casing (7 frames, ~0.49s)
    for k in range(7):
        u = (k + 1) / 7.0
        rec = -4 if k < 3 else (-2 if k < 5 else 0)
        render_frame(
            1.65 + k * 0.07,
            recoil_x=rec,
            beam_prog=min(1.0, u * 1.8),
            beam_alpha=1.0,
            reticle_alpha=1.0,
            ignite_prog=max(0.0, (u - 0.35) * 0.9),
            casing_t=u * 0.55,
            ms=70,
        )

    # BEAT 4: Live Heatmap Ignition & HUD Snap-In (14 frames, ~1.12s)
    for k in range(14):
        u = (k + 1) / 14.0
        render_frame(
            2.14 + k * 0.08,
            beam_prog=1.0,
            beam_alpha=max(0.0, 1.0 - u * 1.6),
            reticle_alpha=max(0.25, 1.0 - u * 0.6),
            ignite_prog=0.55 + u * 0.95,
            hud_alpha=min(1.0, u * 1.5),
            smoke_t=u * 0.45,
            casing_t=0.55 + u * 0.65,
            ms=80,
        )

    # BEAT 5: Barrel Smoke + Post-Shot Wink & Gold Lens Glint (14 frames, ~1.26s)
    for k in range(14):
        u = (k + 1) / 14.0
        winking = 3 <= k <= 9
        glint = 5 <= k <= 7
        render_frame(
            3.26 + k * 0.09,
            reticle_alpha=0.25,
            ignite_prog=1.5,
            hud_alpha=1.0,
            smoke_t=0.45 + u * 0.95,
            is_winking=winking,
            wink_glint=glint,
            ms=90,
        )

    # BEAT 6A: Crisp Readable Hold (2.2s)
    render_frame(4.60, reticle_alpha=0.2, ignite_prog=1.5, hud_alpha=1.0, ms=2200)

    # BEAT 6B: Smooth Ember Reset back to dark grid (10 frames, ~0.85s)
    for k in range(10):
        rem = 1.0 - (k + 1) / 10.0
        render_frame(6.80 + k * 0.085, reticle_alpha=0.2 * rem, ignite_prog=1.5 * rem, hud_alpha=rem, ms=85)

    # Shared 256-color master palette for crisp pixels & small file size
    sample_idxs = np.linspace(0, len(raw_frames) - 1, 8, dtype=int)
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
