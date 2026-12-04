"""Render selected times to PNG (and a contact sheet): python testframes.py out_dir t1 t2 ..."""
import sys, cairo, os
from toon import W, H
import scenes

def render(t):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(0, 0, 0); ctx.paint()
    import numpy as np, style
    def post():
        surf.flush(); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data()); style.apply(buf, int(round(t * 30))); surf.mark_dirty()
    scenes.render_frame(ctx, t, post if scenes.STYLE == 'storybook' else None)
    return surf

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    ts = [float(x) for x in sys.argv[2:]]
    cols = 6; tw, th = W // 4, H // 4
    rows = (len(ts) + cols - 1) // cols
    sheet = cairo.ImageSurface(cairo.FORMAT_RGB24, cols * tw, rows * (th + 30))
    sc = cairo.Context(sheet); sc.set_source_rgb(.1, .1, .1); sc.paint()
    for i, t in enumerate(ts):
        s = render(t)
        s.write_to_png(f'{out}/f_{t:06.2f}.png')
        sc.save(); sc.translate((i % cols) * tw, (i // cols) * (th + 30)); sc.scale(.25, .25)
        sc.set_source_surface(s, 0, 0); sc.paint(); sc.restore()
        sc.set_source_rgb(1, 1, 1); sc.set_font_size(22); sc.move_to((i % cols) * tw + 8, (i // cols) * (th + 30) + th + 22)
        sc.show_text(f't={t:.2f}'); 
    sheet.write_to_png(f'{out}/sheet.png')
