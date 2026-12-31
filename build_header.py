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
WHITE_HOT = (255, 248, 228)
TEXT_MUTED = (188, 158, 144)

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
    " ": ["00000","00000","00000","00000","00000","00000","00000"],
}


def draw_pixel_text(draw, x, y, text, color, scale=1, align="left", shadow=None):
    text = text.upper()
    char_w = 6 * scale
    total_w = len(text) * char_w - scale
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
    a_arr = np.where(is_bg, np.minimum(a_arr, 85), np.maximum(a_arr, 220))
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
    """
    Auto-crop the clean forged 6REBEL / SINNER9 lettering (ignoring bottom-right sparkle),
    compute seamless edge-feathered alpha, exact unlit steel twin, and row split line.
    """
    if not os.path.exists(BANNER_PATH):
        sys.exit(f"Error: '{BANNER_PATH}' not found. Save the new 6REBEL SINNER9 image as '{BANNER_PATH}'.")
    arr = np.array(Image.open(BANNER_PATH).convert("RGB"), dtype=np.uint8)
    h, w = arr.shape[:2]

    # Mask out small bottom-right corner sparkle outside the lettering box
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

    # Seamless alpha: flood-fill dark obsidian backdrop outside letters, keep glowing sparks smooth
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
    # Feather edge gently + preserve faint outer spark glow
    soft_a = np.array(
        Image.fromarray((solid_alpha * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=1.0)),
        dtype=float,
    ) / 255.0
    glow_a = np.clip((lum - 14.0) / 55.0, 0.0, 1.0)
    alpha = np.clip(np.maximum(np.where(is_bg, glow_a * 0.85, solid_alpha), soft_a * 0.75), 0.0, 1.0)

    # Build exact pixel-aligned dark unlit gunmetal version (zero alignment jitter!)
    gray = 0.299 * lit_rgb[:, :, 0] + 0.587 * lit_rgb[:, :, 1] + 0.114 * lit_rgb[:, :, 2]
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    edges = np.clip((gx + gy) * 0.55, 0.0, 90.0)
    dark_base = np.stack([
        np.clip(gray * 0.18 + edges * 0.42 + 6.0, 0, 255),
        np.clip(gray * 0.14 + edges * 0.24 + 4.0, 0, 255),
        np.clip(gray * 0.15 + edges * 0.20 + 5.0, 0, 255),
    ], axis=2)

    # Detect exact gap row between 6REBEL (top line) and SINNER9 (bottom line)
    row_mass = (lum > 45).mean(axis=1)
    search_a, search_b = int(nh * 0.40), int(nh * 0.56)
    row_split = search_a + int(np.argmin(row_mass[search_a:search_b]))
    print(f"Loaded clean banner {nw}x{nh}px (exact 6REBEL/SINNER9 split at y={row_split}).")
    return lit_rgb.astype(float), dark_base, alpha[:, :, None], row_split


