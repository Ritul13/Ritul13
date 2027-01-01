from pathlib import Path
from PIL import Image, ImageDraw

SRC = Path("dystopian_tall.png")
OUT_DIR = Path("bg_slices")
OUT_DIR.mkdir(exist_ok=True)

TW = 800
PANELS = [
    ("01_header_unified", 280),
    ("02_trigun_contrib", 280),
    ("03_goblin_heist", 280),
    ("04_arsenal_loadout", 154),
    ("05_language_matrix", 196),
    ("06_terminal_footer", 56),
]
TH = sum(h for _, h in PANELS)  # 1246
SAFE_BOTTOM = 0.885  # Cuts off bottom 11.5% to clear the sparkle watermark cleanly

raw = Image.open(SRC).convert("RGB")
sw, sh = raw.size
safe_h = int(round(sh * SAFE_BOTTOM))

scale = max(TW / sw, TH / safe_h)
rw, rh = int(round(sw * scale)), int(round(safe_h * scale))
resized = raw.crop((0, 0, sw, safe_h)).resize((rw, rh), Image.Resampling.LANCZOS)

ox = max(0, (rw - TW) // 2)
oy = max(0, int(round((rh - TH) * 0.35)))  # Slight bias off very top sky so magma floor stays visible
canvas = resized.crop((ox, oy, ox + TW, oy + TH))
canvas.save(OUT_DIR / "full_800x1246.png")

dbg = canvas.copy()
dd = ImageDraw.Draw(dbg)
y = 0
for name, h in PANELS:
    crop = canvas.crop((0, y, TW, y + h))
    crop.save(OUT_DIR / f"{name}.png")
    if y > 0:
        dd.line([(0, y), (TW, y)], fill=(255, 214, 107), width=2)
    dd.rectangle([8, y + 6, 260, y + 24], fill=(12, 8, 10), outline=(255, 106, 26))
    dd.text((14, y + 9), f"{name}  ({TW}x{h} | y={y}-{y+h})", fill=(255, 248, 224))
    print(f"Saved bg_slices/{name}.png -> {TW}x{h}px (y={y}..{y+h})")
    y += h

dbg.save("debug_slice_map.png")
print(f"Source: {sw}x{sh}px | safe_h={safe_h}px | scaled={rw}x{rh}px (ox={ox}, oy={oy}) | total={TW}x{TH}px")
print("Opened debug_slice_map.png — check that no sparkle watermark appears at the bottom.")
