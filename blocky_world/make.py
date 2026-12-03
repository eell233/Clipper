"""Render all frames in parallel, encode H.264 + AAC, write blocky_world_short.mp4."""
import os
import subprocess
import sys
import time
import multiprocessing as mp

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render
from timeline import NF, FPS
import audio

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'blocky_world_short.mp4')
TMP = os.environ.get('BW_TMP', '/tmp/claude-0/-home-user-Clipper/5ca6960c-c367-5861-a07c-e7861df09048/scratchpad')


def main():
    os.makedirs(TMP, exist_ok=True)
    render.setup()                       # build the story once, inherited by forked workers
    wav = os.path.join(TMP, 'mix.wav')
    print('audio...', flush=True)
    audio.build_audio(render.STORY.sounds, wav)
    vid = os.path.join(TMP, 'video.mp4')
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x1920',
           '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16',
           '-tune', 'animation', '-pix_fmt', 'yuv420p', '-threads', '2', vid]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    with mp.get_context('fork').Pool(4) as pool:
        for i, b in enumerate(pool.imap(render.render_bytes, range(NF), chunksize=6)):
            ff.stdin.write(b)
            if i % 150 == 0:
                print(f'frame {i}/{NF}  {time.time() - t0:.0f}s', flush=True)
    ff.stdin.close()
    ff.wait()
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', vid, '-i', wav, '-c:v', 'copy',
                    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest', '-movflags', '+faststart',
                    OUT], check=True)
    print('wrote', OUT, f'{time.time() - t0:.0f}s')


if __name__ == '__main__':
    main()
