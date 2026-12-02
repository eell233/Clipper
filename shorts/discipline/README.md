# Discipline vs. Diligence vs. Motivation (58s vertical short)

Final files: `final/` (MP4 1080x1920 30fps H.264/AAC, SRT, thumbnail).

Pipeline (re-run in order; editing `script.py` re-times everything):
1. `python3 tts.py`: narration (ElevenLabs → OpenAI onyx → edge-tts → Kokoro offline fallback), word timestamps via faster-whisper → `build/narration.wav`, `build/timeline.json`
2. `python3 audio.py`: numpy-synthesized SFX + looping pad, ducking, -14 LUFS → `build/mix.wav`
3. `python3 render.py [--preview]`: pycairo frames + additive bloom → `build/video.mp4`
4. `python3 finalize.py`: mux, SRT, thumbnail → `output/`
5. `python3 sheet.py <video> 2`: contact sheet for QA

Deps: `pip install pycairo numpy pillow scipy soundfile pyloudnorm kokoro-onnx faster-whisper edge-tts`, ffmpeg, Inter font.
Kokoro model files: `onnx-community/Kokoro-82M-v1.0-ONNX` on Hugging Face (set `KOKORO_DIR`).
