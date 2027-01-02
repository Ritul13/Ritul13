import math
import base64
from io import BytesIO
from pathlib import Path
import re
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

GOOD_COMMIT = "91a098be"
TALL_COMMIT = "d30df57b"
OUT_DIR = Path("framed_out")
OUT_DIR.mkdir(exist_ok=True)

W_OUT = 896
INNER_W = 800
PAD_X = (W_OUT - INNER_W) // 2  # 48px continuous dystopian frame on left & right
SAFE_BOTTOM = 0.885  # Clears bottom-right sparkle watermark cleanly

# (filename, kind, inner_h, pad_top, pad_bot, corner_radius)
PANELS = [
    ("header_unified.gif",  "gif", 280, 16, 8,  10),
    ("trigun_contrib.gif",  "gif", 280, 8,  8,  10),
    ("goblin_heist.gif",    "gif", 280, 8,  8,  10),
    ("arsenal_loadout.svg", "svg", 154, 8,  8,  10),
    ("language_matrix.svg", "svg", 196, 8,  8,  10),
    ("terminal_footer.svg", "svg", 56,  8,  16, 8),
]
H_OUT = sum(h + pt + pb for _, _, h, pt, pb, _ in PANELS)  # 1358px


def git_bytes(spec):
    return subprocess.check_output(["git", "show", spec])


def smoothstep(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def radial_mask(w, h, cx, cy, rx, ry):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d2 = ((xx - cx) / max(rx, 1.0)) ** 2 + ((yy - cy) / max(ry, 1.0)) ** 2
    return np.exp(-d2 * 1.35).astype(np.float32)


def edge_feather(h, feather_top, feather_bot, span=14.0):
    y = np.arange(h, dtype=np.float32)
    env = np.ones(h, dtype=np.float32)
    if feather_top:
        env = np.minimum(env, np.clip(y / span, 0.0, 1.0))
    if feather_bot:
        env = np.minimum(env, np.clip((h - 1 - y) / span, 0.0, 1.0))
    return env[:, None]


def quant_level(val, step=0.06):
    if val < 0.04:
        return 0.0
    return min(1.25, round(val / step) * step)


def load_tall_canvas_with_shadows():
    tall_path = Path("dystopian_tall.png")
    if not tall_path.exists():
        print(f"Restoring dystopian_tall.png from {TALL_COMMIT}...")
        tall_path.write_bytes(git_bytes(f"{TALL_COMMIT}:dystopian_tall.png"))

    raw = Image.open(tall_path).convert("RGB")
    sw, sh = raw.size
    safe_h = int(round(sh * SAFE_BOTTOM))
    cropped = raw.crop((0, 0, sw, safe_h))

    scale = max(W_OUT / sw, H_OUT / safe_h)
    rw, rh = int(round(sw * scale)), int(round(safe_h * scale))
    resized = cropped.resize((rw, rh), Image.Resampling.LANCZOS)

    ox = max(0, (rw - W_OUT) // 2)
    oy = max(0, int(round((rh - H_OUT) * 0.35)))
    canvas = resized.crop((ox, oy, ox + W_OUT, oy + H_OUT))

    arr = np.array(canvas, dtype=np.float32) / 255.0

    # Smooth vertical lift: moody crimson sky at top, clearer pipes/walls/magma fissures below
    ys = np.linspace(0.0, 1.0, H_OUT, dtype=np.float32)
    gamma = (1.10 - 0.24 * ys)[:, None, None]
    gain = (0.88 + 0.36 * (ys ** 1.15))[:, None, None]
    arr = np.power(np.maximum(0.0, arr), gamma) * gain
    arr *= np.array([1.05, 0.89, 0.87], dtype=np.float32)[None, None, :]

    # Ultra-subtle outer border vignette so left/right edges sit cleanly inside GitHub's card
    xs = np.linspace(-1.0, 1.0, W_OUT, dtype=np.float32)
    vig_x = 1.0 - 0.14 * (np.abs(xs) ** 5.0)
    arr = np.clip(arr * vig_x[None, :, None] * 255.0, 0, 255).astype(np.uint8)
    base_rgba = Image.fromarray(arr, mode="RGB").convert("RGBA")

    # Bake ALL 6 drop shadows onto the continuous canvas BEFORE slicing (eliminates GIF/SVG seam steps!)
    sh_layer = Image.new("RGBA", (W_OUT, H_OUT), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh_layer)
    y_cur = 0
    for _, _, inner_h, pad_t, pad_b, radius in PANELS:
        sd.rounded_rectangle(
            [PAD_X - 3, y_cur + pad_t - 2, PAD_X + INNER_W + 2, y_cur + pad_t + inner_h + 3],
            radius=radius + 2,
            fill=(5, 2, 3, 188),
        )
        y_cur += inner_h + pad_t + pad_b
    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=4.5))
    merged = Image.alpha_composite(base_rgba, sh_layer).convert("RGB")
    print(f"Prepared continuous shadowed dystopian canvas: {W_OUT}x{H_OUT}px (watermark cropped).")
    return merged


