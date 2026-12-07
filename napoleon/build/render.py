"""Frame renderer: Ken Burns shots, smoke, embers/snow, flashes, shake, vignette, grain, captions, year labels."""
import numpy as np, json, math, sys, subprocess, re
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from multiprocessing import Pool
sys.path.insert(0, "build"); from timeline import T, FPS, NFRAMES, VOICE_OFFSET, seg_start
FW, FH = 1080, 1920
FONTS = "/tmp/claude-0/s/535414821480/scratchpad/fonts"
ANTON, CINZEL = f"{FONTS}/Anton-Regular.ttf", f"{FONTS}/Cinzel%5Bwght%5D.ttf"
GOLD, WHITE = (242, 193, 78), (255, 250, 240)
S = seg_start
tNF = S("Never forget")

# ---------------- shots: (start, image, zoom0, zoom1, (cx0,cy0), (cx1,cy1)) centers in 0..1 ----------------
SHOTS = [
 (0.0, "hero", None, None, None, None),                                   # loop shot (handled specially)
 (S("Corsica"), "corsica", 1.0, 1.12, (.5, .52), (.5, .5)),
 (S("A poor"), "corsica", 1.4, 1.55, (.52, .4), (.5, .42)),
 (S("He is born"), "outsider", 1.05, 1.22, (.4, .62), (.38, .66)),
 (S("At military"), "school", 1.0, 1.18, (.5, .55), (.5, .6)),
 (S("He says nothing"), "study", 1.1, 1.3, (.5, .62), (.5, .58)),
 (S("Toulon"), "harbor", 1.25, 1.08, (.5, .58), (.5, .6)),
 (S("He places the guns"), "cannon", 1.05, 1.25, (.45, .6), (.55, .55)),
 (S("Italy"), "alps", 1.0, 1.15, (.4, .6), (.6, .65)),
 (S("He beats bigger"), "battle", 1.1, 1.3, (.55, .62), (.45, .66)),
 (S("1804"), "cathedral", 1.0, 1.15, (.5, .5), (.5, .55)),
 (S("Emperor"), "laurel_n", 1.35, 1.12, (.5, .5), (.5, .5)),
 (S("Austerlitz"), "austerlitz", 1.0, 1.2, (.5, .56), (.5, .6)),
 (S("Then Russia"), "russia", 1.0, 1.18, (.55, .6), (.45, .62)),
 (S("Exile"), "elba", 1.0, 1.3, (.5, .52), (.5, .5)),
 (S("But he escapes"), "confront", 1.0, 1.25, (.5, .6), (.62, .7)),
 (S("France is his"), "triumph", 1.0, 1.1, (.5, .6), (.5, .55)),
 (S("Waterloo"), "helena", 1.25, 1.0, (.48, .58), (.5, .55)),
 (S("But his Code"), "code", 1.0, 1.25, (.5, .7), (.5, .72)),
 (tNF, "hero", None, None, None, None),
]
CHAPTERS = [(S("Corsica"), "CORSICA · 1769"), (S("At military"), "BRIENNE MILITARY SCHOOL · 1779"), (S("Toulon"), "TOULON · 1793"),
            (S("Italy"), "ITALY · 1796"), (S("1804"), "NOTRE-DAME, PARIS · 1804"), (S("Austerlitz"), "AUSTERLITZ · 1805"),
            (S("Then Russia"), "RUSSIA · 1812"), (S("Exile"), "ELBA · 1814"), (S("But he escapes"), "THE HUNDRED DAYS · 1815"),
            (S("Waterloo"), "WATERLOO · ST. HELENA · 1815"), (S("But his Code"), "THE NAPOLEONIC CODE"), (tNF, None)]
HITS = [(S("Toulon"), .5), (S("He places the guns") + 1.05, .7), (S("Italy"), .5), (S("Emperor"), 1.0),
        (S("Austerlitz"), .6), (S("Then Russia"), .4), (S("Exile"), .6), (S("Return"), 1.2), (S("Waterloo"), .35)]
