"""깜빡임 재기: 이웃 3장을 움직임에 맞춘 뒤 남는 밝기 떨림(8비트 0~255 기준). 먼지는 빼고 잰다.
사용: python flicker.py out=out/final kind=b|g start=0 end=120 step=1"""
import sys, numpy as np, cv2; from smooth import *
a = dict(out='out/final', kind='g', start=0, end=120, step=1)
for k in sys.argv[1:]: k, v = k.split('=', 1); a[k] = type(a[k])(v)
o = D+a['out']+'/'; L = lru_cache(4)(lambda f: load(o+f'b_{f:04d}.exr') if a['kind'] == 'b' else np.load(o+f'g_{f:04d}.npy').astype('f')); fine, coarse, acc = [], [], 0
for f in range(a['start']+a['step'], a['end']-a['step'], a['step']):
    c, p, q = L(f), L(f-a['step']), L(f+a['step']); g = gray(c); t = lambda x: tone(x).mean(2)*255
    r = t(c)-.5*(t(warp(p, flow(g, gray(p))))+t(warp(q, flow(g, gray(q))))); b = cv2.resize(r, (r.shape[1]//16, r.shape[0]//16), interpolation=cv2.INTER_AREA)
    fine.append(np.percentile(np.abs(r), [50, 95])); coarse.append(np.percentile(np.abs(b), [50, 95, 99.5])); acc = acc+np.abs(b)
fine, coarse, acc = np.array(fine), np.array(coarse), acc/len(fine); y, x = np.unravel_index(acc.argmax(), acc.shape)
print(f"[flicker {a['kind']}] {len(fine)}장 | 점 떨림 중간 {fine[:,0].mean():.2f} 상위5% {fine[:,1].mean():.2f} | 덩어리(16px) 중간 {coarse[:,0].mean():.2f} 상위5% {coarse[:,1].mean():.2f} 최악 {coarse[:,2].max():.2f} | 제일 심한 곳 x={x*16} y={y*16} ({acc.max():.2f})")
cv2.imwrite(o+f"flicker_{a['kind']}.png", cv2.applyColorMap(np.clip(cv2.resize(acc, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)*50, 0, 255).astype('u1'), cv2.COLORMAP_INFERNO))
