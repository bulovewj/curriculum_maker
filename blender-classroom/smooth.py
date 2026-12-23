"""깜빡임 줄이기: 앞뒤 2장씩을 화면 움직임에 맞춰 겹쳐 평균. 다른 부분(그림자 이동 등)은 섞지 않음.
사용: python smooth.py out=out/final start=0 end=120 step=1  -> g_0000.npy"""
import sys, os, numpy as np, cv2
D = os.path.dirname(os.path.abspath(__file__))+'/'; sys.path.insert(0, D)
from functools import lru_cache
import bpy
def load(path):
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w*h*4, 'f'); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)[::-1, :, :3].copy()
def tone(a): return np.log2(1+np.clip(a, 0, 8)*8)/6          # 눈에 보이는 밝기에 가까운 눈금
def gray(a): return (np.clip(tone(a).mean(2), 0, 1)*255).astype('u1')
def flow(a, b):
    f = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); return cv2.GaussianBlur(f.calc(a, b, None), (0, 0), 6)
def warp(img, fl):
    h, w = fl.shape[:2]; X, Y = np.meshgrid(np.arange(w, dtype='f'), np.arange(h, dtype='f')); return cv2.remap(img, X+fl[..., 0], Y+fl[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
if __name__ == '__main__':
    a = dict(out='out/final', start=0, end=120, step=1, last=120)
    for k in sys.argv[1:]: k, v = k.split('=', 1); a[k] = type(a[k])(v)
    o = D+a['out']+'/'; get = lru_cache(7)(lambda f: load(o+f'b_{f:04d}.exr')); G = lru_cache(7)(lambda f: gray(get(f)))
    for f in range(a['start'], a['end'], a['step']):
        n = o+f'g_{f:04d}.npy'
        if os.path.exists(n): continue
        c = get(f); tc = tone(c); s = c.copy(); W = np.ones(c.shape[:2]+(1,), 'f')
        for k, wt in ((-2, .7), (-1, .9), (1, .9), (2, .7)):
            q = f+k*a['step']
            if not (0 <= q < a['last'] and os.path.exists(o+f'b_{q:04d}.exr')): continue
            x = np.maximum(warp(get(q), flow(G(f), G(q))), 0); d = cv2.GaussianBlur(np.abs(tone(x)-tc).max(2), (0, 0), 1.5); w = (wt*np.exp(-(d/.022)**2))[..., None]; s += x*w; W += w
        np.save(n, (s/W).astype('f2')); print('[smooth]', f, '평균 겹침 %.2f장' % W.mean(), flush=True)
