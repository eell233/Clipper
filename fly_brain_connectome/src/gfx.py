"""Small headless OpenGL engine (moderngl + EGL) for the fly-brain short.

Pipeline per frame:
  HDR float scene buffer (4x MSAA)  ->  resolve  ->  multi-level gaussian bloom  ->  ACES tonemap,
  vignette, dither  ->  8-bit RGB readback.
Passes: background, lit meshes (Blinn-Phong + fresnel rim, procedural compound-eye facets, translucency),
glowing line ribbons (geometry-shader expanded, depth-of-field widened), depth-of-field point sprites
(synapses, sparkles, bokeh), procedural EM slices (instanced).
"""
import numpy as np
import moderngl

W, H = 1080, 1920


def perspective(fovy_deg, aspect, near, far):
    f = 1.0 / np.tan(np.radians(fovy_deg) / 2)
    m = np.zeros((4, 4), np.float32)
    m[0, 0] = f / aspect; m[1, 1] = f
    m[2, 2] = (far + near) / (near - far); m[2, 3] = 2 * far * near / (near - far)
    m[3, 2] = -1
    return m


def look_at(eye, target, up=(0, 1, 0)):
    eye = np.asarray(eye, np.float32); target = np.asarray(target, np.float32)
    f = target - eye; f /= np.linalg.norm(f)
    s = np.cross(f, up); s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4, dtype=np.float32)
    m[0, :3] = s; m[1, :3] = u; m[2, :3] = -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]], np.float32)


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], np.float32)


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], np.float32)


def translate(x, y, z):
    m = np.eye(4, dtype=np.float32); m[:3, 3] = (x, y, z); return m


def scale(s):
    m = np.eye(4, dtype=np.float32)
    if np.isscalar(s): s = (s, s, s)
    m[0, 0], m[1, 1], m[2, 2] = s
    return m


def M(m):  # numpy row-major -> GL column-major bytes
    return np.ascontiguousarray(m.T, dtype=np.float32).tobytes()


COMMON = """
uniform mat4 u_vp; uniform mat4 u_view; uniform mat4 u_model;
uniform float u_focus; uniform float u_aperture; uniform float u_pxscale;
"""

MESH_VS = """
#version 330
""" + COMMON + """
in vec3 in_pos; in vec3 in_nrm; in vec2 in_uv;
out vec3 v_wpos; out vec3 v_nrm; out vec2 v_uv; out vec3 v_opos;
void main(){
  vec4 w = u_model*vec4(in_pos,1.0);
  v_wpos = w.xyz; v_nrm = mat3(u_model)*in_nrm; v_uv = in_uv; v_opos = in_pos;
  gl_Position = u_vp*w;
}"""

MESH_FS = """
#version 330
in vec3 v_wpos; in vec3 v_nrm; in vec2 v_uv; in vec3 v_opos;
uniform vec3 u_cam; uniform vec3 u_base; uniform vec3 u_emit; uniform vec3 u_rim;
uniform float u_alpha; uniform int u_mode; uniform float u_spec; uniform float u_rough;
uniform vec3 u_key; uniform vec3 u_keycol; uniform vec3 u_fill; uniform vec3 u_fillcol;
uniform float u_time; uniform float u_xray;
out vec4 f;
float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7)))*43758.5453); }
vec2 hexc(vec2 p){
  vec2 r = vec2(1.0,1.7320508); vec2 h = r*0.5;
  vec2 a = mod(p, r)-h; vec2 b = mod(p-h, r)-h;
  return dot(a,a)<dot(b,b) ? a : b;
}
void main(){
  vec3 n = normalize(v_nrm); vec3 v = normalize(u_cam - v_wpos);
  if(dot(n,v) < 0.0) n = -n;
  vec3 base = u_base; float spec = u_spec; vec3 emit = u_emit;
  if(u_mode==1){                     // compound eye: hex ommatidia facets
    vec2 g = hexc(v_uv*vec2(46.0,26.0));
    float d = length(g);
    vec3 t = normalize(cross(n, vec3(0.0,1.0,0.0)) + 1e-4); vec3 b = cross(n,t);
    n = normalize(n + (t*g.x + b*g.y)*1.6);
    base *= 0.75 + 0.5*smoothstep(0.5,0.2,d);
    emit += u_rim*0.08*smoothstep(0.42,0.5,d);
  } else if(u_mode==2){              // abdomen bands
    float band = smoothstep(0.35,0.5, fract(v_uv.y*5.0));
    base *= mix(1.0, 0.35, band);
  } else if(u_mode==3){              // wing membrane with veins
    float vein = 0.0;
    for(int i=0;i<5;i++){ float yy = -0.6 + 0.3*float(i) + 0.15*v_uv.x*v_uv.x;
      vein = max(vein, smoothstep(0.03,0.0,abs(v_uv.y - yy))); }
    vein = max(vein, smoothstep(0.03,0.0,abs(v_uv.x-0.55-0.1*v_uv.y)));
    float fr = pow(1.0-abs(dot(n,v)),2.0);
    vec3 irid = 0.5+0.5*cos(6.2831*(vec3(0.0,0.33,0.67)+v_uv.x*0.8+fr));
    f = vec4((irid*0.10 + vec3(0.4,0.8,1.0)*vein*0.6)*u_alpha + u_rim*fr*0.4*u_alpha, 1.0);
    return;
  } else if(u_mode==4){              // poppy seed: reticulate surface
    vec2 g = hexc(v_uv*vec2(22.0,12.0));
    float ridge = smoothstep(0.38,0.5,length(g));
    base = mix(base, base*1.7, ridge);
    n = normalize(n + vec3(g,0.0)*0.6);
  } else if(u_mode==6){              // blocky eye: square facet grid
    vec2 g = fract(v_uv*6.0);
    float ln = step(0.86, max(g.x,g.y));
    base *= mix(1.0, 0.55, ln);
    emit += u_rim*0.1*(1.0-ln);
  } else if(u_mode==7){              // baseplate tiles / brick grooves (world space)
    vec2 g = abs(fract(v_wpos.xz*0.5)-0.5);
    float gy = abs(fract(v_wpos.y*2.0)-0.5);
    float tile = step(0.47, max(g.x,g.y));
    float brick = (abs(n.y) < 0.5) ? step(0.44, gy) : 0.0;
    base *= mix(1.0, 0.72, max(tile*step(0.5,abs(n.y)), brick));
  } else if(u_mode==5){              // sugar crystal sparkle
    emit += vec3(1.0)*pow(max(0.0,sin(u_time*7.0+v_opos.x*40.0)),24.0)*2.0;
  }
  vec3 L1 = normalize(u_key), L2 = normalize(u_fill);
  float d1 = max(0.0, dot(n,L1)*0.8+0.2), d2 = max(0.0, dot(n,L2)*0.7+0.3);
  vec3 h1 = normalize(L1+v);
  float sp = pow(max(0.0,dot(n,h1)), mix(8.0,96.0,1.0-u_rough))*spec;
  float fr = pow(1.0-max(0.0,dot(n,v)), 3.0);
  vec3 col = base*(u_keycol*d1 + u_fillcol*d2*0.6 + 0.04) + u_keycol*sp + u_rim*fr*1.6 + emit;
  if(u_xray > 0.0){                  // x-ray: fade the body to a fresnel shell
    float a = mix(1.0, 0.12 + fr*0.35, u_xray);
    f = vec4(col*a, a*u_alpha);
    return;
  }
  f = vec4(col, u_alpha);
}"""

