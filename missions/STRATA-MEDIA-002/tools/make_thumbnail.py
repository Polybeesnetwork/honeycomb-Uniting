#!/usr/bin/env python3
"""Thumbnail 1280x720 drawn with the same vector rig (hand-off moment), plus title. No AI imagery."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cartoon as CT
import story as S
import skia
import numpy as np
from PIL import Image

t = 57.6
s = skia.Surface(CT.W, CT.H); c = s.getCanvas()
c.save(); c.translate(80, -30); c.scale(1.05, 1.05)      # tighter framing on the two characters
CT.draw_hallway(c, t)
c.restore()
c.drawRect(CT.R(0, 0, 900, CT.H), CT.paint("#000000", shader=CT.lin((0, 0), (900, 0), "#1C1420", "#1C1420", 0.55, 0.0)))
CT.text(c, "The Second Cup", 90, 250, skia.Font(CT.tf("CormorantGaramond-MediumItalic.ttf"), 150), "#FFF6E6", 1.0, shadow=0.8)
CT.text(c, "a small story about heartbreak", 96, 320, skia.Font(CT.tf("Inter-Medium.ttf"), 46), CT.ACCENT, 1.0, shadow=0.8)
CT.watermark(c)
img = s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[..., :3]
out = os.path.join(CT.ROOT, "07_final", "thumbnail.png")
Image.fromarray(np.ascontiguousarray(img)).resize((1280, 720), Image.LANCZOS).save(out, optimize=True)
print(out)
