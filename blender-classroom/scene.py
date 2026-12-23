"""교실 장면 만들기 (단위 m). build() 뒤 set_frame(t초)로 움직임을 정한다."""
import bpy, bmesh, json, math, numpy as np
from mathutils import Vector, Matrix
import common as C
ZT = 0.670                      # 상판 높이(6학년 책상)
WY = 1.25                       # 창가 벽 안쪽 면(y)
X0, X1, Y1, ZC = -3.6, 5.3, -6.2, 2.75   # 교실 뒤·앞·복도 쪽 벽, 천장
cfg = dict(cam=(-.320, -.375, ZT+.052), yaw=33.0, pitch=-4.0, lens=35.0, fstop=6.3, focus=None,
           sun_az=65.0, sun_el=20.0, sun=9.0, sky=1.9, expo=0.28, wx=.13, cur=(.69, 1.30), desk_rot=-2.0, push=.045)
A = {}                          # 움직일 물체 보관

# ------------------------------------------------------------ 도우미
def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    return m, nt, nt.nodes['Principled BSDF']
def lin(r, g, b): f = lambda c: ((c/255+.055)/1.055)**2.4 if c > 10 else c/255/12.92; return (f(r), f(g), f(b), 1)
def tex(nt, path, uv=None, color=True, ext='EXTEND'):
    n = nt.nodes.new('ShaderNodeTexImage'); im = bpy.data.images.load(path, check_existing=True); n.image = im; n.extension = ext
    if not color: im.colorspace_settings.name = 'Non-Color'
    if uv: u = nt.nodes.new('ShaderNodeUVMap'); u.uv_map = uv; nt.links.new(u.outputs[0], n.inputs[0])
    return n
def plain(name, rgb, rough=.5, metal=0, noise=0, scale=30, coat=0):
    m, nt, b = nodes(name); b.inputs['Base Color'].default_value = lin(*rgb); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if coat: b.inputs['Coat Weight'].default_value = coat
    if noise:
        t = nt.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = scale; t.inputs['Detail'].default_value = 4
        co = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(co.outputs['Object'], t.inputs['Vector'])
        h = nt.nodes.new('ShaderNodeHueSaturation'); h.inputs['Color'].default_value = lin(*rgb); mr = nt.nodes.new('ShaderNodeMapRange')
        mr.inputs[1].default_value = .3; mr.inputs[2].default_value = .7; mr.inputs[3].default_value = 1-noise; mr.inputs[4].default_value = 1+noise
        nt.links.new(t.outputs[0], mr.inputs[0]); nt.links.new(mr.outputs[0], h.inputs['Value']); nt.links.new(h.outputs[0], b.inputs['Base Color'])
    return m
def link(ob, col=None): (col or bpy.context.scene.collection).objects.link(ob); return ob
def mesh(name, v, f, mat=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f) if not isinstance(f, np.ndarray) else grid_mesh(me, v, f)
    if smooth: me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    ob = bpy.data.objects.new(name, me); 
    if mat: me.materials.append(mat)
    return ob
def grid_mesh(me, v, q):
    me.vertices.add(len(v)); me.vertices.foreach_set('co', np.asarray(v, 'f').ravel()); me.loops.add(q.size); me.loops.foreach_set('vertex_index', q.ravel().astype('i'))
    me.polygons.add(len(q)); me.polygons.foreach_set('loop_start', np.arange(0, q.size, 4, 'i')); me.update(calc_edges=True); me.validate()
def quads(nr, nc, wrap=True):
    r = np.arange(nr-1)[:, None]; c = np.arange(nc if wrap else nc-1)[None, :]; c2 = (c+1) % nc
    return np.stack(np.broadcast_arrays(r*nc+c, r*nc+c2, (r+1)*nc+c2, (r+1)*nc+c), -1).reshape(-1, 4)
