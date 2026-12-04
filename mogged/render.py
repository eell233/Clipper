"""Render all 1800 frames in parallel to lossless chunks: python render.py [workers]"""
import sys, os, subprocess, multiprocessing as mp, cairo
from toon import W, H
FPS, N = 30, 1800
BUILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build')

def work(args):
    idx, f0, f1 = args
    import scenes, style, numpy as np
    out = os.path.join(BUILD, f'chunk_{idx:02d}.mkv')
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'ffv1', '-pix_fmt', 'bgr0', out], stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    for f in range(f0, f1):
        ctx = cairo.Context(surf)
        ctx.set_source_rgb(0, 0, 0); ctx.paint()
        def post():
            surf.flush(); style.apply(np.ndarray((H, W, 4), np.uint8, surf.get_data()), f); surf.mark_dirty()
        scenes.render_frame(ctx, f / FPS, post if scenes.STYLE == 'storybook' else None)
        surf.flush()
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close(); p.wait()
    return out

if __name__ == '__main__':
    os.makedirs(BUILD, exist_ok=True)
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else os.cpu_count()
    nchunks = nw * 3
    bounds = [round(N * i / nchunks) for i in range(nchunks + 1)]
    jobs = [(i, bounds[i], bounds[i + 1]) for i in range(nchunks)]
    with mp.Pool(nw) as pool:
        outs = pool.map(work, jobs, chunksize=1)
    with open(os.path.join(BUILD, 'chunks.txt'), 'w') as fh:
        for o in outs: fh.write(f"file '{o}'\n")
    print('rendered', len(outs), 'chunks')
