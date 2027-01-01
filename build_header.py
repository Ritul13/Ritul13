from collections import deque
import math
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

GUARD_PATH = "deserter_guard.png"
DOWN_PATH = "deserter_down.png"
UP_PATH = "deserter_up.png"
BANNER_PATH = "banner_led_title.png"
BANNER_FALLBACK = "banner_clean.png"
OUTPUT_PATH = "header_unified.gif"

W, H = 800, 280
TILE = 5  # 800x280 -> exact 160x56 5x5 LED tile matrix

# Magma Wasteland + Electric Cyan-Edge Unified HUD Palette
OBSIDIAN = (10, 8, 10)
BG_TOP = (10, 8, 10)
BG_BOT = (22, 9, 12)
PANEL_BG = (11, 8, 10)
GRID_LINE = (20, 11, 14)
BORDER_DIM = (72, 26, 20)
BORDER_EMBER = (148, 48, 30)
MAGMA_CRIMSON = (216, 42, 34)
SOLAR_ORANGE = (255, 106, 26)
GOLD_BRIGHT = (255, 218, 116)
CYAN_EDGE = (56, 224, 255)
ICE_WHITE = (228, 250, 255)
TEXT_MUTED = (206, 178, 162)
HUD_DIM_TEXT = (148, 102, 88)

# Crisp 5x7 micro-pixel font (kept off the 5px grout for razor-sharp HUD telemetry & taglines)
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
    """Guarantee strict (H, W, 1) broadcast shape for any 2D mask (prevents shape bugs)."""
    assert mask_2d.ndim == 2, f"Expected 2D mask, got shape {mask_2d.shape}"
    return mask_2d[:, :, None]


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


def apply_shake(arr, dx, dy):
    """Artifact-free micro-recoil frame shift (pads exposed 1-2px edge with pure obsidian)."""
    dx, dy = int(round(dx)), int(round(dy))
    if dx == 0 and dy == 0:
        return arr
    out = np.empty_like(arr)
    out[:] = OBSIDIAN
    h, w = arr.shape[:2]
    src_y0 = max(0, -dy)
    src_y1 = min(h, h - dy)
    src_x0 = max(0, -dx)
    src_x1 = min(w, w - dx)
    dst_y0 = max(0, dy)
    dst_y1 = dst_y0 + (src_y1 - src_y0)
    dst_x0 = max(0, dx)
    dst_x1 = dst_x0 + (src_x1 - src_x0)
    out[dst_y0:dst_y1, dst_x0:dst_x1] = arr[src_y0:src_y1, src_x0:src_x1]
    return out


def wipe_corner_sparkle(rgb_arr, bg_rgb):
    out = rgb_arr.copy()
    h, w = out.shape[:2]
    y0, x0 = int(h * 0.78), int(w * 0.78)
    roi = out[y0:, x0:].astype(float)
    sat = roi.max(axis=2) - roi.min(axis=2)
    val = roi.max(axis=2)
    sparkle = (sat < 22.0) & (val < 185.0)
    out[y0:, x0:][sparkle] = np.clip(bg_rgb, 0, 255).astype(np.uint8)
    return out


def load_individual_pose(path, target_h=244):
    """Load 1:1 5x5 deserter sprite, clean obsidian backdrop, and apply crisp micro-pixel sharpening."""
    if not os.path.exists(path):
        sys.exit(f"Error: '{path}' not found in {os.getcwd()}.")
    arr = np.array(Image.open(path).convert("RGBA"), dtype=np.uint8)
    h, w = arr.shape[:2]

    corners = np.array([arr[4, 4, :3], arr[4, -5, :3], arr[-5, 4, :3]], dtype=float)
    bg_rgb = np.median(corners, axis=0)
    arr[:, :, :3] = wipe_corner_sparkle(arr[:, :, :3], bg_rgb)

    rgb = arr[:, :, :3].astype(float)
    dist = np.abs(rgb - bg_rgb).max(axis=2)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    bg_cand = (dist < 22.0) & (sat < 20.0) & (rgb.max(axis=2) < 48.0)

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

    alpha = np.where(is_bg, 0, 255).astype(np.uint8)
    a_soft = np.array(Image.fromarray(alpha, mode="L").filter(ImageFilter.GaussianBlur(radius=0.75)), dtype=np.uint8)
    arr[:, :, 3] = np.where(is_bg, np.minimum(a_soft, 62), np.maximum(a_soft, 236))

    pil = Image.fromarray(arr, mode="RGBA")
    scale = target_h / max(pil.height, 1)
    nw = max(1, int(round(pil.width * scale)))
    resized = pil.resize((nw, target_h), Image.Resampling.LANCZOS)

    # Subtle micro-pixel edge sharpening on RGB only so armor tiles, vents & goggles stay razor-detailed!
    r_ch, g_ch, b_ch, a_ch = resized.split()
    rgb_sharp = Image.merge("RGB", (r_ch, g_ch, b_ch)).filter(
        ImageFilter.UnsharpMask(radius=0.8, percent=55, threshold=2)
    )
    sr, sg, sb = rgb_sharp.split()
    out = Image.merge("RGBA", (sr, sg, sb, a_ch))

    oa = np.array(out, dtype=np.uint8)
    fade_h = 7
    ramp = np.linspace(1.0, 0.0, fade_h)[:, None]
    oa[-fade_h:, :, 3] = (oa[-fade_h:, :, 3].astype(float) * ramp).astype(np.uint8)
    return Image.fromarray(oa, mode="RGBA")