LINE_VS = """
#version 330
""" + COMMON + """
in vec3 in_pos; in vec3 in_col; in vec4 in_attr;   // attr: delay, frac, id, width
out vec3 g_col; out vec4 g_attr; out vec3 g_mpos;
void main(){ g_col = in_col; g_attr = in_attr; g_mpos = in_pos;
  gl_Position = u_vp*u_model*vec4(in_pos,1.0); }"""

LINE_GS = """
#version 330
layout(lines) in; layout(triangle_strip, max_vertices=4) out;
uniform mat4 u_view; uniform mat4 u_model;
uniform float u_focus; uniform float u_aperture; uniform float u_pxscale;
uniform vec2 u_res; uniform float u_grow; uniform float u_stagger; uniform float u_gain;
uniform float u_wscale; uniform vec4 u_pulse; uniform float u_dim; uniform float u_hl;
uniform vec2 u_idrange;
in vec3 g_col[]; in vec4 g_attr[]; in vec3 g_mpos[];
out vec3 f_col; out float f_across; out float f_int;
void main(){
  float id = g_attr[0].z;
  if(id < u_idrange.x || id > u_idrange.y) return;
  float b0 = g_attr[0].x*u_stagger + g_attr[0].y*(1.0-u_stagger);
  float b1 = g_attr[1].x*u_stagger + g_attr[1].y*(1.0-u_stagger);
  if(b0 > u_grow) return;
  vec4 p0 = gl_in[0].gl_Position, p1 = gl_in[1].gl_Position;
  float tip = 0.0;
  if(b1 > u_grow){ float t = (u_grow-b0)/max(1e-5,b1-b0); p1 = mix(p0,p1,t); tip = 1.0; }
  else tip = exp(-(u_grow-b1)*60.0);
  if(p0.w < 0.05 || p1.w < 0.05) return;
  vec3 v0 = (u_view*u_model*vec4(g_mpos[0],1.0)).xyz;
  float z = max(0.05, -v0.z);
  float coc = u_aperture*abs(z-u_focus)/z*u_pxscale*0.02;
  float wpx = min(g_attr[0].w*u_wscale*u_pxscale/z*0.0035 + 0.9, 22.0);
  coc = min(coc, 70.0);
  float wt = wpx + coc;
  float inten = u_gain * min(1.0, wpx/wt) * (1.0 + tip*3.0);
  // pulse highlight
  float d = length(g_mpos[0]-u_pulse.xyz);
  inten *= 1.0 + u_pulse.w*6.0*exp(-d*d/0.08);
  // highlighting groups (CT1 etc.)
  inten *= (id >= 9000.0) ? u_hl : u_dim;
  if(inten < 0.002) return;
  vec2 s0 = p0.xy/p0.w, s1 = p1.xy/p1.w;
  vec2 dir = (s1-s0)*u_res; float L = length(dir);
  dir = L > 1e-4 ? dir/L : vec2(1.0,0.0);
  vec2 nrm = vec2(-dir.y, dir.x)*wt/u_res;
  vec3 c = g_col[0]*(1.0+tip*1.5);
  f_col = c; f_int = inten;
  f_across=-1.0; gl_Position = vec4((s0-nrm)*p0.w, p0.z, p0.w); EmitVertex();
  f_across= 1.0; gl_Position = vec4((s0+nrm)*p0.w, p0.z, p0.w); EmitVertex();
  f_across=-1.0; gl_Position = vec4((s1-nrm)*p1.w, p1.z, p1.w); EmitVertex();
  f_across= 1.0; gl_Position = vec4((s1+nrm)*p1.w, p1.z, p1.w); EmitVertex();
  EndPrimitive();
}"""

