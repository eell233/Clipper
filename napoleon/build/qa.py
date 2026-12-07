"""Watch-check: duration, transcript vs script, caption sync, loop seam (audio + video)."""
import subprocess, json, re, difflib, numpy as np, sys, io
from faster_whisper import WhisperModel
from PIL import Image
V = sys.argv[1] if len(sys.argv) > 1 else "napoleon_short.mp4"
pr = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", V]))
for s in pr["streams"]:
    print(s["codec_type"], s["codec_name"], s.get("width", ""), s.get("height", ""), s.get("r_frame_rate", ""), s.get("sample_rate", ""), "dur", s.get("duration"), "frames", s.get("nb_frames"))
dur = float(pr["format"]["duration"]); print("container duration %.3fs -> %s" % (dur, "OK (55-65s)" if 55 <= dur <= 65 else "OUT OF RANGE"))
# audio from the final file
pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", V, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"])
a = np.frombuffer(pcm, np.float32)
m = WhisperModel("base.en", device="cpu", compute_type="int8")
segs, _ = m.transcribe(a, word_timestamps=True, beam_size=5)
heard = [(w.word.strip(), w.start, w.end) for s in segs for w in s.words]
norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " "))
script = norm(open("script.txt").read().replace("\n", " ")).split()
hw = norm(" ".join(h[0] for h in heard)).split()
sm = difflib.SequenceMatcher(None, script, hw, autojunk=False)
print("transcript/script word match ratio: %.3f" % sm.ratio())
for op, a1, a2, b1, b2 in sm.get_opcodes():
    if op != "equal": print("  diff:", op, script[a1:a2], "->", hw[b1:b2])
# caption sync: compare burned caption word onsets vs whisper onsets on the final mix
sys.path.insert(0, "build")
from render import words, chunks, chunk_times
cw = [(re.sub(r"[^a-z]", "", w["word"].lower()), w["start"]) for w in words]
hv = [(re.sub(r"[^a-z]", "", h[0].lower()), h[1]) for h in heard]
sm2 = difflib.SequenceMatcher(None, [c[0] for c in cw], [h[0] for h in hv], autojunk=False)
offs = [cw[b.a+k][1] - hv[b.b+k][1] for b in sm2.get_matching_blocks() for k in range(b.size)]
offs = np.array(offs); print("caption onset vs heard onset: n=%d, median %+.0f ms, 95%% within %.0f ms" % (len(offs), np.median(offs)*1000, np.percentile(np.abs(offs), 95)*1000))
# loop seam: audio
st = subprocess.check_output(["ffmpeg", "-v", "error", "-i", V, "-ac", "2", "-ar", "44100", "-f", "f32le", "-"])
s2 = np.frombuffer(st, np.float32).reshape(-1, 2)
rms = lambda x: 20*np.log10(np.sqrt(np.mean(x**2)) + 1e-9)
print("audio: last 100ms %.1f dBFS | first 100ms %.1f dBFS | seam sample jump %.4f (typical step %.4f)" % (
    rms(s2[-4410:]), rms(s2[:4410]), np.max(np.abs(s2[-1] - s2[0])), np.median(np.abs(np.diff(s2[:44100, 0])))))
quiet = [rms(s2[i:i+2205]) for i in range(0, len(s2)-2205, 2205)]
print("quietest 50ms window anywhere: %.1f dBFS (no dead-silence gaps if > -50)" % min(quiet))
# loop seam: video first vs last frame
def frame(sel):
    raw = subprocess.check_output(["ffmpeg", "-v", "error"] + sel + ["-i", V, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    return np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(np.float32)
f0 = frame([]); fl = frame(["-sseof", "-0.034"])
diff = np.mean(np.abs(f0 - fl)); psnr = 10*np.log10(255**2/np.mean((f0 - fl)**2))
print("first vs last frame: mean abs diff %.2f/255, PSNR %.1f dB" % (diff, psnr))
Image.fromarray(np.concatenate([f0, fl], 1).astype(np.uint8)).resize((1080, 960)).save("/tmp/claude-0/s/535414821480/scratchpad/seam.png")