def analyze_guard_features(guard_rgba, gx, gy):
    """
    Detect exact pixel masks on the 800x280 stage for:
      1. Visor amber eyes (opening blink & EMP/wave origin)
      2. Katana blade core, native electric arcs, and along-blade coordinate u (0=hilt, 1=tip)
    """
    stage = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    stage.paste(guard_rgba, (gx, gy), guard_rgba)
    arr = np.array(stage, dtype=np.uint8)
    r = arr[:, :, 0].astype(float)
    g = arr[:, :, 1].astype(float)
    b = arr[:, :, 2].astype(float)
    a = arr[:, :, 3]
    yy, xx = np.mgrid[0:H, 0:W]

    # 1. Visor eyes inside head bounding box
    head_box = (
        (xx >= gx + int(guard_rgba.width * 0.34))
        & (xx <= gx + int(guard_rgba.width * 0.68))
        & (yy >= gy + int(guard_rgba.height * 0.16))
        & (yy <= gy + int(guard_rgba.height * 0.38))
    )
    amber_eyes = head_box & (a > 120) & (r > 180) & (g > 90) & ((r - b) > 65)
    eys, exs = np.where(amber_eyes)
    if len(exs) >= 8:
        eye_x, eye_y = int(round(exs.mean())), int(round(eys.mean()))
        m_img = Image.fromarray(np.where(amber_eyes, 255, 0).astype(np.uint8), mode="L")
        m_tight = np.array(m_img, dtype=float) / 255.0
        m_bloom = np.array(m_img.filter(ImageFilter.GaussianBlur(radius=4.0)), dtype=float) / 255.0
        visor_core = m_tight
        visor_halo = np.clip(m_bloom * 1.45, 0.0, 1.0)
    else:
        eye_x, eye_y = gx + int(guard_rgba.width * 0.52), gy + int(guard_rgba.height * 0.27)
        visor_core = np.zeros((H, W), dtype=float)
        for ox in (-9, 9):
            visor_core = np.maximum(visor_core, np.exp(-((xx - (eye_x + ox)) ** 2 + (yy - eye_y) ** 2) / 10.0))
        visor_halo = np.clip(
            np.array(Image.fromarray((visor_core * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=4.0)), dtype=float) / 255.0 * 1.5,
            0.0,
            1.0,
        )

    # 2. Katana blade line geometry (hilt -> tip in guard pose)
    hx, hy = gx + guard_rgba.width * 0.34, gy + guard_rgba.height * 0.80
    tx, ty = gx + guard_rgba.width * 0.94, gy + guard_rgba.height * 0.11
    vx, vy = tx - hx, ty - hy
    vlen2 = max(1.0, vx * vx + vy * vy)
    vlen = math.sqrt(vlen2)

    u_blade = ((xx - hx) * vx + (yy - hy) * vy) / vlen2
    d_perp = np.abs((xx - hx) * (-vy) + (yy - hy) * vx) / vlen

    on_sword_zone = (u_blade >= -0.02) & (u_blade <= 1.05) & (a > 35)
    warm_bright = ((r > 165) & (g > 95) & ((r - b) > 35)) | ((r > 218) & (g > 200))

    # Core steel edge vs. surrounding crackling lightning arcs
    raw_core = on_sword_zone & (d_perp < 14.0) & warm_bright
    raw_arcs = on_sword_zone & (d_perp >= 10.0) & (d_perp < 44.0) & warm_bright

    core_img = Image.fromarray(np.where(raw_core, 255, 0).astype(np.uint8), mode="L")
    blade_core = np.array(core_img.filter(ImageFilter.GaussianBlur(radius=0.9)), dtype=float) / 255.0
    blade_bloom = np.array(core_img.filter(ImageFilter.GaussianBlur(radius=5.5)), dtype=float) / 255.0

    arcs_img = Image.fromarray(np.where(raw_arcs, 255, 0).astype(np.uint8), mode="L")
    blade_arcs = np.array(arcs_img.filter(ImageFilter.GaussianBlur(radius=0.7)), dtype=float) / 255.0

    return {
        "eye_center": (eye_x, eye_y),
        "visor_core": visor_core,
        "visor_halo": visor_halo,
        "u_blade": np.clip(u_blade, 0.0, 1.0),
        "blade_core": blade_core,
        "blade_bloom": np.clip(blade_bloom * 1.45, 0.0, 1.0),
        "blade_arcs": blade_arcs,
        "hilt": (hx, hy),
        "tip": (tx, ty),
    }


def build_base_hud():
    """Unified 800x280 chamfered Magma Wasteland frame matching Trigun & Goblin."""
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

    # Corner tactical brackets
    for cx, cy, dx, dy in [(22, 22, 12, 12), (W - 23, 22, -12, 12), (22, H - 23, 12, -12), (W - 23, H - 23, -12, -12)]:
        draw.line([(cx, cy), (cx + dx, cy)], fill=SOLAR_ORANGE, width=2)
        draw.line([(cx, cy), (cx, cy + dy)], fill=SOLAR_ORANGE, width=2)

    # Top rail accent LEDs
    for i, col in enumerate((MAGMA_CRIMSON, SOLAR_ORANGE, GOLD_BRIGHT)):
        draw.rectangle([32 + i * 10, 11, 38 + i * 10, 15], fill=col)
        draw.rectangle([W - 62 + i * 10, 11, W - 56 + i * 10, 15], fill=col)

    return np.array(img, dtype=np.uint8)