LINE_FS = """
#version 330
in vec3 f_col; in float f_across; in float f_int;
out vec4 f;
void main(){ float a = exp(-f_across*f_across*2.5); f = vec4(f_col*a*f_int, 1.0); }"""

POINT_VS = """
#version 330
""" + COMMON + """
in vec3 in_pos; in vec3 in_col; in vec4 in_attr;   // attr: size, phase, kind, delay
uniform float u_time; uniform float u_gain; uniform vec4 u_waves[4]; uniform float u_wavespeed;
uniform float u_grow; uniform vec4 u_pulse; uniform float u_dim; uniform float u_hl; uniform vec2 u_idrange;
uniform float u_twinkle;
out vec3 v_col; out float v_int;
void main(){
  vec4 vp = u_view*u_model*vec4(in_pos,1.0);
  gl_Position = u_vp*u_model*vec4(in_pos,1.0);
  float z = max(0.05, -vp.z);
  float coc = u_aperture*abs(z-u_focus)/z*u_pxscale*0.02;
  float sz = in_attr.x*u_pxscale/z*0.004 + 1.5;
  float tot = min(sz + coc, 160.0);
  gl_PointSize = tot;
  float inten = u_gain*pow(sz/tot, 1.6);
  float kind = in_attr.z;
  float tw = 0.65+0.35*sin(u_time*(2.0+in_attr.y*3.0)+in_attr.y*40.0);
  inten *= mix(1.0, tw, u_twinkle);
  if(kind > 0.5){                       // synapse: waves + growth gating
    float w = 0.0;
    for(int i=0;i<4;i++){
      float r = (u_time-u_waves[i].w)*u_wavespeed;
      if(u_waves[i].w > -50.0 && r > 0.0){
        float d = length(in_pos-u_waves[i].xyz)-r; w += exp(-d*d*18.0)*exp(-r*0.25);
      }
    }
    inten *= 0.35 + 4.0*w;
    if(in_attr.w > u_grow) inten = 0.0;
    float dp = length(in_pos-u_pulse.xyz);
    inten *= 1.0 + u_pulse.w*8.0*exp(-dp*dp/0.06);
  }
  if(kind > 1.5) inten *= u_hl; else if(kind > 0.5) inten *= u_dim;
  v_col = in_col; v_int = inten;
  if(inten < 0.001) gl_PointSize = 0.0;
}"""

POINT_FS = """
#version 330
in vec3 v_col; in float v_int;
out vec4 f;
void main(){ vec2 d = gl_PointCoord*2.0-1.0; float r2 = dot(d,d); if(r2>1.0) discard;
  float a = exp(-r2*3.0) + 0.25*smoothstep(1.0,0.7,r2)*0.0;
  f = vec4(v_col*a*v_int, 1.0); }"""

SLICE_VS = """
#version 330
""" + COMMON + """
in vec2 in_q;                // quad corner in [-1,1]^2
in float in_i;              // slice index
uniform float u_n; uniform float u_spread; uniform float u_fan; uniform float u_lift;
uniform vec2 u_half;        // half size of slice (x,y)
uniform float u_zr;         // brain half-depth
out vec2 v_xy; out float v_z; out float v_i; out vec3 v_wpos;
void main(){
  float t = in_i/(u_n-1.0);
  float z = (t*2.0-1.0)*u_zr;
  vec3 p = vec3(in_q*u_half, 0.0);
  // fan like a deck of cards: rotate about the bottom edge (x-axis through y=-half.y)
  float ang = u_fan*(t-0.5)*2.4;
  vec3 q = p; q.y += u_half.y;
  float c = cos(ang), s = sin(ang);
  q = vec3(q.x, q.y*c - q.z*s, q.y*s + q.z*c);
  q.y -= u_half.y;
  q.z += z*u_spread;
  q.x += u_fan*(t-0.5)*1.6;
  q.y += u_lift*sin(t*3.14159);
  v_xy = in_q*u_half; v_z = z; v_i = in_i;
  vec4 w = u_model*vec4(q,1.0); v_wpos = w.xyz;
  gl_Position = u_vp*w;
}"""

