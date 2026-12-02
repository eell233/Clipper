"""Low-level Blender helpers: flat-shaded shared primitive meshes, materials, objects, easing."""
import bpy, bmesh, math, random
from mathutils import Vector, Euler, Quaternion, Matrix

SCN = bpy.context.scene
COL = SCN.collection


def srgb(h):
    """'#rrggbb' -> linear rgb tuple."""
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


# ----------------------------------------------------------------------------- materials
_MATS = {}


def mat(hexcol, rough=0.85, spec=0.15, metal=0.0, emit=0.0, name=None):
    key = name or f"{hexcol}_{rough}_{spec}_{metal}_{emit}"
    if key in _MATS:
        return _MATS[key]
    rgb = srgb(hexcol)
    m = bpy.data.materials.new(key)
    m.diffuse_color = (*rgb, 1)
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    b.inputs['Metallic'].default_value = metal
    if emit > 0:
        b.inputs['Emission Color'].default_value = (*rgb, 1)
        b.inputs['Emission Strength'].default_value = emit
    _MATS[key] = m
    return m


def mat_emit(hexcol, strength=1.0, name=None, rgb=None):
    """Pure emission (unlit) material - exact colours (used for the TV key screen, lanterns, sparkles)."""
    key = name or f"E{hexcol}_{strength}"
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(key)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    c = rgb if rgb else srgb(hexcol)
    em.inputs['Color'].default_value = (*c, 1)
    em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (*c, 1)
    _MATS[key] = m
    return m


# ----------------------------------------------------------------------------- shared meshes
MESH = {}


