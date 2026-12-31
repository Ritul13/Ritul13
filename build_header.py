from collections import deque
import math
import os
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

DESERTER_PATH = "deserter_sheet.png"
BANNER_PATH = "banner_sheet.png"
AVATAR_OUT = "avatar_pixel.gif"
BANNER_OUT = "banner_animated.gif"

# Shared 800x260 master canvas -> sliced into 260x260 (avatar) + 540x260 (banner)
W, H = 800, 260
SPLIT_X = 260

# Magma Wasteland HUD Palette (locked to trigun_contrib.gif & goblin_heist.gif)
BG_TOP = (10, 8, 10)
BG_BOT = (26, 10, 12)
PANEL_BG = (14, 9, 11)
GRID_LINE = (24, 13, 15)
BORDER_DIM = (76, 28, 22)
BORDER_EMBER = (148, 52, 32)
RUST_HIGHLIGHT = (196, 98, 46)
MAGMA_CRIMSON = (212, 42, 34)
SOLAR_ORANGE = (255, 106, 26)
GOLD_BRIGHT = (255, 213, 107)
WHITE_HOT = (255, 248, 228)


def smoothstep(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def extract_deserter_pose(quad_rgba, target_h=230):
    """Remove flat charcoal backdrop while keeping glowing arcs, embers & armor crisp."""
    arr = quad_rgba.copy()
    qh, qw = arr.shape[:2]
    # Trim 2% off edges so faint sheet crosshair dividers never leak in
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
    # Only flood-fill flat dark neutral pixels (preserves glowing orange arcs & sparks)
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
    # Soft 1.2px edge feather so dark outlines melt seamlessly into the obsidian grid
    alpha_img = Image.fromarray(alpha, mode="L").filter(ImageFilter.GaussianBlur(radius=1.1))
    a_arr = np.array(alpha_img, dtype=np.uint8)
    # Keep solid interior intact, softly fade bottom 6px into the panel floor
    a_arr = np.where(is_bg, np.minimum(a_arr, 90), np.maximum(a_arr, 210))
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
    # TL=guard/charge (clean), TR=horizontal slash (clean), BL=diagonal slash (clean)
    return {
        "guard": extract_deserter_pose(arr[0:my, 0:mx], target_h=232),
        "hslash": extract_deserter_pose(arr[0:my, mx:w], target_h=232),
        "dslash": extract_deserter_pose(arr[my:h, 0:mx], target_h=232),
    }


def extract_banner_strips(target_w=516):
    """Auto-detect & align the 3 centered banner strips (dark, lit A, lit B)."""
    if not os.path.exists(BANNER_PATH):
        sys.exit(f"Error: '{BANNER_PATH}' not found.")
    arr = np.array(Image.open(BANNER_PATH).convert("RGB"), dtype=np.uint8)
    h, w = arr.shape[:2]

    corners = np.array([arr[4, 4], arr[4, -5], arr[-5, 4], arr[-5, -5]], dtype=float)
    bg_rgb = np.median(corners, axis=0)
    diff = np.abs(arr.astype(float) - bg_rgb).max(axis=2)

    # Use top 65% for column bounds so bottom-right margin watermark is ignored
    col_energy = (diff[: int(h * 0.65), :] > 12).mean(axis=0)
    active_cols = np.where(col_energy > 0.04)[0]
    if len(active_cols) > 40:
        x0, x1 = int(active_cols[0]), int(active_cols[-1]) + 1
    else:
        x0, x1 = int(w * 0.21), int(w * 0.79)

    row_energy = (diff[:, x0:x1] > 12).mean(axis=1) > 0.035
    bands = []
    in_band = False
    start = 0
    for y, flag in enumerate(row_energy):
        if flag and not in_band:
            in_band = True
            start = y
        elif not flag and in_band:
            in_band = False
            if y - start > int(h * 0.14):
                bands.append((start, y))
    if in_band and h - start > int(h * 0.14):
        bands.append((start, h))

    if len(bands) != 3:
        # Safe equal-thirds fallback
        b_h = h // 3
        bands = [(int(i * b_h + b_h * 0.03), int((i + 1) * b_h - b_h * 0.03)) for i in range(3)]

    # Normalize all 3 strips to identical height around their centers for 0px jitter
    min_bh = min(y1 - y0 for y0, y1 in bands)
    strip_w = x1 - x0
    out_h = max(120, min(204, int(round(target_w * (min_bh / max(strip_w, 1))))))

    strips = []
    for y0, y1 in bands:
        cy = (y0 + y1) // 2
        sy0 = max(0, cy - min_bh // 2)
        sy1 = min(h, sy0 + min_bh)
        crop = Image.fromarray(arr[sy0:sy1, x0:x1], mode="RGB")
        resized = crop.resize((target_w, out_h), Image.Resampling.LANCZOS)
        strips.append(np.array(resized, dtype=np.uint8))

    return strips[0], strips[1], strips[2]


def make_edge_feather_mask(h, w, pad=12):
    """Smooth edge mask so banner strips melt invisibly into the HUD backdrop."""
    my = np.ones((h, 1), dtype=float)
    mx = np.ones((1, w), dtype=float)
    ramp = np.linspace(0.0, 1.0, pad)
    my[:pad, 0] = ramp
    my[-pad:, 0] = ramp[::-1]
    mx[0, :pad] = ramp
    mx[0, -pad:] = ramp[::-1]
    return (my * mx)[:, :, None]


def detect_visor_mask_and_center(guard_rgba, paste_x, paste_y):
    """Locate the glowing amber visor eyes in the guard sprite for the opening blink & EMP origin."""
    stage = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    stage.paste(guard_rgba, (paste_x, paste_y), guard_rgba)
    arr = np.array(stage, dtype=np.uint8)
    r = arr[:, :, 0].astype(float)
    g = arr[:, :, 1].astype(float)
    b = arr[:, :, 2].astype(float)
    a = arr[:, :, 3]

    # Restrict strictly to head/visor box
    yy, xx = np.mgrid[0:H, 0:W]
    head_box = (
        (xx >= paste_x + int(guard_rgba.width * 0.34))
        & (xx <= paste_x + int(guard_rgba.width * 0.68))
        & (yy >= paste_y + int(guard_rgba.height * 0.16))
        & (yy <= paste_y + int(guard_rgba.height * 0.38))
    )
    amber = head_box & (a > 120) & (r > 185) & (g > 95) & ((r - b) > 70)
    ys, xs = np.where(amber)
    if len(xs) >= 8:
        cx, cy = int(round(xs.mean())), int(round(ys.mean()))
        # Soft glow mask around the exact eyes
        m_img = Image.fromarray(np.where(amber, 255, 0).astype(np.uint8), mode="L")
        m_glow = m_img.filter(ImageFilter.GaussianBlur(radius=2.2))
        mask = np.maximum(np.array(m_img, dtype=float), np.array(m_glow, dtype=float) * 0.85) / 255.0
    else:
        cx, cy = paste_x + int(guard_rgba.width * 0.52), paste_y + int(guard_rgba.height * 0.27)
        mask = np.zeros((H, W), dtype=float)
        for ox in (-9, 9):
            d2 = (xx - (cx + ox)) ** 2 + (yy - cy) ** 2
            mask = np.maximum(mask, np.exp(-d2 / 14.0))
    return mask, (cx, cy)


def build_base_hud():
    """Shared 800x260 chamfered Magma Wasteland frame bridging both GIFs seamlessly."""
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

    # Outer double HUD border spanning continuously across x=260 seam
    draw.rounded_rectangle([6, 6, W - 7, H - 7], radius=8, outline=BORDER_DIM, width=2)
    draw.rounded_rectangle([12, 12, W - 13, H - 13], radius=6, fill=PANEL_BG, outline=BORDER_EMBER, width=2)

    # Subtle internal grid inside panel
    for gx in range(16, W - 14, 16):
        draw.line([(gx, 14), (gx, H - 14)], fill=(20, 11, 13))
    for gy in range(16, H - 14, 16):
        draw.line([(14, gy), (W - 14, gy)], fill=(20, 11, 13))

    # Corner tactical brackets
    for cx, cy, dx, dy in [(20, 20, 12, 12), (W - 21, 20, -12, 12), (20, H - 21, 12, -12), (W - 21, H - 21, -12, -12)]:
        draw.line([(cx, cy), (cx + dx, cy)], fill=SOLAR_ORANGE, width=2)
        draw.line([(cx, cy), (cx, cy + dy)], fill=SOLAR_ORANGE, width=2)

    # Subtle top/bottom rail ticks near the x=260 splice so both files interlock cleanly
    for ty in (12, H - 13):
        draw.line([(SPLIT_X - 18, ty), (SPLIT_X + 18, ty)], fill=RUST_HIGHLIGHT, width=2)
    draw.rectangle([SPLIT_X - 3, 10, SPLIT_X + 2, 15], fill=GOLD_BRIGHT)
    draw.rectangle([SPLIT_X - 3, H - 16, SPLIT_X + 2, H - 11], fill=GOLD_BRIGHT)

    # Subtle status accents on top rail
    for i, col in enumerate((MAGMA_CRIMSON, SOLAR_ORANGE, GOLD_BRIGHT)):
        draw.rectangle([28 + i * 10, 9, 34 + i * 10, 13], fill=col)
        draw.rectangle([W - 58 + i * 10, 9, W - 52 + i * 10, 13], fill=col)

    return np.array(img, dtype=np.uint8)


def mosaic_arr(arr, block):
    if block <= 1:
        return arr
    h, w = arr.shape[:2]
    sh, sw = max(1, h // block), max(1, w // block)
    small = Image.fromarray(arr, mode="RGB").resize((sw, sh), Image.Resampling.BOX)
    return np.array(small.resize((w, h), Image.Resampling.NEAREST), dtype=np.uint8)


def draw_jagged_bolt(draw, p0, p1, phase, seed, amp=9.0, steps=11, intensity=1.0):
    if intensity <= 0.05:
        return
    pts = []
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    length = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / length, dx / length
    for i in range(steps + 1):
        u = i / steps
        jitter = 0.0 if (i == 0 or i == steps) else math.sin(u * 13.0 + phase * 11.0 + seed) * amp * math.sin(u * math.pi)
        jitter += 0.0 if (i == 0 or i == steps) else math.cos(u * 23.0 - phase * 17.0 + seed * 2.1) * (amp * 0.45)
        pts.append((x0 + dx * u + nx * jitter, y0 + dy * u + ny * jitter))

    c_outer = lerp_color(PANEL_BG, SOLAR_ORANGE, intensity)
    c_mid = lerp_color(PANEL_BG, GOLD_BRIGHT, intensity)
    c_core = lerp_color(PANEL_BG, WHITE_HOT, intensity)
    draw.line(pts, fill=c_outer, width=4)
    draw.line(pts, fill=c_mid, width=2)
    draw.line(pts, fill=c_core, width=1)


def draw_slash_beam(frame_rgb, p0, p1, prog, width_px=10):
    """Blazing katana energy cut sweeping cleanly across the x=260 seam."""
    if not (0.0 <= prog <= 1.0):
        return frame_rgb
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)

    head_u = min(1.0, prog * 1.25)
    tail_u = max(0.0, (prog - 0.35) / 0.65)
    fade = 1.0 if prog < 0.7 else max(0.0, (1.0 - prog) / 0.3)

    x0, y0 = p0
    x1, y1 = p1
    sx = x0 + (x1 - x0) * tail_u
    sy = y0 + (y1 - y0) * tail_u
    ex = x0 + (x1 - x0) * head_u
    ey = y0 + (y1 - y0) * head_u

    ld.line([(sx, sy), (ex, ey)], fill=(255, 76, 22, int(115 * fade)), width=width_px + 10)
    ld.line([(sx, sy), (ex, ey)], fill=(255, 168, 52, int(195 * fade)), width=width_px + 2)
    ld.line([(sx, sy), (ex, ey)], fill=(255, 250, 232, int(250 * fade)), width=max(2, width_px // 2))

    # Impact flash & sparks at the leading edge of the cut
    if prog < 0.88:
        r = int(8 + 8 * math.sin(prog * math.pi))
        ld.ellipse([ex - r, ey - r, ex + r, ey + r], fill=(255, 248, 224, int(210 * fade)))
        for k in range(7):
            ang = k * 0.92 + prog * 8.0
            dist = 10 + (k % 3) * 10 + prog * 16
            px = ex - math.cos(ang) * dist * 0.75
            py = ey + math.sin(ang) * dist * 0.55
            ld.rectangle([px - 1, py - 1, px + 2, py + 2], fill=(255, 213, 107, int(230 * fade)))

    base = Image.fromarray(frame_rgb, mode="RGB").convert("RGBA")
    out = Image.alpha_composite(base, layer).convert("RGB")
    return np.array(out, dtype=np.uint8)


def main():
    poses = load_deserter_poses()
    dark_strip, lit_a, lit_b = extract_banner_strips(target_w=516)
    base_hud = build_base_hud()

    # Exact placements on the 800x260 master canvas
    guard = poses["guard"]
    gx = (SPLIT_X - guard.width) // 2 + 4
    gy = H - 14 - guard.height

    bh, bw = dark_strip.shape[:2]
    bx = SPLIT_X + (W - SPLIT_X - bw) // 2 - 4
    by = (H - bh) // 2
    b_feather = make_edge_feather_mask(bh, bw, pad=12)

    # Save local crop verify sheet (not committed)
    dbg = Image.new("RGB", (W, H), (16, 12, 14))
    dbg.paste(Image.fromarray(base_hud, mode="RGB"), (0, 0))
    dbg.paste(guard, (gx, gy), guard)
    dbg_arr = np.array(dbg, dtype=float)
    dbg_arr[by : by + bh, bx : bx + bw] = (
        dbg_arr[by : by + bh, bx : bx + bw] * (1.0 - b_feather)
        + lit_b.astype(float) * b_feather
    )
    Image.fromarray(dbg_arr.astype(np.uint8), mode="RGB").save("debug_header_layout.png")
    print(f"Saved debug_header_layout.png (banner strip {bw}x{bh} at ({bx},{by}), guard {guard.size} at ({gx},{gy})).")

    visor_mask, (eye_x, eye_y) = detect_visor_mask_and_center(guard, gx, gy)
    print(f"Detected visor eye center at ({eye_x}, {eye_y}).")

    # Precompute coordinate grids & distance from visor eyes
    yy, xx = np.mgrid[0:H, 0:W]
    dist_eyes = np.hypot(xx - eye_x, yy - eye_y)

    # Katana hilt -> tip line in guard pose for live lightning surges
    hilt_pt = (gx + int(guard.width * 0.34), gy + int(guard.height * 0.80))
    tip_pt = (gx + int(guard.width * 0.90), gy + int(guard.height * 0.14))

    # Deterministic rising embers across the full 800x260 scene
    rng = np.random.default_rng(1337)
    embers = [
        (
            float(rng.uniform(24, W - 24)),
            float(rng.uniform(24, H - 24)),
            float(rng.uniform(16.0, 44.0)),
            float(rng.uniform(0.0, 6.28)),
            int(rng.integers(1, 3)),
        )
        for _ in range(36)
    ]

    # Deterministic mosaic flicker cells for disintegration phases
    blk_grid = ((yy // 12) * 73 + (xx // 12) * 151) % 29

    def compose_scene(
        pose_key="guard",
        pose_dx=0,
        pose_dy=0,
        banner_mode="dark",
        h_cut_x=-1,
        d_cut_u=-1.0,
        lit_mix=0.5,
        wire_glow=0.0,
        blade_prog=-1.0,
        pulse_ring=-1.0,
        t_global=0.0,
        show_embers=True,
    ):
        frame = base_hud.copy()

        # Compose banner state inside [by:by+bh, bx:bx+bw]
        if banner_mode == "dark":
            b_img = dark_strip.astype(float)
            if wire_glow > 0.0:
                # Subtle warm pulse along the unlit wireframe during sword charge
                b_img = np.clip(b_img * (1.0 + 0.55 * wire_glow) + lit_a.astype(float) * (0.12 * wire_glow), 0, 255)
        elif banner_mode == "hslash":
            # Horizontal cut unveils 6REBEL (upper ~44% of strip) left-to-right behind h_cut_x
            b_img = dark_strip.astype(float)
            cut_y = int(bh * 0.44)
            local_x = max(0, min(bw, int(h_cut_x - bx)))
            if local_x > 0:
                b_img[:cut_y, :local_x] = lit_a[:cut_y, :local_x].astype(float)
                # Leading molten flash band
                fl_w = min(22, local_x)
                b_img[:cut_y, local_x - fl_w : local_x] = np.clip(
                    b_img[:cut_y, local_x - fl_w : local_x] + 70.0, 0, 255
                )
        elif banner_mode == "dslash":
            # 6REBEL already lit; diagonal sweep unveils SINNER9 + taglines below cut_y
            b_img = dark_strip.astype(float)
            cut_y = int(bh * 0.44)
            b_img[:cut_y, :] = lit_a[:cut_y, :].astype(float)
            by_grid, bx_grid = np.mgrid[0:bh, 0:bw]
            # Diagonal progress metric across the lower region
            diag_metric = (bx_grid / max(bw, 1)) * 0.72 + ((by_grid - cut_y) / max(bh - cut_y, 1)) * 0.28
            lit_target = lit_a.astype(float) * 0.4 + lit_b.astype(float) * 0.6
            reveal_mask = (by_grid >= cut_y) & (diag_metric <= d_cut_u)
            b_img = np.where(reveal_mask[:, :, None], lit_target, b_img)
            # Flash right along the diagonal cut seam
            seam = (by_grid >= cut_y) & (np.abs(diag_metric - d_cut_u) < 0.08)
            b_img = np.where(seam[:, :, None], np.clip(b_img + 90.0, 0, 255), b_img)
        else:
            # Full lit hero hold with gentle breathing ember pulse between lit_a & lit_b
            b_img = lit_a.astype(float) * (1.0 - lit_mix) + lit_b.astype(float) * lit_mix

        roi = frame[by : by + bh, bx : bx + bw].astype(float)
        frame[by : by + bh, bx : bx + bw] = np.clip(
            roi * (1.0 - b_feather) + b_img * b_feather, 0, 255
        ).astype(np.uint8)

        # Paste cyborg deserter pose cleanly on the left panel
        pil = Image.fromarray(frame, mode="RGB")
        spr = poses[pose_key]
        px = (SPLIT_X - spr.width) // 2 + 4 + pose_dx
        py = H - 14 - spr.height + pose_dy
        pil.paste(spr, (px, py), spr)
        draw = ImageDraw.Draw(pil)

        # Subtle rising embers across the full 800px canvas
        if show_embers:
            for ex0, ey0, spd, ph, sz in embers:
                ey = 20 + ((ey0 - t_global * spd) % (H - 40))
                ex = ex0 + math.sin(t_global * 2.2 + ph) * 8.0
                if 18 < ex < W - 18 and 18 < ey < H - 18:
                    bright = 0.55 + 0.45 * math.sin(t_global * 5.0 + ph)
                    col = GOLD_BRIGHT if bright > 0.78 else (SOLAR_ORANGE if bright > 0.45 else MAGMA_CRIMSON)
                    draw.rectangle([int(ex), int(ey), int(ex) + sz, int(ey) + sz], fill=col)

        # Live katana hilt-to-tip electric surge & crackling arcs
        if pose_key == "guard" and blade_prog >= 0.0:
            u = min(1.0, blade_prog)
            bx0, by0 = hilt_pt[0] + pose_dx, hilt_pt[1] + pose_dy
            bx1 = bx0 + (tip_pt[0] - hilt_pt[0]) * u
            by1 = by0 + (tip_pt[1] - hilt_pt[1]) * u
            draw_jagged_bolt(draw, (bx0, by0), (bx1, by1), t_global, seed=1.1, amp=7.5, steps=10, intensity=0.95)
            draw_jagged_bolt(draw, (bx0, by0), (bx1, by1), t_global * 1.3, seed=3.7, amp=11.0, steps=9, intensity=0.65)
            # Sparks jumping rightward off blade toward banner seam
            for s in range(4):
                su = ((t_global * 1.8 + s * 0.27) % 1.0)
                sx = bx0 + (bx1 - bx0) * (0.45 + 0.5 * su) + su * 44.0
                sy = by0 + (by1 - by0) * (0.45 + 0.5 * su) + math.sin(t_global * 9 + s * 2.0) * 8.0
                if 18 < sx < W - 18 and 18 < sy < H - 18:
                    draw.rectangle([int(sx), int(sy), int(sx) + 2, int(sy) + 2], fill=WHITE_HOT if s % 2 == 0 else GOLD_BRIGHT)

        # Rhythmic shockwave pulse radiating from blade across into banner during charge
        if 0.0 <= pulse_ring <= 1.0:
            rad = int(18 + pulse_ring * 420)
            fade = max(0.0, 1.0 - pulse_ring)
            pcx = (hilt_pt[0] + tip_pt[0]) // 2
            pcy = (hilt_pt[1] + tip_pt[1]) // 2
            col = lerp_color(PANEL_BG, GOLD_BRIGHT if pulse_ring < 0.35 else SOLAR_ORANGE, fade * 0.85)
            draw.ellipse([pcx - rad, pcy - rad, pcx + rad, pcy + rad], outline=col, width=2)

        return np.array(pil, dtype=np.uint8)

    # Precompute reference clean scenes for pixel-disintegration & EMP wave transitions
    scene_initial = compose_scene(pose_key="guard", banner_mode="dark", t_global=0.0, show_embers=False)
    mos14_init = mosaic_arr(scene_initial, 14)
    mos8_init = mosaic_arr(scene_initial, 8)
    mos4_init = mosaic_arr(scene_initial, 4)

    master_frames = []
    durations = []
    key_indices = []
    t = 0.0

    # =========================================================================
    # EXACT 15,380 ms TIMELINE (179 frames, 100% synced to trigun_contrib.gif)
    # =========================================================================

    # PHASE 1 [0.00-1.80s] (18 x 100ms = 1800ms): Blinking fine mosaic + visor eyes wake up
    for k in range(18):
        u = k / 17.0
        if k == 10:
            key_indices.append(len(master_frames))
        # Blinking fragmented mosaic blocks on dark obsidian field
        blink_wave = (blk_grid + k * 5) % 29
        block_vis = np.where(blink_wave < 6, 0.52, np.where(blink_wave < 13, 0.24, 0.09))[:, :, None]
        frame = (mos14_init.astype(float) * block_vis * (0.65 + 0.35 * u)).astype(np.uint8)

        # Visor eyes blink sequence: dim -> double flicker -> bright amber lock
        if k < 4:
            eye_lvl = 0.0
        elif k in (4, 5):
            eye_lvl = 0.55
        elif k in (6, 7):
            eye_lvl = 0.12
        elif k in (8, 9):
            eye_lvl = 0.92
        elif k == 10:
            eye_lvl = 0.28
        else:
            eye_lvl = min(1.0, 0.78 + 0.22 * ((k - 11) / 6.0))

        if eye_lvl > 0.0:
            m = (visor_mask * eye_lvl)[:, :, None]
            glow_col = np.array([255.0, 178.0, 62.0])[None, None, :]
            frame = np.clip(frame.astype(float) * (1.0 - m * 0.7) + glow_col * m, 0, 255).astype(np.uint8)

        master_frames.append(frame)
        durations.append(100)
        t += 0.100

    # PHASE 2 [1.80-3.80s] (25 x 80ms = 2000ms): Radial EMP/Magma wave surge from visor eyes
    for k in range(25):
        u = k / 24.0
        if k == 12:
            key_indices.append(len(master_frames))
        wave_r = smoothstep(u) * 760.0

        # Flickering outer dark mosaic ahead of the wave
        blink_wave = (blk_grid + k * 7) % 29
        outer_vis = np.where(blink_wave < 8, 0.58, 0.20)[:, :, None]
        outer_mos = (mos14_init.astype(float) * outer_vis).astype(np.uint8)

        # Stepped resolution sweep: crisp inside -> 4px -> 8px -> dark 14px outside
        frame = np.where((dist_eyes < wave_r - 55)[:, :, None], scene_initial,
                np.where((dist_eyes < wave_r - 12)[:, :, None], mos4_init,
                np.where((dist_eyes < wave_r + 30)[:, :, None], mos8_init, outer_mos)))

        # Glowing amber-orange EMP shockwave ring traveling smoothly across x=260 seam
        ring_dist = np.abs(dist_eyes - wave_r)
        ring_alpha = np.exp(-(ring_dist ** 2) / 145.0) * (1.0 - 0.35 * u)
        ring_rgb = np.where(
            (ring_dist < 4.5)[:, :, None],
            np.array([255.0, 245.0, 215.0]),
            np.array([255.0, 118.0, 32.0]),
        )
        frame = np.clip(
            frame.astype(float) * (1.0 - ring_alpha[:, :, None] * 0.45)
            + ring_rgb * ring_alpha[:, :, None] * 0.95,
            0,
            255,
        ).astype(np.uint8)

        # Keep visor locked bright during surge
        vm = (visor_mask * 0.85)[:, :, None]
        frame = np.clip(frame.astype(float) + np.array([255.0, 170.0, 48.0]) * vm * 0.35, 0, 255).astype(np.uint8)

        master_frames.append(frame)
        durations.append(80)
        t += 0.080

    # PHASE 3 [3.80-7.80s] (50 x 80ms = 4000ms): Single katana hilt-to-tip surge & 3 rhythmic pulses
    for k in range(50):
        u = k / 49.0
        if k in (16, 36):
            key_indices.append(len(master_frames))
        # Blade energizes slowly from hilt -> tip over first 1.6s, then crackles at full charge
        blade_p = min(1.0, u / 0.42)
        # 3 rhythmic pulses (at u=0.35, 0.62, 0.85) rippling across into the dark banner
        pulse_r = -1.0
        wire_g = 0.20 + 0.15 * math.sin(u * math.pi * 6.0)
        for p_start in (0.34, 0.60, 0.82):
            if p_start <= u <= p_start + 0.18:
                pulse_r = (u - p_start) / 0.18
                wire_g = max(wire_g, math.sin(pulse_r * math.pi) * 0.95)
        breath_y = int(round(math.sin(u * math.pi * 4.0) * 1.5))

        frame = compose_scene(
            pose_key="guard",
            pose_dy=breath_y,
            banner_mode="dark",
            wire_glow=wire_g,
            blade_prog=blade_p,
            pulse_ring=pulse_r,
            t_global=t,
        )
        master_frames.append(frame)
        durations.append(80)
        t += 0.080

    # PHASE 4A [7.80-8.20s] (8 x 50ms = 400ms): Horizontal slash reveals 6REBEL
    h_slash_y = by + int(bh * 0.43)
    for k in range(8):
        u = k / 7.0
        if k == 4:
            key_indices.append(len(master_frames))
        cut_x = int(175 + smoothstep(u) * (W - 185))
        lunge = int(round(math.sin(u * math.pi) * 8))
        frame = compose_scene(
            pose_key="hslash",
            pose_dx=lunge,
            banner_mode="hslash",
            h_cut_x=cut_x,
            t_global=t,
        )
        frame = draw_slash_beam(frame, (155, h_slash_y), (W - 16, h_slash_y), u, width_px=9)
        master_frames.append(frame)
        durations.append(50)
        t += 0.050

    # PHASE 4B [8.20-8.60s] (8 x 50ms = 400ms): Diagonal slash reveals SINNER9 + taglines
    for k in range(8):
        u = k / 7.0
        if k == 4:
            key_indices.append(len(master_frames))
        lunge = int(round(math.sin(u * math.pi) * 9))
        frame = compose_scene(
            pose_key="dslash",
            pose_dx=lunge,
            banner_mode="dslash",
            d_cut_u=smoothstep(u) * 1.12,
            t_global=t,
        )
        frame = draw_slash_beam(frame, (148, 118), (W - 18, 214), u, width_px=10)
        master_frames.append(frame)
        durations.append(50)
        t += 0.050

    # PHASE 5 [8.60-14.20s] (56 x 100ms = 5600ms): Hero banner live hold (readable & alive)
    for k in range(56):
        u = k / 55.0
        if k in (10, 28, 46):
            key_indices.append(len(master_frames))
        lit_mix = 0.5 + 0.45 * math.sin(u * math.pi * 4.0)
        breath_y = int(round(math.sin(u * math.pi * 4.0) * 1.2))
        frame = compose_scene(
            pose_key="guard",
            pose_dy=breath_y,
            banner_mode="lit",
            lit_mix=lit_mix,
            blade_prog=1.0,
            t_global=t,
        )
        # Subtle visor breath glow during hero hold
        v_pulse = 0.12 + 0.14 * (0.5 + 0.5 * math.sin(u * math.pi * 6.0))
        vm = (visor_mask * v_pulse)[:, :, None]
        frame = np.clip(frame.astype(float) + np.array([255.0, 178.0, 62.0]) * vm, 0, 255).astype(np.uint8)
        master_frames.append(frame)
        durations.append(100)
        t += 0.100

    # PHASE 6 [14.20-15.38s] (11 x 80ms + 3 x 100ms = 1180ms): Reverse pixel disintegration
    end_clean = master_frames[-1]
    end_m4 = mosaic_arr(end_clean, 4)
    end_m8 = mosaic_arr(end_clean, 8)
    end_m14 = mosaic_arr(end_clean, 14)
    rev_durs = [80] * 11 + [100] * 3
    for k, ms in enumerate(rev_durs):
        u = k / (len(rev_durs) - 1)
        if k == 7:
            key_indices.append(len(master_frames))
        if u < 0.25:
            frame = end_m4.copy()
        elif u < 0.52:
            frame = end_m8.copy()
        else:
            # Fracture into blinking dark mosaic matching Phase 1's exact loop entry
            du = (u - 0.52) / 0.48
            blink_wave = (blk_grid + k * 6) % 29
            block_vis = np.where(blink_wave < 7, 0.50, np.where(blink_wave < 14, 0.22, 0.08))[:, :, None]
            blended = end_m14.astype(float) * (1.0 - du) + mos14_init.astype(float) * du
            frame = (blended * (1.0 - du * 0.72 + block_vis * du * 0.72)).astype(np.uint8)
        master_frames.append(frame)
        durations.append(ms)
        t += ms / 1000.0

    # Slice master 800x260 frames into two seamless GIFs with dedicated 256-color palettes
    av_raw = [f[:, :SPLIT_X] for f in master_frames]
    bn_raw = [f[:, SPLIT_X:] for f in master_frames]

    def save_gif(raw_list, out_path):
        sample_idxs = sorted(set(list(np.linspace(0, len(raw_list) - 1, 14, dtype=int)) + key_indices))
        strip = np.vstack([raw_list[i] for i in sample_idxs])
        pal = Image.fromarray(strip, mode="RGB").quantize(colors=256, method=Image.Quantize.FASTOCTREE)
        q_frames = [
            Image.fromarray(arr, mode="RGB").quantize(palette=pal, dither=Image.Dither.NONE)
            for arr in raw_list
        ]
        q_frames[0].save(
            out_path,
            save_all=True,
            append_images=q_frames[1:],
            duration=durations,
            loop=0,
            optimize=True,
        )
        mb = os.path.getsize(out_path) / (1024 * 1024)
        print(f"Done! Saved {out_path} ({raw_list[0].shape[1]}x{raw_list[0].shape[0]}px, {len(q_frames)} frames, {sum(durations)/1000:.2f}s, {mb:.2f} MB)")

    save_gif(av_raw, AVATAR_OUT)
    save_gif(bn_raw, BANNER_OUT)

    # Local side-by-side HTML preview matching GitHub dark mode (do not commit)
    Path("preview_header.html").write_text(
        """<!doctype html>
<html><body style="margin:0;padding:32px;background:#0d1117;display:flex;justify-content:center;">
  <div style="font-size:0;line-height:0;white-space:nowrap;">
    <img src="avatar_pixel.gif" width="260" height="260" style="vertical-align:top;">
    <img src="banner_animated.gif" width="540" height="260" style="vertical-align:top;">
  </div>
</body></html>
"""
    )
    print("Saved preview_header.html (open in browser to verify flush sync before pushing).")


if __name__ == "__main__":
    main()
