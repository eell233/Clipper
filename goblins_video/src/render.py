"""Render frames with Blender (bpy, Eevee).

python3 render.py --mode main --start 0 --end 1721 --step 1 --scale 0.75 --samples 4 --out ../build/frames
python3 render.py --frames 0,60,120 ...   (explicit frame list, e.g. contact sheets / tests)
"""
import argparse, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ap = argparse.ArgumentParser()
ap.add_argument('--mode', default='main', choices=['main', 'feed'])
ap.add_argument('--start', type=int, default=0)
ap.add_argument('--end', type=int, default=None)
ap.add_argument('--step', type=int, default=1)
ap.add_argument('--frames', default=None)
ap.add_argument('--scale', type=float, default=0.75)
ap.add_argument('--samples', type=int, default=4)
ap.add_argument('--out', default=os.path.join(HERE, '..', 'build', 'frames'))
ap.add_argument('--skip-existing', action='store_true')
args = ap.parse_args()

import bpy
import timeline as TL
import shots

scn = bpy.context.scene
scn.render.engine = 'BLENDER_EEVEE'
scn.eevee.taa_render_samples = args.samples
scn.eevee.use_shadows = True
scn.eevee.shadow_ray_count = 1
scn.eevee.shadow_step_count = 6
try:
    scn.eevee.use_raytracing = False
    scn.eevee.use_fast_gi = False
except Exception:
    pass
scn.view_settings.view_transform = 'Standard'
scn.view_settings.look = 'None'
scn.view_settings.exposure = 0.0
scn.render.film_transparent = False
scn.render.image_settings.file_format = 'PNG'
scn.render.image_settings.color_mode = 'RGB'
scn.render.image_settings.compression = 15
if args.mode == 'main':
    scn.render.resolution_x, scn.render.resolution_y = 1080, 1920
else:
    scn.render.resolution_x, scn.render.resolution_y = 864, 600
scn.render.resolution_percentage = int(round(args.scale * 100))

t0 = time.time()
shots.build()
scn.eevee.shadow_resolution_scale = 0.5
shots.W['sun'].data.shadow_maximum_resolution = 0.03
print(f'built scene in {time.time() - t0:.1f}s, objects={len(bpy.data.objects)}', flush=True)

if args.frames:
    frames = [int(x) for x in args.frames.split(',') if x.strip()]
elif args.mode == 'feed':
    a = TL.SHOT_BY_NAME['tv_wide']['f0']
    b = TL.SHOT_BY_NAME['tv_close']['f1']
    frames = list(range(a, b, args.step))
else:
    end = TL.NFRAMES if args.end is None else min(args.end, TL.NFRAMES)
    frames = list(range(args.start, end, args.step))

os.makedirs(args.out, exist_ok=True)
for i, f in enumerate(frames):
    path = os.path.join(args.out, f'{f:05d}.png')
    if args.skip_existing and os.path.exists(path):
        continue
    t1 = time.time()
    s = shots.setup_frame(f, args.mode)
    scn.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f'frame {f} [{s["name"]}] {time.time() - t1:.2f}s', flush=True)
print('done', time.time() - t0)
