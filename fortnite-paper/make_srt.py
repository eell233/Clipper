"""Subtitles (burned into the picture) → subtitles_en.srt, from story.js + voices/dur.json"""
import os, re, json, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.environ.get('LIB', '/root/lemo-opuscar')
s = open(f'{HERE}/story.js').read(); dur = json.load(open(f'{HERE}/voices/dur.json'))
VO = re.findall(r"\['(v\d)', ([\d.]+), '((?:[^'\\]|\\.)*)'\]", s)
SPLIT = {m[0]: (float(m[1]), m[2], m[3]) for m in re.findall(r"(v\d): \[\[([\d.]+), '((?:[^'\\]|\\.)*)', '((?:[^'\\]|\\.)*)'\]\]", s)}
cues = []
for vid, t0, text in VO:
    t0 = float(t0); t1 = t0 + dur[vid] + .3
    if vid in SPLIT:
        c, a, b = SPLIT[vid]; cues += [dict(t0=t0, t1=t0 + c, text=a), dict(t0=t0 + c, t1=t1, text=b)]
    else: cues.append(dict(t0=t0, t1=t1, text=text))
json.dump(cues, open(f'{HERE}/out/cues.json', 'w'), indent=1)
subprocess.run([f'{LIB}/.venv/bin/python', f'{LIB}/core/render/srt.py', f'{HERE}/out/cues.json', f'{HERE}/subtitles_en.srt'], check=True)
short = [c for c in cues if c['t1'] - c['t0'] < 1.8]
print('cues', len(cues), '| shorter than 1.8 s:', [(round(c['t1'] - c['t0'], 2), c['text']) for c in short])