SLICE_FS = """
#version 330
in vec2 v_xy; in float v_z; in float v_i; in vec3 v_wpos;
uniform float u_time; uniform float u_alpha; uniform float u_scan; uniform vec3 u_tint;
out vec4 f;
vec2 h2(vec2 p){ p = vec2(dot(p,vec2(127.1,311.7)), dot(p,vec2(269.5,183.3))); return fract(sin(p)*43758.5453); }
float ell(vec2 p, vec3 c, vec3 r, float z){ float k = 1.0 - pow((z-c.z)/r.z,2.0); if(k<=0.0) return -1.0;
  vec2 q = (p-c.xy)/(r.xy*sqrt(k)); return 1.0-dot(q,q); }
void main(){
  vec2 xy0 = v_xy;
  vec2 v_xy = (floor(xy0/0.07)+0.5)*0.07;
  float m = -1.0;
  m = max(m, ell(v_xy, vec3(0.0,0.0,0.0), vec3(1.0,0.72,0.58), v_z));
  m = max(m, ell(v_xy, vec3( 1.55,0.0,0.0), vec3(0.62,0.85,0.5), v_z));
  m = max(m, ell(v_xy, vec3(-1.55,0.0,0.0), vec3(0.62,0.85,0.5), v_z));
  m = max(m, ell(v_xy, vec3(0.0,-0.62,0.08), vec3(0.5,0.32,0.38), v_z));
  if(m < 0.0) discard;
  // voronoi cell membranes (EM look)
  vec2 p = v_xy*9.0 + vec2(v_i*3.17, v_i*1.31);
  vec2 ip = floor(p), fp = fract(p); float d1 = 8.0, d2 = 8.0;
  for(int j=-1;j<=1;j++) for(int i=-1;i<=1;i++){
    vec2 g = vec2(i,j); vec2 o = h2(ip+g); vec2 r = g+o-fp; float d = dot(r,r);
    if(d<d1){ d2=d1; d1=d; } else if(d<d2) d2=d; }
  float memb = smoothstep(0.12,0.0, sqrt(d2)-sqrt(d1));
  float mito = smoothstep(0.06,0.02, d1);
  float g = 0.55 - 0.45*memb - 0.3*mito + 0.08*h2(floor(v_xy*80.0)).x;
  float edge = smoothstep(0.12,0.0,m);
  float scan = exp(-pow((v_xy.y - (fract(u_scan + v_i*0.137)*2.0-1.0)*0.9)*14.0, 2.0));
  vec3 col = vec3(0.1+0.42*g) + u_tint*(0.25*memb + 0.9*edge) + vec3(0.6,1.0,1.0)*scan*0.3;
  f = vec4(col*u_alpha, u_alpha);
}"""

VOX_VS = """
#version 330
uniform mat4 u_vp; uniform mat4 u_model;
uniform float u_grow; uniform float u_stagger; uniform float u_time; uniform float u_wavespeed;
uniform float u_dim; uniform float u_hl; uniform float u_gain; uniform float u_pop;
uniform vec4 u_waves[4]; uniform vec4 u_pulse; uniform vec2 u_idrange;
in vec3 in_v; in vec3 in_n;
in vec3 i_pos; in vec3 i_col; in vec4 i_a; in vec4 i_b;   // a: delay frac id size | b: kind phase emit spin
out vec3 v_wpos; out vec3 v_nrm; out vec3 v_col; out vec3 v_loc; out float v_emit;
void main(){
  float id = i_a.z;
  float b = i_a.x*u_stagger + i_a.y*(1.0-u_stagger);
  float s = i_a.w*clamp((u_grow-b)*u_pop, 0.0, 1.0);
  if(id < u_idrange.x || id > u_idrange.y) s = 0.0;
  float emit = i_b.z*u_gain;
  if(i_b.x > 0.5){
    float w = 0.0;
    for(int k=0;k<4;k++){
      float r = (u_time-u_waves[k].w)*u_wavespeed;
      if(u_waves[k].w > -50.0 && r > 0.0){ float d = length(i_pos-u_waves[k].xyz)-r; w += exp(-d*d*18.0)*exp(-r*0.25); }
    }
    emit *= 0.4 + 4.0*w;
    s *= 1.0 + 0.6*w;
  }
  float dp = length(i_pos-u_pulse.xyz);
  float pb = u_pulse.w*exp(-dp*dp/0.06);
  emit = emit*(1.0+6.0*pb) + pb*1.5;
  float h = (id >= 9000.0) ? u_hl : u_dim;
  float hh = clamp(h,0.0,1.0);
  vec3 col = mix(vec3(dot(i_col, vec3(0.3,0.5,0.2)))*0.75, i_col, hh*hh);
  emit *= h;
  if(h < 0.01) s = 0.0;
  vec3 p = in_v*s; vec3 n = in_n;
  if(i_b.w > 0.0){
    float a = u_time*i_b.w + i_b.y*6.283; float c = cos(a), sn = sin(a);
    p.xz = mat2(c,-sn,sn,c)*p.xz; n.xz = mat2(c,-sn,sn,c)*n.xz;
    p.xy = mat2(c,sn,-sn,c)*p.xy; n.xy = mat2(c,sn,-sn,c)*n.xy;
  }
  vec4 wp = u_model*vec4(i_pos + p, 1.0);
  v_wpos = wp.xyz; v_nrm = mat3(u_model)*n; v_col = col; v_emit = emit; v_loc = in_v;
  gl_Position = u_vp*wp;
}"""

VOX_FS = """
#version 330
in vec3 v_wpos; in vec3 v_nrm; in vec3 v_col; in vec3 v_loc; in float v_emit;
uniform vec3 u_cam;
out vec4 f;
void main(){
  vec3 n = normalize(v_nrm); vec3 v = normalize(u_cam - v_wpos);
  vec3 L1 = normalize(vec3(0.5,0.9,0.6)); vec3 L2 = normalize(vec3(-0.6,0.3,-0.4));
  float d1 = max(0.0, dot(n,L1)); float d2 = max(0.0, dot(n,L2));
  float sky = 0.5 + 0.5*n.y;
  vec3 h = normalize(L1+v);
  float sp = pow(max(0.0,dot(n,h)), 40.0)*0.35;
  vec3 a = abs(v_loc)*2.0;
  float mx = max(a.x,max(a.y,a.z)), mn = min(a.x,min(a.y,a.z));
  float mid = a.x+a.y+a.z-mx-mn;
  float edge = smoothstep(0.78,0.95,mid);
  vec3 col = v_col*(vec3(1.0,0.96,0.9)*d1*0.85 + vec3(0.55,0.68,1.0)*(0.35*sky + 0.25*d2) + 0.08);
  col *= mix(1.0, 0.62, edge);
  col += vec3(sp) + v_col*v_emit*mix(1.0,0.75,edge);
  f = vec4(col, 1.0);
}"""