def _finish(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    me.materials.append(None)
    MESH[name] = me
    return me


def _build_meshes():
    # unit cube (-0.5..0.5)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); _finish(bm, 'cube')
    # chamfered cube (chunky heads/bodies)
    for nm, off in (('cubeb', 0.12), ('cubeb2', 0.22)):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=off, segments=1, affect='EDGES')
        _finish(bm, nm)
    # cylinders / cones (radius .5, depth 1, centred)
    for n in (4, 5, 6, 8, 10, 12):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=n, radius1=0.5, radius2=0.5, depth=1.0)
        _finish(bm, f'cyl{n}')
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=n, radius1=0.5, radius2=0.0, depth=1.0)
        _finish(bm, f'cone{n}')
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=n, radius1=0.5, radius2=0.3, depth=1.0)
        _finish(bm, f'frus{n}')
    # rotated hexagon (pointy top) for pupils
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=0.5, radius2=0.5, depth=1.0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(30), 3, 'Z'))
    _finish(bm, 'hexp')
    for s in (1, 2):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=s, radius=0.5); _finish(bm, f'ico{s}')
    # half icosphere (dome, flat at z=0)
    for nm, s in (('dome1', 1), ('dome2', 2)):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=s, radius=0.5)
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(0, 0, 0),
                               plane_no=(0, 0, 1), clear_inner=True)
        edges = [e for e in bm.edges if e.is_boundary]
        bmesh.ops.edgeloop_fill(bm, edges=edges)
        _finish(bm, nm)
    # half hill for the giant: dome2 cut by x=0 (keep x>0)
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.5)
    g = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True)
    g = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0, 0, 0), plane_no=(-1, 0, 0), clear_outer=True)
    _finish(bm, 'halfhill')
    # triangular prism roof: ridge along x, base 1x1 at z=0, apex z=1
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in [(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0), (-.5, 0, 1), (.5, 0, 1)]]
    for f in [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]:
        bm.faces.new([v[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _finish(bm, 'prism')
    # 4-sided pyramid, base at z=0
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=4, radius1=0.7071, radius2=0.0, depth=1.0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(45), 3, 'Z'))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.5))
    _finish(bm, 'pyr4')
    # 5-point star, flat in XZ plane facing -Y, radius .5
    for nm, pts, inner in (('star5', 5, 0.42), ('star4', 4, 0.22)):
        bm = bmesh.new()
        ring_f, ring_b = [], []
        for i in range(pts * 2):
            a = math.pi / 2 + i * math.pi / pts
            r = 0.5 if i % 2 == 0 else 0.5 * inner
            ring_f.append(bm.verts.new((r * math.cos(a), -0.06, r * math.sin(a))))
            ring_b.append(bm.verts.new((r * math.cos(a), 0.06, r * math.sin(a))))
        cf = bm.verts.new((0, -0.12, 0)); cb = bm.verts.new((0, 0.12, 0))
        n = len(ring_f)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((cf, ring_f[j], ring_f[i]))
            bm.faces.new((cb, ring_b[i], ring_b[j]))
            bm.faces.new((ring_f[i], ring_f[j], ring_b[j], ring_b[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _finish(bm, nm)
    # torus (glasses rims), ring in XZ plane
    bm = bmesh.new()
    R, r, nu, nv = 0.5, 0.09, 10, 4
    grid = []
    for i in range(nu):
        a = 2 * math.pi * i / nu
        row = []
        for j in range(nv):
            b = 2 * math.pi * j / nv
            rr = R + r * math.cos(b)
            row.append(bm.verts.new((rr * math.cos(a), r * math.sin(b), rr * math.sin(a))))
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((grid[i][j], grid[(i + 1) % nu][j], grid[(i + 1) % nu][(j + 1) % nv], grid[i][(j + 1) % nv]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _finish(bm, 'torus')


def ground_mesh(name, size, segs, height_fn, seed=1):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=segs, y_segments=segs, size=size / 2)
    rnd = random.Random(seed)
    step = size / segs
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        v.co.x += rnd.uniform(-0.3, 0.3) * step
        v.co.y += rnd.uniform(-0.3, 0.3) * step
        v.co.z = height_fn(v.co.x, v.co.y)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return _finish(bm, name)


# ----------------------------------------------------------------------------- objects
def obj(meshkey, size=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0), m=None, parent=None, name=None):
    me = MESH[meshkey] if isinstance(meshkey, str) else meshkey
    o = bpy.data.objects.new(name or meshkey, me)
    COL.objects.link(o)
    if m is not None:
        o.material_slots[0].link = 'OBJECT'
        o.material_slots[0].material = m
    if isinstance(size, (int, float)):
        size = (size, size, size)
    o.scale = size
    o.location = loc
    o.rotation_euler = rot
    if parent is not None:
        o.parent = parent
    return o


def empty(name='e', loc=(0, 0, 0), rot=(0, 0, 0), parent=None, scale=1.0):
    o = bpy.data.objects.new(name, None)
    COL.objects.link(o)
    o.empty_display_size = 0.2
    o.location = loc
    o.rotation_euler = rot
    o.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    if parent is not None:
        o.parent = parent
    return o


def set_mat(o, m):
    o.material_slots[0].link = 'OBJECT'
    o.material_slots[0].material = m


# ----------------------------------------------------------------------------- math / easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_out(t, p=3):
    t = clamp(t)
    return 1 - (1 - t) ** p


def ease_in(t, p=3):
    t = clamp(t)
    return t ** p


def ease_out_back(t, s=1.9):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def ease_out_elastic(t):
    t = clamp(t)
    if t in (0, 1):
        return t
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi / 3)) + 1


def bounce_out(t):
    t = clamp(t)
    n1, d1 = 7.5625, 2.75
    if t < 1 / d1:
        return n1 * t * t
    if t < 2 / d1:
        t -= 1.5 / d1; return n1 * t * t + 0.75
    if t < 2.5 / d1:
        t -= 2.25 / d1; return n1 * t * t + 0.9375
    t -= 2.625 / d1
    return n1 * t * t + 0.984375


def seg(t, a, b):
    """Normalised progress of t through [a,b]."""
    return clamp((t - a) / (b - a)) if b > a else float(t >= a)


def wobble(t, freq=1.0, seed=0):
    """Smooth pseudo-noise in [-1,1]."""
    r = random.Random(seed)
    ph = [r.uniform(0, 6.28) for _ in range(3)]
    return (math.sin(t * freq * 6.1 + ph[0]) * 0.5 + math.sin(t * freq * 11.3 + ph[1]) * 0.3 +
            math.sin(t * freq * 23.7 + ph[2]) * 0.2)


def hop(t, period, height):
    """Bouncy parabolic hop."""
    p = (t / period) % 1.0
    return 4 * height * p * (1 - p)


_build_meshes()


def merge_objects(objs, name='static'):
    """Bake many static mesh objects (with object-level materials) into ONE mesh object."""
    import numpy as np
    bpy.context.view_layer.update()
    mats, mindex = [], {}
    V, P_tot, P_loop, P_mat = [], [], [], []
    voff = 0
    for o in objs:
        me = o.data
        nv, npoly, nl = len(me.vertices), len(me.polygons), len(me.loops)
        co = np.empty(nv * 3, np.float32); me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        M = np.array(o.matrix_world, np.float32)
        co = co @ M[:3, :3].T + M[:3, 3]
        lv = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', lv)
        lt = np.empty(npoly, np.int32); me.polygons.foreach_get('loop_total', lt)
        m = o.material_slots[0].material if len(o.material_slots) else None
        if m not in mindex:
            mindex[m] = len(mats); mats.append(m)
        V.append(co); P_loop.append(lv + voff); P_tot.append(lt)
        P_mat.append(np.full(npoly, mindex[m], np.int32))
        voff += nv
    V = np.concatenate(V); LV = np.concatenate(P_loop); LT = np.concatenate(P_tot); PM = np.concatenate(P_mat)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
    me.loops.add(len(LV)); me.loops.foreach_set('vertex_index', LV)
    me.polygons.add(len(LT))
    ls = np.concatenate([[0], np.cumsum(LT)[:-1]]).astype(np.int32)
    me.polygons.foreach_set('loop_start', ls)
    me.polygons.foreach_set('material_index', PM)
    me.update(calc_edges=True)
    for p in me.polygons:
        p.use_smooth = False
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    COL.objects.link(ob)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    # remove now-empty static empties
    return ob
