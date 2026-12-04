"""Storybook finish applied to the art layer: paper grain, colored-pencil tooth, warm vignette.
Three grain plates cycle every 4 frames ("boiling" hand-drawn texture); 1800 frames = 150 full cycles, so the loop stays seamless."""
import numpy as np
from scipy.ndimage import gaussian_filter
from toon import W, H

def _plate(seed):
    rng = np.random.default_rng(seed)
    fine = gaussian_filter(rng.standard_normal((H, W)), .8)
    tooth = gaussian_filter(rng.standard_normal((H, W)), (1.0, 6.0))          # horizontal pencil tooth
    diag = gaussian_filter(rng.standard_normal((H, W)), 3.0)
    fiber = gaussian_filter(rng.standard_normal((H // 4, W // 4)), (6, 1.5)).repeat(4, 0).repeat(4, 1)[:H, :W]
    n = fine / fine.std() * .55 + tooth / tooth.std() * .35 + diag / diag.std() * .25 + fiber / fiber.std() * .3
    return n.astype(np.float32)

_PLATES = None
_VIG = None
def _init():
    global _PLATES, _VIG
    _PLATES = [_plate(s) for s in (11, 22, 33)]
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((x - W / 2) / (W * .62)) ** 2 + ((y - H / 2) / (H * .6)) ** 2)
    _VIG = np.clip(1 - .22 * np.clip(r - .55, 0, None) ** 1.6, .7, 1).astype(np.float32)

def apply(buf, frame):
    """buf: HxWx4 uint8 view of a cairo ARGB32 surface (BGRA in memory). Modified in place."""
    if _PLATES is None: _init()
    n = _PLATES[(frame // 4) % 3]
    img = buf[..., :3].astype(np.float32)
    lum = img.mean(2, keepdims=True) / 255.0
    # grain is strongest in mid-tones (like pencil on paper), weaker in deep darks / pure highlights
    amt = (3.5 + 5.5 * (1 - np.abs(lum * 2 - 1)))
    img += n[..., None] * amt
    # warm paper multiply + vignette
    img *= _VIG[..., None]
    img[..., 0] *= .975   # B
    img[..., 2] *= 1.01   # R
    np.clip(img, 0, 255, out=img)
    buf[..., :3] = img.astype(np.uint8)