def make_gif_palette_anchor(width, bg_slice, panel_kind):
    """Preserve exact top/bottom margin seam colors + each panel's hero hues."""
    if panel_kind == "header":
        ramps = [
            [(10, 8, 10), (42, 12, 14), (128, 24, 18), (212, 46, 26), (255, 112, 26), (255, 198, 72), (255, 248, 214)],
            [(12, 42, 62), (20, 128, 188), (48, 212, 255), (140, 240, 255), (235, 252, 255)],
        ]
    elif panel_kind == "trigun":
        ramps = [
            [(10, 8, 10), (44, 14, 14), (124, 28, 22), (208, 48, 30), (255, 118, 34), (255, 214, 107), (255, 248, 224)],
            [(48, 36, 36), (118, 92, 82), (186, 148, 120), (232, 198, 152)],
        ]
    else:
        ramps = [
            [(10, 8, 10), (44, 14, 14), (128, 30, 24), (216, 48, 36), (255, 110, 28), (255, 214, 107), (255, 248, 224)],
            [(36, 62, 34), (66, 112, 56), (98, 154, 74), (118, 224, 142), (182, 158, 134)],
        ]

    strip = np.zeros((16, width, 3), dtype=np.uint8)
    for r_i, ramp in enumerate(ramps):
        n = len(ramp) - 1
        y0, y1 = r_i * 8, (r_i + 1) * 8
        for x in range(width):
            t = (x / max(1, width - 1)) * n
            idx = min(n - 1, int(t))
            t_loc = t - idx
            strip[y0:y1, x] = [int(ramp[idx][c] + (ramp[idx + 1][c] - ramp[idx][c]) * t_loc) for c in range(3)]

    bg_arr = np.array(bg_slice, dtype=np.uint8)
    top_edge = bg_arr[:4, :, :]
    bot_edge = bg_arr[-4:, :, :]
    return np.vstack([top_edge, top_edge, bot_edge, bot_edge, strip])


def detect_trigun_shot_profile(frames_rgb, durations):
    """Auto-detect the exact muzzle-flash/beam frame peak in trigun_contrib.gif."""
    scores = []
    for fr in frames_rgb:
        roi = np.array(fr, dtype=np.uint8)[55:220, 210:780, :]
        r = roi[:, :, 0]
        g = roi[:, :, 1]
        b = roi[:, :, 2]
        warm = (r > 210) & (g > 155) & (r > b + 45)
        hot = (r > 240) & (g > 228) & (b > 195)
        scores.append(float((warm | hot).mean()))

    sc = np.array(scores, dtype=np.float32)
    med = float(np.median(sc))
    exc = np.maximum(0.0, sc - med)
    mx = float(exc.max())
    if mx > 0.0025:
        norm = exc / mx
    else:
        norm = np.zeros_like(exc)

    # Smooth release trail so margin bounce light lingers naturally after firing
    out = np.zeros_like(norm)
    cur = 0.0
    for i, v in enumerate(norm):
        cur = max(float(v), cur * 0.72)
        out[i] = cur

    peak_i = int(np.argmax(out))
    t_peak = sum(durations[:peak_i]) / 1000.0
    print(f"Auto-detected Trigun shot peak: frame {peak_i} (t={t_peak:.2f}s, energy={mx:.4f})")
    return out, peak_i


