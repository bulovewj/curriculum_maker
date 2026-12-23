"""한 장 걸러 렌더한 장면의 사이 장면을 움직임에 맞춰 채움(먼지는 매 프레임 따로 그리므로 영향 없음). 사용: python fill.py out=out/cloud"""
from smooth import *
a = dict(out='out/cloud', end=120)
for k in sys.argv[1:]: k, v = k.split('=', 1); a[k] = type(a[k])(v)
o = D+a['out']+'/'
for f in range(1, a['end'], 2):
    n = o+f'g_{f:04d}.npy'
    if f+1 < a['end'] and not os.path.exists(n):
        p, q = (np.load(o+f'g_{k:04d}.npy').astype('f') for k in (f-1, f+1)); A, B = gray(p), gray(q)
        np.save(n, (.5*(np.maximum(warp(p, -.5*flow(A, B)), 0)+np.maximum(warp(q, -.5*flow(B, A)), 0))).astype('f2')); print('[fill]', f, flush=True)
    v = o+f'v_{f:04d}.npy'
    if f+1 < a['end'] and not os.path.exists(v): np.save(v, (.5*(load(o+f'v_{f-1:04d}.exr')+load(o+f'v_{f+1:04d}.exr'))).astype('f2'))
