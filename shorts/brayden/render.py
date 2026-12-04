"""Render frames (stills or the full 60 s) with captions and the POV slam."""
import argparse
import os
import subprocess
import sys
from multiprocessing import Pool

from PIL import Image, ImageDraw

from lowpoly import H, RED, W, YELLOW, WHITE, INK, Pen, back_out, clamp, font, shake
from scenes import SHOTS
from timeline import BUILD, DUR, FPS, NFRAMES, Timeline, clean_word

CAP_Y = 1330          # caption centre: lower-middle, clear of top 10% (<192) and bottom 20% (>1536)
CAP_SIZE = 104
CAP_STROKE = 13
CAP_MAXW = 940
SAFE_TOP, SAFE_BOT = int(H * 0.10), int(H * 0.80)


def build_chunks(words, max_words=3, max_chars=16):
    """Group words into short caption chunks, breaking at punctuation."""
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        txt = " ".join(clean_word(x["w"]) for x in cur)
        end_punct = w["w"].rstrip("'\"’”").endswith((".", "?", "!", ",", "..."))
        if len(cur) >= max_words or len(txt) >= max_chars or end_punct:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    out = []
    for i, c in enumerate(chunks):
        t0 = c[0]["s"]
        nxt = chunks[i + 1][0]["s"] if i + 1 < len(chunks) else DUR + 10
        t1 = min(nxt, c[-1]["e"] + 0.45)
        out.append({"t0": t0, "t1": t1, "words": c})
    return out


def draw_captions(img, chunks, t):
    d = ImageDraw.Draw(img)
    for ch in chunks:
        if not (ch["t0"] <= t < ch["t1"]):
            continue
        ws = ch["words"]
        pop = back_out(clamp((t - ch["t0"]) / 0.12)) if t - ch["t0"] < 0.12 else 1.0
        size = CAP_SIZE * (0.75 + 0.25 * pop)
        f = font(size)
        toks = [clean_word(w["w"]).upper() for w in ws]
        # active word = last word that has started
        act = 0
        for i, w in enumerate(ws):
            if t >= w["s"] - 0.02:
                act = i
        space = f.getlength(" ") + CAP_STROKE * 1.2
        widths = [f.getlength(s) for s in toks]
        lines, line, lw = [], [], 0
        for i, wdt in enumerate(widths):
            if line and lw + space + wdt > CAP_MAXW:
                lines.append(line)
                line, lw = [], 0
            lw = lw + (space if line else 0) + wdt
            line.append(i)
        lines.append(line)
        lh = size * 1.12
        y0 = CAP_Y - (len(lines) - 1) * lh / 2
        for li, line in enumerate(lines):
            total = sum(widths[i] for i in line) + space * (len(line) - 1)
            x = W / 2 - total / 2
            y = y0 + li * lh
            for i in line:
                col = YELLOW if i == act else WHITE
                if i == act:
                    # active word gets a tiny extra punch
                    fa = font(size * 1.08)
                    d.text((x + widths[i] / 2, y), toks[i], font=fa, fill=col, anchor="mm",
                           stroke_width=CAP_STROKE + 1, stroke_fill=INK)
                else:
                    d.text((x + widths[i] / 2, y), toks[i], font=f, fill=col, anchor="mm",
                           stroke_width=CAP_STROKE, stroke_fill=INK)
                x += widths[i] + space


def draw_pov(img, t):
    """Red POV slam in the hook (kept inside the safe zone)."""
    a = 0.15
    if not (a <= t < 3.0):
        return
    k = (t - a) / 0.16
    sc = 2.6 - 1.6 * back_out(clamp(k)) if k < 1 else 1.0
    out = clamp((3.0 - t) / 0.15)
    d = ImageDraw.Draw(img)
    sx, sy = shake(t, 14 * clamp(1 - (t - a) / 0.4))
    f = font(230 * sc * (0.6 + 0.4 * out))
    d.text((W / 2 + sx, 400 + sy), "POV", font=f, fill=RED, anchor="mm", stroke_width=int(16 * sc), stroke_fill=INK)


_TL = None
_CH = None


def _init():
    global _TL, _CH
    _TL = Timeline()
    _CH = build_chunks(_TL.words)


def render_frame(i, captions=True):
    t = i / FPS
    sh = _TL.shot_at(t)
    P = Pen(bg=(86, 178, 168))
    SHOTS[sh["name"]](P, t, t - sh["t0"], sh["t1"] - sh["t0"], _TL)
    img = P.frame()
    draw_pov(img, t)
    if captions:
        draw_captions(img, _CH, t)
    return img


def _job(i):
    return render_frame(i).tobytes()


def stills(times, out_dir):
    _init()
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for t in times:
        img = render_frame(int(round(t * FPS)))
        p = os.path.join(out_dir, f"still_{t:05.2f}s_{_TL.shot_at(t)['name']}.png")
        img.save(p)
        paths.append(p)
    return paths


def full(out_path, workers=4, start=0, end=NFRAMES):
    _init()
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", out_path]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(workers, initializer=_init) as pool:
        for n, buf in enumerate(pool.imap(_job, range(start, end), chunksize=4)):
            ff.stdin.write(buf)
            if n % 150 == 0:
                print(f"frame {start + n}/{end}", flush=True)
    ff.stdin.close()
    ff.wait()
    return ff.returncode


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["stills", "full", "contact"])
    ap.add_argument("--times", type=str, default="0.4,5.0,9.5,20.0,30.5,47.0,53.0,59.97")
    ap.add_argument("--out", default=None)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    a = ap.parse_args()
    if a.mode == "stills":
        ts = [float(x) for x in a.times.split(",")]
        for p in stills(ts, a.out or os.path.join(BUILD, "stills")):
            print(p)
    elif a.mode == "contact":
        # one frame per shot (middle), tiled into a contact sheet
        _init()
        ims = []
        for sh in _TL.shots:
            tm = (sh["t0"] + sh["t1"]) / 2
            ims.append(render_frame(int(tm * FPS)).resize((270, 480)))
        cols = 9
        rows = (len(ims) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 270, rows * 480), (0, 0, 0))
        for k, im in enumerate(ims):
            sheet.paste(im, ((k % cols) * 270, (k // cols) * 480))
        p = a.out or os.path.join(BUILD, "contact.png")
        sheet.save(p)
        print(p)
    else:
        sys.exit(full(a.out or os.path.join(BUILD, "video_silent.mp4"), a.workers))