def load_led_banner(max_w=476, max_h=170):
    use_path = BANNER_PATH if os.path.exists(BANNER_PATH) else BANNER_FALLBACK
    if not os.path.exists(use_path):
        sys.exit(f"Error: Neither '{BANNER_PATH}' nor '{BANNER_FALLBACK}' found.")
    is_fallback = (use_path == BANNER_FALLBACK)

    arr = np.array(Image.open(use_path).convert("RGB"), dtype=np.uint8)
    h, w = arr.shape[:2]
    corners = np.array([arr[4, 4], arr[4, -5], arr[-5, 4]], dtype=float)
    bg_rgb = np.median(corners, axis=0)
    arr = wipe_corner_sparkle(arr, bg_rgb)

    energy = np.abs(arr.astype(float) - bg_rgb).max(axis=2)
    ys, xs = np.where(energy > 22.0)
    if len(xs) < 100:
        sys.exit(f"Error: Could not detect lettering inside '{use_path}'.")

    pad_x, pad_y = max(8, int(w * 0.015)), max(8, int(h * 0.02))
    y0, y1 = max(0, int(ys.min()) - pad_y), min(h, int(ys.max()) + pad_y)
    x0, x1 = max(0, int(xs.min()) - pad_x), min(w, int(xs.max()) + pad_x)

    crop = Image.fromarray(arr[y0:y1, x0:x1], mode="RGB")
    scale = min(max_w / crop.width, max_h / crop.height)
    nw = max(TILE, (int(round(crop.width * scale)) // TILE) * TILE)
    nh = max(TILE, (int(round(crop.height * scale)) // TILE) * TILE)
    lit_pil = crop.resize((nw, nh), Image.Resampling.LANCZOS).filter(
        ImageFilter.UnsharpMask(radius=0.7, percent=45, threshold=2)
    )
    lit_rgb = np.array(lit_pil, dtype=np.uint8)

    if is_fallback:
        tw, th = nw // TILE, nh // TILE
        blk = np.array(Image.fromarray(lit_rgb, mode="RGB").resize((tw, th), Image.Resampling.BOX), dtype=np.uint8)
        lit_rgb = np.repeat(np.repeat(blk, TILE, axis=0), TILE, axis=1)
        yy_b, xx_b = np.mgrid[0:nh, 0:nw]
        grout = (yy_b % TILE == 0) | (xx_b % TILE == 0)
        lit_rgb[grout] = (lit_rgb[grout].astype(float) * 0.25).astype(np.uint8)

    lum = lit_rgb.max(axis=2).astype(float)
    bg_cand = lum < 22.0
    is_bg = np.zeros((nh, nw), dtype=bool)
    q = deque()
    for x in range(nw):
        for y in (0, nh - 1):
            if bg_cand[y, x] and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))
    for y in range(nh):
        for x in (0, nw - 1):
            if bg_cand[y, x] and not is_bg[y, x]:
                is_bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < nh and 0 <= nx < nw and not is_bg[ny, nx] and bg_cand[ny, nx]:
                is_bg[ny, nx] = True
                q.append((ny, nx))

    solid_a = np.where(is_bg, 0.0, 1.0)
    soft_a = np.array(
        Image.fromarray((solid_a * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.85)),
        dtype=float,
    ) / 255.0
    glow_a = np.clip((lum - 14.0) / 52.0, 0.0, 1.0)
    alpha = np.clip(np.maximum(np.where(is_bg, glow_a * 0.85, solid_a), soft_a * 0.75), 0.0, 1.0)

    gray = 0.299 * lit_rgb[:, :, 0] + 0.587 * lit_rgb[:, :, 1] + 0.114 * lit_rgb[:, :, 2]
    gx_e = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy_e = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    edges = np.clip((gx_e + gy_e) * 0.48, 0.0, 82.0)
    dark_base = np.stack([
        np.clip(gray * 0.19 + edges * 0.36 + 7.0, 0, 255),
        np.clip(gray * 0.16 + edges * 0.24 + 5.0, 0, 255),
        np.clip(gray * 0.18 + edges * 0.24 + 6.0, 0, 255),
    ], axis=2)

    row_mass = (lum > 48).mean(axis=1)
    search_a, search_b = int(nh * 0.40), int(nh * 0.56)
    row_split = search_a + int(np.argmin(row_mass[search_a:search_b]))
    print(f"Loaded LED banner '{use_path}' -> {nw}x{nh}px (exact 6REBEL/SINNER9 split at y={row_split}).")
    return lit_rgb.astype(float), dark_base, m3(alpha), row_split


def find_two_eye_slits(mask_bool, brightness_map):
    h, w = mask_bool.shape
    visited = np.zeros((h, w), dtype=bool)
    comps = []
    ys, xs = np.where(mask_bool)
    for y0, x0 in zip(ys, xs):
        if visited[y0, x0]:
            continue
        q = deque([(int(y0), int(x0))])
        visited[y0, x0] = True
        pixels = []
        while q:
            cy, cx = q.popleft()
            pixels.append((cy, cx))
            for ny in (cy - 1, cy, cy + 1):
                for nx in (cx - 1, cx, cx + 1):
                    if 0 <= ny < h and 0 <= nx < w and mask_bool[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))
        if 3 <= len(pixels) <= 180:
            arr_p = np.array(pixels, dtype=float)
            cx_m, cy_m = float(arr_p[:, 1].mean()), float(arr_p[:, 0].mean())
            score = sum(float(brightness_map[py, px]) for py, px in pixels)
            comps.append((pixels, cx_m, cy_m, score))

    chosen = []
    best_pair_score = -1.0
    for i in range(len(comps)):
        for j in range(i + 1, len(comps)):
            _, x1, y1, s1 = comps[i]
            _, x2, y2, s2 = comps[j]
            dx, dy = abs(x1 - x2), abs(y1 - y2)
            if 7.0 <= dx <= 46.0 and dy <= 12.0:
                pair_score = (s1 + s2) / (1.0 + dy * 0.25)
                if pair_score > best_pair_score:
                    best_pair_score = pair_score
                    chosen = [comps[i], comps[j]]

    if not chosen:
        comps.sort(key=lambda c: c[3], reverse=True)
        chosen = comps[:2]

    out = np.zeros((h, w), dtype=bool)
    info = []
    for pixels, cx_m, cy_m, _ in chosen:
        for py, px in pixels:
            out[py, px] = True
        info.append((round(cx_m, 1), round(cy_m, 1), len(pixels)))
    return out, info


def analyze_guard_features(guard_rgba, gx, gy):
    """
    Surgical feature isolation on deserter_guard.png:
      - Strictly 2 visor eye slits (zero goggle/brow bleed)
      - Signed katana geometry: s_perp < 0 is UPPER-LEFT flame spine, s_perp > 0 is LOWER-RIGHT cyan/air edge
      - 100% clean cold-steel uncharged blade (zero crimson spine residue, chest lightning cooled without holes)
      - Dedicated flame-flicker & breathing cyber-circuit masks for living motion
    """
    g_arr = np.array(guard_rgba, dtype=np.uint8)
    gh, gw = g_arr.shape[:2]
    gr = g_arr[:, :, 0].astype(float)
    gg = g_arr[:, :, 1].astype(float)
    gb = g_arr[:, :, 2].astype(float)
    ga = g_arr[:, :, 3]
    gyy, gxx = np.mgrid[0:gh, 0:gw]

    # 1. Strict 2-eye visor band
    eye_band = (
        (gxx >= int(gw * 0.36)) & (gxx <= int(gw * 0.68))
        & (gyy >= int(gh * 0.22)) & (gyy <= int(gh * 0.36))
    )
    raw_eyes = eye_band & (ga > 180) & (gr > 190) & (gg > 95) & ((gr - gb) > 75)
    eyes_2, eye_info = find_two_eye_slits(raw_eyes, gr + gg)
    if len(eye_info) < 2:
        raw_eyes = eye_band & (ga > 150) & (gr > 165) & (gg > 78) & ((gr - gb) > 55)
        eyes_2, eye_info = find_two_eye_slits(raw_eyes, gr + gg)

    stage_eyes = np.zeros((H, W), dtype=np.uint8)
    if eyes_2.any():
        stage_eyes[gy : gy + gh, gx : gx + gw] = np.where(eyes_2, 255, 0).astype(np.uint8)
        eys, exs = np.where(stage_eyes > 0)
        eye_x, eye_y = int(round(exs.mean())), int(round(eys.mean()))
        e_img = Image.fromarray(stage_eyes, mode="L")
        visor_core = np.array(e_img, dtype=float) / 255.0
        visor_halo = np.clip(np.array(e_img.filter(ImageFilter.GaussianBlur(radius=2.2)), dtype=float) / 255.0 * 1.32, 0.0, 1.0)
        print(f"Isolated {len(eye_info)} crisp visor eye slits (local: {eye_info}) -> stage ({eye_x},{eye_y}).")
    else:
        eye_x, eye_y = gx + int(gw * 0.52), gy + int(gh * 0.29)
        yy, xx = np.mgrid[0:H, 0:W]
        visor_core = np.zeros((H, W), dtype=float)
        for ox in (-7, 7):
            visor_core = np.maximum(visor_core, np.exp(-(((xx - (eye_x + ox)) ** 2) / 5.5 + ((yy - eye_y) ** 2) / 2.2)))
        visor_halo = np.clip(
            np.array(Image.fromarray((visor_core * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=2.2)), dtype=float) / 255.0 * 1.3,
            0.0, 1.0,
        )

    # 2. Auto-track exact katana hilt -> tip axis via bright cyan cutting edge tiles
    cyan_pix = (ga > 140) & (gb > 135) & (gg > 110) & ((gb - gr) > 24) & (gxx > gw * 0.36)
    cys, cxs = np.where(cyan_pix)
    if len(cxs) >= 15:
        pts = np.column_stack([cxs.astype(float), cys.astype(float)])
        mean_pt = pts.mean(axis=0)
        centered = pts - mean_pt
        cov = np.cov(centered.T)
        evals, evecs = np.linalg.eigh(cov)
        axis = evecs[:, int(np.argmax(evals))]
        if axis[0] - axis[1] < 0:
            axis = -axis
        proj = centered @ axis
        p_lo, p_hi = np.percentile(proj, [2, 98])
        hilt_pt = mean_pt + axis * p_lo
        tip_pt = mean_pt + axis * p_hi
        hx, hy = float(hilt_pt[0]), float(hilt_pt[1])
        tx, ty = float(tip_pt[0]), float(tip_pt[1])
        print(f"Auto-tracked cyan blade edge: hilt=({hx:.1f},{hy:.1f}) -> tip=({tx:.1f},{ty:.1f}) ({len(cxs)} cyan px).")
    else:
        hx, hy = gw * 0.40, gh * 0.80
        tx, ty = gw * 0.94, gh * 0.16

    vx, vy = tx - hx, ty - hy
    vlen2 = max(1.0, vx * vx + vy * vy)
    vlen = math.sqrt(vlen2)
    u_blade = ((gxx - hx) * vx + (gyy - hy) * vy) / vlen2
    s_perp = ((gxx - hx) * (-vy) + (gyy - hy) * vx) / vlen

    # Hard protection box around hood, goggles, visor mask & neck scarf
    head_protect = (gxx <= gw * 0.615) & (gyy <= gh * 0.455)

    cyan_or_ice = ((gb - gr) > 16) & (gb > 95) & (gg > 80)
    hot_white = (gr > 205) & (gg > 198) & (gb > 170)
    crimson_or_fire = ((gr - gb) > 16) & (gr > 32) & (gr >= gg * 0.92)
    bright_lightning = ((gr - gb) > 48) & (gr > 165) & (gg > 92)
    any_blade_fx = cyan_or_ice | hot_white | crimson_or_fire

    # Physical katana steel corridor: cyan edge (+4.5) to orange inner spine (-9.0)
    on_blade_u = (u_blade >= -0.02) & (u_blade <= 1.04) & (ga > 18)
    raw_core = on_blade_u & (~head_protect) & (s_perp >= -9.0) & (s_perp <= 4.5) & any_blade_fx
    raw_cyan_edge = on_blade_u & (~head_protect) & (s_perp >= -4.5) & (s_perp <= 5.0) & (cyan_or_ice | hot_white)

    # Open-air zones around the blade (completely clear of hood, scarf, chest, and arms)
    open_air_upper = (~head_protect) & (gxx > gw * 0.59) & (gyy < gh * 0.56)
    open_air_right = (~head_protect) & (gxx > gw * 0.71) & (s_perp > 4.2)
    outside_steel = (s_perp < -8.4) | (s_perp > 4.2)

    raw_outer_erase = (
        (u_blade >= 0.08) & (u_blade <= 1.15) & (ga > 12)
        & outside_steel
        & (
            (open_air_upper & (s_perp >= -56.0) & (s_perp <= 38.0) & any_blade_fx)
            | (open_air_right & (s_perp <= 46.0) & any_blade_fx)
        )
    )
    raw_flames = (
        (u_blade >= 0.28) & (u_blade <= 1.08) & (ga > 22)
        & open_air_upper & (s_perp < -7.5) & (s_perp >= -56.0) & crimson_or_fire
    )
    raw_armor_bolts = (
        (u_blade >= 0.02) & (u_blade <= 0.65) & (ga > 30)
        & (~head_protect) & (~open_air_upper) & (~open_air_right)
        & outside_steel & (s_perp >= -30.0) & (s_perp <= 34.0)
        & bright_lightning
    )
    raw_armor_circuits = (
        (gxx < gw * 0.44) & (gyy > gh * 0.36) & (ga > 150)
        & (gr > 180) & (gg > 78) & ((gr - gb) > 72)
    )

    core_mask = np.array(
        Image.fromarray(np.where(raw_core, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.55)),
        dtype=float,
    ) / 255.0
    cyan_mask = np.array(
        Image.fromarray(np.where(raw_cyan_edge, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.55)),
        dtype=float,
    ) / 255.0
    outer_erase = np.array(
        Image.fromarray(np.where(raw_outer_erase, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(radius=0.6)),
        dtype=float,
    ) / 255.0
    outer_erase = np.clip(outer_erase * (1.0 - core_mask * 1.45), 0.0, 1.0)
    outer_erase[head_protect] = 0.0

    flame_mask = np.array(
        Image.fromarray(np.where(raw_flames, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.5)),
        dtype=float,
    ) / 255.0
    armor_bolts_mask = np.array(
        Image.fromarray(np.where(raw_armor_bolts, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.5)),
        dtype=float,
    ) / 255.0
    armor_circuits_mask = np.array(
        Image.fromarray(np.where(raw_armor_circuits, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.8)),
        dtype=float,
    ) / 255.0

    head_soft = np.array(
        Image.fromarray(np.where(head_protect, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=4.0)),
        dtype=float,
    ) / 255.0
    bloom_mask = np.clip(
        np.array(Image.fromarray(np.where(raw_core, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=4.6)), dtype=float) / 255.0 * 1.35,
        0.0, 1.0,
    ) * (1.0 - head_soft)

    return {
        "eye_center": (eye_x, eye_y),
        "visor_core": visor_core,
        "visor_halo": visor_halo,
        "guard_rgba_f": g_arr.astype(float),
        "u_blade": np.clip(u_blade, 0.0, 1.0),
        "s_perp": s_perp,
        "core_mask": core_mask,
        "cyan_mask": cyan_mask,
        "outer_erase": outer_erase,
        "flame_mask": flame_mask,
        "armor_bolts_mask": armor_bolts_mask,
        "armor_circuits_mask": armor_circuits_mask,
        "bloom_mask": bloom_mask,
        "hilt_local": (hx, hy),
        "tip_local": (tx, ty),
    }


def render_electric_guard_sprite(feats, charge_u, t_global, pulse_boost=0.0, glint_u=-1.0):
    """
    Living 5x5 katana & cyber-armor shader (100% shape-safe via m3()):
      - Uncharged: crisp cold silver-steel blade + metallic glint, zero crimson spine residue.
      - Charged: high-contrast traveling pale ice-white & cyan voltage waves, animated flame spine,
                 and breathing shoulder rune & forearm cybernetic circuits.
    """
    arr = feats["guard_rgba_f"].copy()
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3]

    u_map = feats["u_blade"]
    s_perp = feats["s_perp"]
    core = feats["core_mask"]
    cyan_m = feats["cyan_mask"]
    outer_erase = feats["outer_erase"]
    flames = feats["flame_mask"]
    armor_bolts = feats["armor_bolts_mask"]
    circuits = feats["armor_circuits_mask"]

    active = smoothstep_arr((charge_u - u_map + 0.08) / 0.12)
    inactive = 1.0 - active

    # 1. Erase open-air crimson flames, sparks & upper lightning where uncharged
    alpha = alpha * (1.0 - outer_erase * inactive)

    # 2. Cool lower chest-overlapping lightning bolts down to dark armor charcoal where uncharged
    if charge_u < 1.05:
        bm = m3(armor_bolts * inactive * 0.86)
        rgb = rgb * (1.0 - bm) + np.array([28.0, 24.0, 26.0])[None, None, :] * bm

    # 3. Crisp cold silver-slate steel on uncharged physical blade (keeps 5x5 grout lines crisp!)
    val = rgb.max(axis=2)
    tile_lit = smoothstep_arr((val - 34.0) / 76.0)
    edge_hi = 0.56 + 0.44 * cyan_m
    glint = np.exp(-((u_map - glint_u) ** 2) / 0.0075) * 90.0 if 0.0 <= glint_u <= 1.05 else 0.0
    cold_steel = np.stack([
        np.clip((110.0 * edge_hi + glint) * tile_lit + 14.0 * (1.0 - tile_lit), 0, 255),
        np.clip((122.0 * edge_hi + glint * 1.05) * tile_lit + 14.0 * (1.0 - tile_lit), 0, 255),
        np.clip((145.0 * edge_hi + glint * 1.15) * tile_lit + 18.0 * (1.0 - tile_lit), 0, 255),
    ], axis=2)
    steel_m = m3(core * inactive)
    rgb = rgb * (1.0 - steel_m) + cold_steel * steel_m

    # 4. Living electric surges + animated licking flame tiles when charged
    if charge_u > -0.05:
        surge1 = (0.5 + 0.5 * np.sin((u_map * 4.8 - t_global * 6.8) * math.pi)) ** 4.2
        surge2 = (0.5 + 0.5 * np.sin((u_map * 12.5 - t_global * 13.8) * math.pi)) ** 4.8
        front_flash = np.exp(-((u_map - charge_u) ** 2) / 0.005) if charge_u < 1.04 else 0.0

        peak_env = np.clip(surge1 * 1.05 + surge2 * 0.8 + front_flash + pulse_boost * 0.9, 0.0, 1.0)
        trough_dim = m3(core * active * (1.0 - peak_env) * 0.34)
        rgb = rgb * (1.0 - trough_dim)

        cyan_boost = m3(cyan_m * active * (0.24 + 0.72 * surge1 + 0.50 * pulse_boost))
        ice_boost = m3(core * active * tile_lit * (0.78 * (surge1 ** 1.3) + 0.58 * surge2 + 1.05 * front_flash + 0.65 * pulse_boost))
        rgb += cyan_boost * np.array([28.0, 108.0, 145.0])[None, None, :]
        rgb += ice_boost * np.array([118.0, 168.0, 192.0])[None, None, :]

        # Animated licking flame shimmer traveling upward along crimson/orange spine tiles!
        lick = 0.5 + 0.5 * np.sin(u_map * 18.0 - s_perp * 0.24 - t_global * 19.0)
        lick2 = 0.5 + 0.5 * np.cos(u_map * 29.0 + s_perp * 0.16 - t_global * 27.0)
        flame_mod_2d = 0.68 + 0.58 * (lick * 0.65 + lick2 * 0.35)
        fm_active_2d = flames * active
        rgb = rgb * (1.0 - m3(fm_active_2d * 0.30)) + rgb * m3(fm_active_2d * flame_mod_2d * 0.55)
        rgb += m3(fm_active_2d * ((lick * lick2) ** 1.8) * (0.55 + 0.45 * pulse_boost)) * np.array([195.0, 115.0, 28.0])[None, None, :]

        # Flickering lower native chest bolts
        bolt_flick = (0.5 + 0.5 * np.sin(u_map * 21.0 - t_global * 29.0)) ** 2.4
        rgb += m3(armor_bolts * active * (0.20 + 0.85 * bolt_flick + 0.50 * pulse_boost)) * np.array([145.0, 175.0, 185.0])[None, None, :]

    # 5. Living breathing pulse on his cybernetic shoulder rune & forearm circuits
    circ_pulse = 0.5 + 0.5 * math.sin(t_global * 3.8)
    rgb += m3(circuits * (0.08 + 0.26 * circ_pulse + 0.22 * pulse_boost)) * np.array([150.0, 72.0, 14.0])[None, None, :]

    out = np.empty_like(arr, dtype=np.uint8)
    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def overlay_blade_crackle(frame_rgb, feats, paste_x, paste_y, charge_u, t_global, pulse_boost=0.0, spark_to_banner=False):
    """Erratic hash-snapping forked lightning bolts (pale ice-white core inside warm gold + cyan) + square sparks."""
    if charge_u <= 0.02:
        return frame_rgb

    arr = frame_rgb.astype(float)
    gh, gw = feats["bloom_mask"].shape
    u_map = feats["u_blade"]
    active = smoothstep_arr((charge_u - u_map + 0.08) / 0.12)
    surge = (0.5 + 0.5 * np.sin((u_map * 4.8 - t_global * 6.8) * math.pi)) ** 3.0
    bloom_local = feats["bloom_mask"] * active * (0.08 + 0.26 * surge + 0.28 * pulse_boost)

    sy0, sy1 = max(0, paste_y), min(H, paste_y + gh)
    sx0, sx1 = max(0, paste_x), min(W, paste_x + gw)
    ly0, ly1 = sy0 - paste_y, sy1 - paste_y
    lx0, lx1 = sx0 - paste_x, sx1 - paste_x
    if sy1 > sy0 and sx1 > sx0:
        arr[sy0:sy1, sx0:sx1] += m3(bloom_local[ly0:ly1, lx0:lx1]) * np.array([138.0, 196.0, 195.0])[None, None, :]

    arc_gold_m = Image.new("L", (W, H), 0)
    arc_cyan_m = Image.new("L", (W, H), 0)
    arc_ice_m = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(arc_gold_m)
    cy_d = ImageDraw.Draw(arc_cyan_m)
    cd = ImageDraw.Draw(arc_ice_m)

    hx = paste_x + feats["hilt_local"][0]
    hy = paste_y + feats["hilt_local"][1]
    tx = paste_x + feats["tip_local"][0]
    ty = paste_y + feats["tip_local"][1]
    dx, dy = tx - hx, ty - hy
    blen = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / blen, dx / blen

    max_u = min(1.0, charge_u)
    tick = int(t_global * 16.0)

    for b_idx in range(3):
        if hash_f(tick * 1.7 + b_idx * 19.3) < -0.68 and pulse_boost < 0.25:
            continue
        seg_start = ((t_global * (0.88 + 0.36 * b_idx) + b_idx * 0.31) % max(0.24, max_u)) * 0.68
        seg_end = min(max_u, seg_start + 0.26 + 0.14 * (0.5 + 0.5 * hash_f(tick + b_idx * 7.1)) + 0.08 * pulse_boost)
        if seg_end - seg_start < 0.08:
            continue
        pts = []
        n_steps = 8
        for i in range(n_steps + 1):
            f = i / n_steps
            u = seg_start + (seg_end - seg_start) * f
            if i in (0, n_steps):
                jit = 0.0
            else:
                amp = (8.5 + 5.0 * pulse_boost) * math.sin(f * math.pi)
                raw_j = hash_f(tick * 13.7 + b_idx * 41.3 + i * 5.9) * amp
                jit = max(-7.5, raw_j + 2.2)
            pts.append((hx + dx * u + nx * jit, hy + dy * u + ny * jit))

        drawer_outer = cy_d if b_idx == 0 else gd
        drawer_outer.line(pts, fill=220, width=3)
        cd.line(pts, fill=252, width=1)

        if hash_f(tick * 3.1 + b_idx * 29.7) > 0.12:
            bx0, by0 = pts[4]
            fork_len = 10.0 + 9.0 * (0.5 + 0.5 * hash_f(tick * 5.3 + b_idx))
            fork_dir = 1.0 if (b_idx == 0 or hash_f(tick + b_idx * 11.1) > -0.3) else -0.6
            bx1 = bx0 + nx * fork_dir * (fork_len * 0.6) + dx * 0.04
            by1 = by0 + ny * fork_dir * (fork_len * 0.6) + dy * 0.04
            bx2 = bx1 + nx * fork_dir * (fork_len * 0.55) + hash_f(tick + b_idx * 3.3) * 5.0
            by2 = by1 + ny * fork_dir * (fork_len * 0.55) - 4.0
            drawer_outer.line([(bx0, by0), (bx1, by1), (bx2, by2)], fill=185, width=2)
            cd.line([(bx0, by0), (bx1, by1), (bx2, by2)], fill=235, width=1)

    if spark_to_banner and pulse_boost > 0.34 and max_u > 0.85:
        sx0_b, sy0_b = hx + dx * 0.85, hy + dy * 0.85
        sx1_b, sy1_b = sx0_b + 74.0 * pulse_boost, sy0_b + 26.0 + hash_f(tick * 2.3) * 18.0
        b_pts = []
        for i in range(8):
            f = i / 7.0
            j = 0.0 if i in (0, 7) else hash_f(tick * 7.7 + i * 11.3) * 10.0 * math.sin(f * math.pi)
            b_pts.append((sx0_b + (sx1_b - sx0_b) * f, sy0_b + (sy1_b - sy0_b) * f + j))
        gd.line(b_pts, fill=int(215 * pulse_boost), width=3)
        cd.line(b_pts, fill=int(250 * pulse_boost), width=1)

    for s in range(9):
        su = (t_global * 1.65 + s * 0.15) % 1.0
        if su <= max_u:
            side = 1.0 if (s % 3 != 0) else -0.65
            perp = side * (5.0 + 14.0 * ((su * 1.8 + s * 0.31) % 1.0))
            sx = int((hx + dx * su + nx * perp + (su * 16.0 if side > 0 else 0.0)) // 3) * 3
            sy = int((hy + dy * su + ny * perp - su * 6.0) // 3) * 3
            if 18 < sx < W - 18 and 18 < sy < H - 18:
                if s % 3 == 0:
                    cy_d.rectangle([sx, sy, sx + 2, sy + 2], fill=245)
                else:
                    gd.rectangle([sx, sy, sx + 2, sy + 2], fill=235)
                cd.rectangle([sx, sy, sx + 1, sy + 1], fill=230)

    g_np = m3(np.array(arc_gold_m.filter(ImageFilter.GaussianBlur(radius=1.05)), dtype=float) / 255.0)
    cy_np = m3(np.array(arc_cyan_m.filter(ImageFilter.GaussianBlur(radius=1.05)), dtype=float) / 255.0)
    c_np = m3(np.array(arc_ice_m, dtype=float) / 255.0)
    arr += g_np * np.array([255.0, 178.0, 38.0])[None, None, :] * 0.90
    arr += cy_np * np.array([42.0, 222.0, 255.0])[None, None, :] * 0.92
    arr += c_np * np.array([228.0, 250.0, 255.0])[None, None, :] * 1.08
    return np.clip(arr, 0, 255).astype(np.uint8)


def draw_target_reticle_additive(frame_rgb, cx, cy, prog, locked=False):
    """Trigun-style tactical HUD target-lock reticle closing smoothly over SINNER9 right before Cut 1."""
    if not (0.0 <= prog <= 1.0):
        return frame_rgb
    m_main = Image.new("L", (W, H), 0)
    m_core = Image.new("L", (W, H), 0)
    dm = ImageDraw.Draw(m_main)
    dc = ImageDraw.Draw(m_core)

    rad = int(46 - 24 * smoothstep(min(1.0, prog * 1.25)))
    arm = 10
    fade = smoothstep(min(1.0, prog * 3.0)) * (1.0 if prog < 0.85 else max(0.0, (1.0 - prog) / 0.15))
    if fade <= 0.04:
        return frame_rgb

    val_m = int(230 * fade)
    val_c = int(250 * fade)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x0, y0 = cx + sx * rad, cy + sy * rad
            dm.line([(x0, y0), (x0 - sx * arm, y0)], fill=val_m, width=2)
            dm.line([(x0, y0), (x0, y0 - sy * arm)], fill=val_m, width=2)
            dc.rectangle([x0 - 1, y0 - 1, x0 + 1, y0 + 1], fill=val_c)

    # Fine inner crosshair ticks
    dm.line([(cx - rad - 8, cy), (cx - rad + 4, cy)], fill=val_m, width=1)
    dm.line([(cx + rad - 4, cy), (cx + rad + 8, cy)], fill=val_m, width=1)
    dm.line([(cx, cy - rad - 8), (cx, cy - rad + 4)], fill=val_m, width=1)
    dm.line([(cx, cy + rad - 4), (cx, cy + rad + 8)], fill=val_m, width=1)

    if locked:
        dc.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], outline=val_c, width=1)

    mf = m3(np.array(m_main.filter(ImageFilter.GaussianBlur(radius=0.8)), dtype=float) / 255.0)
    cf = m3(np.array(m_core, dtype=float) / 255.0)
    col_main = np.array([255.0, 96.0, 28.0]) if locked else np.array([48.0, 224.0, 255.0])
    arr = frame_rgb.astype(float)
    arr += mf * col_main[None, None, :] * 0.92
    arr += cf * np.array([235.0, 250.0, 255.0])[None, None, :] * 0.95
    return np.clip(arr, 0, 255).astype(np.uint8)


def draw_impact_ring_additive(frame_rgb, cx, cy, prog, cyan_tint=False):
    """Crisp expanding HUD impact shock-ring triggered at slash contact (Beat 3A & 3B)."""
    if not (0.0 <= prog <= 1.0):
        return frame_rgb
    fade = (1.0 - smoothstep(prog)) ** 1.15
    if fade <= 0.04:
        return frame_rgb

    rx = int(18 + smoothstep(prog) * 145)
    ry = int(10 + smoothstep(prog) * 44)
    m_ring = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m_ring).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=int(240 * fade), width=2)
    rf = m3(np.array(m_ring.filter(ImageFilter.GaussianBlur(radius=1.2)), dtype=float) / 255.0)
    col = np.array([62.0, 230.0, 255.0]) if cyan_tint else np.array([255.0, 186.0, 56.0])
    arr = frame_rgb.astype(float) + rf * col[None, None, :] * 0.90
    return np.clip(arr, 0, 255).astype(np.uint8)


