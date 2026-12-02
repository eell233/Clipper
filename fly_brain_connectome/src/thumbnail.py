"""1080x1920 cover image: glowing 3D connectome + "We mapped a fly's ENTIRE brain"."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import E, draw_brain, sparkles, orbit, BG, L_CT1, P_CT1
import overlay as ov

t = 31.0
eye = orbit((0, 0, 0), 9.3, 0.45, 0.3)
E.begin(eye + np.array([0, -1.0, 0]), (0, -1.0, 0), fov=40, aperture=0.6, time=t, bg=BG["connectome"])
sparkles()
draw_brain(gain=1.2, syn=2.6, shell=0.55, t=t, waves=[(0, 0, 0, t - 0.6), (1.5, 0, 0, t - 0.25), (-1.5, 0.1, 0, t - 0.4)])
img = E.finish(bloom=0.5, exposure=0.9, thresh=1.4, ca=0.0015, sat=1.25)
layer = Image.new("RGBA", (ov.W, ov.H), (0, 0, 0, 0))
d = ImageDraw.Draw(layer)
ov.draw_outlined(d, (ov.W / 2, 1110), "WE MAPPED A FLY'S", ov.font(96), ov.WHITE + (255,), stroke=10, anchor="ms")
ov.draw_outlined(d, (ov.W / 2, 1305), "ENTIRE", ov.font(220), ov.YELLOW + (255,), stroke=14, anchor="ms")
ov.draw_outlined(d, (ov.W / 2 - 60, 1470), "BRAIN", ov.font(170), ov.WHITE + (255,), stroke=13, anchor="ms")
e = ov.emoji_brain(150)
bw = ov.font(170).getlength("BRAIN")
layer.alpha_composite(e, (int(ov.W / 2 - 60 + bw / 2 + 20), 1470 - 135))
ov.draw_outlined(d, (ov.W / 2, 250), "139,255 NEURONS · 54.5M CONNECTIONS", ov.font(44, ov.FONT2), ov.CYAN + (255,), stroke=6, anchor="ms")
out = Image.fromarray(img).convert("RGBA")
out.alpha_composite(layer)
dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "thumbnail.png")
out.convert("RGB").save(dst)
print("saved", dst)