def build_margin_specs(panel_kind, h_slice):
    if panel_kind == "header":
        beacons = [
            (18, 108, (255, 86, 46),  1.0, 0.0),
            (876, 104, (255, 58, 42), 1.4, 1.9),
            (24, 224, (255, 162, 64), 0.9, 3.2),
            (870, 236, (255, 72, 46), 1.2, 4.7),
        ]
        # (side, x_off, y_frac, v_cycles, phase, sz, is_cyan)
        embers = [
            ("L", 12, 0.14, 1, 0.4, 2, False),
            ("L", 26, 0.56, 2, 1.7, 2, True),
            ("L", 34, 0.82, 1, 2.9, 3, False),
            ("L", 18, 0.36, 1, 4.2, 2, False),
            ("R", 14, 0.22, 1, 0.9, 2, False),
            ("R", 28, 0.64, 2, 2.3, 2, True),
            ("R", 20, 0.88, 1, 3.6, 3, False),
            ("R", 36, 0.44, 1, 5.1, 2, False),
        ]
        env = edge_feather(h_slice, feather_top=False, feather_bot=True, span=14.0)
        masks = {
            "storm_l": radial_mask(W_OUT, h_slice, 26, 86, 110, 120) * env,
            "storm_r": radial_mask(W_OUT, h_slice, W_OUT - 26, 82, 115, 125) * env,
            "storm_top": radial_mask(W_OUT, h_slice, W_OUT * 0.5, 0, 420, 26) * env,
            "cyan_l": radial_mask(W_OUT, h_slice, 32, 152, 85, 115) * env,
            "cyan_r": radial_mask(W_OUT, h_slice, W_OUT - 32, 146, 95, 120) * env,
        }
    elif panel_kind == "trigun":
        beacons = [
            (16, 124, (255, 76, 40),  1.1, 0.8),
            (26, 188, (255, 168, 66), 0.8, 2.5),
            (874, 116, (255, 58, 38), 1.3, 1.3),
            (868, 224, (255, 140, 56), 0.9, 4.1),
        ]
        embers = [
            ("L", 16, 0.18, 1, 0.6, 2, False),
            ("L", 30, 0.68, 2, 1.9, 2, False),
            ("L", 22, 0.90, 1, 3.8, 3, False),
            ("L", 10, 0.44, 1, 5.2, 2, False),
            ("R", 16, 0.28, 1, 1.1, 2, False),
            ("R", 26, 0.72, 2, 2.8, 3, False),
            ("R", 34, 0.52, 1, 4.4, 2, False),
            ("R", 12, 0.86, 1, 0.2, 2, False),
        ]
        env = edge_feather(h_slice, feather_top=True, feather_bot=True, span=14.0)
        masks = {
            "muzzle_r": radial_mask(W_OUT, h_slice, W_OUT - 24, 134, 96, 135) * env,
            "muzzle_l": radial_mask(W_OUT, h_slice, 26, 142, 82, 120) * env,
            "heat_l": radial_mask(W_OUT, h_slice, 22, 198, 68, 95) * env,
        }
    else:  # goblin
        beacons = [
            (18, 92, (255, 62, 40),   1.2, 0.5),
            (26, 212, (255, 152, 54), 0.9, 2.9),
            (876, 108, (255, 58, 42), 1.5, 1.6),
            (870, 228, (255, 166, 62), 0.8, 4.4),
        ]
        embers = [
            ("L", 14, 0.20, 1, 0.3, 2, False),
            ("L", 28, 0.62, 1, 2.2, 2, False),
            ("L", 20, 0.86, 2, 3.7, 3, False),
            ("R", 18, 0.16, 1, 1.0, 2, False),
            ("R", 32, 0.58, 2, 2.5, 3, False),
            ("R", 12, 0.84, 1, 4.0, 2, False),
            ("R", 26, 0.38, 1, 5.4, 2, False),
        ]
        env = edge_feather(h_slice, feather_top=True, feather_bot=True, span=14.0)
        masks = {
            "alarm_l": radial_mask(W_OUT, h_slice, 24, h_slice * 0.52, 72, 145) * env,
            "alarm_r": radial_mask(W_OUT, h_slice, W_OUT - 24, h_slice * 0.52, 72, 145) * env,
            "laser_l": radial_mask(W_OUT, h_slice, 42, 173, 52, 34) * env,
            "exit_r": radial_mask(W_OUT, h_slice, W_OUT - 38, 162, 60, 74) * env,
        }
    return beacons, embers, masks


