"""Composite rendered frames: upscale, TV news overlay (keyed + perspective-warped), whip-pan blur,
burned-in word-synced captions, then encode H.264/AAC with the mixed audio.

python3 composite.py --frames ../build/frames --feed ../build/feed --out ../final/goblins.mp4
python3 composite.py --frames ../build/preview --step 3 --out ../build/preview.mp4      (low-fps preview)
"""
import argparse, os, sys, subprocess, math, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as TL

W, H = 1080, 1920
FONT = os.path.join(HERE, '..', 'assets', 'LuckiestGuy-Regular.ttf')
NEWS_FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
YELLOW = (255, 212, 0)
CAP_CX, CAP_CY = 490, 1235     # inside safe area: x 0..940, y 250..1500
CAP_MAXW = 840


# ============================================================================ captions
@functools.lru_cache(maxsize=None)
def caption_image(words, hi, size=108):
    """RGBA image of one caption chunk (white, thick black outline, soft shadow, yellow emphasis)."""
    words = list(words)
    while True:
        font = ImageFont.truetype(FONT, size)
        space = size * 0.28
        widths = [font.getbbox(w)[2] - font.getbbox(w)[0] for w in words]
        total = sum(widths) + space * (len(words) - 1)
        if total <= CAP_MAXW - 40 or size < 60:
            break
        size -= 4
    stroke = 9
    pad = 40
    asc, desc = font.getmetrics()
    img_w = int(total + 2 * pad)
    img_h = int(asc + desc + 2 * pad)
    txt = Image.new('RGBA', (img_w, img_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    x = pad
    for i, w in enumerate(words):
        col = YELLOW if i == hi else (255, 255, 255)
        bb = font.getbbox(w)
        d.text((x - bb[0], pad), w, font=font, fill=col + (255,), stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
        x += widths[i] + space
    # soft drop shadow
    alpha = txt.split()[3]
    sh = Image.new('RGBA', txt.size, (0, 0, 0, 0))
    sh.putalpha(alpha.point(lambda a: int(a * 0.55)))
    sh = sh.filter(ImageFilter.GaussianBlur(7))
    out = Image.new('RGBA', (img_w, img_h + 12), (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 10))
    out.alpha_composite(txt, (0, 0))
    return out


def pop_scale(u):
    """0.8 -> 1.05 -> 1.0 over ~0.17 s."""
    if u < 0.08:
        return 0.8 + 0.25 * (u / 0.08)
    if u < 0.17:
        return 1.05 - 0.05 * ((u - 0.08) / 0.09)
    return 1.0


def active_chunk(t):
    for c in TL.CHUNKS:
        if c['start'] - 0.02 <= t < c['show_end']:
            return c
    return None


def draw_caption(img, t):
    c = active_chunk(t)
    if c is None:
        return img
    cap = caption_image(tuple(c['words']), c['hi'])
    s = pop_scale(t - c['start'] + 0.02)
    if abs(s - 1) > 1e-3:
        cap = cap.resize((max(1, int(cap.width * s)), max(1, int(cap.height * s))), Image.LANCZOS)
    img.alpha_composite(cap, (int(CAP_CX - cap.width / 2), int(CAP_CY - cap.height / 2)))
    return img


# ============================================================================ TV overlay
def news_overlay(feed):
    """Draw LIVE tag + lower third onto a feed frame (RGB PIL image)."""
    fw, fh = feed.size
    im = feed.convert('RGBA')
    d = ImageDraw.Draw(im)
    s = fh / 450
    # LIVE tag
    f_live = ImageFont.truetype(NEWS_FONT, int(30 * s))
    x0, y0 = int(18 * s), int(16 * s)
    tw = d.textlength('LIVE', font=f_live)
    d.rounded_rectangle([x0, y0, x0 + tw + 58 * s, y0 + 46 * s], radius=int(8 * s), fill=(225, 25, 35, 255))
    d.ellipse([x0 + 12 * s, y0 + 15 * s, x0 + 28 * s, y0 + 31 * s], fill=(255, 255, 255, 255))
    d.text((x0 + 38 * s, y0 + 5 * s), 'LIVE', font=f_live, fill=(255, 255, 255, 255))
    # lower third
    bh = int(fh * 0.25)
    by = fh - bh - int(10 * s)
    d.rectangle([0, by, fw, by + int(bh * 0.32)], fill=(255, 205, 0, 255))
    f_small = ImageFont.truetype(NEWS_FONT, int(bh * 0.24))
    d.text((int(14 * s), by + int(bh * 0.03)), 'BREAKING NEWS', font=f_small, fill=(20, 20, 20, 255))
    d.rectangle([0, by + int(bh * 0.32), fw, by + bh], fill=(200, 20, 30, 255))
    head = 'GOBLINS ATTACK LOCAL VILLAGE'
    size = int(bh * 0.46)
    while True:
        f_head = ImageFont.truetype(NEWS_FONT, size)
        if d.textlength(head, font=f_head) < fw - 28 * s or size < 10:
            break
        size -= 1
    d.text((int(14 * s), by + int(bh * 0.40)), head, font=f_head, fill=(255, 255, 255, 255))
    return im.convert('RGB')


def perspective_coeffs(dst, src):
    """Coefficients mapping output quad (dst) -> input rect (src) for PIL PERSPECTIVE."""
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()


def tv_composite(frame, feed):
    a = np.asarray(frame).astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    key = (g - np.maximum(r, b)).clip(0, 255)
    mask = key > 90
    if mask.sum() < 500:
        return frame
    ys, xs = np.nonzero(mask)
    sm, df = xs + ys, xs - ys
    tl = (xs[sm.argmin()], ys[sm.argmin()]); br = (xs[sm.argmax()], ys[sm.argmax()])
    tr = (xs[df.argmax()], ys[df.argmax()]); bl = (xs[df.argmin()], ys[df.argmin()])
    fw, fh = feed.size
    feed = news_overlay(feed)
    # scanlines + slight glow for the CRT look
    fa = np.asarray(feed).astype(np.float32)
    fa[::3] *= 0.9
    fa = np.clip(fa * 1.05 + 6, 0, 255).astype(np.uint8)
    feed = Image.fromarray(fa)
    co = perspective_coeffs([tl, tr, br, bl], [(0, 0), (fw, 0), (fw, fh), (0, fh)])
    warped = feed.transform(frame.size, Image.PERSPECTIVE, co, Image.BICUBIC)
    m = Image.fromarray((np.clip((key - 40) / 80.0, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    out = Image.composite(warped, frame, m)
    return out


# ============================================================================ whip blur
def whip_blur(img, t):
    w0, w1 = TL.whip_window_global()
    if not (w0 - 0.03 <= t <= w1 + 0.03):
        return img
    u = (t - w0) / (w1 - w0)
    k = int(10 + 150 * math.sin(math.pi * min(1, max(0, u))))
    a = np.asarray(img).astype(np.float32)
    c = np.cumsum(np.pad(a, ((0, 0), (k, k), (0, 0)), mode='edge'), axis=1)
    out = (c[:, 2 * k:] - c[:, :-2 * k]) / (2 * k)
    out = out[:, :a.shape[1]]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


# ============================================================================ main
def compose_frame(f, frames_dir, feed_dir, captions=True):
    t = f / TL.FPS
    p = os.path.join(frames_dir, f'{f:05d}.png')
    img = Image.open(p).convert('RGB')
    if img.size != (W, H):
        img = img.resize((W, H), Image.LANCZOS)
    s = TL.shot_at(f)
    if s['name'] in ('tv_wide', 'tv_close') and feed_dir:
        fp = os.path.join(feed_dir, f'{f:05d}.png')
        if not os.path.exists(fp):  # nearest available feed frame
            cands = sorted(int(x[:5]) for x in os.listdir(feed_dir) if x.endswith('.png'))
            fp = os.path.join(feed_dir, f'{min(cands, key=lambda c: abs(c - f)):05d}.png') if cands else None
        if fp:
            img = tv_composite(img, Image.open(fp).convert('RGB'))
    img = whip_blur(img, t)
    img = img.convert('RGBA')
    if captions:
        img = draw_caption(img, t)
    return img.convert('RGB')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames', required=True)
    ap.add_argument('--feed', default=None)
    ap.add_argument('--audio', default=os.path.join(HERE, '..', 'build', 'mix.wav'))
    ap.add_argument('--out', required=True)
    ap.add_argument('--step', type=int, default=1)
    ap.add_argument('--crf', type=int, default=17)
    args = ap.parse_args()
    fps = TL.FPS / args.step
    frames = list(range(0, TL.NFRAMES, args.step))
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', f'{fps}',
           '-i', '-', '-i', args.audio, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'slow',
           '-crf', str(args.crf), '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-level', '4.2', '-r', f'{fps}',
           '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', f'{TL.DURATION:.4f}', '-movflags', '+faststart',
           args.out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last = None
    for i, f in enumerate(frames):
        try:
            img = compose_frame(f, args.frames, args.feed)
            last = img
        except FileNotFoundError:
            img = last
        proc.stdin.write(img.tobytes())
        if i % 100 == 0:
            print('composite', f, flush=True)
    proc.stdin.close()
    proc.wait()
    print('wrote', args.out)


if __name__ == '__main__':
    main()
