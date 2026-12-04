"""Final pass/fail checks for button_loop.mp4."""
import json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V = os.path.join(HERE, 'button_loop.mp4')
QA = os.path.join(HERE, 'qa')
os.makedirs(QA, exist_ok=True)


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def frame(i):
    raw = sh_bytes(['ffmpeg', '-v', 'error', '-i', V, '-vf', f'select=eq(n\\,{i})', '-vframes', '1',
                    '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    return np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(np.float64)


def sh_bytes(cmd):
    return subprocess.run(cmd, capture_output=True, check=True).stdout


res = {}
p = json.loads(sh(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', V]).stdout)
vs = [s for s in p['streams'] if s['codec_type'] == 'video'][0]
au = [s for s in p['streams'] if s['codec_type'] == 'audio'][0]
res['format_duration'] = float(p['format']['duration'])
res['video_duration'] = float(vs['duration'])
res['frames'] = int(vs['nb_read_frames'])
res['size'] = f"{vs['width']}x{vs['height']}"
res['fps'] = vs['r_frame_rate']
res['vcodec'] = vs['codec_name'] + '/' + vs['pix_fmt']
res['acodec'] = f"{au['codec_name']} {au['sample_rate']} Hz {au['channels']}ch"
res['audio_duration'] = float(au['duration'])

# seam check
f0, f1, f2 = frame(0), frame(1), frame(2)
fl1, fl2 = frame(1799), frame(1798)
seam = np.mean(np.abs(fl1 - f0))
step_start = np.mean(np.abs(f1 - f0))
step_end = np.mean(np.abs(fl1 - fl2))
res['seam_MAD_1799_vs_0'] = round(seam, 3)
res['MAD_0_vs_1'] = round(step_start, 3)
res['MAD_1798_vs_1799'] = round(step_end, 3)

# loudness on the final encoded file
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', V, '-map', '0:a', '-af', 'ebur128=peak=true+sample', '-f', 'null', '-'],
                   capture_output=True, text=True).stderr
tail = r[r.rindex('Summary:'):]
def grab(key, txt):
    i = txt.index(key)
    return float(txt[i:].split(':')[1].split()[0])
res['integrated_LUFS'] = grab('I:', tail)
res['true_peak_dBTP'] = grab('True peak:\n    Peak:', tail) if 'True peak:' in tail else None
res['sample_peak_dBFS'] = grab('Sample peak:\n    Peak:', tail)
pcm = np.frombuffer(sh_bytes(['ffmpeg', '-v', 'error', '-i', V, '-map', '0:a', '-f', 'f32le', '-ac', '1', '-']), np.float32)
res['clipped_samples'] = int(np.sum(np.abs(pcm) >= 0.999))
res['audio_seam_jump'] = float(abs(pcm[-1] - pcm[0]))

print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(QA, 'checks.json'), 'w'), indent=1)

# contact sheet: 12 evenly spaced frames + frame0 | frame1799
idx = [int(round(k * 1800 / 12)) + 75 for k in range(12)]
sel = '+'.join(f'eq(n\\,{i})' for i in idx)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', V, '-vf',
                f"select='{sel}',scale=270:480,drawtext=text='%{{n}}':x=6:y=6:fontsize=22:fontcolor=yellow:box=1,tile=6x2",
                '-vsync', '0', '-frames:v', '1', os.path.join(QA, 'contact_sheet.png')], check=True)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', V, '-vf',
                "select='eq(n\\,0)+eq(n\\,1799)',scale=540:960,tile=2x1", '-vsync', '0', '-frames:v', '1',
                os.path.join(QA, 'seam_frame0_vs_1799.png')], check=True)
print('sheet frames', idx)
