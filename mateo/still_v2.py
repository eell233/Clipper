"""Character still: updated Mateo in the original blocky style."""
import cairo, math, random
import render as R

W, H = 1080, 1920
s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s)
# blocky night-sky backdrop with sunburst
R.vgrad(c, 0, 0, W, H, R.rgb('2A1B6E'), R.rgb('5B2FB8'))
for i in range(24):
    a0 = i / 24 * 2 * math.pi; a1 = a0 + math.pi / 24
    c.move_to(540, 1000); c.line_to(540 + 2600 * math.cos(a0), 1000 + 2600 * math.sin(a0))
    c.line_to(540 + 2600 * math.cos(a1), 1000 + 2600 * math.sin(a1)); c.close_path()
    c.set_source_rgba(1, 1, 1, 0.05); c.fill()
R.starfield(c, 1.3, 0, 0, W, 1500, density=0.6)
R.vdisc(c, 880, 330, 110, 20, R.jup_col)
R.vdisc(c, 170, 520, 60, 14, lambda a, b: R.rgb('D9DCE6') if (int(a * 4 + 3) + int(b * 4)) % 3 else R.rgb('A7ADBE'))
# blocky ground
c.translate(0, -230)
R.box(c, -10, 1700, W + 20, 260, R.rgb('3FAE6A'), lw=5, sh=0.0)
for k in range(12):
    R.box(c, k * 100 - 10, 1700, 100, 34, R.rgb('5CCB84') if k % 2 else R.rgb('4FBD77'), oc=None)
R.box(c, -10, 1760, W + 20, 600, R.rgb('8A5A35'), lw=5)
for k in range(14):
    R.box(c, k * 90 + (k % 3) * 10, 1800 + (k % 2) * 60, 40, 24, R.rgb('6E4527'), oc=None)
# grown-up astronaut Mateo (behind, right)
R.person(c, 815, 1720, 1.3, age=1.0, outfit='suit', helmet=True, look=R.MATEO_V2,
         pose=dict(la=0.3, ra=-0.3), face=dict(mouth='grin', look=(-0.6, 0)), t=0.3)
# kid Mateo (front, centre-left) holding a toy rocket up
R.person(c, 375, 1760, 2.15, age=0.0, outfit='kid', look=R.MATEO_V2,
         pose=dict(la=0.3, ra=-2.55, ht=0.04),
         face=dict(look=(0.6, -0.8), mouth='grin'), t=0.0,
         hold=('R', lambda cc, hx, hy: R.toy_rocket(cc, hx, hy + 10, 1.4, math.pi)))
# title in the video's caption style
c.select_font_face(R.FONT); c.set_font_size(170)
txt = 'MATEO'; ext = c.text_extents(txt)
c.translate(0, 230); c.move_to(540 - ext.x_advance / 2, 290); c.text_path(txt)
c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(30); c.set_source_rgb(0, 0, 0); c.stroke_preserve()
c.set_source_rgb(*R.rgb('FFE14D')); c.fill()
c.set_font_size(50)
for txt, y in (('KID', 0), ('ASTRONAUT', 0)):
    pass
c.translate(0, -230)
for txt, x, y in (('LITTLE MATEO', 330, 1880), ('ASTRONAUT MATEO', 800, 1880)):
    e = c.text_extents(txt); c.move_to(x - e.x_advance / 2, y); c.text_path(txt)
    c.set_line_width(14); c.set_source_rgb(0, 0, 0); c.stroke_preserve(); c.set_source_rgb(1, 1, 1); c.fill()
s.write_to_png('mateo_blocky_v2.png')
print('saved')
