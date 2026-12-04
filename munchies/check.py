"""QA: format, loudness, loop-seam diff, contact sheet + first/last frame comparison."""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
MP4 = os.path.join(os.path.dirname(HERE), "munchies_loop.mp4")
QA = os.path.join(HERE, "qa")
os.makedirs(QA, exist_ok=True)


def run(*a):
    return subprocess.run(a, capture_output=True, text=True).stdout + subprocess.run(a, capture_output=True, text=True).stderr


def frames(idx):
    """decode exact frame indices from the MP4."""
    sel = "+".join(f"eq(n\\,{i})" for i in idx)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", MP4, "-vf", f"select='{sel}'", "-vsync", "0",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    n = len(raw) // (1080 * 1920 * 3)
    return [np.frombuffer(raw, np.uint8)[k * 1080 * 1920 * 3:(k + 1) * 1080 * 1920 * 3].reshape(1920, 1080, 3) for k in range(n)]


def main():
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", MP4],
                                     capture_output=True, text=True).stdout)
    v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    a = [s for s in info["streams"] if s["codec_type"] == "audio"][0]
    print(f"video {v['codec_name']} {v['width']}x{v['height']} {v['pix_fmt']} {v['r_frame_rate']} frames={v.get('nb_frames')} dur={v.get('duration')}")
    print(f"audio {a['codec_name']} {a['sample_rate']} Hz {a['channels']}ch dur={a.get('duration')}  container dur={info['format']['duration']}")
    ln = subprocess.run(["ffmpeg", "-hide_banner", "-i", MP4, "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
    j = json.loads(ln[ln.rfind("{"):ln.rfind("}") + 1])
    print(f"loudness {j['input_i']} LUFS, true peak {j['input_tp']} dBTP, LRA {j['input_lra']}")

    f0, f1, f1798, f1799 = frames([0, 1, 1798, 1799])
    d = lambda x, y: float(np.mean(np.abs(x.astype(np.int16) - y.astype(np.int16))))
    seam, step_a, step_b = d(f1799, f0), d(f0, f1), d(f1798, f1799)
    print(f"loop seam |f1799-f0| = {seam:.3f}   normal steps |f0-f1| = {step_a:.3f}, |f1798-f1799| = {step_b:.3f}")
    print("LOOP OK" if seam <= 1.5 * max(step_a, step_b) + 0.3 else "LOOP SEAM TOO BIG")

    # side by side first/last
    fnt = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 40)
    sb = Image.new("RGB", (1080, 1000), (20, 20, 20))
    for k, (img, lab) in enumerate(((f1799, "frame 1799 (last)"), (f0, "frame 0 (first)"))):
        sb.paste(Image.fromarray(img).resize((540, 960)), (k * 540, 40))
        ImageDraw.Draw(sb).text((k * 540 + 10, 0), lab, font=fnt, fill=(255, 255, 255))
    sb.save(os.path.join(QA, "loop_first_last.png"))

    idx = [int(i) for i in np.linspace(0, 1799, 12)]
    fr = frames(idx)
    f = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 26)
    tw, th = 360, 640
    sheet = Image.new("RGB", (6 * tw, 2 * (th + 36)), (20, 20, 20))
    dd = ImageDraw.Draw(sheet)
    for i, (n, img) in enumerate(zip(idx, fr)):
        x, y = (i % 6) * tw, (i // 6) * (th + 36)
        sheet.paste(Image.fromarray(img).resize((tw, th), Image.LANCZOS), (x, y + 36))
        dd.text((x + 8, y + 4), f"f{n}  {n / 30:.1f}s", font=f, fill=(255, 255, 255))
    sheet.save(os.path.join(QA, "contact_sheet.png"))
    print("wrote qa/contact_sheet.png, qa/loop_first_last.png")


if __name__ == "__main__":
    main()
