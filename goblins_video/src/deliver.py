"""Deliverables + QC: SRT, thumbnail, contact sheet, loop-seam check, duration/silence checks."""
import os, sys, subprocess, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as TL
import composite as CP

FINAL = os.path.join(HERE, '..', 'final')
BUILD = os.path.join(HERE, '..', 'build')
NAME = 'goblins_attack_village'


def ts(t):
    ms = int(round(t * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def write_srt():
    lines = []
    wi = 0
    for i, c in enumerate(TL.CHUNKS, 1):
        n = len(c['words'])
        words = [w['word'] for w in TL.WORDS[wi:wi + n]]
        wi += n
        lines += [str(i), f"{ts(c['start'])} --> {ts(c['show_end'])}", ' '.join(words), '']
    p = os.path.join(FINAL, f'{NAME}.srt')
    open(p, 'w').write('\n'.join(lines))
    return p


def outlined(d, xy, text, font, fill, stroke=12):
    d.text(xy, text, font=font, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))


def thumbnail(frame_png, y0=290):
    img = Image.open(frame_png).convert('RGB').resize((1080, 1920), Image.LANCZOS).convert('RGBA')
    # darken the top a little so the title pops
    grad = Image.new('L', (1, 1920))
    for y in range(1920):
        grad.putpixel((0, y), int(150 * max(0, 1 - abs(y - y0 - 220) / 520)))
    shade = Image.new('RGBA', (1080, 1920), (0, 0, 0, 255))
    shade.putalpha(grad.resize((1080, 1920)))
    img.alpha_composite(shade)
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rows = [([('IF ', (255, 255, 255)), ('GOBLINS', CP.YELLOW)], 150),
            ([('ATTACK...', (255, 255, 255))], 150),
            ([('DO ', (255, 255, 255)), ('NOT', CP.YELLOW), (' RUN!', (255, 255, 255))], 165)]
    y = y0
    for parts, size in rows:
        font = ImageFont.truetype(CP.FONT, size)
        while sum(d.textlength(p, font=font) for p, _ in parts) > 840:
            size -= 6
            font = ImageFont.truetype(CP.FONT, size)
        tw = sum(d.textlength(p, font=font) for p, _ in parts)
        x = 470 - tw / 2
        for p, col in parts:
            outlined(d, (x, y), p, font, col)
            x += d.textlength(p, font=font)
        y += int(size * 1.08)
    sh = layer.split()[3].point(lambda a: int(a * 0.6))
    shadow = Image.new('RGBA', img.size, (0, 0, 0, 0)); shadow.putalpha(sh)
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    img.alpha_composite(shadow, (0, 12))
    img.alpha_composite(layer)
    p = os.path.join(FINAL, f'{NAME}_thumbnail.png')
    img.convert('RGB').save(p)
    return p


def contact_sheet(mp4, out):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', mp4, '-vf',
                    "fps=1/2,scale=216:384,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
                    "text='%{pts\\:hms}':x=4:y=4:fontsize=16:fontcolor=white:box=1:boxcolor=black@0.5,tile=8x4",
                    '-frames:v', '1', out], check=True)
    return out


def loop_check(mp4):
    """Last 2 s followed by first 2 s, plus frame strip and audio continuity numbers."""
    d = TL.DURATION
    a = os.path.join(BUILD, 'tail.mp4'); b = os.path.join(BUILD, 'head.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{d - 2:.3f}', '-i', mp4, '-c:v', 'libx264', '-crf', '18',
                    '-c:a', 'aac', a], check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', mp4, '-t', '2', '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac',
                    b], check=True)
    lst = os.path.join(BUILD, 'loop.txt')
    open(lst, 'w').write(f"file '{a}'\nfile '{b}'\n")
    out = os.path.join(BUILD, 'loop_check.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', out],
                   check=True)
    # frame strip: last 4 frames | first 4 frames
    strip = os.path.join(BUILD, 'loop_strip.png')
    n = TL.NFRAMES
    sel = '+'.join([f'eq(n\\,{k})' for k in list(range(n - 4, n)) + [0, 1, 2, 3]])
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', mp4, '-vf', f"select='{sel}',scale=270:480,tile=8x1",
                    '-vsync', '0', '-frames:v', '1', strip], check=True)
    # audio continuity across the wrap
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-f', 'f32le', '-ac', '1', '-ar', '48000', '-'],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    w = 2400
    rms_end = float(np.sqrt(np.mean(x[-w:] ** 2))); rms_start = float(np.sqrt(np.mean(x[:w] ** 2)))
    lead = np.argmax(np.abs(x) > 0.01) / 48000
    return out, strip, dict(rms_last_50ms=round(rms_end, 4), rms_first_50ms=round(rms_start, 4),
                            first_audible_s=round(float(lead), 3), samples=len(x), seconds=round(len(x) / 48000, 3))


def probe(mp4):
    j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', mp4],
                                  capture_output=True, check=True).stdout)
    v = [s for s in j['streams'] if s['codec_type'] == 'video'][0]
    a = [s for s in j['streams'] if s['codec_type'] == 'audio'][0]
    return dict(size=f"{v['width']}x{v['height']}", fps=v['r_frame_rate'], vcodec=v['codec_name'],
                acodec=a['codec_name'], frames=v.get('nb_frames'), duration=float(j['format']['duration']),
                mb=round(int(j['format']['size']) / 1e6, 1))


if __name__ == '__main__':
    mp4 = os.path.join(FINAL, f'{NAME}.mp4')
    os.makedirs(FINAL, exist_ok=True)
    print('srt', write_srt())
    if len(sys.argv) > 1:
        print('thumb', thumbnail(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 290))
    if os.path.exists(mp4):
        print(probe(mp4))
        print('sheet', contact_sheet(mp4, os.path.join(BUILD, 'contact_sheet.png')))
        print(loop_check(mp4))