def wrap_gif(fname, panel_kind, bg_slice, inner_h, pad_t, radius):
    data = git_bytes(f"{GOOD_COMMIT}:{fname}")
    frames_rgb = []
    durations = []
    with Image.open(BytesIO(data)) as im:
        for i in range(getattr(im, "n_frames", 1)):
            im.seek(i)
            durations.append(int(im.info.get("duration", 80)))
            fr = im.convert("RGB")
            if fr.size != (INNER_W, inner_h):
                fr = fr.resize((INNER_W, inner_h), Image.Resampling.LANCZOS)
            frames_rgb.append(fr)

    total_ms = sum(durations)
    total_s = total_ms / 1000.0
    h_slice = bg_slice.height
    base_f32 = np.array(bg_slice, dtype=np.float32)

    shot_env, trigun_peak_i = (detect_trigun_shot_profile(frames_rgb, durations) if panel_kind == "trigun" else (None, 0))
    beacons, embers, masks = build_margin_specs(panel_kind, h_slice)

    # Rounded mask guarantees 100% opaque unmodified panel interior
    inner_mask = Image.new("L", (INNER_W, inner_h), 0)
    ImageDraw.Draw(inner_mask).rounded_rectangle([0, 0, INNER_W - 1, inner_h - 1], radius=radius, fill=255)

    composited = []
    peak_idx = 0
    peak_score = -1.0
    cum_ms = 0

    for i, fr in enumerate(frames_rgb):
        t_s = cum_ms / 1000.0
        phase = t_s / max(total_s, 1e-6)  # Exact seamless [0, 1) loop phase
        bg_arr = base_f32.copy()

        # 1. Per-panel reactive outer margin glow (quantized levels preserve GIF delta compression)
        glow_list = []
        r_score = 0.0
        if panel_kind == "header":
            # Downward cleave (7.60-7.92s) -> crimson-amber storm flash
            if 7.56 <= t_s <= 8.08:
                u = (t_s - 7.56) / 0.52
                s = math.sin(min(1.0, u) * math.pi) ** 0.75
                glow_list.append((masks["storm_l"], (255, 88, 30), s * 0.85))
                glow_list.append((masks["storm_r"], (255, 118, 42), s * 0.92))
                glow_list.append((masks["storm_top"], (255, 96, 36), s * 0.70))
                r_score = s + 0.5
            # Upward whip (7.92-8.36s) -> electric cyan-ice flash
            if 7.90 <= t_s <= 8.42:
                u = (t_s - 7.90) / 0.52
                s = math.sin(min(1.0, u) * math.pi) ** 0.75
                glow_list.append((masks["cyan_l"], (56, 224, 255), s * 0.82))
                glow_list.append((masks["cyan_r"], (56, 224, 255), s * 0.86))
                glow_list.append((masks["storm_top"], (98, 228, 255), s * 0.45))
                r_score = max(r_score, s + 0.6)
            # Soft ambient cloud breathing during reveal/hold
            amb = 0.14 + 0.10 * math.sin(2.0 * math.pi * phase * 2.0)
            if t_s < 1.80 or t_s > 14.30:
                amb *= 0.35
            glow_list.append((masks["storm_top"], (196, 48, 32), amb))
            for pt in (5.60, 6.48, 7.28, 10.05, 12.51):
                if abs(t_s - pt) < 0.24:
                    p = math.cos(((t_s - pt) / 0.24) * math.pi * 0.5) ** 2
                    glow_list.append((masks["cyan_r"], (68, 210, 255), p * 0.34))
        elif panel_kind == "trigun":
            s = float(shot_env[i])
            if s > 0.04:
                glow_list.append((masks["muzzle_r"], (255, 168, 56), s * 0.96))
                glow_list.append((masks["muzzle_l"], (255, 106, 36), s * 0.64))
                r_score = s + (1.0 if i == trigun_peak_i else 0.0)
            amb = 0.16 + 0.10 * math.sin(2.0 * math.pi * phase * 3.0)
            glow_list.append((masks["heat_l"], (220, 68, 30), amb))
        else:  # goblin
            if 4.20 <= t_s <= 14.14:
                pulse = 0.20 + 0.24 * (0.5 + 0.5 * math.sin(t_s * 5.2))
                glow_list.append((masks["alarm_l"], (218, 42, 34), pulse))
                glow_list.append((masks["alarm_r"], (218, 42, 34), pulse))
            if 6.72 <= t_s <= 7.16:
                s = math.sin(((t_s - 6.72) / 0.44) * math.pi)
                glow_list.append((masks["alarm_l"], (255, 148, 42), s * 0.72))
                glow_list.append((masks["alarm_r"], (255, 148, 42), s * 0.72))
            if 8.12 <= t_s <= 10.60:
                if t_s < 8.80:
                    ls = 0.35 + 0.45 * smoothstep((t_s - 8.12) / 0.68)
                elif t_s < 10.35:
                    ls = 0.78 + 0.18 * math.sin(t_s * 14.0)
                else:
                    ls = max(0.0, (10.60 - t_s) / 0.25) * 0.80
                glow_list.append((masks["laser_l"], (255, 62, 42), ls * 1.05))
                r_score = ls + 0.6
            if 12.25 <= t_s <= 13.40:
                s = math.sin(((t_s - 12.25) / 1.15) * math.pi)
                glow_list.append((masks["exit_r"], (255, 148, 48), s * 0.82))
            if 14.14 <= t_s <= 14.66:
                s = 1.0 - (t_s - 14.14) / 0.52
                glow_list.append((masks["alarm_l"], (108, 224, 138), s * 0.42))
                glow_list.append((masks["alarm_r"], (255, 208, 96), s * 0.46))

        if r_score > peak_score:
            peak_score = r_score
            peak_idx = i

        for mask_2d, col, strength in glow_list:
            qs = quant_level(strength, step=0.06)
            if qs > 0.0:
                c_arr = np.array(col, dtype=np.float32)[None, None, :]
                bg_arr += mask_2d[:, :, None] * c_arr * qs

        canvas = Image.fromarray(np.clip(bg_arr, 0, 255).astype(np.uint8), mode="RGB")
        draw = ImageDraw.Draw(canvas)

        # 2. Pulsing distant tower beacons strictly inside outer corridors
        for bx, by, bcol, freq, bph in beacons:
            raw_b = 0.20 + 0.80 * (max(0.0, math.sin(2.0 * math.pi * phase * round(freq * total_s / 6.0) + bph)) ** 2.2)
            qb = round(raw_b * 5.0) / 5.0  # 5 discrete steps = crisp blink & lean GIF diffs
            if qb >= 0.4:
                rad = 3 if qb >= 0.8 else 2
                halo = tuple(int(c * qb * 0.65) for c in bcol)
                draw.ellipse([bx - rad, by - rad, bx + rad, by + rad], fill=halo)
            core = tuple(min(255, int(c * (0.45 + 0.55 * qb) + (40 if qb >= 0.8 else 0))) for c in bcol)
            draw.rectangle([bx - 1, by - 1, bx, by], fill=core)

        # 3. Seamless-loop rising pixel embers strictly inside left/right 48px corridors
        for side, x_off, yf, v_cyc, eph, sz, is_cyan in embers:
            ey = int(((yf - v_cyc * phase) % 1.0) * h_slice)
            sway = int(round(math.sin(2.0 * math.pi * phase * 2.0 + eph) * 2.0))
            ex = (x_off + sway) if side == "L" else (W_OUT - x_off + sway)
            if (ex < PAD_X - 2 or ex > PAD_X + INNER_W + 2) and (3 <= ey <= h_slice - 4):
                br = 0.45 + 0.55 * math.sin(2.0 * math.pi * phase * 3.0 + eph)
                if is_cyan:
                    ecol = (190, 245, 255) if br > 0.72 else (56, 206, 245)
                else:
                    ecol = (255, 220, 120) if br > 0.74 else ((255, 118, 38) if br > 0.46 else (196, 52, 34))
                draw.rectangle([ex, ey, ex + sz - 1, ey + sz - 1], fill=ecol)

        # 4. Paste 100% opaque original panel on top (zero background/effect bleed!)
        canvas.paste(fr, (PAD_X, pad_t), inner_mask)
        composited.append(np.array(canvas, dtype=np.uint8))
        cum_ms += durations[i]

    sample_idxs = sorted(set(list(np.linspace(0, len(composited) - 1, min(14, len(composited)), dtype=int)) + [peak_idx]))
    anchor = make_gif_palette_anchor(W_OUT, bg_slice, panel_kind)
    strip = np.vstack([composited[idx] for idx in sample_idxs] + [anchor, anchor])
    pal = Image.fromarray(strip, mode="RGB").quantize(colors=256, method=Image.Quantize.FASTOCTREE)
    q_frames = [
        Image.fromarray(arr, mode="RGB").quantize(palette=pal, dither=Image.Dither.NONE)
        for arr in composited
    ]

    out_path = OUT_DIR / fname
    q_frames[0].save(
        out_path,
        save_all=True,
        append_images=q_frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    mb = out_path.stat().st_size / (1024 * 1024)
    flag = "  [WARN: >8.5 MB]" if mb > 8.5 else ""
    print(f"Saved {out_path} ({W_OUT}x{h_slice}px, {len(q_frames)} frames, {total_s:.2f}s, {mb:.2f} MB, peak_frame={peak_idx}){flag}")
    return np.array(q_frames[peak_idx].convert("RGB"), dtype=np.uint8)


SVG_DF_CSS = """
      @keyframes dfEmber {
        0% { transform: translateY(14px); opacity: 0; }
        18% { opacity: 0.92; }
        82% { opacity: 0.78; }
        100% { transform: translateY(-96px); opacity: 0; }
      }
      @keyframes dfBeacon {
        0%, 100% { opacity: 0.25; }
        45%, 55% { opacity: 0.96; }
      }
      @keyframes dfMagma {
        0%, 100% { opacity: 0.22; }
        50% { opacity: 0.68; }
      }
      @keyframes dfMist {
        0%, 100% { transform: translateX(-18px); opacity: 0.16; }
        50% { transform: translateX(18px); opacity: 0.30; }
      }
      .df-ember { animation: dfEmber 5.4s linear infinite; }
      .df-beacon { animation: dfBeacon 3.6s ease-in-out infinite; }
      .df-magma { animation: dfMagma 4.2s ease-in-out infinite; }
      .df-mist { animation: dfMist 9.5s ease-in-out infinite; }
"""


def build_svg_margin_fx(panel_kind, h_out):
    els = []
    # Subtle drifting atmospheric mist hugging upper/lower margins (well clear of the panel center)
    if panel_kind != "footer":
        els.append(f'<ellipse class="df-mist" cx="140" cy="{h_out - 4}" rx="170" ry="7" fill="#C4422A" fill-opacity="0.22"/>')
        els.append(f'<ellipse class="df-mist" cx="760" cy="{h_out - 5}" rx="180" ry="7" fill="#E05A2C" fill-opacity="0.20" style="animation-delay:-4.2s"/>')

    if panel_kind == "arsenal":
        beacons = [(16, 48, "#FF4A32", "0s"), (28, 126, "#FFA840", "-1.4s"), (874, 58, "#FF3E2C", "-2.2s"), (866, 132, "#FF8A38", "-0.9s")]
        embers = [(14, 118, 2, "#FFD56B", "0s"), (32, 146, 2, "#FF6A1A", "-1.8s"), (22, 132, 3, "#C92822", "-3.4s"),
                  (876, 122, 2, "#FFD56B", "-0.7s"), (860, 148, 2, "#FF6A1A", "-2.6s"), (870, 138, 3, "#FF8A34", "-4.1s")]
    elif panel_kind == "langs":
        beacons = [(18, 66, "#FF4A32", "-0.6s"), (26, 166, "#FF9A3C", "-2.1s"), (876, 54, "#FF3E2C", "-1.2s"), (868, 152, "#FFD56B", "-2.8s")]
        embers = [(12, 142, 2, "#FF6A1A", "-0.5s"), (28, 184, 3, "#FFD56B", "-2.3s"), (38, 162, 2, "#C92822", "-3.9s"),
                  (878, 150, 2, "#FFD56B", "-1.1s"), (862, 190, 2, "#FF6A1A", "-3.0s"), (872, 128, 3, "#FF8A34", "-4.5s")]
    else:  # footer: warm pulsing magma fissures below the terminal bar (y=64..80) + side ledges
        beacons = [(20, 40, "#FF6A1A", "-0.3s"), (874, 38, "#FF4A32", "-1.7s")]
        embers = [(28, 74, 2, "#FFD56B", "0s"), (190, 74, 2, "#FF6A1A", "-1.4s"), (468, 76, 2, "#FFD56B", "-2.9s"),
                  (716, 74, 2, "#FF6A1A", "-0.8s"), (866, 72, 3, "#FF8A34", "-3.5s")]
        for mx, mr, dl in [(178, 42, "0s"), (472, 54, "-1.5s"), (698, 48, "-2.6s")]:
            els.append(f'<ellipse class="df-magma" cx="{mx}" cy="73" rx="{mr}" ry="5" fill="#FF6A1A" style="animation-delay:{dl}"/>')

    for bx, by, col, dl in beacons:
        els.append(f'<circle class="df-beacon" cx="{bx}" cy="{by}" r="4.5" fill="{col}" fill-opacity="0.45" style="animation-delay:{dl}"/>')
        els.append(f'<rect class="df-beacon" x="{bx-1}" y="{by-1}" width="2.5" height="2.5" fill="#FFE6C2" style="animation-delay:{dl}"/>')

    for ex, ey, sz, col, dl in embers:
        els.append(f'<rect class="df-ember" x="{ex}" y="{ey}" width="{sz}" height="{sz}" fill="{col}" style="animation-delay:{dl}"/>')

    return "\n  ".join(els)


def wrap_svg(fname, panel_kind, bg_slice, inner_h, pad_t):
    h_out = bg_slice.height
    src_txt = git_bytes(f"{GOOD_COMMIT}:{fname}").decode("utf-8")

    buf = BytesIO()
    bg_slice.save(buf, format="JPEG", quality=84, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    m_defs = re.search(r"</defs>", src_txt, flags=re.I)
    if not m_defs:
        raise RuntimeError(f"Could not find </defs> in {fname}")

    head = src_txt[:m_defs.end()]
    head = re.sub(r'width="\d+"', f'width="{W_OUT}"', head, count=1)
    head = re.sub(r'height="\d+"', f'height="{h_out}"', head, count=1)
    head = re.sub(r'viewBox="[^"]+"', f'viewBox="0 0 {W_OUT} {h_out}"', head, count=1)

    if "</style>" in head:
        head = head.replace("</style>", SVG_DF_CSS + "    </style>", 1)
    else:
        head = head.replace("</defs>", f"<style>{SVG_DF_CSS}</style>\n  </defs>", 1)

    body = src_txt[m_defs.end():src_txt.rfind("</svg>")]
    fx_svg = build_svg_margin_fx(panel_kind, h_out)

    # Note: shadow is already baked seamlessly into bg_slice — no extra rect shadow mismatch!
    out_svg = (
        head
        + f'\n  <image href="data:image/jpeg;base64,{b64}" x="0" y="0" width="{W_OUT}" height="{h_out}" preserveAspectRatio="none"/>'
        + f'\n  {fx_svg}'
        + f'\n  <g transform="translate({PAD_X}, {pad_t})">'
        + body
        + "\n  </g>\n</svg>\n"
    )
    out_path = OUT_DIR / fname
    out_path.write_text(out_svg)
    print(f"Saved {out_path} ({W_OUT}x{h_out}px, {out_path.stat().st_size/1024:.1f} KB)")


def main():
    tall = load_tall_canvas_with_shadows()
    y = 0
    peaks = []
    kind_map = {
        "header_unified.gif": "header",
        "trigun_contrib.gif": "trigun",
        "goblin_heist.gif": "goblin",
        "arsenal_loadout.svg": "arsenal",
        "language_matrix.svg": "langs",
        "terminal_footer.svg": "footer",
    }

    for fname, kind, inner_h, pad_t, pad_b, radius in PANELS:
        slice_h = inner_h + pad_t + pad_b
        bg_slice = tall.crop((0, y, W_OUT, y + slice_h))
        if kind == "gif":
            peaks.append(wrap_gif(fname, kind_map[fname], bg_slice, inner_h, pad_t, radius))
        else:
            wrap_svg(fname, kind_map[fname], bg_slice, inner_h, pad_t)
        y += slice_h

    if peaks:
        Image.fromarray(np.vstack(peaks), mode="RGB").save("debug_reactive_peaks.png")
        print("Saved debug_reactive_peaks.png (peak reactive frame: header cleave / trigun shot / goblin laser).")

    imgs = "".join(f'<img src="framed_out/{fn}" style="display:block;width:100%;height:auto;" />' for fn, *_ in PANELS)
    html = (
        f'<!doctype html><html><body style="margin:0;background:#0d1117;padding:24px;display:flex;justify-content:center;">'
        f'<div style="width:100%;max-width:{W_OUT}px;border:1px solid #30363d;border-radius:6px;overflow:hidden;">{imgs}</div>'
        f'</body></html>'
    )
    Path("preview_framed.html").write_text(html)
    print("Opened preview_framed.html — check reactive outer animations, lifted lower margins & seamless cuts.")


if __name__ == "__main__":
    main()
