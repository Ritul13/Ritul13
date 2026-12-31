from collections import deque
import math
import os
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

DESERTER_PATH = "deserter_sheet.png"
BANNER_PATH = "banner_clean.png"
OUTPUT_PATH = "header_unified.gif"

W, H = 800, 280

# Magma Wasteland HUD Palette (locked to trigun_contrib.gif & goblin_heist.gif)
OBSIDIAN = (10, 8, 10)
BG_TOP = (10, 8, 10)
BG_BOT = (24, 10, 12)
PANEL_BG = (12, 8, 10)
GRID_LINE = (21, 12, 14)
BORDER_DIM = (72, 26, 20)
BORDER_EMBER = (146, 48, 30)
MAGMA_CRIMSON = (212, 42, 34)
SOLAR_ORANGE = (255, 106, 26)
GOLD_BRIGHT = (255, 213, 107)
WHITE_HOT = (255, 248, 218)
TEXT_MUTED = (198, 168, 152)

# Crisp 5x7 Pixel Font for Taglines & Status Plate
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
    "J": ["00111","00010","00010","00010","00010","10010","01100"],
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
    " ": ["00000","00000","00000","00000","00000","00000","00000"],
}


def draw_pixel_text(draw, x, y, text, color, scale=1, letter_gap=2, align="left", shadow=None):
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
                    if shadow is not None:
                        draw.rectangle([px + 1, py + 1, px + scale, py + scale], fill=shadow)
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


def extract_deserter_pose(quad_rgba, target_h=248):
    """Remove flat charcoal backdrop while keeping glowing arcs, armor & sparks crisp."""
    arr = quad_rgba.copy()
    qh, qw = arr.shape[:2]
    my, mx = max(2, int(qh * 0.02)), max(2, int(qw * 0.02))
    arr = arr[my : qh - my, mx : qw - mx].copy()
    qh, qw = arr.shape[:2]

    corners = np.array(
        [arr[2, 2, :3], arr[2, -3, :3], arr[-3, 2, :3], arr[-3, -3, :3]],
        dtype=float,
    )
    bg_rgb = np.median(corners, axis=0)

    rgb = arr[:, :, :3].astype(float)
    dist = np.abs(rgb - bg_rgb).max(axis=2)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    bg_cand = (dist < 22) & (sat < 22) & (rgb.max(axis=2) < 62)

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

    alpha = np.where(is_bg, 0, 255).astype(np.uint8)
    alpha_img = Image.fromarray(alpha, mode="L").filter(ImageFilter.GaussianBlur(radius=1.0))
    a_arr = np.array(alpha_img, dtype=np.uint8)
    a_arr = np.where(is_bg, np.minimum(a_arr, 80), np.maximum(a_arr, 224))
    arr[:, :, 3] = a_arr

    pil = Image.fromarray(arr, mode="RGBA")
    scale = target_h / max(pil.height, 1)
    new_w = max(1, int(round(pil.width * scale)))
    out = pil.resize((new_w, target_h), Image.Resampling.LANCZOS)

    oa = np.array(out, dtype=np.uint8)
    fade_h = 8
    ramp = np.linspace(1.0, 0.0, fade_h)[:, None]
    oa[-fade_h:, :, 3] = (oa[-fade_h:, :, 3].astype(float) * ramp).astype(np.uint8)
    return Image.fromarray(oa, mode="RGBA")


def load_deserter_poses():
    if not os.path.exists(DESERTER_PATH):
        sys.exit(f"Error: '{DESERTER_PATH}' not found.")
    arr = np.array(Image.open(DESERTER_PATH).convert("RGBA"), dtype=np.uint8)
    h, w = arr.shape[:2]
    mx, my = w // 2, h // 2
    return {
        "guard": extract_deserter_pose(arr[0:my, 0:mx], target_h=248),
        "hslash": extract_deserter_pose(arr[0:my, mx:w], target_h=248),
        "dslash": extract_deserter_pose(arr[my:h, 0:mx], target_h=248),
    }


def load_clean_banner(max_w=474, max_h=176):
    if not os.path.exists(BANNER_PATH):
        sys.exit(f"Error: '{BANNER_PATH}' not found.")
    arr = np.array(Image.open(BANNER_PATH).convert("RGB"), dtype=np.uint8)
    h, w = arr.shape[:2]

    # Mask out small bottom-right corner sparkle outside lettering box
    arr[int(h * 0.74):, int(w * 0.85):] = arr[4, 4]

    corners = np.array([arr[4, 4], arr[4, -5], arr[-5, 4]], dtype=float)
    bg_rgb = np.median(corners, axis=0)
    energy = np.abs(arr.astype(float) - bg_rgb).max(axis=2)

    ys, xs = np.where(energy > 22)
    if len(xs) < 100:
        sys.exit("Error: Could not detect lettering inside banner_clean.png.")

    pad_x, pad_y = max(8, int(w * 0.015)), max(8, int(h * 0.02))
    y0, y1 = max(0, int(ys.min()) - pad_y), min(h, int(ys.max()) + pad_y)
    x0, x1 = max(0, int(xs.min()) - pad_x), min(w, int(xs.max()) + pad_x)

    crop = Image.fromarray(arr[y0:y1, x0:x1], mode="RGB")
    scale = min(max_w / crop.width, max_h / crop.height)
    nw, nh = max(1, int(round(crop.width * scale))), max(1, int(round(crop.height * scale)))
    lit_rgb = np.array(crop.resize((nw, nh), Image.Resampling.LANCZOS), dtype=np.uint8)

    lum = lit_rgb.max(axis=2).astype(float)
    bg_cand = lum < 24.0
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

    solid_alpha = np.where(is_bg, 0.0, 1.0)
    soft_a = np.array(
        Image.fromarray((solid_alpha * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=1.0)),
        dtype=float,
    ) / 255.0
    glow_a = np.clip((lum - 14.0) / 55.0, 0.0, 1.0)
    alpha = np.clip(np.maximum(np.where(is_bg, glow_a * 0.85, solid_alpha), soft_a * 0.75), 0.0, 1.0)

    # Pixel-aligned dark gunmetal unlit twin
    gray = 0.299 * lit_rgb[:, :, 0] + 0.587 * lit_rgb[:, :, 1] + 0.114 * lit_rgb[:, :, 2]
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    edges = np.clip((gx + gy) * 0.55, 0.0, 90.0)
    dark_base = np.stack([
        np.clip(gray * 0.18 + edges * 0.42 + 6.0, 0, 255),
        np.clip(gray * 0.14 + edges * 0.24 + 4.0, 0, 255),
        np.clip(gray * 0.15 + edges * 0.20 + 5.0, 0, 255),
    ], axis=2)

    row_mass = (lum > 45).mean(axis=1)
    search_a, search_b = int(nh * 0.40), int(nh * 0.56)
    row_split = search_a + int(np.argmin(row_mass[search_a:search_b]))
    print(f"Loaded clean banner {nw}x{nh}px (exact 6REBEL/SINNER9 split at y={row_split}).")
    return lit_rgb.astype(float), dark_base, alpha[:, :, None], row_split


