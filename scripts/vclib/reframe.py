"""Stage 5: 16:9 (or any) -> 9:16 reframing.

`plan_reframe` samples frames inside the clip, detects faces, picks the active speaker (largest face with
mouth-region motion, with hysteresis so the camera does not ping-pong between people), smooths the path
(deadzone + exponential smoothing + speed limit + zero-phase moving average, reset at scene cuts) and
returns an ffmpeg filtergraph fragment producing [vbase] at WxH.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .common import info, warn


def _even(x: float) -> int:
    return int(round(x / 2.0)) * 2


class FaceDetector:
    def __init__(self, cfg: dict):
        import cv2
        self.cv2 = cv2
        self.mp = None
        rc = cfg["reframe"]
        model = rc.get("mediapipe_model")
        if rc.get("detector") in ("auto", "mediapipe") and model and Path(model).is_file():
            try:
                from mediapipe.tasks import python as mp_python
                from mediapipe.tasks.python import vision
                import mediapipe as mp
                opts = vision.FaceDetectorOptions(base_options=mp_python.BaseOptions(model_asset_path=str(model)),
                                                  min_detection_confidence=0.5)
                self.mp = vision.FaceDetector.create_from_options(opts)
                self._mp_mod = mp
                info("face detector: mediapipe")
            except Exception as e:  # pragma: no cover - optional path
                warn(f"mediapipe unavailable ({e}); using OpenCV")
        elif rc.get("detector") == "mediapipe":
            warn("reframe.detector is 'mediapipe' but reframe.mediapipe_model is not set to a .tflite file; using OpenCV")
        base = Path(cv2.data.haarcascades)
        self.frontal = cv2.CascadeClassifier(str(base / "haarcascade_frontalface_alt2.xml"))  # fewer false positives than _default
        self.profile = cv2.CascadeClassifier(str(base / "haarcascade_profileface.xml"))

    def detect(self, small_bgr) -> list[tuple[int, int, int, int]]:
        if self.mp is not None:
            rgb = self.cv2.cvtColor(small_bgr, self.cv2.COLOR_BGR2RGB)
            img = self._mp_mod.Image(image_format=self._mp_mod.ImageFormat.SRGB, data=rgb)
            res = self.mp.detect(img)
            return [(d.bounding_box.origin_x, d.bounding_box.origin_y, d.bounding_box.width, d.bounding_box.height)
                    for d in res.detections]
        gray = self.cv2.cvtColor(small_bgr, self.cv2.COLOR_BGR2GRAY)
        gray = self.cv2.equalizeHist(gray)
        h = gray.shape[0]
        ms = max(20, int(h * 0.06))
        faces = list(self.frontal.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(ms, ms)))
        if not faces:
            faces = list(self.profile.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5, minSize=(ms, ms)))
            flipped = self.cv2.flip(gray, 1)
            w = gray.shape[1]
            for (x, y, fw, fh) in self.profile.detectMultiScale(flipped, scaleFactor=1.12, minNeighbors=5, minSize=(ms, ms)):
                faces.append((w - x - fw, y, fw, fh))
        return [tuple(int(v) for v in f) for f in faces]


def _track_faces(video: Path, start: float, end: float, cfg: dict) -> tuple[list[float], list[float | None], int]:
    import cv2
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        warn("OpenCV could not open the video for face tracking")
        return [], [], 0
    det = FaceDetector(cfg)
    sample_dt = 1.0 / float(cfg["reframe"].get("sample_fps", 6))
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, start - 0.5) * 1000)
    times, xs = [], []
    prev_gray, cur_x, challenger, challenger_n = None, None, None, 0
    next_t = start
    found = 0
    switch_n = max(2, int(round(0.8 / sample_dt)))
    while True:
        ok = cap.grab()
        if not ok:
            break
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        if t > end + 0.2:
            break
        if t < next_t:
            continue
        next_t = t + sample_dt
        ok, frame = cap.retrieve()
        if not ok:
            continue
        H, W = frame.shape[:2]
        scale = 640.0 / W
        small = cv2.resize(frame, (640, int(H * scale)))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        faces = det.detect(small)
        best_x = None
        if faces:
            found += 1
            scores = []
            areas = np.array([fw * fh for (_, _, fw, fh) in faces], dtype=float)
            for (x, y, fw, fh), area in zip(faces, areas):
                motion = 0.0
                if prev_gray is not None:
                    y0, y1 = int(y + fh * 0.6), int(min(gray.shape[0], y + fh * 1.05))
                    x0, x1 = int(x + fw * 0.2), int(x + fw * 0.8)
                    if y1 > y0 and x1 > x0:
                        motion = float(np.mean(cv2.absdiff(gray[y0:y1, x0:x1], prev_gray[y0:y1, x0:x1])))
                cx = (x + fw / 2) / small.shape[1]
                cont = 0.15 if cur_x is not None and abs(cx - cur_x) < 0.08 else 0.0
                scores.append((0.5 * area / areas.max() + 0.5 * min(1.0, motion / 12.0) + cont, cx))
            top = max(scores)[1]
            if cur_x is None or abs(top - cur_x) < 0.08:
                cur_x, challenger, challenger_n = top, None, 0
            else:
                # hysteresis: require the other face to win for ~0.8 s before switching
                if challenger is not None and abs(top - challenger) < 0.08:
                    challenger_n += 1
                else:
                    challenger, challenger_n = top, 1
                if challenger_n >= switch_n:
                    cur_x, challenger, challenger_n = challenger, None, 0
                else:
                    # keep following the current face if it is still visible
                    near = [cx for _, cx in scores if abs(cx - cur_x) < 0.12]
                    if near:
                        cur_x = near[0]
            best_x = cur_x
        prev_gray = gray
        times.append(max(0.0, t - start))
        xs.append(best_x)
    cap.release()
    return times, xs, found


def _smooth_path(times, xs, n_frames, fps, cuts_rel, cfg) -> np.ndarray:
    rc = cfg["reframe"]
    # forward/back fill
    filled = []
    last = None
    for x in xs:
        last = x if x is not None else last
        filled.append(last)
    first = next((x for x in filled if x is not None), 0.5)
    filled = [first if x is None else x for x in filled]
    ft = np.arange(n_frames) / fps
    raw = np.interp(ft, np.array(times), np.array(filled)) if len(times) > 1 else np.full(n_frames, filled[0] if filled else 0.5)
    alpha = float(np.clip(rc.get("smoothing", 0.85), 0.0, 0.98))
    dead = float(rc.get("deadzone", 0.06))
    max_step = float(rc.get("max_speed", 0.9)) * 0.32 / fps  # crop width ~= 0.32 of a 16:9 frame
    cut_frames = {int(round(c * fps)) for c in cuts_rel}
    out = np.zeros(n_frames)
    cam = target = raw[0]
    seg_starts = [0]
    for k in range(n_frames):
        if k in cut_frames and k > 0:
            cam = target = raw[min(n_frames - 1, k + 2)]  # hard cut: jump with the edit
            seg_starts.append(k)
        if abs(raw[k] - target) > dead:
            target = raw[k]
        new = alpha * cam + (1 - alpha) * target
        step = np.clip(new - cam, -max_step, max_step)
        cam = cam + step
        out[k] = cam
    # zero-phase moving average within each segment (no smoothing across hard cuts)
    seg_starts.append(n_frames)
    win = max(1, int(fps * 0.5)) | 1
    res = out.copy()
    for a, b in zip(seg_starts[:-1], seg_starts[1:]):
        seg = out[a:b]
        if len(seg) > win:
            pad = win // 2
            padded = np.pad(seg, pad, mode="edge")
            res[a:b] = np.convolve(padded, np.ones(win) / win, mode="valid")
    return res


def plan_reframe(video: Path, probe: dict, start: float, end: float, cfg: dict, scene_cuts: list[float],
                 work: Path) -> tuple[str, str]:
    """Return (filtergraph producing [vbase] from [0:v], mode_used)."""
    W, H = probe["width"], probe["height"]
    ow, oh, fps = int(cfg["export"]["width"]), int(cfg["export"]["height"]), int(cfg["export"]["fps"])
    mode = cfg["reframe"]["mode"]
    target_ar = ow / oh
    src_ar = W / H

    blur = (f"[0:v]fps={fps},split=2[bgsrc][fgsrc];"
            f"[bgsrc]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},gblur=sigma=28,eq=brightness=-0.06[bg];"
            f"[fgsrc]scale={ow}:{oh}:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[vbase]")

    if src_ar <= target_ar * 1.05:
        # already vertical (or close): fill the frame, centre-crop any excess
        return (f"[0:v]fps={fps},scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},setsar=1[vbase]",
                "vertical-source")

    cw, ch = _even(H * target_ar), _even(H)
    center = f"[0:v]fps={fps},crop={cw}:{ch}:{(W - cw) // 2}:0,scale={ow}:{oh}:flags=lanczos,setsar=1[vbase]"
    if mode == "center":
        return center, "center"
    if mode == "blur":
        return blur, "blur"

    times, xs, found = _track_faces(video, start, end, cfg)
    ratio = found / max(1, len(times))
    if ratio < 0.25:
        fb = cfg["reframe"].get("no_face_fallback", "blur")
        info(f"faces found in {ratio:.0%} of samples -> falling back to {fb}")
        return (blur, "blur(no-face)") if fb == "blur" else (center, "center(no-face)")
    n_frames = int(np.ceil((end - start) * fps)) + 1
    cuts_rel = [c - start for c in scene_cuts if start < c < end]
    path = _smooth_path(times, xs, n_frames, fps, cuts_rel, cfg)
    xs_px = np.clip(path * W - cw / 2, 0, W - cw)
    lines, last = [], None
    for k, x in enumerate(xs_px):
        xi = _even(x)
        if xi != last:
            lines.append(f"{k / fps:.4f} crop@track x {xi};")
            last = xi
    (work / "crop.cmd").write_text("\n".join(lines) + "\n", encoding="utf-8")
    x0 = _even(xs_px[0])
    info(f"speaker tracking: faces in {ratio:.0%} of samples, {len(lines)} camera keyframes")
    graph = (f"[0:v]fps={fps},sendcmd=f=crop.cmd,crop@track={cw}:{ch}:{x0}:0,"
             f"scale={ow}:{oh}:flags=lanczos,setsar=1[vbase]")
    return graph, "track"