COLD = (S("Then Russia"), S("Exile"))

def hero_kb(t):   # one continuous slow push-in that wraps across the loop point
    u = (t - tNF) if t >= tNF else t + (T - tNF)
    return 1.0 + 0.032*u, (.5, .5 - 0.004*u)

# ---------------- captions ----------------
KEY = {"NAPOLEON", "EMPEROR", "EXILE", "ELBA", "RETURN", "OUTSIDER", "EUROPE", "CODE", "WATERLOO", "AUSTERLITZ", "TOULON", "CORSICA"}
SOLO = {"EMPEROR", "EXILE", "ELBA", "RETURN"}
words = json.load(open("build/words.json"))
for w in words: w["start"] += VOICE_OFFSET; w["end"] += VOICE_OFFSET
def clean(wd): return re.sub(r"[.,:!?]+$", "", wd).upper() if not wd.endswith("...") else wd.upper()
chunks, cur = [], []
for i, w in enumerate(words):
    c = clean(w["word"]); solo = c in SOLO
    if cur and (solo or len(cur) == 3 or re.search(r"[.,:!?]$", words[i-1]["word"]) or words[i-1]["line"] != w["line"]):
        chunks.append(cur); cur = []
    cur.append(i)
    if solo: chunks.append(cur); cur = []
if cur: chunks.append(cur)
chunk_times = []
for ci, ch in enumerate(chunks):
    st = words[ch[0]]["start"]; en = words[ch[-1]]["end"] + 0.35
    if ci + 1 < len(chunks): en = min(en, words[chunks[ci+1][0]]["start"])
    chunk_times.append((st, min(en, T - 0.12)))
def disp(i):
    s = clean(words[i]["word"])
    return ("..." + s) if i == 0 else s
def is_gold(s): s2 = s.strip("."); return s2 in KEY or s2.isdigit()

# ---------------- worker state ----------------
G = {}
def periodic_noise(h, w, seed, beta=2.6):
    r = np.random.default_rng(seed); ky = np.fft.fftfreq(h)[:, None]; kx = np.fft.rfftfreq(w)[None, :]
    k = np.sqrt(kx**2 + ky**2); k[0, 0] = 1; amp = k**(-beta/2); amp[0, 0] = 0
    spec = amp*np.exp(2j*np.pi*r.random(amp.shape)); n = np.fft.irfft2(spec, (h, w))
    return ((n - n.min())/(n.max() - n.min())).astype(np.float32)