def keep_top_two_components(mask_bool):
    """Isolate strictly the 2 largest connected components (left & right eye slits only)."""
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
        if len(pixels) >= 4:
            comps.append(pixels)

    comps.sort(key=len, reverse=True)
    out = np.zeros((h, w), dtype=bool)
    centers = []
    for comp in comps[:2]:
        for py, px in comp:
            out[py, px] = True
        arr_p = np.array(comp, dtype=float)
        centers.append((round(float(arr_p[:, 1].mean()), 1), round(float(arr_p[:, 0].mean()), 1), len(comp)))
    return out, centers


def analyze_guard_features(guard_rgba, gx, gy):
    """
    High-precision isolation:
      1. Strictly the 2 glowing visor eye slits (zero goggle/brow/cheek bleed)
      2. Sprite-local katana steel core vs. outer baked lightning/aura (allows 100% smudge-free uncharged steel)
    """
    g_arr = np.array(guard_rgba, dtype=np.uint8)
    gh, gw = g_arr.shape[:2]
    gr = g_arr[:, :, 0].astype(float)
    gg = g_arr[:, :, 1].astype(float)
    gb = g_arr[:, :, 2].astype(float)
    ga = g_arr[:, :, 3]
    gyy, gxx = np.mgrid[0:gh, 0:gw]

    # 1. Strict visor-slit band (explicitly BELOW forehead goggles at y<0.23 and ABOVE mask nose at y>0.33)
    eye_band = (
        (gxx >= int(gw * 0.43)) & (gxx <= int(gw * 0.67))
        & (gyy >= int(gh * 0.235)) & (gyy <= int(gh * 0.325))
    )
    raw_eyes = eye_band & (ga > 180) & (gr > 195) & (gg > 105) & ((gr - gb) > 75)
    eyes_2, eye_info = keep_top_two_components(raw_eyes)
    if len(eye_info) < 2:
        raw_eyes = eye_band & (ga > 150) & (gr > 170) & (gg > 85) & ((gr - gb) > 55)
        eyes_2, eye_info = keep_top_two_components(raw_eyes)

    # Map crisp 2-eye mask onto full 800x280 stage
    stage_eyes = np.zeros((H, W), dtype=np.uint8)
    if eyes_2.any():
        stage_eyes[gy : gy + gh, gx : gx + gw] = np.where(eyes_2, 255, 0).astype(np.uint8)
        eys, exs = np.where(stage_eyes > 0)
        eye_x, eye_y = int(round(exs.mean())), int(round(eys.mean()))
        e_img = Image.fromarray(stage_eyes, mode="L")
        visor_core = np.array(e_img, dtype=float) / 255.0
        # Tight halo (radius 2.4px) keeps the two slits distinctly separated in pure dark
        visor_halo = np.clip(np.array(e_img.filter(ImageFilter.GaussianBlur(radius=2.4)), dtype=float) / 255.0 * 1.35, 0.0, 1.0)
        print(f"Isolated {len(eye_info)} crisp visor eye slits (sprite-local centers/px: {eye_info}) -> stage ({eye_x},{eye_y}).")
    else:
        eye_x, eye_y = gx + int(gw * 0.54), gy + int(gh * 0.275)
        yy, xx = np.mgrid[0:H, 0:W]
        visor_core = np.zeros((H, W), dtype=float)
        for ox in (-7, 7):
            visor_core = np.maximum(visor_core, np.exp(-(((xx - (eye_x + ox)) ** 2) / 5.5 + ((yy - eye_y) ** 2) / 2.2)))
        visor_halo = np.clip(
            np.array(Image.fromarray((visor_core * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=2.4)), dtype=float) / 255.0 * 1.3,
            0.0, 1.0,
        )

    # 2. Sprite-local katana geometry (moves in lockstep with guard breathing!)
    hx, hy = gw * 0.34, gh * 0.80
    tx, ty = gw * 0.94, gh * 0.11
    vx, vy = tx - hx, ty - hy
    vlen2 = max(1.0, vx * vx + vy * vy)
    vlen = math.sqrt(vlen2)

    u_blade = ((gxx - hx) * vx + (gyy - hy) * vy) / vlen2
    d_perp = np.abs((gxx - hx) * (-vy) + (gyy - hy) * vx) / vlen

    on_blade_zone = (u_blade >= -0.02) & (u_blade <= 1.06) & (ga > 15)
    # Bright warm plasma pixels (lightning + hot steel edge)
    bright_elec = ((gr > 135) & (gg > 68) & ((gr - gb) > 36)) | ((gr > 210) & (gg > 195))
    # Dim baked orange-brown halo exclusively in free air around the upper blade (zero armor/scarf hit)
    warm_halo = (u_blade > 0.22) & (d_perp >= 6.0) & (d_perp < 36.0) & ((gr - gb) > 22) & (gr > 42) & (gg > 24) & (gb < 65)

    # Tight physical katana steel edge (d_perp < 7.5px)
    raw_core = on_blade_zone & (d_perp < 7.5) & (bright_elec | ((gr > 105) & ((gr - gb) > 22)))
    # Outer crackling arcs + soft baked orange smudge (d_perp >= 6.5px) -> cleanly hidden when uncharged!
    raw_arcs = on_blade_zone & (d_perp >= 6.5) & (d_perp < 48.0) & (u_blade > 0.14) & (bright_elec | warm_halo)
    # Only the vivid lightning filaments (excluding dim halo) get boosted when charged
    raw_filaments = on_blade_zone & (d_perp >= 6.5) & (d_perp < 48.0) & (u_blade > 0.14) & bright_elec

    core_mask = np.array(
        Image.fromarray(np.where(raw_core, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.8)),
        dtype=float,
    ) / 255.0
    # Slight dilation on arc alpha-eraser mask catches 1px dark-brown fringe pixels around uncharged blade
    arc_erase = np.array(
        Image.fromarray(np.where(raw_arcs, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(radius=0.8)),
        dtype=float,
    ) / 255.0
    # Protect the tight steel core itself from alpha-erasure
    arc_erase = np.clip(arc_erase * (1.0 - core_mask * 1.25), 0.0, 1.0)

    filament_mask = np.array(
        Image.fromarray(np.where(raw_filaments, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.6)),
        dtype=float,
    ) / 255.0
    bloom_mask = np.clip(
        np.array(Image.fromarray(np.where(raw_core, 255, 0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=5.2)), dtype=float) / 255.0 * 1.5,
        0.0, 1.0,
    )

    return {
        "eye_center": (eye_x, eye_y),
        "visor_core": visor_core,
        "visor_halo": visor_halo,
        "guard_rgba_f": g_arr.astype(float),
        "u_blade": np.clip(u_blade, 0.0, 1.0),
        "core_mask": core_mask,
        "arc_erase": arc_erase,
        "filament_mask": filament_mask,
        "bloom_mask": bloom_mask,
        "hilt_local": (hx, hy),
        "tip_local": (tx, ty),
    }


def render_electric_guard_sprite(feats, charge_u, t_global, pulse_boost=0.0):
    """
    Build the guard RGBA sprite dynamically in sprite-local space:
      - Uncharged portion: 100% clean bare dark gunmetal blade, ZERO rusty-brown outer smudge.
      - Charged portion: high-contrast traveling incandescent electricity surges + crackling native filaments.
    """
    arr = feats["guard_rgba_f"].copy()
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3]

    u_map = feats["u_blade"]
    core = feats["core_mask"]
    arc_erase = feats["arc_erase"]
    filaments = feats["filament_mask"]

    # Crisp hilt -> tip activation ramp
    active = smoothstep_arr((charge_u - u_map + 0.08) / 0.12)
    inactive = 1.0 - active

    # 1. Completely erase baked outer lightning arcs & orange-brown halo where uncharged!
    alpha = alpha * (1.0 - arc_erase * inactive)

    # 2. Cool uncharged steel edge into sleek dark gunmetal (no orange/brown tint left behind)
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    bare_steel = np.stack([lum * 0.44, lum * 0.47, lum * 0.53], axis=2)
    steel_m = (core * inactive)[:, :, None]
    rgb = rgb * (1.0 - steel_m) + bare_steel * steel_m

    # 3. High-contrast traveling electricity waves strictly inside the charged steel & filaments
    if charge_u > -0.05:
        # Sharp bright voltage crests separated by cooler amber troughs -> unmistakable electricity
        surge1 = (0.5 + 0.5 * np.sin((u_map * 5.0 - t_global * 5.6) * math.pi)) ** 3.2
        surge2 = (0.5 + 0.5 * np.sin((u_map * 13.0 - t_global * 11.8) * math.pi)) ** 4.0
        front_flash = np.exp(-((u_map - charge_u) ** 2) / 0.0055) if charge_u < 1.04 else 0.0

        # Slightly deepen resting charged steel so bright electric crests pop vividly
        trough_dim = (core * active * (1.0 - np.clip(surge1 * 0.9 + surge2 * 0.6 + pulse_boost, 0.0, 1.0)) * 0.26)[:, :, None]
        rgb = rgb * (1.0 - trough_dim)

        crest = active * (0.14 + 0.95 * surge1 + 0.65 * surge2 + 0.90 * front_flash + 0.65 * pulse_boost)
        rgb += (core * crest)[:, :, None] * np.array([135.0, 128.0, 92.0])[None, None, :]

        # Rapid electric shimmer inside the native lightning arcs
        fil_flick = (0.5 + 0.5 * np.sin(u_map * 22.0 - t_global * 28.0)) ** 2.0
        fil_boost = active * (0.20 + 0.95 * fil_flick + 0.55 * pulse_boost)
        rgb += (filaments * fil_boost)[:, :, None] * np.array([255.0, 224.0, 118.0])[None, None, :]

    out = np.empty_like(arr, dtype=np.uint8)
    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def overlay_blade_crackle(frame_rgb, feats, paste_x, paste_y, charge_u, t_global, pulse_boost=0.0):
    """
    Additive soft plasma bloom + razor-thin 1px high-voltage electric micro-arcs
    hugging ONLY the charged portion of the blade (zero thick painted zigzags).
    """
    if charge_u <= 0.02:
        return frame_rgb

    arr = frame_rgb.astype(float)
    gh, gw = feats["bloom_mask"].shape
    u_map = feats["u_blade"]
    active = smoothstep_arr((charge_u - u_map + 0.08) / 0.12)
    surge = (0.5 + 0.5 * np.sin((u_map * 5.0 - t_global * 5.6) * math.pi)) ** 2.4
    bloom_local = feats["bloom_mask"] * active * (0.12 + 0.30 * surge + 0.32 * pulse_boost)

    # Clip safely to stage bounds
    sy0, sy1 = max(0, paste_y), min(H, paste_y + gh)
    sx0, sx1 = max(0, paste_x), min(W, paste_x + gw)
    ly0, ly1 = sy0 - paste_y, sy1 - paste_y
    lx0, lx1 = sx0 - paste_x, sx1 - paste_x
    if sy1 > sy0 and sx1 > sx0:
        bm = bloom_local[ly0:ly1, lx0:lx1][:, :, None]
        arr[sy0:sy1, sx0:sx1] += bm * np.array([255.0, 146.0, 36.0])[None, None, :]

    # Crisp 1px crawling high-voltage micro-arcs + tiny sparks via additive mask
    arc_glow_m = Image.new("L", (W, H), 0)
    arc_core_m = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(arc_glow_m)
    cd = ImageDraw.Draw(arc_core_m)

    hx = paste_x + feats["hilt_local"][0]
    hy = paste_y + feats["hilt_local"][1]
    tx = paste_x + feats["tip_local"][0]
    ty = paste_y + feats["tip_local"][1]
    dx, dy = tx - hx, ty - hy
    blen = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / blen, dx / blen

    max_u = min(1.0, charge_u)
    tick = int(t_global * 18.0)

    # 2 short hopping 1px micro-bolts dancing up the charged edge (video_2 smooth vibe + electric crackle)
    for b_idx in range(2):
        seg_start = ((t_global * (0.95 + 0.35 * b_idx) + b_idx * 0.47) % max(0.25, max_u)) * 0.72
        seg_end = min(max_u, seg_start + 0.30)
        if seg_end - seg_start < 0.10:
            continue
        pts = []
        n_steps = 7
        for i in range(n_steps + 1):
            f = i / n_steps
            u = seg_start + (seg_end - seg_start) * f
            if i in (0, n_steps):
                jit = 0.0
            else:
                jit = math.sin(i * 3.7 + tick * 2.3 + b_idx * 5.1) * (6.5 + 3.5 * pulse_boost) * math.sin(f * math.pi)
            pts.append((hx + dx * u + nx * jit, hy + dy * u + ny * jit))
        gd.line(pts, fill=190, width=2)
        cd.line(pts, fill=245, width=1)

    # 6 fine 1px electric sparks snapping off the blade
    for s in range(6):
        su = (t_global * 1.55 + s * 0.21) % 1.0
        if su <= max_u:
            side = 1.0 if s % 2 == 0 else -1.0
            perp = side * (4.0 + 11.0 * ((su * 1.7 + s * 0.3) % 1.0))
            sx = hx + dx * su + nx * perp + (su * 12.0 if side > 0 else 0.0)
            sy = hy + dy * su + ny * perp - su * 5.0
            if 18 < sx < W - 18 and 18 < sy < H - 18:
                cd.rectangle([int(sx), int(sy), int(sx) + 1, int(sy) + 1], fill=255)
                gd.rectangle([int(sx) - 1, int(sy) - 1, int(sx) + 2, int(sy) + 2], fill=135)

    g_np = (np.array(arc_glow_m.filter(ImageFilter.GaussianBlur(radius=1.1)), dtype=float) / 255.0)[:, :, None]
    c_np = (np.array(arc_core_m, dtype=float) / 255.0)[:, :, None]
    arr += g_np * np.array([255.0, 165.0, 40.0])[None, None, :]
    arr += c_np * np.array([255.0, 245.0, 190.0])[None, None, :]
    return np.clip(arr, 0, 255).astype(np.uint8)