QUAD_VS = """
#version 330
in vec2 in_q; out vec2 v_uv;
void main(){ v_uv = in_q*0.5+0.5; gl_Position = vec4(in_q,0.0,1.0); }"""

BG_FS = """
#version 330
in vec2 v_uv; uniform float u_time; uniform vec3 u_c1; uniform vec3 u_c2; uniform float u_sky; out vec4 f;
float h(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453); }
float n2(vec2 p){ vec2 i=floor(p), fr=fract(p); fr=fr*fr*(3.0-2.0*fr);
  return mix(mix(h(i),h(i+vec2(1,0)),fr.x), mix(h(i+vec2(0,1)),h(i+vec2(1,1)),fr.x), fr.y); }
void main(){
  if(u_sky > 0.5){
    float y = v_uv.y;
    vec3 c = mix(u_c2, u_c1, smoothstep(0.15, 1.0, y));
    c += vec3(1.0,0.95,0.8)*0.25*exp(-pow(length((v_uv-vec2(0.78,0.86))*vec2(1.0,1.77)),2.0)*6.0);
    // blocky pixel clouds drifting
    vec2 g = floor(vec2(v_uv.x*14.0 + u_time*0.15, v_uv.y*25.0));
    float cl = n2(g*0.35) * smoothstep(0.45, 0.85, y);
    float cl2 = n2((g+vec2(3.0,1.0))*0.35);
    if(cl > 0.55 && cl2 > 0.35) c = mix(c, vec3(1.0), 0.9);
    f = vec4(c, 1.0); return;
  }
  vec2 p = (v_uv-vec2(0.5,0.55))*vec2(1.0,1.77);
  float r = length(p);
  float neb = n2(p*3.0+u_time*0.05)*0.6 + n2(p*7.0-u_time*0.03)*0.4;
  vec3 c = u_c1*exp(-r*r*2.2)*(0.6+0.6*neb) + u_c2*exp(-pow(length(p-vec2(0.3,-0.4)),2.0)*3.0)*0.5*neb;
  f = vec4(c + vec3(0.004,0.004,0.012), 1.0);
}"""

BLUR_FS = """
#version 330
in vec2 v_uv; uniform sampler2D u_tex; uniform vec2 u_dir; uniform float u_thresh; out vec4 f;
void main(){
  float w[5] = float[](0.227027, 0.1945946, 0.1216216, 0.054054, 0.016216);
  vec3 c = texture(u_tex, v_uv).rgb*w[0];
  for(int i=1;i<5;i++){ c += texture(u_tex, v_uv+u_dir*float(i)).rgb*w[i];
                        c += texture(u_tex, v_uv-u_dir*float(i)).rgb*w[i]; }
  if(u_thresh > 0.0) c = max(c - u_thresh, 0.0);
  f = vec4(c,1.0);
}"""

FINAL_FS = """
#version 330
in vec2 v_uv; uniform sampler2D u_hdr; uniform sampler2D u_b0; uniform sampler2D u_b1; uniform sampler2D u_b2;
uniform sampler2D u_b3; uniform sampler2D u_b4; uniform float u_bloom; uniform float u_exposure;
uniform float u_fade; uniform float u_flash; uniform float u_seed; uniform float u_ca; uniform float u_sat;
out vec4 f;
vec3 aces(vec3 x){ return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.0,1.0); }
void main(){
  vec2 cd = (v_uv-0.5);
  vec3 c;
  c.r = texture(u_hdr, v_uv - cd*u_ca).r; c.g = texture(u_hdr, v_uv).g; c.b = texture(u_hdr, v_uv + cd*u_ca).b;
  vec3 b = texture(u_b0,v_uv).rgb*0.5 + texture(u_b1,v_uv).rgb*0.7 + texture(u_b2,v_uv).rgb*0.9
         + texture(u_b3,v_uv).rgb*1.0 + texture(u_b4,v_uv).rgb*1.1;
  c = (c + b*u_bloom)*u_exposure;
  c += vec3(u_flash);
  c = aces(c);
  c = mix(vec3(dot(c, vec3(0.2126,0.7152,0.0722))), c, u_sat);
  c = clamp(c, 0.0, 1.0);
  float vig = smoothstep(1.05, 0.25, length(cd*vec2(1.0,0.8)));
  c *= mix(0.55,1.0,vig);
  c = pow(c, vec3(1.0/2.2));
  c *= u_fade;
  float n = fract(sin(dot(v_uv*vec2(1080.0,1920.0)+u_seed, vec2(12.9898,78.233)))*43758.5453);
  c += (n-0.5)/255.0;
  f = vec4(c,1.0);
}"""