def box(name, size, loc, mat, bev=.003, seg=3, rot=None, plan=0):
    """모서리를 둥글린 상자. plan>0 이면 위에서 본 네 귀퉁이도 크게 둥글림."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if plan:
        ed = [e for e in bm.edges if abs(e.verts[0].co.z-e.verts[1].co.z) > 1e-6]; bmesh.ops.bevel(bm, geom=ed, offset=plan, segments=6, affect='EDGES', profile=.5)
        ed = [e for e in bm.edges if abs(e.verts[0].co.z-e.verts[1].co.z) < 1e-6]
    else: ed = bm.edges[:]
    bmesh.ops.bevel(bm, geom=ed, offset=min(bev, min(size)*.45), segments=seg, affect='EDGES', profile=.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat); me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    try: me.set_sharp_from_angle(angle=math.radians(40))
    except Exception: pass
    ob = bpy.data.objects.new(name, me); ob.location = loc
    if rot: ob.rotation_euler = rot
    return link(ob)
def tube(name, pts, r, mat, bend=.03, closed=False):
    """꺾이는 곳이 둥근 쇠파이프."""
    P = [Vector(p) for p in pts]; out = []
    for i, p in enumerate(P):
        if 0 < i < len(P)-1:
            a, b = (P[i-1]-p), (P[i+1]-p); k = min(bend, a.length*.45, b.length*.45); s, e = p+a.normalized()*k, p+b.normalized()*k
            out += [((1-t)**2*s+2*t*(1-t)*p+t*t*e) for t in np.linspace(0, 1, 7)]
        else: out.append(p)
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 4; cu.use_fill_caps = True
    sp = cu.splines.new('POLY'); sp.points.add(len(out)-1)
    for q, p in zip(sp.points, out): q.co = (*p, 1)
    sp.use_smooth = True; cu.materials.append(mat); return link(bpy.data.objects.new(name, cu))

# ------------------------------------------------------------ 재질
def wood_far(name, tint, rough=.42, scale=1.0):
    m, nt, b = nodes(name); t = tex(nt, '//tex/top_col.png' if False else TEX+'top_far.png', ext='MIRROR'); co = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    oi = nt.nodes.new('ShaderNodeObjectInfo'); sep = nt.nodes.new('ShaderNodeCombineXYZ'); sx = nt.nodes.new('ShaderNodeSeparateXYZ'); add = nt.nodes.new('ShaderNodeVectorMath')
    nt.links.new(co.outputs['Object'], sx.inputs[0]); nt.links.new(sx.outputs[1], sep.inputs[0]); ax_ = nt.nodes.new('ShaderNodeMath'); nt.links.new(sx.outputs[0], ax_.inputs[0]); nt.links.new(sx.outputs[2], ax_.inputs[1]); nt.links.new(ax_.outputs[0], sep.inputs[1])
    nt.links.new(sep.outputs[0], mp.inputs[0]); mp.inputs['Scale'].default_value = (1.54*scale, 2.22*scale, 1); nt.links.new(mp.outputs[0], add.inputs[0]); nt.links.new(oi.outputs['Random'], add.inputs[1]); nt.links.new(add.outputs[0], t.inputs[0])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1; mx.inputs[7].default_value = tint
    h = nt.nodes.new('ShaderNodeHueSaturation'); mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs[3].default_value = .86; mr.inputs[4].default_value = 1.12
    nt.links.new(oi.outputs['Random'], mr.inputs[0]); nt.links.new(mr.outputs[0], h.inputs['Value']); nt.links.new(t.outputs[0], mx.inputs[6]); nt.links.new(mx.outputs[2], h.inputs['Color']); nt.links.new(h.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough; return m
def hero_mat():
    m, nt, b = nodes('상판'); L = nt.links; n = nt.nodes
    tc, tr, th = tex(nt, TEX+'top_col.png', 'top'), tex(nt, TEX+'top_rgh.png', 'top', False), tex(nt, TEX+'top_hgt.png', 'top', False)
    sc, sr, sh = tex(nt, TEX+'side_col.png', 'side', ext='REPEAT'), tex(nt, TEX+'side_rgh.png', 'side', False, 'REPEAT'), tex(nt, TEX+'side_hgt.png', 'side', False, 'REPEAT')
    at = n.new('ShaderNodeAttribute'); at.attribute_name = 'depth'; ns = n.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 160; co = n.new('ShaderNodeTexCoord'); L.new(co.outputs['Object'], ns.inputs['Vector'])
    ad = n.new('ShaderNodeMath'); ad.operation = 'MULTIPLY_ADD'; ad.inputs[1].default_value = .8; L.new(ns.outputs[0], ad.inputs[0]); L.new(at.outputs['Fac'], ad.inputs[2])
    mr = n.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; mr.inputs[1].default_value = 1.05; mr.inputs[2].default_value = 1.45; L.new(ad.outputs[0], mr.inputs[0])
    def mix(a, c, typ, i):
        x = n.new('ShaderNodeMix'); x.data_type = typ; L.new(mr.outputs[0], x.inputs[0]); L.new(a.outputs[0], x.inputs[i]); L.new(c.outputs[0], x.inputs[i+1]); return x.outputs[2 if typ == 'RGBA' else 0]
    L.new(mix(tc, sc, 'RGBA', 6), b.inputs['Base Color']); L.new(mix(tr, sr, 'FLOAT', 2), b.inputs['Roughness'])
    bp = n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 1; bp.inputs['Distance'].default_value = .0006; L.new(mix(th, sh, 'FLOAT', 2), bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    b.inputs['IOR'].default_value = 1.44; return m
def cloth_mat():
    m, nt, b = nodes('커튼'); n = nt.nodes; L = nt.links; o = n['Material Output']; n.remove(b)
    d = n.new('ShaderNodeBsdfDiffuse'); t = n.new('ShaderNodeBsdfTranslucent'); d.inputs[0].default_value = lin(226, 212, 186); t.inputs[0].default_value = lin(232, 208, 168)
    x = n.new('ShaderNodeMixShader'); x.inputs[0].default_value = .45; L.new(d.outputs[0], x.inputs[1]); L.new(t.outputs[0], x.inputs[2])
    tr = n.new('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value = (1, .9, .76, 1); y = n.new('ShaderNodeMixShader'); y.inputs[0].default_value = .13   # 얇은 천: 햇빛 일부가 통과
    L.new(x.outputs[0], y.inputs[1]); L.new(tr.outputs[0], y.inputs[2]); L.new(y.outputs[0], o.inputs[0]); return m

# ------------------------------------------------------------ 주인공 책상 상판
def hero_top(mat):
    ns = 3600; s = np.arange(ns)*C.PERIM/ns; x, y, nx, ny = C.perim(s); R = C.edge_radius(s); ch = C.chips(s)
    und = .10*C.noise1d(s, 9, 31)+.05*C.noise1d(s, 3, 32)
    rows = []   # (안쪽 거리, 깊이, 호 위치)
    ins = [224.99, 120, 40, 18, 15, 12, 10, 8.4]; a = np.linspace(0, np.pi/2, 15)
    for d in ins: rows.append((np.full(ns, float(d)), np.zeros(ns), 0))
    for t in a: rows.append((R*(1-np.sin(t)), R*(1-np.cos(t)), np.sin(t)))
    rb = 2.0
    for k in np.linspace(0, 1, 9)[1:-1]: rows.append((np.zeros(ns), R+(C.TH-rb-R)*k, 1-k*.6))
    for t in np.linspace(0, np.pi/2, 6): rows.append((np.full(ns, rb*(1-np.cos(t))), np.full(ns, C.TH-rb)+rb*np.sin(t), .3*(1-t)))
    rows.append((np.full(ns, 30.), np.full(ns, C.TH), 0)); rows.append((np.full(ns, 224.99), np.full(ns, C.TH), 0))
    V, UV, SV, D = [], [], [], []
    for d, dep, w in rows:
        w = max(w, 0); d2 = d+ch*w**.7+und*w; dz = dep+ch*.55*np.clip(1-np.abs(w-.5)*1.6, 0, 1)*(d[0] < 8)+und*.4*w*(d[0] < 8)
        k = np.minimum(d2, 210.); 
        px, py = x-nx*k, y-ny*k
        if d[0] >= 40: f = 1-d[0]/225.*1.0; px, py = x*f, y*f    # 안쪽은 비율로 줄여 뒤집힘 방지
        V.append(np.stack([px, py, -dz], 1)/1000); UV.append(np.stack([(py+C.LY/2)/C.LY, 1-(px+C.LX/2)/C.LX], 1)); SV.append(np.stack([s/C.PERIM, dz/C.TH], 1)); D.append(dz)
    nr = len(rows); q = quads(nr, ns); v = np.concatenate(V); v = np.concatenate([v, [[0, 0, 0], [0, 0, -C.TH/1000]]])
    ob = mesh('상판', v, q[:, ::-1], mat); me = ob.data; li = np.empty(len(me.loops), 'i'); me.loops.foreach_get('vertex_index', li)
    # 가운데 막기
    uv = np.concatenate(UV+[np.array([[.5, .5], [.5, .5]])]); sv = np.concatenate(SV+[np.zeros((2, 2))]); dd = np.concatenate(D+[np.array([0, C.TH])])
    a1 = me.uv_layers.new(name='top'); a1.data.foreach_set('uv', uv[li].astype('f').ravel())
    s2 = sv[li].copy(); s2 = s2.reshape(-1, 4, 2); w = (s2[:, :, 0].max(1)-s2[:, :, 0].min(1)) > .5; s2[w, :, 0] = np.where(s2[w, :, 0] < .5, s2[w, :, 0]+1, s2[w, :, 0]); s2[:, :, 1] = 1-s2[:, :, 1]
    a2 = me.uv_layers.new(name='side'); a2.data.foreach_set('uv', s2.astype('f').ravel())
    at = me.attributes.new('depth', 'FLOAT', 'POINT'); at.data.foreach_set('value', dd.astype('f'))
    link(ob); return ob
# ------------------------------------------------------------ 몽당연필 · 지우개 가루
def pencil():
    Lp, nx, nt_ = 46., 460, 240; x = np.linspace(0, Lp, nx)[:, None]; th = (np.arange(nt_)/nt_*2*np.pi)[None, :]
    a = (th+np.pi/6) % (np.pi/3)-np.pi/6; rh = np.minimum(3.5/np.cos(a), 3.86); rh = 3.5/np.cos(a)-np.clip(3.5/np.cos(a)-3.80, 0, None)*.75
    rc = .32+x*np.tan(np.radians(11.5)); r = np.minimum(rc, rh); r = r*np.where(x > Lp-.5, np.sqrt(np.clip(1-((x-Lp+.5)/.5)**2*.16, 0, 1)), 1)
    r = np.where(x < .3, np.minimum(r, .16+.16*np.sqrt(np.clip(x/.3, 0, 1))), r)
    v = np.stack(np.broadcast_arrays(x-Lp/2, r*np.cos(th), r*np.sin(th)), -1).reshape(-1, 3)
    m, nt, b = nodes('연필'); L = nt.links; L.new(tex(nt, TEX+'pen_col.png', 'uv').outputs[0], b.inputs['Base Color']); L.new(tex(nt, TEX+'pen_rgh.png', 'uv', False).outputs[0], b.inputs['Roughness'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Distance'].default_value = .0006; L.new(tex(nt, TEX+'pen_hgt.png', 'uv', False).outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    ob = mesh('연필', v/1000, quads(nx, nt_)[:, ::-1], m); me = ob.data; li = np.empty(len(me.loops), 'i'); me.loops.foreach_get('vertex_index', li)
    u = (li//nt_)/(nx-1); w = (li % nt_)/nt_; w = w.reshape(-1, 4); k = (w.max(1)-w.min(1)) > .5; w[k] = np.where(w[k] < .5, w[k]+1, w[k])
    me.uv_layers.new(name='uv').data.foreach_set('uv', np.stack([u, 1-w.ravel()], 1).astype('f').ravel()); link(ob)
    # 뒤쪽 잘린 면(나무+심)과 앞쪽 심 끝
    rr = np.array([0, .3, .6, .95, 1.02, 1.3, 2, 2.8, 3.3])[:, None]; e = rr/3.3*(rh*.92-.0); e = np.where(rr < 1.5, rr, e); jag = np.random.default_rng(2).normal(0, .05, e.shape)
    v2 = np.stack(np.broadcast_arrays(Lp/2+.02+jag*(rr > 1.1), e*np.cos(th), e*np.sin(th)), -1).reshape(-1, 3); m2, nt, b = nodes('연필뒤'); g = nt.nodes.new('ShaderNodeAttribute'); g.attribute_name = 'rad'
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = .30; cr.color_ramp.elements[0].color = lin(46, 45, 48); cr.color_ramp.elements[1].position = .33; cr.color_ramp.elements[1].color = lin(172, 134, 94)
    nt.links.new(g.outputs['Fac'], cr.inputs[0]); nt.links.new(cr.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .7
    o2 = mesh('연필뒤', v2/1000, quads(len(rr), nt_), m2); o2.data.attributes.new('rad', 'FLOAT', 'POINT').data.foreach_set('value', np.repeat(rr[:, 0]/3.3, nt_).astype('f')); link(o2); o2.parent = ob
    return ob
def crumbs(H):
    """지우개 가루: 돌돌 말린 작은 가락. 연필 자국을 지운 자리 둘레에 모여 있음."""
    r = np.random.default_rng(12); V, F, Cc = [], [], []; off = 0; PX, PY = C.PEN; put = []
    def one(x, y, L, rad, z0=0):
        nonlocal off
        n, k = 18, 12; t = np.linspace(0, 1, n); curl = r.normal(0, 2.2); a = r.uniform(0, 6.28)+curl*(t-.5)+.25*np.cumsum(r.normal(0, .35, n)); px = x+np.cumsum(np.cos(a))*L/n; py = y+np.cumsum(np.sin(a))*L/n
        R = rad*np.clip(np.sin(np.pi*np.clip(t*1.0, .02, .98))**.27, .12, 1)*(1+.22*np.interp(t, np.linspace(0, 1, 7), r.normal(0, 1, 7))); lift = z0+np.abs(r.normal(0, .25*rad))*np.sin(np.pi*t)**2
        th = np.arange(k)/k*6.2832; nxx, nyy = -np.sin(a), np.cos(a); bump = 1+.055*r.standard_normal((n, k))+.07*np.sin(np.arange(n)[:, None]*.9+th*2+r.uniform(0, 6))
        X = px[:, None]+nxx[:, None]*np.cos(th)*R[:, None]*bump; Y = py[:, None]+nyy[:, None]*np.cos(th)*R[:, None]*bump; Z = (R*.86+lift)[:, None]+np.sin(th)*R[:, None]*bump*.86
        V.append(np.stack([X, Y, np.maximum(Z, .01)], -1).reshape(-1, 3)); F.append(quads(n, k)[:, ::-1]+off); off += n*k
        g = np.clip(r.normal(.68, .17), .22, .92); Cc.append(np.tile([g*1.0, g*.985, g*.96, 1], (n*k, 1))*np.repeat(1+.10*r.standard_normal(n), k)[:, None])
    pen_a = PENROT
    def free(x, y):    # 연필 몸통과 겹치지 않게
        dx, dy = x-PX, y-PY; u, w = dx*math.cos(pen_a)+dy*math.sin(pen_a), -dx*math.sin(pen_a)+dy*math.cos(pen_a); return not (abs(u) < 26 and abs(w) < 5.5)
    for cx, cy, sx, sy, n in [(PX+34, PY-2, 13, 17, 60), (PX-20, PY+30, 12, 15, 44), (PX+10, PY+15, 45, 45, 60), (0, 0, 120, 170, 90)]:
        for _ in range(n):
            x, y = r.normal(cx, sx), r.normal(cy, sy)
            if abs(x) < 214 and abs(y) < 314 and free(x, y): one(x, y, float(np.clip(r.gamma(2.6, 1.55), .8, 9)), float(np.clip(r.normal(.37, .10), .16, .62)))
    for _ in range(1500):      # 아주 작은 부스러기·먼지
        k = r.random() < .62; x, y = (r.normal(PX+18, 34), r.normal(PY+12, 36)) if k else (r.uniform(-214, 214), r.uniform(-314, 314))
        if abs(x) < 214 and abs(y) < 314 and free(x, y): rd = float(np.clip(r.gamma(3, .035), .035, .24)); one(x, y, rd*r.uniform(1.6, 4), rd)
    v = np.concatenate(V)/1000; f = np.concatenate(F); m, nt, b = nodes('지우개가루'); at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'col'; nt.links.new(at.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .85
    b.inputs['Roughness'].default_value = 1; b.inputs['Specular IOR Level'].default_value = .12; b.inputs['Subsurface Weight'].default_value = .75; b.inputs['Subsurface Radius'].default_value = (1, .85, .7); b.inputs['Subsurface Scale'].default_value = .0009
    ob = mesh('지우개가루', v, f, m); ca = ob.data.attributes.new('col', 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set('color', np.clip(np.concatenate(Cc), .05, .95).astype('f').ravel()); link(ob); ob.parent = H; return ob

# ------------------------------------------------------------ 가구
def desk_frame(M, par=None, top=None):
    """책상 틀: 25mm 각진 듯 둥근 쇠파이프 다리 + 아래 서랍판."""
    obs = []
    for s in (-1, 1):
        y = s*.285; obs.append(tube('다리', [(-.20, y, .012), (-.16, y, .635), (.16, y, .635), (.20, y, .012)], .0125, M['steel'], .05))
        obs.append(tube('받침', [(-.185, y, .20), (.185, y, .20)], .009, M['steel'])); 
        for x in (-.20, .20): obs.append(box('발', (.034, .034, .024), (x, y, .013), M['rubber'], .006))
    obs.append(tube('가로대', [(.185, -.285, .24), (.185, .285, .24)], .010, M['steel']))
    obs.append(box('서랍바닥', (.36, .54, .010), (.02, 0, .515), M['bin'], .003)); obs.append(box('서랍뒤', (.010, .54, .125), (.195, 0, .58), M['bin'], .003))
    for s in (-1, 1): obs.append(box('서랍옆', (.36, .010, .125), (.02, s*.268, .58), M['bin'], .003))
    if top: obs.append(box('책상판', (.45, .65, .020), (0, 0, ZT-.010), top, .003, 3, None, .022))
    return obs
def chair(M):
    obs = [box('앉는판', (.36, .38, .012), (0, 0, .392), M['wood_c'], .004, 3, None, .05)]
    bm = bmesh.new(); n = 25   # 살짝 휜 등판
    ys = np.linspace(-.19, .19, n); vs = []
    for x in (0, .011):
        for z in np.linspace(0, .17, 9):
            for y in ys: rr = .035; 
            for y in ys: 
                e = max(0, abs(y)-(.19-.05)); lim = .17/2-.05+math.sqrt(max(0, .05**2-e**2)); zz = max(-lim, min(lim, z-.085)); vs.append(bm.verts.new((x-.030*(1-(y/.19)**2)*-1-.03, y, .70+zz)))
    bm.verts.ensure_lookup_table(); g = lambda s, i, j: vs[s*9*n+i*n+j]
    for i in range(8):
        for j in range(n-1): bm.faces.new((g(0, i, j), g(0, i, j+1), g(0, i+1, j+1), g(0, i+1, j))); bm.faces.new((g(1, i, j), g(1, i+1, j), g(1, i+1, j+1), g(1, i, j+1)))
    for j in range(n-1): bm.faces.new((g(0, 0, j), g(1, 0, j), g(1, 0, j+1), g(0, 0, j+1))); bm.faces.new((g(0, 8, j), g(0, 8, j+1), g(1, 8, j+1), g(1, 8, j)))
    for i in range(8): bm.faces.new((g(0, i, 0), g(0, i+1, 0), g(1, i+1, 0), g(1, i, 0))); bm.faces.new((g(0, i, n-1), g(1, i, n-1), g(1, i+1, n-1), g(0, i+1, n-1)))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    be = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 1.0]; bmesh.ops.bevel(bm, geom=be, offset=.0035, segments=3, affect='EDGES', profile=.5)
    me = bpy.data.meshes.new('등판'); bm.to_mesh(me); bm.free(); me.materials.append(M['wood_c']); me.polygons.foreach_set('use_smooth', [True]*len(me.polygons)); o = link(bpy.data.objects.new('등판', me)); o.location = (-.185, 0, 0); obs.append(o)
    for s in (-1, 1):
        y = s*.165; obs.append(tube('의자다리', [(.17, y, .01), (.14, y, .378), (-.15, y, .378), (-.175, y, .52), (-.196, y, .74)], .010, M['steel'], .05)); obs.append(tube('의자뒷다리', [(-.13, y, .37), (-.20, y, .01)], .010, M['steel']))
    obs.append(tube('의자가로', [(-.17, -.165, .17), (-.17, .165, .17)], .008, M['steel'])); return obs
def group(name, obs):
    c = bpy.data.collections.new(name)
    for o in obs:
        for cc in list(o.users_collection): cc.objects.unlink(o)
        c.objects.link(o)
    return c
def inst(col, loc, rz=0):
    """가구 세트를 놓는다(메시는 공유, 물체는 따로 -> 물체별 색 차이)."""
    M = Matrix.Translation(loc) @ Matrix.Rotation(rz, 4, 'Z')
    for o in col.objects: d = bpy.data.objects.new(o.name, o.data); d.matrix_world = M @ o.matrix_basis; link(d)

# ------------------------------------------------------------ 교실
def room(M):
    T = .24; W = WY+T
    box('바닥', (X1-X0+.4, WY-Y1+.6, .05), ((X0+X1)/2, (WY+Y1)/2, -.025), M['floor'], .002); box('천장', (X1-X0+.4, WY-Y1+.6, .05), ((X0+X1)/2, (WY+Y1)/2, ZC+.025), M['ceil'], .002)
    box('뒷벽', (.2, WY-Y1+.6, ZC), (X0-.1, (WY+Y1)/2, ZC/2), M['wall'], .003); box('앞벽', (.2, WY-Y1+.6, ZC), (X1+.1, (WY+Y1)/2, ZC/2), M['wall'], .003); box('복도벽', (X1-X0, .2, ZC), ((X0+X1)/2, Y1-.1, ZC/2), M['wall'], .003)
    # 칠판(글자 없음)
    cy = -2.55; box('칠판', (.03, 3.8, 1.2), (X1-.03, cy, 1.55), M['board'], .004)
    for z in (.93, 2.17): box('칠판틀', (.05, 3.92, .05), (X1-.035, cy, z), M['wood_d'], .006)
    for y in (-1.94, 1.94): box('칠판틀', (.05, .05, 1.24), (X1-.035, cy+y, 1.55), M['wood_d'], .006)
    # 게시판(빈 초록 천 + 나무 테두리)
    box('게시판', (.02, .90, 1.10), (X1-.02, .52, 1.55), M['felt'], .004)
    for z in (.98, 2.12): box('게시판틀', (.04, 1.0, .045), (X1-.028, .52, z), M['wood_d'], .006)
    for y in (.045, .995): box('게시판틀', (.04, .045, 1.10), (X1-.028, y, 1.55), M['wood_d'], .006)
    box('분필받침', (.10, 3.8, .025), (X1-.06, cy, .90), M['wood_d'], .005); box('교탁', (.5, .75, .95), (X1-1.15, -2.2, .475), M['wood_d'], .012, 4)
    # 창가 벽: 아래벽 + 기둥 + 윗벽
    zs, zt = .80, 2.46; box('아래벽', (X1-X0, T, zs-.03), ((X0+X1)/2, WY+T/2, (zs-.03)/2), M['wains'], .003); box('윗벽', (X1-X0, T, ZC-zt), ((X0+X1)/2, WY+T/2, (ZC+zt)/2), M['wall'], .003)
    box('창턱', (X1-X0, T+.05, .03), ((X0+X1)/2, WY+T/2-.025, zs-.015), M['paint'], .006, 4)
    uw, pier = 1.72, .26; x = cfg['wx']-uw-pier; k = 0; xs = []
    while x-pier-uw > X0: x -= uw+pier
    while x < X1-.1:
        e = min(x+uw, X1-.02); xs.append((x, e)); window(M, x, e, zs, zt); a, b = e, min(e+pier, X1)
        if b-a > .02: box('기둥', (b-a, T, zt-zs), ((a+b)/2, WY+T/2, (zs+zt)/2), M['wall'], .008, 4)
        x += uw+pier
    if xs[0][0] > X0+.02: box('기둥', (xs[0][0]-X0, T, zt-zs), ((xs[0][0]+X0)/2, WY+T/2, (zs+zt)/2), M['wall'], .008, 4)
    # 커튼 봉
    tube('커튼봉', [(X0+.05, WY-.075, 2.56), (X1-.05, WY-.075, 2.56)], .011, M['steel']); return xs
def window(M, x0, x1, z0, z1):
    """페인트칠한 나무 창틀: 여닫이 두 짝, 작은 유리칸."""
    y = WY+.13; m = M['paint']; w = x1-x0; h = z1-z0; b = .0035
    for z in (z0+.02, z1-.02): box('창틀', (w, .10, .04), ((x0+x1)/2, y, z), m, b)
    for x in (x0+.02, x1-.02): box('창틀', (.04, .10, h-.08), (x, y, (z0+z1)/2), m, b)
    ix0, ix1, iz0, iz1 = x0+.04, x1-.04, z0+.04, z1-.04; sw = (ix1-ix0)/2+.02
    for k, (a, yy) in enumerate([(ix0, y-.021), (ix1-sw, y+.021)]):
        for x in (a+.0225, a+sw-.0225): box('창살', (.045, .034, iz1-iz0), (x, yy, (iz0+iz1)/2), m, b)
        for z in (iz0+.03, iz1-.0225): box('창살', (sw-.09, .034, .06 if z < 1.5 else .045), (a+sw/2, yy, z), m, b)
        box('창살', (.026, .030, iz1-iz0-.1), (a+sw/2, yy, (iz0+iz1)/2), m, b)
        lo, hi = iz0+.06, iz1-.045; n = 4
        for i in range(1, n): box('창살', (sw-.09, .030, .026), (a+sw/2, yy, lo+(hi-lo)*i/n), m, b)

# ------------------------------------------------------------ 커튼
def curtain(name, x0, x1, mat, seed, nx=260, nz=90):
    ob = mesh(name, curtain_v(0, x0, x1, seed, nx, nz), quads(nz, nx, False), mat); link(ob); ob['p'] = [x0, x1, seed, nx, nz]; return ob
def curtain_v(t, x0, x1, seed, nx, nz):
    """바람에 약하게 흔들리는 주름 커튼. 아래로 갈수록 더 움직인다. 5초 안에서 부드럽게 이어짐."""
    r = np.random.default_rng(int(seed)); u = np.linspace(0, 1, nx)[None, :]; w = np.linspace(0, 1, nz)[:, None]; z = 2.53-(2.53-.72)*w
    n = (x1-x0)/.088; ph = r.uniform(0, 6.28, 4); g = w**1.6
    fold = np.sin(2*np.pi*n*u+ph[0]+.8*np.sin(3*u*np.pi+ph[1])+.5*w*np.sin(5*u+ph[2])); amp = .020+.022*w
    sw = .017*np.sin(2*np.pi*.23*t+ph[3]*0+.6)+.006*np.sin(2*np.pi*.51*t+1.9); rip = .010*np.sin(2*np.pi*(.31*t-1.1*u)+ph[1])
    y = WY-.075+amp*fold+g*(.8*sw+rip)-.012*g; x = x0+(x1-x0)*u+.012*np.cos(2*np.pi*n*u+ph[0])*(.4+w)+g*(1.15*sw+.5*rip)+.02*w*(u-.5)
    return np.stack(np.broadcast_arrays(x, y, z+.004*np.sin(2*np.pi*n*u+ph[0])*w), -1).reshape(-1, 3)

# ------------------------------------------------------------ 빛
def world():
    w = bpy.data.worlds.new('하늘'); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; n = nt.nodes; L = nt.links; bg = n['Background']
    co = n.new('ShaderNodeTexCoord'); sp = n.new('ShaderNodeSeparateXYZ'); L.new(co.outputs['Generated'], sp.inputs[0])
    sky = n.new('ShaderNodeValToRGB'); L.new(sp.outputs[2], sky.inputs[0]); e = sky.color_ramp.elements; e[0].position = 0; e[0].color = (1.0, .82, .60, 1); e[1].position = .9; e[1].color = (.20, .33, .58, 1)
    for p, c in [(.12, (.95, .83, .66, 1)), (.30, (.72, .72, .70, 1)), (.55, (.38, .50, .68, 1))]: q = e.new(p); q.color = c
    # 해 쪽이 더 밝은 하늘
    sd = sun_dir(); dt = n.new('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; dt.inputs[1].default_value = sd; L.new(co.outputs['Generated'], dt.inputs[0])
    mr = n.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHERSTEP'; mr.inputs[1].default_value = .2; mr.inputs[2].default_value = 1; mr.inputs[3].default_value = .55; mr.inputs[4].default_value = 1.9; L.new(dt.outputs['Value'], mr.inputs[0])
    # 먼 나무: 어두운 초록 덩어리
    ns = n.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 7; ns.inputs['Detail'].default_value = 5; L.new(co.outputs['Generated'], ns.inputs['Vector'])
    h = n.new('ShaderNodeMath'); h.operation = 'MULTIPLY_ADD'; h.inputs[1].default_value = .42; h.inputs[2].default_value = -.085; L.new(ns.outputs[0], h.inputs[0]); lt = n.new('ShaderNodeMath'); lt.operation = 'SUBTRACT'; L.new(h.outputs[0], lt.inputs[0]); L.new(sp.outputs[2], lt.inputs[1])
    m2 = n.new('ShaderNodeMapRange'); m2.inputs[1].default_value = -.004; m2.inputs[2].default_value = .014; L.new(lt.outputs[0], m2.inputs[0])
    n2 = n.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 38; n2.inputs['Detail'].default_value = 4; L.new(co.outputs['Generated'], n2.inputs['Vector']); tr = n.new('ShaderNodeValToRGB'); L.new(n2.outputs[0], tr.inputs[0])
    tr.color_ramp.elements[0].position = .38; tr.color_ramp.elements[0].color = (.045, .06, .018, 1); tr.color_ramp.elements[1].position = .68; tr.color_ramp.elements[1].color = (.42, .36, .12, 1)
    mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; L.new(m2.outputs[0], mx.inputs[0]); L.new(sky.outputs[0], mx.inputs[6]); L.new(tr.outputs[0], mx.inputs[7]); L.new(mx.outputs[2], bg.inputs[0])
    st = n.new('ShaderNodeMath'); st.operation = 'MULTIPLY'; st.inputs[1].default_value = cfg['sky']; L.new(mr.outputs[0], st.inputs[0]); L.new(st.outputs[0], bg.inputs[1])
    w.cycles.sampling_method = 'MANUAL'; w.cycles.sample_map_resolution = 512
def sun_dir(): a, e = math.radians(cfg['sun_az']), math.radians(cfg['sun_el']); return Vector((math.cos(a)*math.cos(e), math.sin(a)*math.cos(e), math.sin(e)))
def lights(xs):
    s = bpy.data.lights.new('해', 'SUN'); s.energy = cfg['sun']; s.angle = math.radians(.6); s.color = (1, .77, .51); o = link(bpy.data.objects.new('해', s)); o.rotation_euler = sun_dir().to_track_quat('Z', 'Y').to_euler(); A['sun'] = o
    for a, b in xs:        # 창마다 빛 통로(portal): 하늘빛 노이즈 줄이기
        l = bpy.data.lights.new('창빛', 'AREA'); l.shape = 'RECTANGLE'; l.size = b-a; l.size_y = 1.66; l.cycles.is_portal = True; p = link(bpy.data.objects.new('창빛', l)); p.location = ((a+b)/2, WY+.23, 1.63); p.rotation_euler = (-math.pi/2, 0, 0)

PENROT = math.radians(-63)
def build(tex_dir):
    global TEX; TEX = tex_dir.rstrip('/')+'/'
    from PIL import Image; import os
    if not os.path.exists(TEX+'top_far.png'): Image.open(TEX+'top_col.png').resize((1300, 900), Image.LANCZOS).save(TEX+'top_far.png')
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    M = dict(steel=plain('쇠파이프', (150, 158, 150), .38, .0, .04, 60, .3), rubber=plain('고무발', (40, 38, 36), .8), bin=plain('서랍', (120, 126, 118), .5, 0, .05), wood_c=wood_far('의자나무', (.95, .86, .74, 1), .4), wood_t=wood_far('책상나무', (1, .97, .92, 1), .36),
             wood_d=wood_far('진한나무', (.62, .48, .38, 1), .45), board=plain('칠판', (38, 72, 56), .6, 0, .12, 3), felt=plain('게시판천', (104, 132, 96), .95, 0, .08, 40), wall=plain('벽', (226, 214, 188), .85, 0, .03, 4), ceil=plain('천장', (232, 226, 210), .9), wains=plain('징두리', (168, 178, 150), .55, 0, .04, 6), paint=plain('창틀칠', (228, 222, 204), .5, 0, .05, 25), floor=wood_far('마루', (.60, .47, .36, 1), .32, .8))
    H = hero_top(hero_mat()); H.location = (0, 0, ZT); H.rotation_euler = (0, 0, math.radians(cfg['desk_rot']))
    for o in desk_frame(M): o.matrix_world = Matrix.Rotation(H.rotation_euler.z, 4, 'Z') @ o.matrix_basis
    p = pencil(); p.parent = H; p.location = (C.PEN[0]/1000, C.PEN[1]/1000, .00352); p.rotation_euler = (math.radians(30), 0, PENROT); crumbs(H)
    D = group('책상세트', desk_frame(M, top=M['wood_t'])); K = group('의자세트', chair(M)); r = np.random.default_rng(4)
    for i in range(4):
        for j in range(5):
            x, y = .98*(i), -1.18*j
            if i or j: inst(D, (x+r.normal(0, .015), y+r.normal(0, .02), 0), r.normal(0, .02))
            if i or j: inst(K, (x-.26+r.normal(0, .025), y+r.normal(0, .025), 0), r.normal(0, .05))
    xs = room(M); cl = cloth_mat(); A['cur'] = [curtain('커튼1', *cfg['cur'], cl, 1)]
    for i, (a, b) in enumerate(xs):
        if a > 1.5: A['cur'].append(curtain(f'커튼{i+2}', a-.10, a+.30, cl, 5+i, 160, 40)); 
    world(); lights(xs)
    c = bpy.data.cameras.new('카메라'); co = link(bpy.data.objects.new('카메라', c)); sc.camera = co; A['cam'] = co; c.lens = cfg['lens']; c.clip_start = .005; c.dof.use_dof = True; c.dof.aperture_fstop = cfg['fstop']; c.dof.aperture_blades = 9; c.dof.aperture_rotation = .2; A['pen'] = p; A['H'] = H
    set_frame(0); return sc
def cam_base():
    y, p = math.radians(cfg['yaw']), math.radians(cfg['pitch']); d = Vector((math.cos(y)*math.cos(p), math.sin(y)*math.cos(p), math.sin(p))); return Vector(cfg['cam']), d
def set_frame(t, dur=5.0):
    """t초의 카메라·커튼 위치."""
    pos, d = cam_base(); f = cfg['push']*(t/dur); h = Vector((d.x, d.y, 0)).normalized(); co = A['cam']; co.location = pos+h*f; co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); bpy.context.view_layer.update()
    tgt = A['pen'].matrix_world @ Vector((-.004, 0, .003)); fo = (tgt-co.location).dot(d); co.data.dof.focus_distance = cfg['focus'] or fo
    for o in A['cur']:
        x0, x1, s, nx, nz = o['p']; v = curtain_v(t, x0, x1, s, int(nx), int(nz)); o.data.vertices.foreach_set('co', v.astype('f').ravel()); o.data.update()
def settings(sc, w, h, spp, thr=.02):
    sc.render.engine = 'CYCLES'; y = sc.cycles; y.device = 'CPU'; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100; sc.render.threads_mode = 'AUTO'
    y.samples = spp; y.use_adaptive_sampling = True; y.adaptive_threshold = thr; y.adaptive_min_samples = max(8, spp//4); y.max_bounces = 5; y.diffuse_bounces = 3; y.glossy_bounces = 3; y.transmission_bounces = 2; y.transparent_max_bounces = 6; y.caustics_reflective = False; y.caustics_refractive = False
    y.sample_clamp_indirect = 4; y.sample_clamp_direct = 0; y.use_light_tree = False; y.blur_glossy = .5; y.use_denoising = True; y.denoiser = 'OPENIMAGEDENOISE'; y.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; y.denoising_prefilter = 'ACCURATE'
    sc.render.use_persistent_data = True; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = cfg['expo']; sc.render.image_settings.file_format = 'PNG'; sc.render.film_transparent = False