def build_base_hud():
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

    draw.rounded_rectangle([8, 8, W - 9, H - 9], radius=8, outline=BORDER_DIM, width=2)
    draw.rounded_rectangle([14, 14, W - 15, H - 15], radius=6, fill=PANEL_BG, outline=BORDER_EMBER, width=2)

    for gx in range(18, W - 16, 16):
        draw.line([(gx, 16), (gx, H - 16)], fill=(18, 10, 12))
    for gy in range(18, H - 16, 16):
        draw.line([(16, gy), (W - 16, gy)], fill=(18, 10, 12))

    for cx, cy, dx, dy in [(22, 22, 12, 12), (W - 23, 22, -12, 12), (22, H - 23, 12, -12), (W - 23, H - 23, -12, -12)]:
        draw.line([(cx, cy), (cx + dx, cy)], fill=SOLAR_ORANGE, width=2)
        draw.line([(cx, cy), (cx, cy + dy)], fill=SOLAR_ORANGE, width=2)

    for i, col in enumerate((MAGMA_CRIMSON, SOLAR_ORANGE, GOLD_BRIGHT)):
        draw.rectangle([32 + i * 10, 11, 38 + i * 10, 15], fill=col)
        draw.rectangle([W - 62 + i * 10, 11, W - 56 + i * 10, 15], fill=col)

    return np.array(img, dtype=np.uint8)


