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
SAFE_BOTTOM = 0.885  # Clears the bottom-right sparkle watermark cleanly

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


def load_tall_canvas():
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

    arr = np.array(canvas, dtype=np.float32)
    arr = np.power(np.clip(arr / 255.0, 0.0, 1.0), 1.12) * 255.0
    arr *= np.array([1.04, 0.88, 0.88], dtype=np.float32)[None, None, :]
    arr = np.clip(arr * 0.86, 0, 255).astype(np.uint8)
    print(f"Prepared continuous dystopian frame: {W_OUT}x{H_OUT}px (watermark cropped).")
    return Image.fromarray(arr, mode="RGB")


def add_card_shadow(bg_slice, inner_h, pad_t, radius):
    """Soft dark shadow behind each opaque panel so it pops off the dystopian backdrop."""
    sh = Image.new("RGBA", bg_slice.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle(
        [PAD_X - 3, pad_t - 2, PAD_X + INNER_W + 2, pad_t + inner_h + 3],
        radius=radius + 2,
        fill=(6, 3, 4, 190),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=4.5))
    return Image.alpha_composite(bg_slice.convert("RGBA"), sh).convert("RGB")


def wrap_gif(fname, bg_slice, inner_h, pad_t, radius):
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

    base_bg = add_card_shadow(bg_slice, inner_h, pad_t, radius)
    mask = Image.new("L", (INNER_W, inner_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, INNER_W - 1, inner_h - 1], radius=radius, fill=255)

    composited = []
    for fr in frames_rgb:
        canvas = base_bg.copy()
        # 100% opaque original panel pasted cleanly inside — zero background bleed!
        canvas.paste(fr, (PAD_X, pad_t), mask)
        composited.append(np.array(canvas, dtype=np.uint8))

    sample_idxs = np.linspace(0, len(composited) - 1, min(14, len(composited)), dtype=int)
    strip = np.vstack([composited[i] for i in sample_idxs])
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
    print(f"Saved {out_path} ({W_OUT}x{bg_slice.height}px, {len(q_frames)} frames, {sum(durations)/1000:.2f}s, {mb:.2f} MB)")


def wrap_svg(fname, bg_slice, inner_h, pad_t, radius):
    h_out = bg_slice.height
    src_txt = git_bytes(f"{GOOD_COMMIT}:{fname}").decode("utf-8")

    buf = BytesIO()
    bg_slice.save(buf, format="JPEG", quality=82, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    m_defs = re.search(r"</defs>", src_txt, flags=re.I)
    if not m_defs:
        raise RuntimeError(f"Could not find </defs> in {fname}")

    head = src_txt[:m_defs.end()]
    head = re.sub(r'width="\d+"', f'width="{W_OUT}"', head, count=1)
    head = re.sub(r'height="\d+"', f'height="{h_out}"', head, count=1)
    head = re.sub(r'viewBox="[^"]+"', f'viewBox="0 0 {W_OUT} {h_out}"', head, count=1)

    body = src_txt[m_defs.end():src_txt.rfind("</svg>")]
    bg_and_shadow = (
        f'\n  <image href="data:image/jpeg;base64,{b64}" x="0" y="0" width="{W_OUT}" height="{h_out}" preserveAspectRatio="none"/>'
        f'\n  <rect x="{PAD_X - 3}" y="{pad_t - 2}" width="{INNER_W + 6}" height="{inner_h + 6}" rx="{radius + 2}" fill="#050304" fill-opacity="0.72"/>'
        f'\n  <g transform="translate({PAD_X}, {pad_t})">'
    )
    out_svg = head + bg_and_shadow + body + "\n  </g>\n</svg>\n"
    out_path = OUT_DIR / fname
    out_path.write_text(out_svg)
    print(f"Saved {out_path} ({W_OUT}x{h_out}px, {out_path.stat().st_size/1024:.1f} KB)")


def main():
    tall = load_tall_canvas()
    y = 0
    for fname, kind, inner_h, pad_t, pad_b, radius in PANELS:
        slice_h = inner_h + pad_t + pad_b
        bg_slice = tall.crop((0, y, W_OUT, y + slice_h))
        if kind == "gif":
            wrap_gif(fname, bg_slice, inner_h, pad_t, radius)
        else:
            wrap_svg(fname, bg_slice, inner_h, pad_t, radius)
        y += slice_h

    imgs = "".join(f'<img src="framed_out/{fn}" style="display:block;width:100%;height:auto;" />' for fn, *_ in PANELS)
    html = f'<!doctype html><html><body style="margin:0;background:#0d1117;padding:24px;display:flex;justify-content:center;"><div style="width:100%;max-width:{W_OUT}px;border:1px solid #30363d;border-radius:6px;overflow:hidden;">{imgs}</div></body></html>'
    Path("preview_framed.html").write_text(html)
    print("Opened preview_framed.html — check all 6 opaque panels sitting over the continuous outer frame.")


if __name__ == "__main__":
    main()
