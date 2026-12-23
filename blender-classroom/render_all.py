"""영상 전체 렌더. 서버(CPU)·맥(METAL) 공용, 중단돼도 이어서 가능.
사용: python render_all.py mode=beauty|vol|comp w=1920 h=1080 spp=32 dev=METAL out=out/final start=0 end=120 step=1"""
import sys, os, time, bpy, numpy as np
D = os.path.dirname(os.path.abspath(__file__))+'/'; sys.path.insert(0, D); import scene as S, passes as P
FPS, NF = 24, 120
def device(sc, dev):
    if dev == 'CPU': return
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = dev; p.get_devices()
    for d in p.devices: d.use = d.type == dev
    on = [d.name for d in p.devices if d.use]; print('사용 장치:', on, flush=True); assert on, dev+' 장치 없음'
    sc.cycles.device = 'GPU'; sc.cycles.denoising_use_gpu = True
if __name__ == '__main__':
    a = dict(mode='beauty', w=1920, h=1080, spp=32, dev='CPU', out='out/final', start=0, end=NF, step=1, thr=.02, seed=1, crop='')
    for k in sys.argv[1:]: k, v = k.split('=', 1); a[k] = type(a[k])(v)
    sc = S.build(D+'tex'); w, h, m = a['w'], a['h'], a['mode']; o = D+a['out']+'/'; os.makedirs(o, exist_ok=True)
    if m == 'vol': S.settings(sc, w//2, h//2, a['spp'], .01); P.to_volume(sc)
    else: S.settings(sc, w, h, a['spp'], a['thr'])
    if m != 'comp': device(sc, a['dev']); P.exr(sc)
    else: mt = P.motes()
    if a['crop']:      # 일부만 렌더: 왼쪽,오른쪽,위,아래(0~1)
        r = sc.render; r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x, y0, y1 = [float(q) for q in a['crop'].split(',')]; r.border_min_y, r.border_max_y = 1-y1, 1-y0
    for f in range(a['start'], a['end'], a['step']):
        n = {'beauty': f'b_{f:04d}.exr', 'vol': f'v_{f:04d}.exr', 'comp': f'c_{f:04d}.png'}[m]
        if os.path.exists(o+n): continue
        t = time.time(); S.set_frame(f/FPS); sc.cycles.seed = f*7+1 if a['seed'] else 1; tmp = o+'tmp_'+n
        if m == 'comp':
            g = o+f'g_{f:04d}.npy'; b = np.load(g).astype('f') if os.path.exists(g) else P.load(o+f'b_{f:04d}.exr')
            if b.shape[:2] != (h, w): import cv2; b = np.maximum(cv2.resize(b, (w, h), interpolation=cv2.INTER_CUBIC), 0); b = np.maximum(b+.45*(b-cv2.GaussianBlur(b, (0, 0), 1.2)), b*.6)   # 확대 후 살짝 또렷하게
            q = o+f'v_{f:04d}.npy'; vv = np.load(q).astype('f') if os.path.exists(q) else P.load(o+f'v_{f:04d}.exr')
            P.save_png(P.combine(b, vv, P.dust(sc, mt, f/FPS, w, h)), tmp, sc)
        else: sc.render.filepath = tmp; bpy.ops.render.render(write_still=True)
        os.replace(tmp, o+n); print(f'[{m}] {f} {time.time()-t:.1f}s', flush=True)