def init():
    G["img"] = {n: Image.open(f"build/art/{n}.png").convert("RGB") for n in set(s[1] for s in SHOTS)}
    smoke = periodic_noise(FH//2, FW//2, 5); G["smoke"] = np.asarray(Image.fromarray((smoke*255).astype(np.uint8)).resize((FW, FH), Image.BICUBIC), np.float32)/255
    y, x = np.mgrid[0:FH, 0:FW].astype(np.float32)
    G["vig"] = (1 - 0.72*np.clip((np.hypot((x - FW/2)/(FW*.62), (y - FH/2)/(FH*.6)) - .45)/.75, 0, 1)**1.6)[..., None]
    r = np.random.default_rng(1); G["grain"] = [(r.standard_normal((FH//2, FW//2))*0.035).astype(np.float32) for _ in range(10)]
    G["grain"] = [np.asarray(Image.fromarray(((g + .5)*255).clip(0, 255).astype(np.uint8)).resize((FW, FH), Image.BILINEAR), np.float32)/255 - .5 for g in G["grain"]]
    r = np.random.default_rng(2); n = 70
    G["emb"] = dict(x=r.random(n), ph=r.random(n), k=r.integers(5, 12, n), sw=r.integers(1, 4, n), sp=r.random(n)*6.28, sz=r.uniform(2, 6, n), br=r.uniform(.3, 1, n))
    r = np.random.default_rng(3); n = 260
    G["snow"] = dict(x=r.random(n), ph=r.random(n), k=r.integers(8, 20, n), sw=r.integers(2, 6, n), sp=r.random(n)*6.28, sz=r.uniform(2, 7, n), br=r.uniform(.4, 1, n))
    G["fcap"] = {sz: ImageFont.truetype(ANTON, sz) for sz in (118, 132, 180, 198)}
    f = ImageFont.truetype(CINZEL, 40); f.set_variation_by_axes([700]); G["fyear"] = f

def shot_at(t):
    i = max(k for k, s in enumerate(SHOTS) if s[0] <= t); return i, SHOTS[i]
def kb_frame(t):
    i, (st, name, z0, z1, c0, c1) = shot_at(t)
    if z0 is None: z, c = hero_kb(t)
    else:
        en = SHOTS[i+1][0] if i + 1 < len(SHOTS) else T; u = (t - st)/(en - st); u = u*u*(3 - 2*u)*.4 + u*.6
        z = z0 + (z1 - z0)*u; c = (c0[0] + (c1[0] - c0[0])*u, c0[1] + (c1[1] - c0[1])*u)
    img = G["img"][name]; W, H = img.size; cw, ch = W/z, H/z
    # impact shake
    sx = sy = 0.0
    for th, g in HITS:
        dt = (t - th) % T
        if dt < .5: a = g*22*math.exp(-dt*9); sx += a*math.sin(dt*71); sy += a*math.cos(dt*53)
    cx = min(max(c[0]*W + sx, cw/2), W - cw/2); cy = min(max(c[1]*H + sy, ch/2), H - ch/2)
    fr = img.transform((FW, FH), Image.EXTENT, (cx - cw/2, cy - ch/2, cx + cw/2, cy + ch/2), Image.BILINEAR)
    return np.asarray(fr, np.float32)/255, name

def particles(out, P, t, falling, color, glow):
    n = len(P["x"]); u = (P["ph"] + P["k"]*t/T) % 1
    ys = (u if falling else 1 - u)*(FH + 80) - 40
    xs = P["x"]*FW + 40*np.sin(2*np.pi*P["sw"]*t/T + P["sp"])
    for j in range(n):
        r = P["sz"][j]; R = int(r*3); x0, y0 = int(xs[j]), int(ys[j])
        if x0 < -R or x0 >= FW + R or y0 < -R or y0 >= FH + R: continue
        ya, yb, xa, xb = max(0, y0-R), min(FH, y0+R+1), max(0, x0-R), min(FW, x0+R+1)
        yy, xx = np.mgrid[ya:yb, xa:xb]; d = np.hypot(xx - xs[j], yy - ys[j])
        a = (np.exp(-(d/r)**2) + glow*np.exp(-(d/(r*2.5))**2)*.35)*P["br"][j]
        out[ya:yb, xa:xb] += a[..., None]*color
    return out

def caption_layer(t):
    lay = Image.new("RGBA", (FW, FH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    ci = next((k for k, (a, b) in enumerate(chunk_times) if a <= t < b), None)
    if ci is not None:
        ids = [i for i in chunks[ci] if words[i]["start"] <= t + 0.02]
        solo = len(chunks[ci]) == 1 and clean(words[chunks[ci][0]]["word"]) in SOLO
        base = 180 if solo else 118
        items = []
        for i in ids:
            s = disp(i); age = t - words[i]["start"]
            pop = 1 + (0.18 if solo else 0.12)*max(0, 1 - age/0.13)
            sz = min(int(base*pop/2)*2, 198 if solo else 132); sz = 198 if sz > 180 and solo else (180 if solo else (132 if pop > 1.06 else 118))
            items.append((s, G["fcap"][sz], GOLD if (is_gold(s) or solo) else WHITE))
        # layout: greedy wrap into lines within 860px, centred at x=510 (clear of right-edge buttons)
        lines, cur, wsum = [], [], 0
        for s, f, c in items:
            w = d.textlength(s, font=f)
            if cur and wsum + 28 + w > 860: lines.append(cur); cur, wsum = [], 0
            cur.append((s, f, c, w)); wsum += w + (28 if len(cur) > 1 else 0)
        if cur: lines.append(cur)
        lh = 150 if not solo else 210; y = 1130 - lh*(len(lines) - 1)/2
        for ln in lines:
            tw = sum(it[3] for it in ln) + 28*(len(ln) - 1); x = 510 - tw/2
            for s, f, c, w in ln:
                d.text((x + 6, y + 8), s, font=f, fill=(0, 0, 0, 150), anchor="lm")
                d.text((x, y), s, font=f, fill=c + (255,), anchor="lm", stroke_width=7, stroke_fill=(10, 6, 2, 255))
                x += w + 28
            y += lh
    # chapter label (year)
    k = max(j for j, c in enumerate(CHAPTERS) if c[0] <= t) if t >= CHAPTERS[0][0] else None
    if k is not None and CHAPTERS[k][1]:
        st = CHAPTERS[k][0]; en = CHAPTERS[k+1][0]; a = min(1, (t - st)/0.25, (en - t)/0.2)
        lbl = CHAPTERS[k][1]; f = G["fyear"]; w = d.textlength(lbl, font=f); y = 300
        d.line([(510 - w/2 - 70, y), (510 - w/2 - 20, y)], fill=GOLD + (int(220*a),), width=3)
        d.line([(510 + w/2 + 20, y), (510 + w/2 + 70, y)], fill=GOLD + (int(220*a),), width=3)
        d.text((512, y + 3), lbl, font=f, fill=(0, 0, 0, int(160*a)), anchor="mm")
        d.text((510, y), lbl, font=f, fill=GOLD + (int(255*a),), anchor="mm")
    return lay

def render(fi):
    t = fi/FPS
    fr, name = kb_frame(t)
    # drifting smoke, periodic over the loop (scrolls exactly one screen height per loop)
    off = int((t/T)*FH) % FH; sm = np.roll(G["smoke"], -off, 0); sm2 = np.roll(G["smoke"][:, ::-1], int((t/T)*FH*2) % FH, 0)
    smoke = np.clip((sm*.6 + sm2*.4) - .35, 0, 1)**1.5
    cold = COLD[0] <= t < COLD[1]
    sc = np.array([.55, .58, .62] if cold else [.75, .5, .25], np.float32)
    fr = 1 - (1 - fr)*(1 - smoke[..., None]*sc*.55)
    if cold: fr = particles(fr, G["snow"], t, True, np.array([.9, .92, .95], np.float32), .2)
    elif name not in ("helena", "elba"): fr = particles(fr, G["emb"], t, False, np.array([1., .62, .22], np.float32), 1)
    for th, g in HITS:   # light flash on impacts
        dt = (t - th) % T
        if dt < .35: fr = fr + np.array([1, .85, .6], np.float32)*g*.55*math.exp(-dt*12)
    fr = fr*G["vig"] + G["grain"][fi % 10][..., None]
    out = Image.fromarray((np.clip(fr, 0, 1)*255).astype(np.uint8))
    out = Image.alpha_composite(out.convert("RGBA"), caption_layer(t)).convert("RGB")
    return out.tobytes()

if __name__ == "__main__":
    frames = [int(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else None
    if frames:   # preview stills
        init()
        for fi in frames:
            Image.frombytes("RGB", (FW, FH), render(fi)).save(f"/tmp/claude-0/s/535414821480/scratchpad/f{fi:04d}.png")
        sys.exit()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{FW}x{FH}", "-r", str(FPS), "-i", "-",
                           "-i", "build/mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "22", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p",
                           "-profile:v", "high", "-level", "4.1", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-t", f"{T:.4f}", "-movflags", "+faststart", "napoleon_short.mp4"],
                          stdin=subprocess.PIPE)
    with Pool(4, initializer=init) as p:
        for k, b in enumerate(p.imap(render, range(NFRAMES), chunksize=6)):
            ff.stdin.write(b)
            if k % 300 == 0: print("frame", k, "/", NFRAMES, flush=True)
    ff.stdin.close(); ff.wait(); print("done", NFRAMES, "frames", T, "s")
