"""Render all 1800 frames in 4 parallel workers -> H.264 segments -> concat + AAC mux."""
import os, subprocess, sys
from multiprocessing import Process

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, 'build')
NF = 1800
CRF = '14'


def worker(k, a, b):
    import render
    out = os.path.join(BUILD, f'seg{k}.mp4')
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', '1080x1920',
                          '-r', '30', '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
                          '-c:v', 'libx264', '-preset', 'slow', '-crf', CRF, '-profile:v', 'high',
                          '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                          '-x264-params', 'keyint=60:min-keyint=60', out], stdin=subprocess.PIPE)
    for i in range(a, b):
        p.stdin.write(render.frame_bytes(i))
        if (i - a) % 60 == 0:
            print(f'worker {k}: frame {i}', flush=True)
    p.stdin.close()
    p.wait()


def main():
    os.makedirs(BUILD, exist_ok=True)
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    # split so each chunk starts on a 60-frame boundary
    bounds = [round(NF * k / n / 60) * 60 for k in range(n + 1)]
    ps = [Process(target=worker, args=(k, bounds[k], bounds[k + 1])) for k in range(n)]
    for p in ps:
        p.start()
    for p in ps:
        p.join()
    lst = os.path.join(BUILD, 'list.txt')
    with open(lst, 'w') as f:
        for k in range(n):
            f.write(f"file 'seg{k}.mp4'\n")
    out = os.path.join(HERE, 'button_loop.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-i', os.path.join(HERE, 'audio', 'mix_master.wav'),
                    '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000',
                    '-ac', '2', '-t', '60', '-movflags', '+faststart', out], check=True)
    print('wrote', out)


if __name__ == '__main__':
    main()