def build_base_hud():
    """Unified chamfered Magma Wasteland HUD over continuous 01_header_unified dystopian slice."""
    slice_path = os.path.join("bg_slices", "01_header_unified.png")
    if os.path.exists(slice_path):
        bg_src = np.array(Image.open(slice_path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
        bg_src = np.power(np.clip(bg_src / 255.0, 0.0, 1.0), 1.18) * 255.0
        bg_src *= np.array([1.03, 0.87, 0.89], dtype=np.float32)[None, None, :]
        # Outer frame margin (~72% brightness) so sky flows seamlessly into Panel 2 below
        outer_arr = np.clip(bg_src * 0.72, 0, 255).astype(np.uint8)
        # Inner HUD glass (~42% brightness, slightly darker behind right wordmark for razor contrast)
        xs = np.linspace(0.0, 1.0, W, dtype=np.float32)
        x_scrim = 0.44 - 0.12 * smoothstep_arr((xs - 0.30) / 0.45)
        inner_arr = np.clip(bg_src * x_scrim[None, :, None], 0, 255)
        inner_arr[::3, :, :] *= 0.90  # subtle HUD scanlines
        inner_arr = inner_arr.astype(np.uint8)

        img = Image.fromarray(outer_arr, mode="RGB")
        inner_img = Image.fromarray(inner_arr, mode="RGB")
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle([12, 12, W - 13, H - 13], radius=6, fill=255)
        img.paste(inner_img, (0, 0), mask)

        # Ultra-faint translucent inner HUD grid
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        for gx in range(20, W - 16, 20):
            od.line([(gx, 16), (gx, H - 16)], fill=(255, 110, 70, 16))
        for gy in range(20, H - 16, 20):
            od.line([(16, gy), (W - 16, gy)], fill=(255, 110, 70, 16))
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([6, 6, W - 7, H - 7], radius=8, outline=BORDER_DIM, width=2)
        draw.rounded_rectangle([12, 12, W - 13, H - 13], radius=6, outline=BORDER_EMBER, width=2)
    else:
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

    # Top telemetry rail pills (unified directly with trigun_contrib.gif header grammar!)
    draw.rectangle([28, 7, 186, 17], fill=(16, 9, 11), outline=BORDER_DIM, width=1)
    draw_pixel_text(draw, 44, 9, "HUD // 5X5 MATRIX", HUD_DIM_TEXT, scale=1, letter_gap=2, align="left")

    draw.rectangle([W - 212, 7, W - 28, 17], fill=(16, 9, 11), outline=BORDER_DIM, width=1)
    draw_pixel_text(draw, W - 36, 9, "RITUL13 // AT LARGE", HUD_DIM_TEXT, scale=1, letter_gap=2, align="right")

    # Subtle bottom-rail tactical notch accents
    for i, col in enumerate((MAGMA_CRIMSON, SOLAR_ORANGE, GOLD_BRIGHT, CYAN_EDGE)):
        draw.rectangle([32 + i * 9, H - 15, 37 + i * 9, H - 11], fill=col)

    return np.array(img, dtype=np.uint8)


def eval_bezier(p0, p1, ctrl, u):
    iu = 1.0 - u
    return (
        iu * iu * p0[0] + 2 * iu * u * ctrl[0] + u * u * p1[0],
        iu * iu * p0[1] + 2 * iu * u * ctrl[1] + u * u * p1[1],
    )


def draw_crescent_slash_additive(frame_rgb, p0, p1, ctrl, prog, max_w=11.0, seed=1.0, edge_sign=1.0, init_head=0.34):
    if not (0.0 <= prog <= 1.0):
        return frame_rgb

    head_u = min(1.0, smoothstep(min(1.0, init_head + prog * (1.16 - init_head))))
    tail_u = max(0.0, smoothstep(max(0.0, (prog - 0.16) / 0.84)))
    fade = 1.0 if prog < 0.56 else max(0.0, (1.0 - prog) / 0.44)
    if head_u - tail_u < 0.04 or fade <= 0.02:
        return frame_rgb

    def bezier_tan(u):
        return (
            2 * (1 - u) * (ctrl[0] - p0[0]) + 2 * u * (p1[0] - ctrl[0]),
            2 * (1 - u) * (ctrl[1] - p0[1]) + 2 * u * (p1[1] - ctrl[1]),
        )

    def make_taper_poly(scale_w, shift_n=0.0):
        top_pts, bot_pts = [], []
        n_pts = 34
        for i in range(n_pts):
            s = i / (n_pts - 1)
            u = tail_u + (head_u - tail_u) * s
            px, py = eval_bezier(p0, p1, ctrl, u)
            tx, ty = bezier_tan(u)
            tl = max(1e-4, math.hypot(tx, ty))
            nx, ny = -ty / tl, tx / tl
            taper = (math.sin(s * math.pi) ** 1.05) * (0.48 + 0.66 * s)
            hw = scale_w * taper * fade
            sh = shift_n * taper * fade
            top_pts.append((px + nx * (hw + sh), py + ny * (hw + sh)))
            bot_pts.append((px - nx * (hw - sh), py - ny * (hw - sh)))
        return top_pts + list(reversed(bot_pts))

    m_crimson = Image.new("L", (W, H), 0)
    m_gold = Image.new("L", (W, H), 0)
    m_cyan = Image.new("L", (W, H), 0)
    m_ice = Image.new("L", (W, H), 0)

    ImageDraw.Draw(m_crimson).polygon(make_taper_poly(max_w * 1.50, shift_n=-edge_sign * max_w * 0.42), fill=int(230 * fade))
    ImageDraw.Draw(m_gold).polygon(make_taper_poly(max_w * 0.80, shift_n=-edge_sign * max_w * 0.08), fill=int(245 * fade))
    ImageDraw.Draw(m_cyan).polygon(make_taper_poly(max_w * 0.50, shift_n=edge_sign * max_w * 0.42), fill=int(245 * fade))
    ImageDraw.Draw(m_ice).polygon(make_taper_poly(max_w * 0.25, shift_n=edge_sign * max_w * 0.20), fill=int(255 * fade))

    cd = ImageDraw.Draw(m_ice)
    gd = ImageDraw.Draw(m_gold)
    cyd = ImageDraw.Draw(m_cyan)
    bolt_pts = []
    for i in range(16):
        s = i / 15.0
        u = tail_u + (head_u - tail_u) * s
        px, py = eval_bezier(p0, p1, ctrl, u)
        tx, ty = bezier_tan(u)
        tl = max(1e-4, math.hypot(tx, ty))
        nx, ny = -ty / tl, tx / tl
        j = 0.0 if i in (0, 15) else math.sin(s * 21.0 + prog * 28.0 + seed) * (max_w * 0.88) * math.sin(s * math.pi)
        bolt_pts.append((px + nx * j, py + ny * j))
    gd.line(bolt_pts, fill=int(215 * fade), width=2)
    cd.line(bolt_pts, fill=int(250 * fade), width=1)

    for k in range(14):
        su = tail_u + (head_u - tail_u) * (0.20 + 0.78 * ((k * 0.37) % 1.0))
        px, py = eval_bezier(p0, p1, ctrl, su)
        ang = k * 1.3 + prog * 8.5 + seed
        dist = 6.0 + (k % 4) * 6.0 + prog * 14.0
        sx = int((px + math.cos(ang) * dist) // 3) * 3
        sy = int((py + math.sin(ang) * dist * 0.70) // 3) * 3
        if 18 < sx < W - 18 and 18 < sy < H - 18:
            if k % 3 == 0:
                cyd.rectangle([sx, sy, sx + 2, sy + 2], fill=int(240 * fade))
            else:
                gd.rectangle([sx, sy, sx + 2, sy + 2], fill=int(235 * fade))
            cd.rectangle([sx, sy, sx + 1, sy + 1], fill=int(235 * fade))

    crim_f = m3(np.array(m_crimson.filter(ImageFilter.GaussianBlur(radius=3.4)), dtype=float) / 255.0)
    gold_f = m3(np.array(m_gold.filter(ImageFilter.GaussianBlur(radius=0.85)), dtype=float) / 255.0)
    cyan_f = m3(np.array(m_cyan.filter(ImageFilter.GaussianBlur(radius=1.05)), dtype=float) / 255.0)
    ice_f = m3(np.array(m_ice, dtype=float) / 255.0)

    arr = frame_rgb.astype(float)
    arr += crim_f * np.array([255.0, 66.0, 22.0])[None, None, :] * 0.88
    arr += gold_f * np.array([255.0, 190.0, 46.0])[None, None, :] * 0.90
    arr += cyan_f * np.array([38.0, 222.0, 255.0])[None, None, :] * 0.92
    arr += ice_f * np.array([228.0, 250.0, 255.0])[None, None, :] * 1.06
    return np.clip(arr, 0, 255).astype(np.uint8)


def make_palette_anchor(width):
    ramps = [
        [(10, 8, 10), (42, 12, 14), (128, 24, 18), (212, 46, 26), (255, 112, 26), (255, 188, 54), (255, 226, 118), (255, 248, 206)],
        [(12, 42, 62), (18, 120, 175), (36, 196, 248), (92, 232, 255), (178, 244, 255), (228, 250, 255), (252, 254, 255)],
        [(36, 40, 48), (64, 70, 82), (96, 104, 118), (132, 142, 158), (168, 180, 198), (206, 218, 232)],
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
    poses = {
        "guard": load_individual_pose(GUARD_PATH, target_h=244),
        "down": load_individual_pose(DOWN_PATH, target_h=244),
        "up": load_individual_pose(UP_PATH, target_h=244),
    }
    lit_banner, dark_banner, banner_alpha, row_split = load_led_banner(max_w=476, max_h=170)
    base_hud = build_base_hud()

    guard = poses["guard"]
    gx = 16
    gy = H - 14 - guard.height

    bh, bw = lit_banner.shape[:2]
    bx = ((274 + (W - 290 - bw) // 2) // TILE) * TILE
    by = ((26 + (178 - bh) // 2) // TILE) * TILE

    feats = analyze_guard_features(guard, gx, gy)
    eye_x, eye_y = feats["eye_center"]
    print(f"Guard {guard.size} at ({gx},{gy}) | Banner {bw}x{bh} at ({bx},{by}) | Row split y={by + row_split}.")

    yy, xx = np.mgrid[0:H, 0:W]
    tx_grid = (xx // TILE) * TILE + TILE // 2
    ty_grid = (yy // TILE) * TILE + TILE // 2
    dist_eyes_tile = np.hypot(tx_grid - eye_x, ty_grid - eye_y)

    rng = np.random.default_rng(1337)
    tile_noise_small = rng.random((H // TILE, W // TILE))
    tile_noise = np.repeat(np.repeat(tile_noise_small, TILE, axis=0), TILE, axis=1)

    diag_tile = (tx_grid / W) * 0.44 + ((H - ty_grid) / H) * 0.34 + (dist_eyes_tile / 860.0) * 0.22
    dissolve_field = diag_tile * 0.52 + tile_noise * 0.48

    embers = [
        (
            float(rng.uniform(22, W - 22)),
            float(rng.uniform(24, H - 22)),
            float(rng.uniform(16.0, 42.0)),
            float(rng.uniform(0.0, 6.28)),
            int(rng.integers(2, 4)),
            i % 4 == 0,
        )
        for i in range(34)
    ]

    by_g, bx_g = np.mgrid[0:bh, 0:bw]
    bx_t = (bx_g // TILE) * TILE + TILE // 2
    by_t = (by_g // TILE) * TILE + TILE // 2

    def make_pose_layer(pose_key, dx=0.0, dy=0.0, charge_u=1.15, glint_u=-1.0, t_global=0.0, pulse_boost=0.0):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if pose_key == "guard":
            spr = render_electric_guard_sprite(feats, charge_u=charge_u, t_global=t_global, pulse_boost=pulse_boost, glint_u=glint_u)
        else:
            spr = poses[pose_key]
        px = gx + (guard.width - spr.width) // 2 + int(round(dx))
        py = H - 14 - spr.height + int(round(dy))
        layer.paste(spr, (px, py), spr)
        return layer, px, py

    def compose_scene(
        pose_key="guard",
        pose_dx=0.0,
        pose_dy=0.0,
        banner_mode="dark",
        rev_front_x=-100.0,
        tag_alpha=0.0,
        wire_glow=0.0,
        sheen_u=-1.0,
        sheen_cyan=False,
        charge_u=1.15,
        glint_u=-1.0,
        pulse_boost=0.0,
        spark_to_banner=False,
        t_global=0.0,
        show_embers=True,
        hud_live_ticks=True,
    ):
        frame = base_hud.copy().astype(float)

        # 1. 5x5 LED 6REBEL / SINNER9 wordmark
        if banner_mode == "dark":
            b_img = dark_banner.copy()
            if wire_glow > 0.0:
                b_img = np.clip(b_img * (1.0 + 0.45 * wire_glow) + lit_banner * (0.14 * wire_glow), 0, 255)
        elif banner_mode == "down_first":
            b_img = dark_banner.copy()
            curve_x = (rev_front_x - bx) + (by_t - row_split) * 0.40
            rev = m3(smoothstep_arr((curve_x - bx_t + 18.0) / 26.0) * (by_g >= row_split))
            edge_flash = m3(np.exp(-(((bx_t - curve_x) / 14.0) ** 2)) * (by_g >= row_split))
            lit_glow = np.clip(lit_banner + edge_flash * np.array([75.0, 130.0, 148.0])[None, None, :], 0, 255)
            b_img = b_img * (1.0 - rev) + lit_glow * rev
        elif banner_mode == "up_second":
            b_img = dark_banner.copy()
            b_img[row_split:, :] = lit_banner[row_split:, :]
            curve_x = (rev_front_x - bx) - (row_split - by_t) * 0.30
            rev = m3(smoothstep_arr((curve_x - bx_t + 18.0) / 26.0) * (by_g < row_split))
            edge_flash = m3(np.exp(-(((bx_t - curve_x) / 14.0) ** 2)) * (by_g < row_split))
            lit_glow = np.clip(lit_banner + edge_flash * np.array([75.0, 130.0, 148.0])[None, None, :], 0, 255)
            b_img = b_img * (1.0 - rev) + lit_glow * rev
        else:
            breath_b = 1.0 + 0.045 * math.sin(t_global * 3.6)
            b_img = np.clip(lit_banner * breath_b, 0, 255)
            if 0.0 <= sheen_u <= 1.25:
                band = (bx_t / max(bw, 1)) - (by_t / max(bh, 1)) * 0.32
                sh = m3(np.exp(-((band - (sheen_u - 0.12)) ** 2) / 0.0048))
                tint = np.array([58.0, 128.0, 152.0]) if sheen_cyan else np.array([105.0, 96.0, 68.0])
                b_img = np.clip(b_img + sh * tint[None, None, :], 0, 255)

        roi = frame[by : by + bh, bx : bx + bw]
        frame[by : by + bh, bx : bx + bw] = roi * (1.0 - banner_alpha) + b_img * banner_alpha

        pil = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), mode="RGB")
        draw = ImageDraw.Draw(pil)

        # 2. Living HUD top-rail status LED & bottom-right micro signal equalizer (kills static holds!)
        if hud_live_ticks:
            top_led_col = CYAN_EDGE if math.sin(t_global * 5.2) > 0.0 else SOLAR_ORANGE
            draw.rectangle([34, 10, 38, 14], fill=top_led_col)
            # Subtle 6-bar micro-signal telemetry meter in bottom-right HUD rail
            for bi in range(6):
                lvl = int(2 + 4 * (0.5 + 0.5 * math.sin(t_global * (4.5 + bi * 1.1) + bi * 1.4)))
                bx_bar = W - 64 + bi * 6
                col_bar = CYAN_EDGE if bi >= 4 else (GOLD_BRIGHT if lvl >= 5 else SOLAR_ORANGE)
                draw.rectangle([bx_bar, H - 15 - lvl, bx_bar + 3, H - 15], fill=col_bar)

        # 3. Razor-sharp micro-pixel tagline & status telemetry plates
        cx_ban = bx + bw // 2
        p1_w, p1_h = 378, 17
        p1_x, p1_y = cx_ban - p1_w // 2, 213
        p2_w, p2_h = 172, 16
        p2_x, p2_y = cx_ban - p2_w // 2, 236

        if tag_alpha > 0.04:
            bd1 = lerp_color(PANEL_BG, BORDER_EMBER, tag_alpha)
            fg1 = lerp_color(PANEL_BG, GOLD_BRIGHT, tag_alpha)
            bg1 = lerp_color(PANEL_BG, (18, 9, 11), tag_alpha)
            draw.rectangle([p1_x, p1_y, p1_x + p1_w, p1_y + p1_h], fill=bg1, outline=bd1, width=1)
            draw.rectangle([p1_x, p1_y, p1_x + 3, p1_y + p1_h], fill=lerp_color(PANEL_BG, SOLAR_ORANGE, tag_alpha))
            draw.rectangle([p1_x + p1_w - 3, p1_y, p1_x + p1_w, p1_y + p1_h], fill=lerp_color(PANEL_BG, CYAN_EDGE, tag_alpha))
            draw_pixel_text(
                draw, cx_ban, p1_y + 5,
                "DATA ANALYST // CYBER DESERTER // WASTELAND DAEMON",
                fg1, scale=1, letter_gap=2, align="center",
            )

            bd2 = lerp_color(PANEL_BG, BORDER_DIM, tag_alpha)
            fg2 = lerp_color(PANEL_BG, TEXT_MUTED, tag_alpha)
            draw.rectangle([p2_x, p2_y, p2_x + p2_w, p2_y + p2_h], fill=bg1, outline=bd2, width=1)
            led_on = 0.55 + 0.45 * math.sin(t_global * 6.5)
            led_col = lerp_color(PANEL_BG, CYAN_EDGE if led_on > 0.5 else SOLAR_ORANGE, tag_alpha)
            draw.rectangle([p2_x + 8, p2_y + 6, p2_x + 11, p2_y + 9], fill=led_col)
            draw_pixel_text(
                draw, cx_ban + 6, p2_y + 5,
                "[ STATUS: AT LARGE ]",
                fg2, scale=1, letter_gap=2, align="center",
            )
        else:
            draw.rectangle([p1_x, p1_y, p1_x + p1_w, p1_y + p1_h], outline=(32, 14, 16), width=1)
            draw.rectangle([p2_x, p2_y, p2_x + p2_w, p2_y + p2_h], outline=(26, 12, 14), width=1)

        # 4. Detached floating square LED embers
        if show_embers:
            for ex0, ey0, spd, ph, sz, is_cyan in embers:
                ey = 22 + ((ey0 - t_global * spd) % (H - 42))
                ex = ex0 + math.sin(t_global * 2.2 + ph) * 7.5
                if 18 < ex < W - 18 and 20 < ey < H - 18:
                    br = 0.5 + 0.5 * math.sin(t_global * 5.2 + ph)
                    if is_cyan:
                        col = ICE_WHITE if br > 0.72 else CYAN_EDGE
                    else:
                        col = GOLD_BRIGHT if br > 0.78 else (SOLAR_ORANGE if br > 0.45 else MAGMA_CRIMSON)
                    draw.rectangle([int(ex), int(ey), int(ex) + sz - 1, int(ey) + sz - 1], fill=col)

        # 5. Crisp single-pose composite (zero ghosting!)
        layer, pax, pay = make_pose_layer(
            pose_key, dx=pose_dx, dy=pose_dy, charge_u=charge_u, glint_u=glint_u, t_global=t_global, pulse_boost=pulse_boost
        )
        pil = Image.alpha_composite(pil.convert("RGBA"), layer).convert("RGB")
        out_arr = np.array(pil, dtype=np.uint8)

        # 6. Additive living electricity & forked micro-arcs on guard blade
        if pose_key == "guard":
            out_arr = overlay_blade_crackle(
                out_arr, feats, pax, pay, charge_u=charge_u, t_global=t_global,
                pulse_boost=pulse_boost, spark_to_banner=spark_to_banner,
            )

        return out_arr

    scene_start = compose_scene(
        pose_key="guard", banner_mode="dark", charge_u=-0.25, t_global=0.0, show_embers=False, hud_live_ticks=False
    )
    obsidian_canvas = np.full((H, W, 3), OBSIDIAN, dtype=np.uint8)

    raw_frames = []
    durations = []
    key_indices = []
    t = 0.0

    # =========================================================================
    # EXACT 15,380 ms 3-BEAT HUD TIMELINE (295 frames, 25fps motion, 0 desync)
    # =========================================================================

    # PHASE 1 [0.00-1.80s] (36 x 50ms = 1800ms): Preserved dark opening + 5x5 dust + ONLY 2 crisp amber eyes
    for k in range(36):
        u = k / 35.0
        if k == 24:
            key_indices.append(len(raw_frames))
        twinkle = 0.5 + 0.5 * np.sin((tile_noise * 18.0 + k * 0.45) * math.pi)
        dust_m = m3((tile_noise > 0.88) * twinkle * (0.14 + 0.16 * u))
        frame = obsidian_canvas.astype(float) * (1.0 - dust_m) + scene_start.astype(float) * dust_m

        if k < 6:
            eye_lvl = 0.0
        elif k < 10:
            eye_lvl = smoothstep((k - 6) / 3.0) * 0.68
        elif k < 13:
            eye_lvl = 0.06
        elif k < 17:
            eye_lvl = 0.96
        elif k < 19:
            eye_lvl = 0.18
        else:
            eye_lvl = min(1.0, 0.82 + 0.18 * ((k - 19) / 16.0))

        if eye_lvl > 0.01:
            frame += m3(feats["visor_halo"] * eye_lvl) * np.array([255.0, 122.0, 26.0])[None, None, :] * 0.90
            frame += m3(feats["visor_core"] * eye_lvl) * np.array([255.0, 236.0, 148.0])[None, None, :] * 1.15

        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(50)
        t += 0.050

    diag_blackout_idx = 28

    # PHASE 2 [1.80-3.60s] (45 x 40ms = 1800ms, 25fps): BEAT 1 — HUD Scan + Crisp 5x5 Pixel-Scatter Wave
    eye_rim_clear = smoothstep_arr((dist_eyes_tile - 20.0) / 18.0)
    diag_wave_kick_idx = len(raw_frames) + 8
    for k in range(45):
        u = k / 44.0
        if k == 20:
            key_indices.append(len(raw_frames))
        wave_r = smoothstep(u) * 870.0
        eff_dist = dist_eyes_tile + (tile_noise - 0.5) * 34.0
        reveal = m3(smoothstep_arr((wave_r - eff_dist) / 30.0))

        # Tight high-saturation crimson -> gold -> cyan spark rim (ZERO muddy brown edge!)
        raw_ring = np.exp(-(((eff_dist - (wave_r - 7.0)) / 8.0) ** 2)) * (1.0 - 0.25 * u) * eye_rim_clear
        ring_hi = raw_ring ** 1.7
        crimson_trail = (np.exp(-(((eff_dist - (wave_r - 15.0)) / 9.5) ** 2)) ** 1.8) * (1.0 - 0.30 * u) * eye_rim_clear
        cyan_spark = m3(ring_hi * (tile_noise > 0.66))
        gold_spark = m3(ring_hi * (tile_noise > 0.36))

        frame = obsidian_canvas.astype(float) * (1.0 - reveal) + scene_start.astype(float) * reveal
        frame += m3(crimson_trail) * np.array([218.0, 42.0, 28.0])[None, None, :] * 0.65
        frame += gold_spark * np.array([255.0, 206.0, 68.0])[None, None, :] * 0.85
        frame += cyan_spark * np.array([96.0, 238.0, 255.0])[None, None, :] * 1.15

        # Crisp 2-eye slits locked on top of takeoff so they never get swallowed!
        eye_keep = m3(feats["visor_core"] * 0.92)
        frame = frame * (1.0 - eye_keep * 0.55) + np.array([255.0, 218.0, 108.0])[None, None, :] * eye_keep
        frame += m3(feats["visor_halo"] * 0.32) * np.array([255.0, 130.0, 28.0])[None, None, :]

        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(40)
        t += 0.040

    diag_uncharged_idx = len(raw_frames) + 4  # verify clean cold silver steel + glint!

    # PHASE 3 [3.60-7.60s] (80 x 50ms = 4000ms, 20fps): BEAT 2 — Cold-Steel Glint -> Electric Ignition + HUD Target Lock
    sinner_cx = bx + bw // 2
    sinner_cy = by + row_split + (bh - row_split) // 2
    rebel_cx = bx + bw // 2
    rebel_cy = by + row_split // 2

    for k in range(80):
        u = k / 79.0
        if k in (16, 44, 72):
            key_indices.append(len(raw_frames))
        if u < 0.14:
            charge_u = -0.25
            glint_u = u / 0.14
        else:
            charge_u = -0.10 + smoothstep(min(1.0, (u - 0.14) / 0.34)) * 1.25
            glint_u = -1.0

        p_boost = 0.0
        wire_g = 0.10 + 0.10 * math.sin(u * math.pi * 6.0)
        for p_t in (0.50, 0.72, 0.92):
            if abs(u - p_t) < 0.08:
                p_boost = math.cos(((u - p_t) / 0.08) * (math.pi * 0.5)) ** 2
                wire_g = max(wire_g, p_boost * 0.85)
        breath = math.sin(u * math.pi * 4.0) * 1.0
        frame = compose_scene(
            pose_key="guard",
            pose_dy=breath,
            banner_mode="dark",
            wire_glow=wire_g,
            charge_u=charge_u,
            glint_u=glint_u,
            pulse_boost=p_boost,
            spark_to_banner=True,
            t_global=t,
        )
        vp = 0.14 + 0.12 * (0.5 + 0.5 * math.sin(u * math.pi * 6.0))
        frame = np.clip(
            frame.astype(float) + m3(feats["visor_halo"] * vp) * np.array([255.0, 140.0, 36.0])[None, None, :],
            0, 255,
        ).astype(np.uint8)

        # Trigun HUD Target Lock closing smoothly onto SINNER9 right before Beat 3 downward cleave!
        if u >= 0.70:
            lock_u = (u - 0.70) / 0.30
            frame = draw_target_reticle_additive(frame, sinner_cx, sinner_cy, lock_u, locked=(lock_u >= 0.58))

        raw_frames.append(frame)
        durations.append(50)
        t += 0.050

    diag_lock_idx = len(raw_frames) - 3  # verify charged blade + HUD target lock!

    # PHASE 4A [7.60-7.92s] (8 x 40ms = 320ms, 25fps): BEAT 3A — Heavy Downward Cleave -> SINNER9 + Impact Ring & Recoil
    d_p0 = (228.0, 178.0)
    d_ctrl = (488.0, 144.0)
    d_p1 = (756.0, 198.0)
    diag_down_idx = len(raw_frames) + 2
    shake_down = [(0, 2), (2, 1), (-1, 1), (1, 0), (0, 0), (0, 0), (0, 0), (0, 0)]
    for k in range(8):
        u = k / 7.0
        if k in (1, 3, 6):
            key_indices.append(len(raw_frames))
        head_u = min(1.0, smoothstep(min(1.0, 0.34 + u * 0.82)))
        tip_x, _ = eval_bezier(d_p0, d_p1, d_ctrl, head_u)
        front_x = tip_x if k < 7 else float(bx + bw + 80)
        drop_x = 12.0 * math.sin(u * math.pi * 0.72) + 3.0
        drop_y = 6.0 * smoothstep(u)
        frame = compose_scene(
            pose_key="down",
            pose_dx=drop_x,
            pose_dy=drop_y,
            banner_mode="down_first",
            rev_front_x=front_x,
            tag_alpha=smoothstep(max(0.0, (u - 0.22) / 0.78)),
            t_global=t,
        )
        # 2-frame vertical cleave smear bridging high-guard tip cleanly into downward pose
        if k < 2:
            frame = draw_crescent_slash_additive(
                frame, (242.0, 56.0), (256.0, 226.0), (290.0, 140.0),
                0.42 + k * 0.32, max_w=8.5, seed=9.1, edge_sign=1.0, init_head=0.45,
            )
        frame = draw_crescent_slash_additive(
            frame, d_p0, d_p1, d_ctrl, u, max_w=11.5, seed=4.7, edge_sign=1.0, init_head=0.34
        )
        # HUD impact shock-ring right as cleave strikes SINNER9
        if k >= 2:
            frame = draw_impact_ring_additive(frame, sinner_cx, sinner_cy, (k - 2) / 5.0, cyan_tint=False)
        frame = apply_shake(frame, shake_down[k][0], shake_down[k][1])
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 4B [7.92-8.28s] (9 x 40ms = 360ms, 25fps): BEAT 3B — Rising Upward Whip -> 6REBEL + Cyan Impact Ring & Recoil
    u_p0 = (220.0, 120.0)
    u_ctrl = (480.0, 58.0)
    u_p1 = (756.0, 54.0)
    diag_up_idx = len(raw_frames) + 2
    shake_up = [(0, -2), (2, -1), (-1, -1), (1, 0), (0, 0), (0, 0), (0, 0), (0, 0), (0, 0)]
    for k in range(9):
        u = k / 8.0
        if k in (1, 3, 6):
            key_indices.append(len(raw_frames))
        head_u = min(1.0, smoothstep(min(1.0, 0.34 + u * 0.82)))
        tip_x, _ = eval_bezier(u_p0, u_p1, u_ctrl, head_u)
        front_x = tip_x if k < 7 else float(bx + bw + 80)
        if k < 7:
            p_key = "up"
            lift_x = 10.0 * math.sin(u * math.pi * 0.85) + 2.0
            lift_y = 4.0 - 9.0 * smoothstep(u)
        else:
            p_key = "guard"
            lift_x = 6.0 * (1.0 - (k - 6) / 3.0)
            lift_y = -4.0 * (1.0 - (k - 6) / 3.0)
        frame = compose_scene(
            pose_key=p_key,
            pose_dx=lift_x,
            pose_dy=lift_y,
            banner_mode="up_second",
            rev_front_x=front_x,
            tag_alpha=1.0,
            charge_u=1.15,
            pulse_boost=0.58 if p_key == "guard" else 0.0,
            t_global=t,
        )
        frame = draw_crescent_slash_additive(
            frame, u_p0, u_p1, u_ctrl, u, max_w=11.0, seed=1.3, edge_sign=-1.0, init_head=0.34
        )
        if k >= 2:
            frame = draw_impact_ring_additive(frame, rebel_cx, rebel_cy, (k - 2) / 6.0, cyan_tint=True)
        frame = apply_shake(frame, shake_up[k][0], shake_up[k][1])
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 4C [8.28-8.48s] (5 x 40ms = 200ms, 25fps): Snappy high-guard follow-through settle
    settle_dx = [4.0, 2.5, 1.5, 0.5, 0.0]
    settle_dy = [-3.0, -2.0, -1.0, -0.5, 0.0]
    for k in range(5):
        frame = compose_scene(
            pose_key="guard",
            pose_dx=settle_dx[k],
            pose_dy=settle_dy[k],
            banner_mode="lit",
            tag_alpha=1.0,
            charge_u=1.15,
            pulse_boost=0.45 * (1.0 - k / 5.0),
            t_global=t,
        )
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 5 [8.48-14.08s] (80 x 70ms = 5600ms): ZERO-STATIC Living Hero Hold (crackle + flames + telemetry + dual sheen)
    diag_hold_idx = len(raw_frames) + 26
    for k in range(80):
        u = k / 79.0
        if k in (16, 40, 64):
            key_indices.append(len(raw_frames))
        breath = math.sin(u * math.pi * 4.0) * 1.1
        sheen = -1.0
        sh_cyan = False
        if 0.14 <= u <= 0.46:
            sheen = (u - 0.14) / 0.32 * 1.25
        elif 0.60 <= u <= 0.88:
            sheen = (u - 0.60) / 0.28 * 1.25
            sh_cyan = True

        h_pulse = 0.0
        for pt in (0.28, 0.72):
            if abs(u - pt) < 0.07:
                h_pulse = math.cos(((u - pt) / 0.07) * (math.pi * 0.5)) ** 2 * 0.55

        frame = compose_scene(
            pose_key="guard",
            pose_dy=breath,
            banner_mode="lit",
            tag_alpha=1.0,
            sheen_u=sheen,
            sheen_cyan=sh_cyan,
            charge_u=1.15,
            pulse_boost=h_pulse,
            t_global=t,
        )
        vp = 0.14 + 0.14 * (0.5 + 0.5 * math.sin(u * math.pi * 6.0))
        frame = np.clip(
            frame.astype(float) + m3(feats["visor_halo"] * vp) * np.array([255.0, 144.0, 38.0])[None, None, :],
            0, 255,
        ).astype(np.uint8)
        raw_frames.append(frame)
        durations.append(70)
        t += 0.070

    # PHASE 6 [14.08-15.38s] (31 x 40ms + 1 x 60ms = 1300ms, 25fps): Reverse 5x5 tile dissolve -> 2 amber eyes linger
    end_clean = raw_frames[-1].astype(float)
    rev_durs = [40] * 31 + [60]
    for k, ms in enumerate(rev_durs):
        u = k / (len(rev_durs) - 1)
        if k == 16:
            key_indices.append(len(raw_frames))
        thresh = smoothstep(u) * 1.22 - 0.08
        keep = m3(smoothstep_arr((dissolve_field - thresh) / 0.14))
        ember_edge = m3((np.exp(-(((dissolve_field - thresh) / 0.042) ** 2)) ** 1.5) * (1.0 - u) * 0.70)

        frame = obsidian_canvas.astype(float) * (1.0 - keep) + end_clean * keep
        frame += ember_edge * np.array([255.0, 142.0, 34.0])[None, None, :]

        eye_hold = max(0.0, 1.0 - smoothstep(max(0.0, (u - 0.58) / 0.42)))
        if eye_hold > 0.02:
            frame += m3(feats["visor_halo"] * eye_hold * 0.72) * np.array([255.0, 124.0, 28.0])[None, None, :]
            frame += m3(feats["visor_core"] * eye_hold * 0.94) * np.array([255.0, 236.0, 150.0])[None, None, :]

        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(ms)
        t += ms / 1000.0

    assert sum(durations) == 15380, f"Timeline mismatch: {sum(durations)} ms != 15380 ms"

    sample_idxs = sorted(set(list(np.linspace(0, len(raw_frames) - 1, 16, dtype=int)) + key_indices))
    anchor = make_palette_anchor(W)
    strip = np.vstack([raw_frames[i] for i in sample_idxs] + [anchor, anchor, anchor])
    pal = Image.fromarray(strip, mode="RGB").quantize(colors=256, method=Image.Quantize.FASTOCTREE)
    q_frames = [
        Image.fromarray(arr, mode="RGB").quantize(palette=pal, dither=Image.Dither.NONE)
        for arr in raw_frames
    ]

    # Save 6-row quantized verify sheet (do not commit)
    diag = np.vstack([
        np.array(q_frames[diag_blackout_idx].convert("RGB")),
        np.array(q_frames[diag_wave_kick_idx].convert("RGB")),
        np.array(q_frames[diag_uncharged_idx].convert("RGB")),
        np.array(q_frames[diag_lock_idx].convert("RGB")),
        np.array(q_frames[diag_down_idx].convert("RGB")),
        np.array(q_frames[diag_up_idx].convert("RGB")),
    ])
    Image.fromarray(diag, mode="RGB").save("debug_precision_check.png")
    print("Saved debug_precision_check.png (6-row check: 2 eyes / wave / cold steel / target lock / down cut / up cut).")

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