def eval_bezier(p0, p1, ctrl, u):
    iu = 1.0 - u
    return (
        iu * iu * p0[0] + 2 * iu * u * ctrl[0] + u * u * p1[0],
        iu * iu * p0[1] + 2 * iu * u * ctrl[1] + u * u * p1[1],
    )


def draw_crescent_slash_additive(frame_rgb, p0, p1, ctrl, prog, max_w=9.5, seed=1.0):
    """
    Pure float RGB additive curved katana crescent (ZERO grey alpha-composite artifacts!).
    Launches smoothly along the katana's true arc with needle-sharp tapered ends and electric crackle.
    """
    if not (0.0 <= prog <= 1.0):
        return frame_rgb

    head_u = min(1.0, smoothstep(min(1.0, prog * 1.30)))
    tail_u = max(0.0, smoothstep(max(0.0, (prog - 0.26) / 0.74)))
    fade = 1.0 if prog < 0.62 else max(0.0, (1.0 - prog) / 0.38)
    if head_u - tail_u < 0.02 or fade <= 0.02:
        return frame_rgb

    def bezier_tan(u):
        return (
            2 * (1 - u) * (ctrl[0] - p0[0]) + 2 * u * (p1[0] - ctrl[0]),
            2 * (1 - u) * (ctrl[1] - p0[1]) + 2 * u * (p1[1] - ctrl[1]),
        )

    def make_taper_poly(scale_w):
        top_pts, bot_pts = [], []
        n_pts = 30
        for i in range(n_pts):
            s = i / (n_pts - 1)
            u = tail_u + (head_u - tail_u) * s
            px, py = eval_bezier(p0, p1, ctrl, u)
            tx, ty = bezier_tan(u)
            tl = max(1e-4, math.hypot(tx, ty))
            nx, ny = -ty / tl, tx / tl
            # Razor-sharp pointed tips at s=0 and s=1, sleekest arc belly near s=0.64
            taper = (math.sin(s * math.pi) ** 1.05) * (0.55 + 0.60 * s)
            hw = scale_w * taper * fade
            top_pts.append((px + nx * hw, py + ny * hw))
            bot_pts.append((px - nx * hw, py - ny * hw))
        return top_pts + list(reversed(bot_pts))

    m_bloom = Image.new("L", (W, H), 0)
    m_gold = Image.new("L", (W, H), 0)
    m_core = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m_bloom).polygon(make_taper_poly(max_w * 1.60), fill=int(235 * fade))
    ImageDraw.Draw(m_gold).polygon(make_taper_poly(max_w * 0.72), fill=int(245 * fade))
    ImageDraw.Draw(m_core).polygon(make_taper_poly(max_w * 0.28), fill=int(255 * fade))

    # Fine 1px crackling high-voltage filament hugging the crescent + electric sparks
    cd = ImageDraw.Draw(m_core)
    gd = ImageDraw.Draw(m_gold)
    bolt_pts = []
    for i in range(15):
        s = i / 14.0
        u = tail_u + (head_u - tail_u) * s
        px, py = eval_bezier(p0, p1, ctrl, u)
        tx, ty = bezier_tan(u)
        tl = max(1e-4, math.hypot(tx, ty))
        nx, ny = -ty / tl, tx / tl
        j = 0.0 if i in (0, 14) else math.sin(s * 19.0 + prog * 26.0 + seed) * (max_w * 0.90) * math.sin(s * math.pi)
        bolt_pts.append((px + nx * j, py + ny * j))
    gd.line(bolt_pts, fill=int(210 * fade), width=2)
    cd.line(bolt_pts, fill=int(245 * fade), width=1)

    for k in range(12):
        su = tail_u + (head_u - tail_u) * (0.25 + 0.73 * ((k * 0.37) % 1.0))
        px, py = eval_bezier(p0, p1, ctrl, su)
        ang = k * 1.25 + prog * 8.0 + seed
        dist = 5.0 + (k % 4) * 5.0 + prog * 13.0
        sx = px + math.cos(ang) * dist
        sy = py + math.sin(ang) * dist * 0.65
        if 18 < sx < W - 18 and 18 < sy < H - 18:
            cd.rectangle([sx, sy, sx + 1, sy + 1], fill=int(240 * fade))
            gd.rectangle([sx - 1, sy - 1, sx + 2, sy + 2], fill=int(165 * fade))

    bloom_f = (np.array(m_bloom.filter(ImageFilter.GaussianBlur(radius=4.0)), dtype=float) / 255.0)[:, :, None]
    gold_f = (np.array(m_gold.filter(ImageFilter.GaussianBlur(radius=0.8)), dtype=float) / 255.0)[:, :, None]
    core_f = (np.array(m_core, dtype=float) / 255.0)[:, :, None]

    # Pure additive incandescent plasma (warm yellow-white core -> never collapses into grey!)
    arr = frame_rgb.astype(float)
    arr += bloom_f * np.array([255.0, 88.0, 18.0])[None, None, :] * 0.92
    arr += gold_f * np.array([255.0, 186.0, 48.0])[None, None, :] * 0.95
    arr += core_f * np.array([255.0, 246.0, 196.0])[None, None, :] * 1.05
    return np.clip(arr, 0, 255).astype(np.uint8)