class Engine:
    def __init__(self, w=W, h=H, samples=4):
        self.w, self.h = w, h
        self.ctx = moderngl.create_standalone_context(backend="egl")
        ctx = self.ctx
        self.ms_col = ctx.renderbuffer((w, h), 4, samples=samples, dtype="f2")
        self.ms_dep = ctx.depth_renderbuffer((w, h), samples=samples)
        self.ms_fbo = ctx.framebuffer([self.ms_col], self.ms_dep)
        self.hdr = ctx.texture((w, h), 4, dtype="f2")
        self.hdr.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.hdr_fbo = ctx.framebuffer([self.hdr])
        # bloom pyramid
        self.levels = []
        lw, lh = w // 2, h // 2
        for i in range(5):
            a = ctx.texture((lw, lh), 4, dtype="f2"); b = ctx.texture((lw, lh), 4, dtype="f2")
            for t in (a, b):
                t.filter = (moderngl.LINEAR, moderngl.LINEAR); t.repeat_x = t.repeat_y = False
            self.levels.append((a, b, ctx.framebuffer([a]), ctx.framebuffer([b]), lw, lh))
            lw, lh = max(1, lw // 2), max(1, lh // 2)
        self.out = ctx.texture((w, h), 3)
        self.out_fbo = ctx.framebuffer([self.out])
        self.p_mesh = ctx.program(vertex_shader=MESH_VS, fragment_shader=MESH_FS)
        self.p_line = ctx.program(vertex_shader=LINE_VS, geometry_shader=LINE_GS, fragment_shader=LINE_FS)
        self.p_point = ctx.program(vertex_shader=POINT_VS, fragment_shader=POINT_FS)
        self.p_slice = ctx.program(vertex_shader=SLICE_VS, fragment_shader=SLICE_FS)
        self.p_bg = ctx.program(vertex_shader=QUAD_VS, fragment_shader=BG_FS)
        self.p_blur = ctx.program(vertex_shader=QUAD_VS, fragment_shader=BLUR_FS)
        self.p_final = ctx.program(vertex_shader=QUAD_VS, fragment_shader=FINAL_FS)
        self.p_vox = ctx.program(vertex_shader=VOX_VS, fragment_shader=VOX_FS)
        import geo as _g
        cp, cn, _, ci = _g.box((0, 0, 0), (1, 1, 1))
        cube = np.hstack([cp[ci], cn[ci]]).astype(np.float32)
        self.cube_vbo = ctx.buffer(cube.tobytes())
        self.sky = 0.0
        q = np.array([-1, -1, 1, -1, -1, 1, 1, 1], np.float32)
        self.qbuf = ctx.buffer(q.tobytes())
        self.vq = {p: ctx.vertex_array(p, [(self.qbuf, "2f", "in_q")]) for p in (self.p_bg, self.p_blur, self.p_final)}
        ctx.enable(moderngl.PROGRAM_POINT_SIZE)

    # ---------- resources
    def mesh(self, pos, nrm, uv, idx):
        ctx = self.ctx
        data = np.hstack([pos, nrm, uv]).astype(np.float32)
        vbo = ctx.buffer(data.tobytes()); ibo = ctx.buffer(idx.astype(np.int32).tobytes())
        vao = ctx.vertex_array(self.p_mesh, [(vbo, "3f 3f 2f", "in_pos", "in_nrm", "in_uv")], ibo)
        return dict(vao=vao, vbo=vbo, ibo=ibo, n=len(idx))

    def update_mesh(self, m, pos, nrm, uv, idx):
        data = np.hstack([pos, nrm, uv]).astype(np.float32)
        m["vbo"].orphan(data.nbytes); m["vbo"].write(data.tobytes())
        m["ibo"].orphan(idx.nbytes if idx.dtype == np.int32 else len(idx) * 4); m["ibo"].write(idx.astype(np.int32).tobytes())
        m["n"] = len(idx)

    def lines(self, p, col, attr):
        """p: (N,2,3) segments; col (N,3) ; attr (N,2,4)"""
        n = len(p)
        data = np.zeros((n, 2, 10), np.float32)
        data[:, :, 0:3] = p; data[:, :, 3:6] = col[:, None, :]; data[:, :, 6:10] = attr
        vbo = self.ctx.buffer(data.tobytes())
        vao = self.ctx.vertex_array(self.p_line, [(vbo, "3f 3f 4f", "in_pos", "in_col", "in_attr")])
        return dict(vao=vao, vbo=vbo, n=n * 2)

    def update_lines(self, l, p, col, attr):
        n = len(p)
        data = np.zeros((n, 2, 10), np.float32)
        data[:, :, 0:3] = p; data[:, :, 3:6] = col[:, None, :]; data[:, :, 6:10] = attr
        l["vbo"].orphan(data.nbytes); l["vbo"].write(data.tobytes()); l["n"] = n * 2

    def points(self, p, col, attr):
        data = np.hstack([p, col, attr]).astype(np.float32)
        vbo = self.ctx.buffer(data.tobytes())
        vao = self.ctx.vertex_array(self.p_point, [(vbo, "3f 3f 4f", "in_pos", "in_col", "in_attr")])
        return dict(vao=vao, vbo=vbo, n=len(p))

    def update_points(self, pt, p, col, attr):
        data = np.hstack([p, col, attr]).astype(np.float32)
        pt["vbo"].orphan(data.nbytes); pt["vbo"].write(data.tobytes()); pt["n"] = len(p)

    def voxels(self, pos, col, a, b):
        data = np.hstack([pos, col, a, b]).astype(np.float32)
        vbo = self.ctx.buffer(data.tobytes())
        vao = self.ctx.vertex_array(self.p_vox, [(self.cube_vbo, "3f 3f", "in_v", "in_n"),
                                                 (vbo, "3f 3f 4f 4f/i", "i_pos", "i_col", "i_a", "i_b")])
        return dict(vao=vao, vbo=vbo, n=len(pos))

    def update_voxels(self, v, pos, col, a, b):
        data = np.hstack([pos, col, a, b]).astype(np.float32)
        v["vbo"].orphan(data.nbytes); v["vbo"].write(data.tobytes()); v["n"] = len(pos)

    def draw_voxels(self, v, model=None, grow=10.0, stagger=0.0, gain=1.0, waves=None, wavespeed=2.2,
                    pulse=(0, 0, 0, 0), dim=1.0, hl=1.0, idrange=(-1e9, 1e9), pop=25.0):
        ctx = self.ctx; p = self.p_vox
        p["u_vp"].write(M(self.vp)); p["u_model"].write(M(np.eye(4, dtype=np.float32) if model is None else model))
        p["u_grow"] = grow; p["u_stagger"] = stagger; p["u_time"] = self.time; p["u_wavespeed"] = wavespeed
        p["u_dim"] = dim; p["u_hl"] = hl; p["u_gain"] = gain; p["u_pop"] = pop
        w = np.full((4, 4), -100.0, np.float32)
        if waves:
            for i, wv in enumerate(waves[:4]): w[i] = wv
        p["u_waves"].write(w.tobytes()); p["u_pulse"] = tuple(pulse); p["u_idrange"] = idrange
        p["u_cam"] = tuple(self.eye)
        ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.BLEND); self.ms_fbo.depth_mask = True
        v["vao"].render(moderngl.TRIANGLES, vertices=36, instances=v["n"])

    def slices(self, n):
        q = np.array([-1, -1, 1, -1, -1, 1, 1, -1, 1, 1, -1, 1], np.float32).reshape(-1, 2)
        data = np.zeros((n, 6, 3), np.float32)
        data[:, :, :2] = q; data[:, :, 2] = np.arange(n)[:, None]
        vbo = self.ctx.buffer(data.tobytes())
        vao = self.ctx.vertex_array(self.p_slice, [(vbo, "2f 1f", "in_q", "in_i")])
        return dict(vao=vao, n=n * 6, count=n)

    # ---------- frame
    def begin(self, cam_eye, cam_target, fov=40, near=0.05, far=200.0, focus=None, aperture=0.0,
              bg=((0.05, 0.02, 0.10), (0.0, 0.05, 0.08)), time=0.0, up=(0, 1, 0)):
        self.view = look_at(cam_eye, cam_target, up)
        self.proj = perspective(fov, self.w / self.h, near, far)
        self.vp = self.proj @ self.view
        self.eye = np.asarray(cam_eye, np.float32)
        if focus is None: focus = float(np.linalg.norm(np.asarray(cam_target) - self.eye))
        self.focus, self.aperture, self.time = focus, aperture, time
        self.pxscale = self.h / (2 * np.tan(np.radians(fov) / 2))  # pixels per unit at z=1
        self.ms_fbo.use(); self.ms_fbo.viewport = (0, 0, self.w, self.h)
        self.ms_fbo.clear(0, 0, 0, 1, depth=1.0, viewport=(0, 0, self.w, self.h))
        self.ctx.disable(moderngl.DEPTH_TEST); self.ctx.disable(moderngl.BLEND)
        self.p_bg["u_time"] = time; self.p_bg["u_c1"] = bg[0]; self.p_bg["u_c2"] = bg[1]; self.p_bg["u_sky"] = self.sky
        self.vq[self.p_bg].render(moderngl.TRIANGLE_STRIP)

    def _common(self, p, model):
        p["u_vp"].write(M(self.vp)); p["u_model"].write(M(model))
        if "u_view" in p: p["u_view"].write(M(self.view))
        for k, v in (("u_focus", self.focus), ("u_aperture", self.aperture), ("u_pxscale", self.pxscale)):
            if k in p: p[k] = v

    def draw_mesh(self, m, model=None, base=(0.5, 0.5, 0.5), emit=(0, 0, 0), rim=(0, 0, 0), alpha=1.0, mode=0,
                  spec=0.5, rough=0.4, xray=0.0, key=(0.6, 0.8, 0.7), keycol=(1.0, 0.95, 0.9),
                  fill=(-0.7, 0.2, -0.4), fillcol=(0.55, 0.68, 1.0), additive=False):
        ctx = self.ctx
        p = self.p_mesh
        self._common(p, np.eye(4, dtype=np.float32) if model is None else model)
        p["u_cam"] = tuple(self.eye); p["u_base"] = base; p["u_emit"] = emit; p["u_rim"] = rim
        p["u_alpha"] = alpha; p["u_mode"] = mode; p["u_spec"] = spec; p["u_rough"] = rough
        p["u_key"] = key; p["u_keycol"] = keycol; p["u_fill"] = fill; p["u_fillcol"] = fillcol
        p["u_time"] = self.time; p["u_xray"] = xray
        ctx.enable(moderngl.DEPTH_TEST)
        if additive or xray > 0 or alpha < 1:
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = (moderngl.ONE, moderngl.ONE) if (additive or mode == 3) else (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            self.ms_fbo.depth_mask = False
        else:
            ctx.disable(moderngl.BLEND); self.ms_fbo.depth_mask = True
        m["vao"].render(moderngl.TRIANGLES, vertices=m["n"])
        self.ms_fbo.depth_mask = True

    def draw_lines(self, l, model=None, grow=10.0, stagger=0.0, gain=1.0, wscale=1.0, pulse=(0, 0, 0, 0),
                   dim=1.0, hl=1.0, idrange=(-1e9, 1e9)):
        ctx = self.ctx; p = self.p_line
        self._common(p, np.eye(4, dtype=np.float32) if model is None else model)
        p["u_res"] = (self.w, self.h); p["u_grow"] = grow; p["u_stagger"] = stagger; p["u_gain"] = gain
        p["u_wscale"] = wscale; p["u_pulse"] = tuple(pulse); p["u_dim"] = dim; p["u_hl"] = hl
        p["u_idrange"] = idrange
        ctx.enable(moderngl.DEPTH_TEST); self.ms_fbo.depth_mask = False
        ctx.enable(moderngl.BLEND); ctx.blend_func = (moderngl.ONE, moderngl.ONE)
        l["vao"].render(moderngl.LINES, vertices=l["n"])
        self.ms_fbo.depth_mask = True

    def draw_points(self, pt, model=None, gain=1.0, waves=None, wavespeed=2.0, grow=10.0, pulse=(0, 0, 0, 0),
                    dim=1.0, hl=1.0, twinkle=1.0):
        ctx = self.ctx; p = self.p_point
        self._common(p, np.eye(4, dtype=np.float32) if model is None else model)
        p["u_time"] = self.time; p["u_gain"] = gain; p["u_wavespeed"] = wavespeed; p["u_grow"] = grow
        w = np.full((4, 4), -100.0, np.float32)
        if waves:
            for i, wv in enumerate(waves[:4]): w[i] = wv
        p["u_waves"].write(w.tobytes())
        p["u_pulse"] = tuple(pulse); p["u_dim"] = dim; p["u_hl"] = hl; p["u_twinkle"] = twinkle
        ctx.enable(moderngl.DEPTH_TEST); self.ms_fbo.depth_mask = False
        ctx.enable(moderngl.BLEND); ctx.blend_func = (moderngl.ONE, moderngl.ONE)
        pt["vao"].render(moderngl.POINTS, vertices=pt["n"])
        self.ms_fbo.depth_mask = True

    def draw_slices(self, s, model=None, spread=1.0, fan=0.0, lift=0.0, alpha=1.0, scan=0.0,
                    tint=(0.2, 0.9, 1.0), half=(2.3, 1.05), zr=0.6, additive=False, count=None):
        ctx = self.ctx; p = self.p_slice
        self._common(p, np.eye(4, dtype=np.float32) if model is None else model)
        p["u_n"] = float(s["count"]); p["u_spread"] = spread; p["u_fan"] = fan; p["u_lift"] = lift
        p["u_half"] = half; p["u_zr"] = zr; p["u_alpha"] = alpha
        p["u_scan"] = scan; p["u_tint"] = tint
        ctx.enable(moderngl.DEPTH_TEST)
        if additive:
            ctx.enable(moderngl.BLEND); ctx.blend_func = (moderngl.ONE, moderngl.ONE); self.ms_fbo.depth_mask = False
        else:
            ctx.disable(moderngl.BLEND); self.ms_fbo.depth_mask = True
        n = s["n"] if count is None else int(count) * 6
        s["vao"].render(moderngl.TRIANGLES, vertices=n)
        self.ms_fbo.depth_mask = True

    def finish(self, bloom=1.0, exposure=1.0, fade=1.0, flash=0.0, ca=0.004, seed=0.0, thresh=0.25, sat=1.0):
        ctx = self.ctx
        ctx.disable(moderngl.DEPTH_TEST); ctx.disable(moderngl.BLEND)
        ctx.copy_framebuffer(self.hdr_fbo, self.ms_fbo)
        src = self.hdr
        for i, (a, b, fa, fb, lw, lh) in enumerate(self.levels):
            fa.use(); fa.viewport = (0, 0, lw, lh)
            src.use(0); self.p_blur["u_tex"] = 0
            self.p_blur["u_dir"] = (1.0 / lw, 0.0); self.p_blur["u_thresh"] = thresh if i == 0 else 0.0
            self.vq[self.p_blur].render(moderngl.TRIANGLE_STRIP)
            fb.use(); fb.viewport = (0, 0, lw, lh); a.use(0); self.p_blur["u_dir"] = (0.0, 1.0 / lh); self.p_blur["u_thresh"] = 0.0
            self.vq[self.p_blur].render(moderngl.TRIANGLE_STRIP)
            src = b
        self.out_fbo.use(); self.out_fbo.viewport = (0, 0, self.w, self.h)
        self.hdr.use(0)
        for i, lv in enumerate(self.levels): lv[1].use(1 + i)
        pf = self.p_final
        pf["u_hdr"] = 0
        for i in range(5): pf[f"u_b{i}"] = 1 + i
        pf["u_bloom"] = bloom; pf["u_exposure"] = exposure; pf["u_fade"] = fade; pf["u_flash"] = flash
        pf["u_seed"] = seed; pf["u_ca"] = ca; pf["u_sat"] = sat
        self.vq[pf].render(moderngl.TRIANGLE_STRIP)
        img = np.frombuffer(self.out_fbo.read(components=3), np.uint8).reshape(self.h, self.w, 3)
        return img[::-1]
