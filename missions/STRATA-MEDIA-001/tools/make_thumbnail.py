#!/usr/bin/env python3
"""Thumbnail: AI base still (reference-locked to master_still) + code-typeset title.
Output 1280x720 PNG (YouTube recommended size, < 2 MB)."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)
TW, TH = 1280, 720
F = lambda n, s: ImageFont.truetype(P("assets", "fonts", n), s)

im = Image.open(P("assets", "stills", "thumb_base.png")).convert("RGB")
r = max(TW / im.width, TH / im.height)
im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
l, t = (im.width - TW) // 2, (im.height - TH) // 2
im = im.crop((l, t, l + TW, t + TH)).filter(ImageFilter.UnsharpMask(2, 50, 2))
a = np.asarray(im, np.float32) / 255
# left-side darkening for the title + gentle vignette + warm lift
yy, xx = np.mgrid[0:TH, 0:TW].astype(np.float32)
left = 1 - 0.55 * np.clip((0.62 - xx / TW) / 0.62, 0, 1) ** 1.2
vig = 1 - 0.35 * np.clip(np.sqrt(((xx - TW / 2) / (TW / 2)) ** 2 + ((yy - TH / 2) / (TH / 2)) ** 2) - 0.5, 0, None) ** 1.5
a = a * (left * vig)[..., None]
a = 0.02 + a * 0.98 * np.array([1.03, 1.0, 0.97])
img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).convert("RGBA")

layer = Image.new("RGBA", (TW, TH), (0, 0, 0, 0)); sh = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
d, ds = ImageDraw.Draw(layer), ImageDraw.Draw(sh)
x0, y = 78, 150
lab = F("Inter-Medium.ttf", 22)
txt = "B E Y O N D   G R I E F"
ds.text((x0, y + 2), txt, font=lab, fill=(0, 0, 0, 200)); d.text((x0, y), txt, font=lab, fill=(243, 199, 131, 255))
y += 52
big = F("CormorantGaramond-SemiBold.ttf", 104)
for line in ("If your heart", "is broken,"):
    ds.text((x0, y + 4), line, font=big, fill=(0, 0, 0, 230)); d.text((x0, y), line, font=big, fill=(252, 248, 240, 255))
    y += 104
em = F("CormorantGaramond-MediumItalic.ttf", 96)
ds.text((x0, y + 8), "watch this.", font=em, fill=(0, 0, 0, 230)); d.text((x0, y + 4), "watch this.", font=em, fill=(243, 199, 131, 255))
d.line([(x0 + 4, y + 138), (x0 + 124, y + 138)], fill=(243, 199, 131, 200), width=3)
wm = F("Inter-Regular.ttf", 20)
ww = d.textlength("faiz agentic", font=wm)
d.text((TW - ww - 34, TH - 44), "faiz agentic", font=wm, fill=(255, 255, 255, 150))
sh = sh.filter(ImageFilter.GaussianBlur(7))
out = Image.alpha_composite(Image.alpha_composite(img, sh), layer).convert("RGB")
os.makedirs(P("07_final"), exist_ok=True)
out.save(P("07_final", "thumbnail.png"), optimize=True)
print("thumbnail", out.size, os.path.getsize(P("07_final", "thumbnail.png")) // 1024, "KB")
