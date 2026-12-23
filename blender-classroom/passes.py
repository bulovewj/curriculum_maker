"""빛줄기·먼지 패스와 합성. 모두 선형(linear) 값으로 더한 뒤 AgX로 변환."""
import bpy, math, numpy as np, scene as S
from mathutils import Vector
from scipy import ndimage as ndi
def load(path):
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w*h*4, 'f'); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)[::-1, :, :3].copy()
def exr(sc):
    f = sc.render.image_settings; f.file_format = 'OPEN_EXR'; f.color_mode = 'RGB'; f.color_depth = '16'; f.exr_codec = 'DWAA' if 'DWAA' in [e.identifier for e in f.bl_rna.properties['exr_codec'].enum_items] else 'ZIP'
def save_png(a, path, sc):
    h, w = a.shape[:2]; im = bpy.data.images.new('out', w, h, float_buffer=True); b = np.ones((h, w, 4), 'f'); b[..., :3] = a[::-1]; im.pixels.foreach_set(b.ravel()); im.update()
    f = sc.render.image_settings; o = f.file_format; f.file_format = 'PNG'; f.color_mode = 'RGB'; f.color_depth = '8'; im.save_render(path, scene=sc); bpy.data.images.remove(im); f.file_format = o
# ---------- 빛줄기: 물체는 모두 검게, 공기만 햇빛에 비치게 ----------
DENS = .016
def to_volume(sc):
    for m in bpy.data.materials:
        nt = m.node_tree; n = nt.nodes
        e = n.new('ShaderNodeEmission'); e.inputs[1].default_value = 0
        if m.name.startswith('커튼'):      # 커튼: 스스로는 안 보이고 햇빛 30%만 통과
            e = n.new('ShaderNodeBsdfTransparent'); e.inputs[0].default_value = (.34, .29, .22, 1)
        nt.links.new(e.outputs[0], next(x for x in n if x.type == 'OUTPUT_MATERIAL').inputs[0])
    sc.world.node_tree.nodes['Background'].inputs[1].default_value = 0
    for l in list(sc.world.node_tree.nodes['Background'].inputs[1].links)+list(sc.world.node_tree.nodes['Background'].inputs[0].links): sc.world.node_tree.links.remove(l)
    for o in list(bpy.data.objects):
        if o.type == 'LIGHT' and o.data.type == 'AREA': bpy.data.objects.remove(o)
    m = bpy.data.materials.new('공기'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new('ShaderNodeOutputMaterial'); v = nt.nodes.new('ShaderNodeVolumeScatter'); v.inputs['Density'].default_value = DENS; v.inputs['Anisotropy'].default_value = .6; nt.links.new(v.outputs[0], o.inputs['Volume'])
    x0, x1, y0, y1 = -1.2, S.X1-.02, -4.0, S.WY+.02; S.box('공기', (x1-x0, y1-y0, S.ZC-.05), ((x0+x1)/2, (y0+y1)/2, S.ZC/2), m, .001, 1)
    c = sc.cycles; c.max_bounces = 0; c.volume_bounces = 0
# ---------- 먼지: 위치·흐림 원·햇빛 여부를 계산해 직접 그림(노이즈 없음) ----------
N = 1500
def motes():
    r = np.random.default_rng(77); pos, d = S.cam_base(); q = d.to_track_quat('-Z', 'Y'); R, U = np.array(q @ Vector((1, 0, 0))), np.array(q @ Vector((0, 1, 0))); d = np.array(d)
    z = .20+2.3*r.random(N)**1.25; u = r.uniform(-.62, .62, N); v = r.uniform(-.40, .42, N); p = np.array(pos)+z[:, None]*(d+u[:, None]*R+v[:, None]*U)
    return dict(p=p, r=np.clip(r.lognormal(math.log(.055), .55, N), .02, .26)/1000, v=r.normal(0, .0035, (N, 3))+np.array([-.004, .005, -.0015]), a=r.uniform(.002, .007, (N, 3)), f=r.uniform(.08, .30, (N, 3)), ph=r.uniform(0, 6.28, (N, 3)), tw=r.uniform(0, 6.28, N), tf=r.uniform(.1, .45, N))
def mote_pos(m, t): return m['p']+m['v']*t+m['a']*(np.sin(2*np.pi*m['f']*t+m['ph'])-np.sin(m['ph']))
def dust(sc, m, t, w, h, gain=2.0):
    dg = bpy.context.evaluated_depsgraph_get(); cam = S.A['cam']; mw = cam.matrix_world; o = np.array(mw.translation); R, U, B = (np.array(mw.col[i][:3]) for i in range(3)); F = -B; f = cam.data.lens; foc = cam.data.dof.focus_distance*1000; fpx = f/36*w; ap = f/cam.data.dof.aperture_fstop
    sun = np.array(S.sun_dir()); a1 = np.cross(sun, [0, 0, 1]); a1 /= np.linalg.norm(a1); a2 = np.cross(sun, a1); out = np.zeros((h, w), 'f'); P = mote_pos(m, t); D = P-o; z = D @ F; X = w/2+fpx*(D @ R)/z; Y = h/2-fpx*(D @ U)/z
    k = [(0, 0), (.7, 0), (-.7, 0), (0, .7), (0, -.7)]; L = [(0, 0), (.6, .4), (-.6, -.4), (.4, -.6), (-.4, .6)]; cur = [c.name for c in S.A['cur']]
    for i in np.where((z > .06) & (X > -60) & (X < w+60) & (Y > -60) & (Y < h+60))[0]:
        p = Vector(P[i]); vis = 0
        for q in L:     # 렌즈 여러 점에서 보이는지
            s = Vector(o+(R*q[0]+U*q[1])*ap/2000); e = p-s; hit = sc.ray_cast(dg, s, e.normalized(), distance=e.length-.0005); vis += not hit[0]
        if not vis: continue
        lit = 0
        for q in k:     # 해 원반 여러 점(반그림자)
            dv = Vector(sun+(a1*q[0]+a2*q[1])*.0052).normalized(); s = p; tr = 1.
            for _ in range(3):
                hit = sc.ray_cast(dg, s, dv, distance=6)
                if not hit[0]: break
                if hit[4].name in cur: tr *= .30; s = hit[1]+dv*.001
                else: tr = 0; break
            lit += tr
        if lit <= 0: continue
        dd = np.linalg.norm(D[i]); c = sun @ (D[i]/dd); ph = (1-.55**2)/(4*math.pi*(1+.55**2-2*.55*c)**1.5)
        en = gain*S.cfg['sun']*math.pi*m['r'][i]**2*ph*4/(dd*dd)/(1/fpx)**2*(vis/5)*(lit/5)*(.7+.3*math.sin(2*math.pi*m['tf'][i]*t+m['tw'][i])); en *= smooth_in(m, i, t)
        rad = ap*(f/(foc-f))*abs(z[i]*1000-foc)/(z[i]*1000)/2/36*w; rad = max(rad, m['r'][i]*fpx/z[i]*.8)
        rr = rad+2.5; x0, x1, y0, y1 = max(0, int(X[i]-rr)), min(w, int(X[i]+rr)+2), max(0, int(Y[i]-rr)), min(h, int(Y[i]+rr)+2)
        if x0 >= x1 or y0 >= y1: continue
        gx, gy = np.meshgrid(np.arange(x0, x1)+.5-X[i], np.arange(y0, y1)+.5-Y[i]); q = np.hypot(gx, gy)
        if rad < 1: g = np.exp(-(q/.85)**2)/(math.pi*.85**2)
        else: e = .75+.10*rad; k2 = np.clip((rad+e-q)/(2*e), 0, 1); g = k2*k2*(3-2*k2)/(math.pi*rad*rad)
        out[y0:y1, x0:x1] += (en*g).astype('f')
    return out[..., None]*np.array(S.A['sun'].data.color, 'f')
def smooth_in(m, i, t): return 1.0
def combine(beauty, vol, dst, bloom=.045, volg=1.0):
    h, w = beauty.shape[:2]
    if vol.shape[:2] != (h, w): vol = np.stack([ndi.zoom(vol[..., k], (h/vol.shape[0], w/vol.shape[1]), order=1) for k in range(3)], -1)
    a = beauty+vol*volg+dst; c = np.minimum(a, 6.0); s = w/1920; g = np.zeros_like(a)
    for sg, wt in [(6, .4), (28, .35), (95, .25)]:       # 렌즈 번짐(밝은 창 둘레)
        k = max(1, int(sg*s/4)); q = c[:h//k*k, :w//k*k].reshape(h//k, k, w//k, k, 3).mean((1, 3)); q = np.stack([ndi.gaussian_filter(q[..., j], sg*s/k, mode='nearest') for j in range(3)], -1)
        g += wt*np.stack([np.asarray(__import__('PIL.Image').Image.fromarray(q[..., j]).resize((w, h), 2)) for j in range(3)], -1)
    return a*(1-bloom)+g*bloom