def draw_crescent_slash(frame_rgb, p0, p1, ctrl_offset, prog, max_w=10.5, seed=1.0):
    """
    Sleek needle-tapered curved katana crescent slash (no blocky sticks or circle tips)
    with soft solar bloom, incandescent core, fine electric crackle, and micro sparks.
    """
    if not (0.0 <= prog <= 1.0):
        return frame_rgb

    head_u = min(1.0, smoothstep(min(1.0, prog * 1.32)))
    tail_u = max(0.0, smoothstep(max(0.0, (prog - 0.28) / 0.72)))
    fade = 1.0 if prog < 0.65 else max(0.0, (1.0 - prog) / 0.35)
    if head_u - tail_u < 0.02 or fade <= 0.02:
        return frame_rgb

    x0, y0 = p0
    x1, y1 = p1
    cx = (x0 + x1) * 0.5 + ctrl_offset[0]
    cy = (y0 + y1) * 0.5 + ctrl_offset[1]

    def bezier(u):
        iu = 1.0 - u
        return (
            iu * iu * x0 + 2 * iu * u * cx + u * u * x1,
            iu * iu * y0 + 2 * iu * u * cy + u * u * y1,
        )

    def bezier_tan(u):
        return (
            2 * (1 - u) * (cx - x0) + 2 * u * (x1 - cx),
            2 * (1 - u) * (cy - y0) + 2 * u * (y1 - cy),
        )

    def make_taper_poly(scale_w):
        top_pts, bot_pts = [], []
        n_pts = 26
        for i in range(n_pts):
            s = i / (n_pts - 1)
            u = tail_u + (head_u - tail_u) * s
            px, py = bezier(u)
            tx, ty = bezier_tan(u)
            tl = max(1e-4, math.hypot(tx, ty))
            nx, ny = -ty / tl, tx / tl
            # Sharp pointed tips at s=0 and s=1, fullest near s=0.68 (leading blade belly)
            taper = (math.sin(s * math.pi) ** 0.85) * (0.65 + 0.55 * s)
            hw = scale_w * taper * fade
            top_pts.append((px + nx * hw, py + ny * hw))
            bot_pts.append((px - nx * hw, py - ny * hw))
        return top_pts + list(reversed(bot_pts))

    # 1. Soft outer plasma bloom
    bloom = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bloom)
    bd.polygon(make_taper_poly(max_w * 1.45), fill=(255, 92, 24, int(155 * fade)))
    bloom = bloom.filter(ImageFilter.GaussianBlur(radius=3.5))

    # 2. Mid gold + razor white-hot inner crescent + fine electric edge crackle
    core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)
    cd.polygon(make_taper_poly(max_w * 0.72), fill=(255, 206, 84, int(230 * fade)))
    cd.polygon(make_taper_poly(max_w * 0.30), fill=(255, 252, 236, int(252 * fade)))

    # Delicate 1px high-voltage lightning filament hugging the crescent
    bolt_pts = []
    for i in range(14):
        s = i / 13.0
        u = tail_u + (head_u - tail_u) * s
        px, py = bezier(u)
        tx, ty = bezier_tan(u)
        tl = max(1e-4, math.hypot(tx, ty))
        nx, ny = -ty / tl, tx / tl
        j = 0.0 if i in (0, 13) else math.sin(s * 17.0 + prog * 24.0 + seed) * (max_w * 0.95) * math.sin(s * math.pi)
        bolt_pts.append((px + nx * j, py + ny * j))
    cd.line(bolt_pts, fill=(255, 244, 195, int(215 * fade)), width=1)

    # Fine 1-2px ember sparks spraying cleanly off the cut
    for k in range(10):
        su = tail_u + (head_u - tail_u) * (0.30 + 0.68 * ((k * 0.37) % 1.0))
        px, py = bezier(su)
        ang = k * 1.15 + prog * 7.0 + seed
        dist = 5.0 + (k % 4) * 5.0 + prog * 12.0
        sx = px + math.cos(ang) * dist
        sy = py + math.sin(ang) * dist * 0.65
        if 18 < sx < W - 18 and 18 < sy < H - 18:
            sz = 1 if k % 2 else 2
            cd.rectangle([sx, sy, sx + sz, sy + sz], fill=(255, 232, 140, int(225 * fade)))

    base = Image.fromarray(frame_rgb, mode="RGB").convert("RGBA")
    out = Image.alpha_composite(Image.alpha_composite(base, bloom), core).convert("RGB")
    return np.array(out, dtype=np.uint8)