def make_plasma_palette_anchor(width):
    """
    Compact synthetic color anchor strip used ONLY during palette calculation so
    warm incandescent yellow-white/gold/orange plasma tones ALWAYS keep dedicated
    256-color palette entries (prevents white-hot slashes from ever quantizing to grey).
    """
    ramp_colors = [
        (10, 8, 10), (36, 12, 12), (110, 24, 18), (190, 44, 24),
        (238, 86, 22), (255, 136, 32), (255, 182, 54), (255, 214, 96),
        (255, 236, 152), (255, 246, 196), (255, 252, 226),
    ]
    strip = np.zeros((24, width, 3), dtype=np.uint8)
    n = len(ramp_colors) - 1
    for x in range(width):
        t = (x / max(1, width - 1)) * n
        i = min(n - 1, int(t))
        f = t - i
        strip[:, x] = lerp_color(ramp_colors[i], ramp_colors[i + 1], f)
    return strip


def main():
    poses = load_deserter_poses()
    lit_banner, dark_banner, banner_alpha, row_split = load_clean_banner(max_w=474, max_h=176)
    base_hud = build_base_hud()

    guard = poses["guard"]
    gx = 18
    gy = H - 14 - guard.height

    bh, bw = lit_banner.shape[:2]
    bx = 278 + (W - 294 - bw) // 2
    by = 24 + (182 - bh) // 2

    feats = analyze_guard_features(guard, gx, gy)
    eye_x, eye_y = feats["eye_center"]
    print(f"Guard {guard.size} at ({gx},{gy}) | Banner {bw}x{bh} at ({bx},{by}) | Row split y={by + row_split}.")

    yy, xx = np.mgrid[0:H, 0:W]
    dist_eyes = np.hypot(xx - eye_x, yy - eye_y)

    # Fine 2px pixel-scatter noise (video_2.webm dissolve vibe)
    rng = np.random.default_rng(1337)
    fine_noise_small = rng.random((H // 2, W // 2))
    fine_noise = np.repeat(np.repeat(fine_noise_small, 2, axis=0), 2, axis=1)

    diag_norm = (xx / W) * 0.45 + ((H - yy) / H) * 0.35 + (dist_eyes / 860.0) * 0.20
    dissolve_field = diag_norm * 0.52 + fine_noise * 0.48

    embers = [
        (
            float(rng.uniform(22, W - 22)),
            float(rng.uniform(22, H - 22)),
            float(rng.uniform(14.0, 38.0)),
            float(rng.uniform(0.0, 6.28)),
            int(rng.integers(1, 2)),
        )
        for _ in range(30)
    ]

    def make_pose_layer(pose_key, dx=0, dy=0, charge_u=1.15, t_global=0.0, pulse_boost=0.0):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if pose_key == "guard":
            spr = render_electric_guard_sprite(feats, charge_u=charge_u, t_global=t_global, pulse_boost=pulse_boost)
        else:
            spr = poses[pose_key]
        px = gx + (guard.width - spr.width) // 2 + int(dx)
        py = H - 14 - spr.height + int(dy)
        layer.paste(spr, (px, py), spr)
        return layer, px, py

    def compose_scene(
        pose_a="guard",
        pose_b=None,
        pose_blend=0.0,
        pose_dx=0,
        pose_dy=0,
        banner_mode="dark",
        h_cut_x=-1,
        d_cut_u=-1.0,
        tag_alpha=0.0,
        wire_glow=0.0,
        sheen_u=-1.0,
        charge_u=1.15,
        pulse_boost=0.0,
        t_global=0.0,
        show_embers=True,
    ):
        frame = base_hud.copy().astype(float)

        # 1. 6REBEL / SINNER9 forged typography
        if banner_mode == "dark":
            b_img = dark_banner.copy()
            if wire_glow > 0.0:
                b_img = np.clip(b_img * (1.0 + 0.45 * wire_glow) + lit_banner * (0.14 * wire_glow), 0, 255)
        elif banner_mode == "hslash":
            b_img = dark_banner.copy()
            local_x = max(0, min(bw, int(h_cut_x - bx)))
            if local_x > 0:
                b_img[:row_split, :local_x] = lit_banner[:row_split, :local_x]
                fl_w = min(26, local_x)
                ramp = np.linspace(0.0, 1.0, fl_w)[None, :, None]
                b_img[:row_split, local_x - fl_w : local_x] = np.clip(
                    b_img[:row_split, local_x - fl_w : local_x] + ramp * np.array([85.0, 68.0, 28.0])[None, None, :],
                    0, 255,
                )
        elif banner_mode == "dslash":
            b_img = dark_banner.copy()
            b_img[:row_split, :] = lit_banner[:row_split, :]
            by_g, bx_g = np.mgrid[0:bh, 0:bw]
            diag_m = (bx_g / max(bw, 1)) * 0.78 + ((by_g - row_split) / max(bh - row_split, 1)) * 0.22
            rev = (by_g >= row_split) & (diag_m <= d_cut_u)
            b_img = np.where(rev[:, :, None], lit_banner, b_img)
            seam = (by_g >= row_split) & (np.abs(diag_m - d_cut_u) < 0.065)
            b_img = np.where(
                seam[:, :, None],
                np.clip(b_img + np.array([92.0, 74.0, 32.0])[None, None, :], 0, 255),
                b_img,
            )
        else:
            b_img = lit_banner.copy()
            if 0.0 <= sheen_u <= 1.25:
                by_g, bx_g = np.mgrid[0:bh, 0:bw]
                band = (bx_g / max(bw, 1)) - (by_g / max(bh, 1)) * 0.35
                sh = np.exp(-((band - (sheen_u - 0.15)) ** 2) / 0.0045)
                b_img = np.clip(b_img + sh[:, :, None] * np.array([72.0, 62.0, 38.0])[None, None, :], 0, 255)

        roi = frame[by : by + bh, bx : bx + bw]
        frame[by : by + bh, bx : bx + bw] = roi * (1.0 - banner_alpha) + b_img * banner_alpha

        pil = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), mode="RGB")
        draw = ImageDraw.Draw(pil)

        # 2. Razor-sharp widened-pitch pixel-font tagline & status plates
        cx_ban = bx + bw // 2
        p1_w, p1_h = 376, 17
        p1_x, p1_y = cx_ban - p1_w // 2, 213
        p2_w, p2_h = 172, 16
        p2_x, p2_y = cx_ban - p2_w // 2, 236

        if tag_alpha > 0.04:
            bd1 = lerp_color(PANEL_BG, BORDER_EMBER, tag_alpha)
            fg1 = lerp_color(PANEL_BG, GOLD_BRIGHT, tag_alpha)
            bg1 = lerp_color(PANEL_BG, (22, 10, 12), tag_alpha)
            sh1 = lerp_color(PANEL_BG, (8, 4, 5), tag_alpha)
            draw.rectangle([p1_x, p1_y, p1_x + p1_w, p1_y + p1_h], fill=bg1, outline=bd1, width=1)
            draw.rectangle([p1_x, p1_y, p1_x + 3, p1_y + p1_h], fill=lerp_color(PANEL_BG, SOLAR_ORANGE, tag_alpha))
            draw.rectangle([p1_x + p1_w - 3, p1_y, p1_x + p1_w, p1_y + p1_h], fill=lerp_color(PANEL_BG, SOLAR_ORANGE, tag_alpha))
            draw_pixel_text(
                draw, cx_ban, p1_y + 5,
                "DATA ANALYST // CYBER DESERTER // WASTELAND DAEMON",
                fg1, scale=1, letter_gap=2, align="center", shadow=sh1,
            )

            bd2 = lerp_color(PANEL_BG, BORDER_DIM, tag_alpha)
            fg2 = lerp_color(PANEL_BG, TEXT_MUTED, tag_alpha)
            draw.rectangle([p2_x, p2_y, p2_x + p2_w, p2_y + p2_h], fill=bg1, outline=bd2, width=1)
            led_on = 0.55 + 0.45 * math.sin(t_global * 6.5)
            led_col = lerp_color(PANEL_BG, SOLAR_ORANGE if led_on > 0.5 else MAGMA_CRIMSON, tag_alpha)
            draw.rectangle([p2_x + 8, p2_y + 6, p2_x + 11, p2_y + 9], fill=led_col)
            draw_pixel_text(
                draw, cx_ban + 6, p2_y + 5,
                "[ STATUS: AT LARGE ]",
                fg2, scale=1, letter_gap=2, align="center", shadow=sh1,
            )
        else:
            draw.rectangle([p1_x, p1_y, p1_x + p1_w, p1_y + p1_h], outline=(34, 15, 16), width=1)
            draw.rectangle([p2_x, p2_y, p2_x + p2_w, p2_y + p2_h], outline=(28, 13, 14), width=1)

        # 3. Ambient rising embers
        if show_embers:
            for ex0, ey0, spd, ph, sz in embers:
                ey = 20 + ((ey0 - t_global * spd) % (H - 40))
                ex = ex0 + math.sin(t_global * 2.0 + ph) * 7.0
                if 18 < ex < W - 18 and 18 < ey < H - 18:
                    br = 0.5 + 0.5 * math.sin(t_global * 4.8 + ph)
                    col = GOLD_BRIGHT if br > 0.78 else (SOLAR_ORANGE if br > 0.45 else MAGMA_CRIMSON)
                    draw.rectangle([int(ex), int(ey), int(ex) + sz, int(ey) + sz], fill=col)

        # 4. Composite deserter pose (with smooth kinetic blend between poses)
        layer_a, pax, pay = make_pose_layer(pose_a, dx=pose_dx, dy=pose_dy, charge_u=charge_u, t_global=t_global, pulse_boost=pulse_boost)
        if pose_b is not None and pose_blend > 0.01:
            layer_b, _, _ = make_pose_layer(pose_b, dx=pose_dx, dy=pose_dy, charge_u=charge_u, t_global=t_global, pulse_boost=pulse_boost)
            mix = np.array(layer_a, dtype=float) * (1.0 - pose_blend) + np.array(layer_b, dtype=float) * pose_blend
            comp_layer = Image.fromarray(np.clip(mix, 0, 255).astype(np.uint8), mode="RGBA")
        else:
            comp_layer = layer_a

        pil = Image.alpha_composite(pil.convert("RGBA"), comp_layer).convert("RGB")
        out_arr = np.array(pil, dtype=np.uint8)

        # 5. Additive high-voltage blade bloom & 1px micro-arcs
        if pose_a == "guard" and (pose_b is None or pose_blend < 0.35):
            out_arr = overlay_blade_crackle(out_arr, feats, pax, pay, charge_u=charge_u, t_global=t_global, pulse_boost=pulse_boost)

        return out_arr

    # Reference clean start scene (bare gunmetal sword + dark steel banner, ZERO smudge)
    scene_start = compose_scene(pose_a="guard", banner_mode="dark", charge_u=-0.25, t_global=0.0, show_embers=False)
    obsidian_canvas = np.full((H, W, 3), OBSIDIAN, dtype=np.uint8)

    raw_frames = []
    durations = []
    key_indices = []
    t = 0.0

    # =========================================================================
    # EXACT 15,380 ms UNIFIED TIMELINE (288 frames, 25fps motion, 0 desync)
    # =========================================================================

    # PHASE 1 [0.00-1.80s] (36 x 50ms = 1800ms): Pure obsidian + fine dust + ONLY 2 crisp visor eyes blink awake
    for k in range(36):
        u = k / 35.0
        if k == 24:
            key_indices.append(len(raw_frames))
        twinkle = 0.5 + 0.5 * np.sin((fine_noise * 18.0 + k * 0.45) * math.pi)
        dust_m = ((fine_noise > 0.87) * twinkle * (0.12 + 0.14 * u))[:, :, None]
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
            frame += (feats["visor_halo"] * eye_lvl)[:, :, None] * np.array([255.0, 122.0, 26.0])[None, None, :] * 0.90
            frame += (feats["visor_core"] * eye_lvl)[:, :, None] * np.array([255.0, 236.0, 148.0])[None, None, :] * 1.15

        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(50)
        t += 0.050

    diag_blackout_idx = 28  # crisp 2-eye check frame

    # PHASE 2 [1.80-3.60s] (45 x 40ms = 1800ms, 25fps): Electric 2px pixel-scatter wave reveal from visor
    for k in range(45):
        u = k / 44.0
        if k == 20:
            key_indices.append(len(raw_frames))
        wave_r = smoothstep(u) * 870.0
        eff_dist = dist_eyes + (fine_noise - 0.5) * 70.0
        reveal = smoothstep_arr((wave_r - eff_dist) / 56.0)[:, :, None]

        # Electric gold-white spark rim along the sweeping pixel wave front
        edge_band = np.exp(-(((eff_dist - (wave_r - 16.0)) / 20.0) ** 2)) * (1.0 - 0.30 * u)
        spark_rim = (edge_band * (fine_noise > 0.70))[:, :, None]
        frame = obsidian_canvas.astype(float) * (1.0 - reveal) + scene_start.astype(float) * reveal
        frame += (edge_band * (0.30 + 0.60 * fine_noise))[:, :, None] * np.array([255.0, 142.0, 38.0])[None, None, :]
        frame += spark_rim * np.array([255.0, 242.0, 178.0])[None, None, :] * 0.95

        frame += (feats["visor_halo"] * 0.48)[:, :, None] * np.array([255.0, 134.0, 32.0])[None, None, :]
        frame += (feats["visor_core"] * 0.42)[:, :, None] * np.array([255.0, 240.0, 168.0])[None, None, :]

        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(40)
        t += 0.040

    diag_uncharged_idx = len(raw_frames)  # clean bare-steel blade check frame

    # PHASE 3 [3.60-7.80s] (84 x 50ms = 4200ms, 20fps): Bare steel -> hilt-to-tip electric surge & crackling pulses
    for k in range(84):
        u = k / 83.0
        if k in (18, 46, 74):
            key_indices.append(len(raw_frames))
        # Brief 0.25s clean bare-steel beat before electric ignition climbs hilt -> tip
        if u < 0.06:
            charge_u = -0.25
        else:
            charge_u = -0.10 + smoothstep(min(1.0, (u - 0.06) / 0.36)) * 1.25

        p_boost = 0.0
        wire_g = 0.10 + 0.10 * math.sin(u * math.pi * 6.0)
        for p_t in (0.44, 0.68, 0.89):
            if abs(u - p_t) < 0.08:
                p_boost = math.cos(((u - p_t) / 0.08) * (math.pi * 0.5)) ** 2
                wire_g = max(wire_g, p_boost * 0.85)
        breath = math.sin(u * math.pi * 4.0) * 1.2
        frame = compose_scene(
            pose_a="guard",
            pose_dy=breath,
            banner_mode="dark",
            wire_glow=wire_g,
            charge_u=charge_u,
            pulse_boost=p_boost,
            t_global=t,
        )
        vp = 0.15 + 0.14 * (0.5 + 0.5 * math.sin(u * math.pi * 6.0))
        frame = np.clip(
            frame.astype(float) + (feats["visor_halo"] * vp)[:, :, None] * np.array([255.0, 140.0, 36.0])[None, None, :],
            0, 255,
        ).astype(np.uint8)
        raw_frames.append(frame)
        durations.append(50)
        t += 0.050

    # PHASE 4A [7.80-8.20s] (10 x 40ms = 400ms, 25fps): Horizontal blade-origin crescent unveils 6REBEL
    # Launches directly off the hslash katana arc at chest/tip level (206, 166) -> curves cleanly across 6REBEL!
    h_p0 = (206.0, 166.0)
    h_ctrl = (425.0, 80.0)
    h_p1 = (W - 18.0, float(by + int(row_split * 0.48)))
    diag_hslash_idx = len(raw_frames) + 4
    for k in range(10):
        u = k / 9.0
        if k in (3, 5, 7):
            key_indices.append(len(raw_frames))
        head_u = min(1.0, smoothstep(min(1.0, u * 1.30)))
        tip_x, _ = eval_bezier(h_p0, h_p1, h_ctrl, head_u)
        lunge = math.sin(u * math.pi) * 8.0
        pa, pb, bl = ("guard", "hslash", (k + 1) / 3.0) if k < 2 else ("hslash", None, 0.0)
        frame = compose_scene(
            pose_a=pa,
            pose_b=pb,
            pose_blend=bl,
            pose_dx=lunge,
            banner_mode="hslash",
            h_cut_x=tip_x,
            t_global=t,
        )
        frame = draw_crescent_slash_additive(frame, h_p0, h_p1, h_ctrl, u, max_w=9.5, seed=1.3)
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 4B [8.20-8.64s] (11 x 40ms = 440ms, 25fps): Diagonal blade-origin crescent unveils SINNER9 + taglines
    # Launches off the dslash downward katana arc (226, 168) -> sweeps cleanly across SINNER9 (zero mask/eye overlap!)
    d_p0 = (226.0, 168.0)
    d_ctrl = (505.0, 150.0)
    d_p1 = (W - 16.0, 212.0)
    diag_dslash_idx = len(raw_frames) + 5
    for k in range(11):
        u = k / 10.0
        if k in (3, 5, 7):
            key_indices.append(len(raw_frames))
        head_u = min(1.0, smoothstep(min(1.0, u * 1.30)))
        tip_x, _ = eval_bezier(d_p0, d_p1, d_ctrl, head_u)
        cut_prog = (tip_x - bx) / max(1.0, float(bw)) + 0.06
        lunge = math.sin(u * math.pi) * 9.0
        pa, pb, bl = ("hslash", "dslash", (k + 1) / 3.0) if k < 2 else ("dslash", None, 0.0)
        frame = compose_scene(
            pose_a=pa,
            pose_b=pb,
            pose_blend=bl,
            pose_dx=lunge,
            banner_mode="dslash",
            d_cut_u=cut_prog,
            tag_alpha=smoothstep(max(0.0, (u - 0.34) / 0.66)),
            t_global=t,
        )
        frame = draw_crescent_slash_additive(frame, d_p0, d_p1, d_ctrl, u, max_w=10.0, seed=4.7)
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 4C [8.64-8.80s] (4 x 40ms = 160ms, 25fps): Smooth kinetic recoil blend back to guard
    for k in range(4):
        u = (k + 1) / 4.0
        frame = compose_scene(
            pose_a="dslash",
            pose_b="guard",
            pose_blend=smoothstep(u),
            pose_dx=(1.0 - u) * 5.0,
            banner_mode="lit",
            tag_alpha=1.0,
            charge_u=1.15,
            t_global=t,
        )
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 5 [8.80-14.08s] (66 x 80ms = 5280ms): Hero hold — blazing letters + crackling electric katana
    for k in range(66):
        u = k / 65.0
        if k in (14, 34, 54):
            key_indices.append(len(raw_frames))
        breath = math.sin(u * math.pi * 4.0) * 1.2
        sheen = (u - 0.22) / 0.42 if 0.22 <= u <= 0.74 else -1.0
        frame = compose_scene(
            pose_a="guard",
            pose_dy=breath,
            banner_mode="lit",
            tag_alpha=1.0,
            sheen_u=sheen,
            charge_u=1.15,
            t_global=t,
        )
        vp = 0.14 + 0.12 * (0.5 + 0.5 * math.sin(u * math.pi * 6.0))
        frame = np.clip(
            frame.astype(float) + (feats["visor_halo"] * vp)[:, :, None] * np.array([255.0, 144.0, 38.0])[None, None, :],
            0, 255,
        ).astype(np.uint8)
        raw_frames.append(frame)
        durations.append(80)
        t += 0.080

    # PHASE 6 [14.08-15.38s] (31 x 40ms + 1 x 60ms = 1300ms, 25fps): Reverse fine 2px dissolve -> ONLY 2 eyes linger
    end_clean = raw_frames[-1].astype(float)
    rev_durs = [40] * 31 + [60]
    for k, ms in enumerate(rev_durs):
        u = k / (len(rev_durs) - 1)
        if k == 16:
            key_indices.append(len(raw_frames))
        thresh = smoothstep(u) * 1.22 - 0.08
        keep = smoothstep_arr((dissolve_field - thresh) / 0.18)[:, :, None]
        ember_edge = np.exp(-(((dissolve_field - thresh) / 0.052) ** 2)) * (1.0 - u) * 0.55

        frame = obsidian_canvas.astype(float) * (1.0 - keep) + end_clean * keep
        frame += ember_edge[:, :, None] * np.array([255.0, 128.0, 34.0])[None, None, :]

        eye_hold = max(0.0, 1.0 - smoothstep(max(0.0, (u - 0.58) / 0.42)))
        if eye_hold > 0.02:
            frame += (feats["visor_halo"] * eye_hold * 0.72)[:, :, None] * np.array([255.0, 124.0, 28.0])[None, None, :]
            frame += (feats["visor_core"] * eye_hold * 0.92)[:, :, None] * np.array([255.0, 236.0, 150.0])[None, None, :]

        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(ms)
        t += ms / 1000.0

    # Global 256-color palette anchored with dedicated warm incandescent plasma ramp + slash keyframes
    sample_idxs = sorted(set(list(np.linspace(0, len(raw_frames) - 1, 16, dtype=int)) + key_indices))
    anchor = make_plasma_palette_anchor(W)
    strip = np.vstack([raw_frames[i] for i in sample_idxs] + [anchor, anchor, anchor])
    pal = Image.fromarray(strip, mode="RGB").quantize(colors=256, method=Image.Quantize.FASTOCTREE)
    q_frames = [
        Image.fromarray(arr, mode="RGB").quantize(palette=pal, dither=Image.Dither.NONE)
        for arr in raw_frames
    ]

    # Save local 4-frame precision verify sheet (do not commit)
    diag = np.vstack([
        np.array(q_frames[diag_blackout_idx].convert("RGB")),
        np.array(q_frames[diag_uncharged_idx].convert("RGB")),
        np.array(q_frames[diag_hslash_idx].convert("RGB")),
        np.array(q_frames[diag_dslash_idx].convert("RGB")),
    ])
    Image.fromarray(diag, mode="RGB").save("debug_precision_check.png")
    print("Saved debug_precision_check.png (4-row check: 2 eyes / bare steel / hslash / dslash — quantized!).")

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
