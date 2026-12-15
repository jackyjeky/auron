"""Generate docs/social-preview.png (1280x640) untuk GitHub.
Jalankan dengan python yang punya Pillow: proyek tts-env atau global bila ada.
"""
import math
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 640
BG = (4, 10, 18)
CYAN = (56, 189, 248)
WHITE = (234, 246, 254)
MUTED = (120, 170, 200)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img, "RGBA")

# grid samar
for x in range(0, W, 64):
    d.line([(x, 0), (x, H)], fill=(56, 189, 248, 14))
for y in range(0, H, 64):
    d.line([(0, y), (W, y)], fill=(56, 189, 248, 14))

# orb kiri: cincin konsentris + waveform + inti
cx, cy = 300, 320
for r, a in [(150, 70), (118, 120), (88, 90)]:
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(56, 189, 248, a), width=3)
pts = []
for x in range(-110, 111, 4):
    env = math.cos(x / 110 * math.pi / 2)
    y = math.sin(x * 0.07) * 10 * env + math.sin(x * 0.02) * 4 * env
    pts.append((cx + x, cy + y))
d.line(pts, fill=(56, 189, 248, 235), width=4)
d.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], fill=CYAN)

def font(size, bold=False):
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()

# teks kanan
X = 540
d.text((X, 210), "AURON", font=font(92, True), fill=WHITE)
d.text((X, 325), "Your local AI agent for Windows.", font=font(34), fill=WHITE)
d.text((X, 380), "Voice Core HUD · OpenCode brain · verified window control", font=font(22), fill=MUTED)
d.text((X, 560), "OPENCODE BRAIN  ·  PYTHON STDLIB ONLY  ·  MIT", font=font(19, True), fill=CYAN)

out = "docs/social-preview.png"
img.save(out, optimize=True)
print("saved", out, img.size)