def main():
    poses = load_deserter_poses()
    lit_banner, dark_banner, banner_alpha, row_split = load_clean_banner(max_w=474, max_h=176)
    base_hud = build_base_hud()

    guard = poses["guard"]
    gx = 18
    gy = H - 14 - guard.height

    bh, bw = lit_banner.shape[:2]
    bx = 278 + (W - 294 - bw) // 2
    by = 24 + (182 - bh) // 2  # Crisp room below for pixel-font tagline & status plates

    feats = analyze_guard_features(guard, gx, gy)
    eye_x, eye_y = feats["eye_center"]
    print(f"Guard {guard.size} at ({gx},{gy}) | Visor center ({eye_x},{eye_y}) | Banner {bw}x{bh} at ({bx},{by}).")

    # Precompute coordinate grids & fine 2px pixel-scatter noise (video_2.webm dissolve vibe)
    yy, xx = np.mgrid[0:H, 0:W]
    dist_eyes = np.hypot(xx - eye_x, yy - eye_y)

    rng = np.random.default_rng(1337)
    fine_noise_small = rng.random((H // 2, W // 2))
    fine_noise = np.repeat(np.repeat(fine_noise_small, 2, axis=0), 2, axis=1)

    # Organic reverse dissolve field (diagonal sweep + fine 2px scatter, eyes stay brightest last)
    diag_norm = (xx / W) * 0.45 + ((H - yy) / H) * 0.35 + (dist_eyes / 860.0) * 0.20
    dissolve_field = diag_norm * 0.52 + fine_noise * 0.48

    # Subtle ambient rising embers across full 800x280 canvas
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

    # Pre-paste each pose onto a clean RGBA layer so smooth kinetic crossfades are effortless
    def make_pose_layer(pose_key, dx=0, dy=0):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        spr = poses[pose_key]
        px = gx + (guard.width - spr.width) // 2 + int(dx)
        py = H - 14 - spr.height + int(dy)
        layer.paste(spr, (px, py), spr)
        return layer

    def apply_blade_electricity(frame_rgb, charge_u, t_global, pulse_boost=0.0):
        """
        Video-2-style smooth internal blade glow translated into high-voltage electricity:
        energy travels smoothly hilt -> tip strictly inside the native blade & lightning pixels.
        """
        arr = frame_rgb.astype(float)
        u_map = feats["u_blade"]
        core = feats["blade_core"]
        bloom = feats["blade_bloom"]
        arcs = feats["blade_arcs"]

        # Smooth hilt->tip charge envelope (0=uncharged dark steel, 1=energized plasma)
        active = smoothstep_arr((charge_u - u_map + 0.14) / 0.16)
        inactive = 1.0 - active

        # Cool down uncharged portions of the blade & hide outer sparks until charge reaches them
        if charge_u < 1.08:
            lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
            cool_steel = np.stack([lum * 0.42, lum * 0.40, lum * 0.44], axis=2)
            cool_m = (core * inactive * 0.78)[:, :, None]
            arr = arr * (1.0 - cool_m) + cool_steel * cool_m
            # Dim native outer sparks where charge hasn't arrived
            arc_dim = (arcs * inactive * 0.85)[:, :, None]
            arr = arr * (1.0 - arc_dim) + np.array(PANEL_BG)[None, None, :] * arc_dim

        # Traveling electric plasma waves flowing continuously up the blade (hilt -> tip)
        wave1 = 0.5 + 0.5 * np.sin((u_map * 5.2 - t_global * 4.4) * math.pi)
        wave2 = 0.5 + 0.5 * np.sin((u_map * 11.5 - t_global * 9.6) * math.pi)
        # Subtle leading surge bright spot right at the charge front while powering up
        front_flash = np.exp(-((u_map - charge_u) ** 2) / 0.008) if charge_u < 1.02 else 0.0
        elec_intensity = active * (0.28 + 0.48 * (wave1 ** 1.6) + 0.28 * (wave2 ** 2.2) + 0.55 * front_flash + 0.45 * pulse_boost)

        # Additive incandescent electric white-gold strictly inside blade core & soft aura
        core_glow = (core * elec_intensity)[:, :, None]
        bloom_glow = (bloom * active * (0.14 + 0.24 * (wave1 ** 1.5) + 0.28 * pulse_boost))[:, :, None]
        # High-frequency electric crackle shimmer inside the native lightning arcs
        arc_flick = 0.55 + 0.45 * np.sin(u_map * 19.0 + t_global * 26.0)
        arc_glow = (arcs * active * (0.25 + 0.65 * arc_flick + 0.40 * pulse_boost))[:, :, None]

        arr += core_glow * np.array([115.0, 108.0, 96.0])[None, None, :]
        arr += bloom_glow * np.array([255.0, 148.0, 42.0])[None, None, :]
        arr += arc_glow * np.array([255.0, 218.0, 120.0])[None, None, :]

        # Tiny 1-2px electric spark motes drifting off the charged blade edge
        out_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
        if charge_u > 0.15:
            draw = ImageDraw.Draw(out_img)
            hx, hy = feats["hilt"]
            tx, ty = feats["tip"]
            for s in range(7):
                su = ((t_global * 1.45 + s * 0.19) % 1.0)
                if su <= min(1.0, charge_u):
                    perp_off = math.sin(t_global * 14.0 + s * 2.7) * (6.0 + 10.0 * su)
                    sx = hx + (tx - hx) * su + perp_off * 0.65 + (su * 14.0 if s % 2 == 0 else 0.0)
                    sy = hy + (ty - hy) * su - abs(perp_off) * 0.45 - su * 6.0
                    if 18 < sx < W - 18 and 18 < sy < H - 18:
                        col = WHITE_HOT if s % 3 == 0 else GOLD_BRIGHT
                        draw.rectangle([int(sx), int(sy), int(sx) + 1, int(sy) + 1], fill=col)
        return np.array(out_img, dtype=np.uint8)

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

        # 1. Compose 6REBEL / SINNER9 forged typography cleanly into [by:by+bh, bx:bx+bw]
        if banner_mode == "dark":
            b_img = dark_banner.copy()
            if wire_glow > 0.0:
                b_img = np.clip(b_img * (1.0 + 0.45 * wire_glow) + lit_banner * (0.14 * wire_glow), 0, 255)
        elif banner_mode == "hslash":
            b_img = dark_banner.copy()
            local_x = max(0, min(bw, int(h_cut_x - bx)))
            if local_x > 0:
                b_img[:row_split, :local_x] = lit_banner[:row_split, :local_x]
                fl_w = min(28, local_x)
                ramp = np.linspace(0.0, 1.0, fl_w)[None, :, None]
                b_img[:row_split, local_x - fl_w : local_x] = np.clip(
                    b_img[:row_split, local_x - fl_w : local_x] + ramp * 85.0, 0, 255
                )
        elif banner_mode == "dslash":
            b_img = dark_banner.copy()
            b_img[:row_split, :] = lit_banner[:row_split, :]
            by_g, bx_g = np.mgrid[0:bh, 0:bw]
            diag_m = (bx_g / max(bw, 1)) * 0.72 + ((by_g - row_split) / max(bh - row_split, 1)) * 0.28
            rev = (by_g >= row_split) & (diag_m <= d_cut_u)
            b_img = np.where(rev[:, :, None], lit_banner, b_img)
            seam = (by_g >= row_split) & (np.abs(diag_m - d_cut_u) < 0.07)
            b_img = np.where(seam[:, :, None], np.clip(b_img + 95.0, 0, 255), b_img)
        else:
            b_img = lit_banner.copy()
            # Calm metallic magma shimmer gliding slowly across the letters during hero hold
            if 0.0 <= sheen_u <= 1.25:
                by_g, bx_g = np.mgrid[0:bh, 0:bw]
                band = (bx_g / max(bw, 1)) - (by_g / max(bh, 1)) * 0.35
                sh = np.exp(-((band - (sheen_u - 0.15)) ** 2) / 0.0045)
                b_img = np.clip(b_img + sh[:, :, None] * np.array([68.0, 58.0, 42.0])[None, None, :], 0, 255)

        roi = frame[by : by + bh, bx : bx + bw]
        frame[by : by + bh, bx : bx + bw] = roi * (1.0 - banner_alpha) + b_img * banner_alpha

        pil = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), mode="RGB")
        draw = ImageDraw.Draw(pil)

        # 2. Crisp pixel-font tagline & status telemetry plates (razor-sharp at 800px!)
        cx_ban = bx + bw // 2
        p1_w, p1_h = 336, 17
        p1_x, p1_y = cx_ban - p1_w // 2, 213
        p2_w, p2_h = 154, 16
        p2_x, p2_y = cx_ban - p2_w // 2, 236

        if tag_alpha > 0.04:
            bd1 = lerp_color(PANEL_BG, BORDER_EMBER, tag_alpha)
            fg1 = lerp_color(PANEL_BG, GOLD_BRIGHT, tag_alpha)
            bg1 = lerp_color(PANEL_BG, (24, 11, 13), tag_alpha)
            draw.rectangle([p1_x, p1_y, p1_x + p1_w, p1_y + p1_h], fill=bg1, outline=bd1, width=1)
            draw.rectangle([p1_x, p1_y, p1_x + 3, p1_y + p1_h], fill=lerp_color(PANEL_BG, SOLAR_ORANGE, tag_alpha))
            draw.rectangle([p1_x + p1_w - 3, p1_y, p1_x + p1_w, p1_y + p1_h], fill=lerp_color(PANEL_BG, SOLAR_ORANGE, tag_alpha))
            draw_pixel_text(draw, cx_ban, p1_y + 5, "DATA ANALYST // CYBER DESERTER // WASTELAND DAEMON", fg1, scale=1, align="center")

            bd2 = lerp_color(PANEL_BG, BORDER_DIM, tag_alpha)
            fg2 = lerp_color(PANEL_BG, TEXT_MUTED, tag_alpha)
            draw.rectangle([p2_x, p2_y, p2_x + p2_w, p2_y + p2_h], fill=bg1, outline=bd2, width=1)
            # Live pulsing status LED dot
            led_on = 0.55 + 0.45 * math.sin(t_global * 6.5)
            led_col = lerp_color(PANEL_BG, SOLAR_ORANGE if led_on > 0.5 else MAGMA_CRIMSON, tag_alpha)
            draw.rectangle([p2_x + 8, p2_y + 6, p2_x + 11, p2_y + 9], fill=led_col)
            draw_pixel_text(draw, cx_ban + 5, p2_y + 5, "[ STATUS: AT LARGE ]", fg2, scale=1, align="center")
        else:
            # Faint unlit plate silhouettes before the diagonal slash
            draw.rectangle([p1_x, p1_y, p1_x + p1_w, p1_y + p1_h], outline=(34, 15, 16), width=1)
            draw.rectangle([p2_x, p2_y, p2_x + p2_w, p2_y + p2_h], outline=(28, 13, 14), width=1)

        # 3. Ambient rising embers behind/around character
        if show_embers:
            for ex0, ey0, spd, ph, sz in embers:
                ey = 20 + ((ey0 - t_global * spd) % (H - 40))
                ex = ex0 + math.sin(t_global * 2.0 + ph) * 7.0
                if 18 < ex < W - 18 and 18 < ey < H - 18:
                    br = 0.5 + 0.5 * math.sin(t_global * 4.8 + ph)
                    col = GOLD_BRIGHT if br > 0.78 else (SOLAR_ORANGE if br > 0.45 else MAGMA_CRIMSON)
                    draw.rectangle([int(ex), int(ey), int(ex) + sz, int(ey) + sz], fill=col)

        # 4. Paste cyborg deserter pose (with smooth kinetic crossfade when switching poses!)
        layer_a = make_pose_layer(pose_a, dx=pose_dx, dy=pose_dy)
        if pose_b is not None and pose_blend > 0.01:
            layer_b = make_pose_layer(pose_b, dx=pose_dx, dy=pose_dy)
            a_np = np.array(layer_a, dtype=float)
            b_np = np.array(layer_b, dtype=float)
            # Subtle kinetic motion blend so pose transitions feel fluid, never teleported
            mix = a_np * (1.0 - pose_blend) + b_np * pose_blend
            comp_layer = Image.fromarray(np.clip(mix, 0, 255).astype(np.uint8), mode="RGBA")
        else:
            comp_layer = layer_a

        pil = Image.alpha_composite(pil.convert("RGBA"), comp_layer).convert("RGB")
        out_arr = np.array(pil, dtype=np.uint8)

        # 5. Blade-native electricity glow when holding guard katana
        if pose_a == "guard" and (pose_b is None or pose_blend < 0.35):
            out_arr = apply_blade_electricity(out_arr, charge_u=charge_u, t_global=t_global, pulse_boost=pulse_boost)

        return out_arr

    # Reference clean initial scene (dark steel banner + uncharged blade) for smooth wave reveal
    scene_start = compose_scene(pose_a="guard", banner_mode="dark", charge_u=-0.1, t_global=0.0, show_embers=False)
    obsidian_canvas = np.full((H, W, 3), OBSIDIAN, dtype=np.uint8)

    # Save local verification image (do not commit)
    dbg = compose_scene(pose_a="guard", banner_mode="lit", tag_alpha=1.0, charge_u=1.15, sheen_u=0.45, t_global=10.0)
    Image.fromarray(dbg, mode="RGB").save("debug_header_layout.png")
    print("Saved debug_header_layout.png (verify crisp lettering & layout).")

    raw_frames = []
    durations = []
    key_indices = []
    t = 0.0

    # =========================================================================
    # EXACT 15,380 ms UNIFIED TIMELINE (288 frames, 25fps motion, 0 desync!)
    # =========================================================================

    # PHASE 1 [0.00-1.80s] (36 x 50ms = 1800ms): Pure dark obsidian + fine 2px pixel dust + glowing eyes blink awake
    for k in range(36):
        u = k / 35.0
        if k == 20:
            key_indices.append(len(raw_frames))
        # Ultra-fine 2px pixel shimmer ghosting faintly in the dark (video_2 vibe)
        twinkle = 0.5 + 0.5 * np.sin((fine_noise * 18.0 + k * 0.45) * math.pi)
        dust_m = ((fine_noise > 0.86) * twinkle * (0.14 + 0.16 * u))[:, :, None]
        frame = obsidian_canvas.astype(float) * (1.0 - dust_m) + scene_start.astype(float) * dust_m

        # Visor eyes blink sequence in pure dark: off -> quick blink -> flicker -> bright steady lock
        if k < 6:
            eye_lvl = 0.0
        elif k < 10:
            eye_lvl = smoothstep((k - 6) / 3.0) * 0.65
        elif k < 13:
            eye_lvl = 0.08
        elif k < 17:
            eye_lvl = 0.95
        elif k < 19:
            eye_lvl = 0.22
        else:
            eye_lvl = min(1.0, 0.82 + 0.18 * ((k - 19) / 16.0))

        if eye_lvl > 0.01:
            halo_m = (feats["visor_halo"] * eye_lvl)[:, :, None]
            core_m = (feats["visor_core"] * eye_lvl)[:, :, None]
            frame += halo_m * np.array([255.0, 128.0, 32.0])[None, None, :] * 0.95
            frame += core_m * np.array([255.0, 232.0, 140.0])[None, None, :] * 1.15

        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(50)
        t += 0.050

    # PHASE 2 [1.80-3.60s] (45 x 40ms = 1800ms, 25fps): Organic luminous 2px pixel-reassembly wave from visor
    for k in range(45):
        u = k / 44.0
        if k == 20:
            key_indices.append(len(raw_frames))
        wave_r = smoothstep(u) * 860.0
        # Fine 2px pixel-scattered wave front (no harsh blocky squares!)
        eff_dist = dist_eyes + (fine_noise - 0.5) * 74.0
        reveal = smoothstep_arr((wave_r - eff_dist) / 62.0)[:, :, None]

        # Delicate warm golden glow right along the materializing pixel wave front
        edge_band = np.exp(-(((eff_dist - (wave_r - 18.0)) / 24.0) ** 2)) * (1.0 - 0.35 * u)
        frame = obsidian_canvas.astype(float) * (1.0 - reveal) + scene_start.astype(float) * reveal
        frame += (edge_band * (0.35 + 0.65 * fine_noise))[:, :, None] * np.array([255.0, 152.0, 48.0])[None, None, :]

        # Keep visor eyes burning steadily through the wave
        frame += (feats["visor_halo"] * 0.55)[:, :, None] * np.array([255.0, 140.0, 36.0])[None, None, :]
        frame += (feats["visor_core"] * 0.45)[:, :, None] * np.array([255.0, 238.0, 165.0])[None, None, :]

        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(40)
        t += 0.040

    # PHASE 3 [3.60-7.80s] (84 x 50ms = 4200ms, 20fps): Blade-native hilt-to-tip electric charge & pulses
    for k in range(84):
        u = k / 83.0
        if k in (22, 54, 76):
            key_indices.append(len(raw_frames))
        # Smooth hilt->tip climb over first 1.65s, then high-voltage electric flow
        charge_u = smoothstep(min(1.0, u / 0.40)) * 1.15
        # 3 subtle electric surge pulses telegraphing the slash
        p_boost = 0.0
        wire_g = 0.12 + 0.10 * math.sin(u * math.pi * 6.0)
        for p_t in (0.42, 0.66, 0.88):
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
        # Subtle visor breathing glow
        vp = 0.18 + 0.16 * (0.5 + 0.5 * math.sin(u * math.pi * 6.0))
        frame = np.clip(
            frame.astype(float) + (feats["visor_halo"] * vp)[:, :, None] * np.array([255.0, 145.0, 40.0])[None, None, :],
            0,
            255,
        ).astype(np.uint8)
        raw_frames.append(frame)
        durations.append(50)
        t += 0.050

    # PHASE 4A [7.80-8.20s] (10 x 40ms = 400ms, 25fps): Fluid horizontal tapered crescent unveils 6REBEL
    h_slash_y = by + int(row_split * 0.55)
    for k in range(10):
        u = k / 9.0
        if k == 4:
            key_indices.append(len(raw_frames))
        cut_x = int(195 + smoothstep(u) * (W - 210))
        lunge = math.sin(u * math.pi) * 9.0
        if k < 2:
            pa, pb, bl = "guard", "hslash", (k + 1) / 3.0
        else:
            pa, pb, bl = "hslash", None, 0.0
        frame = compose_scene(
            pose_a=pa,
            pose_b=pb,
            pose_blend=bl,
            pose_dx=lunge,
            banner_mode="hslash",
            h_cut_x=cut_x,
            t_global=t,
        )
        frame = draw_crescent_slash(frame, (170, h_slash_y + 10), (W - 18, h_slash_y - 4), (10, -22), u, max_w=11.0, seed=1.3)
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 4B [8.20-8.64s] (11 x 40ms = 440ms, 25fps): Fluid diagonal tapered crescent unveils SINNER9 + taglines
    for k in range(11):
        u = k / 10.0
        if k == 5:
            key_indices.append(len(raw_frames))
        lunge = math.sin(u * math.pi) * 10.0
        if k < 2:
            pa, pb, bl = "hslash", "dslash", (k + 1) / 3.0
        else:
            pa, pb, bl = "dslash", None, 0.0
        frame = compose_scene(
            pose_a=pa,
            pose_b=pb,
            pose_blend=bl,
            pose_dx=lunge,
            banner_mode="dslash",
            d_cut_u=smoothstep(u) * 1.12,
            tag_alpha=smoothstep(max(0.0, (u - 0.35) / 0.65)),
            t_global=t,
        )
        frame = draw_crescent_slash(frame, (158, 114), (W - 16, 224), (24, -18), u, max_w=11.5, seed=4.7)
        raw_frames.append(frame)
        durations.append(40)
        t += 0.040

    # PHASE 4C [8.64-8.80s] (4 x 40ms = 160ms, 25fps): Smooth recoil blend back to guard pose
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

    # PHASE 5 [8.80-14.08s] (66 x 80ms = 5280ms): Clean hero hold — unobstructed blazing letters + live electric blade
    for k in range(66):
        u = k / 65.0
        if k in (14, 34, 54):
            key_indices.append(len(raw_frames))
        breath = math.sin(u * math.pi * 4.0) * 1.2
        # Gentle metallic sheen sweeps once cleanly across 6REBEL SINNER9 mid-hold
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
        vp = 0.16 + 0.14 * (0.5 + 0.5 * math.sin(u * math.pi * 6.0))
        frame = np.clip(
            frame.astype(float) + (feats["visor_halo"] * vp)[:, :, None] * np.array([255.0, 148.0, 42.0])[None, None, :],
            0,
            255,
        ).astype(np.uint8)
        raw_frames.append(frame)
        durations.append(80)
        t += 0.080

    # PHASE 6 [14.08-15.38s] (31 x 40ms + 1 x 60ms = 1300ms, 25fps): Reverse fine 2px pixel dissolve -> glowing eyes fade last
    end_clean = raw_frames[-1].astype(float)
    rev_durs = [40] * 31 + [60]
    for k, ms in enumerate(rev_durs):
        u = k / (len(rev_durs) - 1)
        if k == 16:
            key_indices.append(len(raw_frames))
        # Fine 2px pixel erosion back to pure dark obsidian (video_2.webm 00:03.2-00:04.5 vibe)
        thresh = smoothstep(u) * 1.22 - 0.08
        keep = smoothstep_arr((dissolve_field - thresh) / 0.18)[:, :, None]
        # Brief ember spark glow on pixels right as they dissolve away
        ember_edge = np.exp(-(((dissolve_field - thresh) / 0.055) ** 2)) * (1.0 - u) * 0.55

        frame = obsidian_canvas.astype(float) * (1.0 - keep) + end_clean * keep
        frame += ember_edge[:, :, None] * np.array([255.0, 120.0, 32.0])[None, None, :]

        # Visor eyes linger glowing in the dark longest, then fade softly into frame 0
        eye_hold = max(0.0, 1.0 - smoothstep(max(0.0, (u - 0.58) / 0.42)))
        if eye_hold > 0.02:
            frame += (feats["visor_halo"] * eye_hold * 0.75)[:, :, None] * np.array([255.0, 130.0, 32.0])[None, None, :]
            frame += (feats["visor_core"] * eye_hold * 0.90)[:, :, None] * np.array([255.0, 232.0, 145.0])[None, None, :]

        raw_frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        durations.append(ms)
        t += ms / 1000.0

    # Quantize with one rich 256-color palette sampled across all key moments
    sample_idxs = sorted(set(list(np.linspace(0, len(raw_frames) - 1, 18, dtype=int)) + key_indices))
    strip = np.vstack([raw_frames[i] for i in sample_idxs])
    pal = Image.fromarray(strip, mode="RGB").quantize(colors=256, method=Image.Quantize.FASTOCTREE)
    q_frames = [
        Image.fromarray(arr, mode="RGB").quantize(palette=pal, dither=Image.Dither.NONE)
        for arr in raw_frames
    ]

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
