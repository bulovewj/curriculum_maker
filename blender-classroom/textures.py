import numpy as np, sys, time
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from common import *
P = 10; W, H = int(LY*P), int(LX*P); T0 = time.time()
def log(*a): print(f'{time.time()-T0:5.1f}s', *a, flush=True)
def noise(sx, sy, seed, w=W, h=H):
    r = np.random.default_rng(seed); a = r.standard_normal((int(h/sy)+5, int(w/sx)+5)).astype('f')
    b = np.asarray(Image.fromarray(a).resize((int(a.shape[1]*sx), int(a.shape[0]*sy)), Image.BICUBIC))
    oy, ox = int(1.5*sy), int(1.5*sx); b = b[oy:oy+h, ox:ox+w]; return b/b.std()
def lerp(a, b, t): return a+(b-a)*t[..., None]
def canvas(): im = Image.new('F', (W, H), 0); return im, ImageDraw.Draw(im)
def px(lx, ly): return ((np.asarray(ly)+LY/2)*P, (np.asarray(lx)+LX/2)*P)   # (열, 행)
def blur(a, s): return ndi.gaussian_filter(a, s, truncate=3)

sv = lambda a, n: Image.fromarray((np.clip(a, 0, 1)*255+.5).astype('u1')).save('tex/'+n, compress_level=2)
S = lambda *v: np.array(v, 'f')/255
g = ((np.arange(W)+.5)/P-LY/2)[None, :].astype('f'); c = ((np.arange(H)+.5)/P-LX/2)[:, None].astype('f')
# ---------- 나뭇결: 나이테 원통을 비스듬히 잘라낸 무늬 ----------
n_leaf = noise(2600, 1400, 1); n_slow = noise(1500, 900, 2); n_mid = noise(420, 70, 3); n_fine = noise(160, 9, 4)
early = np.zeros((H, W), 'f'); ring = np.zeros((H, W), 'f'); tone = np.zeros((H, W), 'f')
for i, (lo, hi, c0, dep, sp, tn) in enumerate([(-230, -92, -168, 46, 3.6, .02), (-92, 66, -38, 38, 4.1, -.05), (66, 230, 171, 60, 3.3, .05)]):
    a, b = max(0, int((lo+LX/2)*P)), min(H, int((hi+LX/2)*P)); sl = slice(a, b)
    cc = c[sl]-c0+10*n_slow[sl]+3.0*np.sin(g/140+i*2)
    dd = dep+15*n_leaf[sl]
    r = np.sqrt(cc**2+dd**2)+.55*n_mid[sl]+.12*n_fine[sl]
    q = r/sp; rr = np.random.default_rng(50+i).random(400)
    q = q+.5*np.interp(q, np.arange(0, 400, 3), np.random.default_rng(60+i).standard_normal(134))
    f = q-np.floor(q); k = rr[np.clip(np.floor(q).astype(int), 0, 399)]
    ring[sl] = f**2.4*(1-smooth(.9, 1, f))*(.55+.75*k); early[sl] = 1-smooth(.25, .5, f); tone[sl] = tn
    if a > 0: tone[a-1:a+2] -= .35      # 무늬목 이음선
log('나이테')
fib = .6*noise(700, 5, 5)+.4*noise(260, 2.2, 6)
r = np.random.default_rng(8); im, d = canvas(); n = 210000
yy = r.uniform(0, H-1, n); xx = r.uniform(0, W-1, n); keep = r.random(n) < (.10+.9*early[yy.astype(int), xx.astype(int)])
L = r.gamma(2.2, 13, n)+5; st = r.uniform(.35, 1, n); tl = r.normal(0, .012, n)
for x, y, l, s, t in zip(xx[keep], yy[keep], L[keep], st[keep], tl[keep]): d.line([(x-l/2, y-l*t), (x+l/2, y+l*t)], fill=float(s), width=1)
pores = blur(np.asarray(im).copy(), (.6, 1.4)); pores = np.clip(pores*1.6, 0, 1); log('물관')

# ---------- 가장자리 거리와 닳음 ----------
ax, ay = np.abs(c)-A, np.abs(g)-B
ed = -(np.hypot(np.maximum(ax, 0), np.maximum(ay, 0))+np.minimum(np.maximum(ax, ay), 0)-RC)   # 안쪽으로 거리(mm)
corner = np.exp(-((np.hypot(np.abs(c)-LX/2, np.abs(g)-LY/2))/42)**2)
wn = .55*noise(90, 45, 9)+.45*noise(26, 12, 10)
we = .6*noise(75, 75, 109)+.45*noise(24, 24, 110)+.3*noise(9, 7, 111)+.35*wn
wear = (1-smooth(0, 1, (ed-(3.6+8*corner)-2.2*we)/(2.2+1.6*np.abs(we))))*(.72+.28*smooth(-1, .6, noise(200, 200, 112)))
arm = smooth(-128, -205, c)*smooth(-.2, 1.3, .8*noise(620, 330, 13)+.45*wn+.35)          # 팔이 닿아 칠이 벗겨진 곳
patch = smooth(1.55, 2.3, .75*noise(300, 130, 14)+.6*wn)
wear = np.clip(np.maximum(wear, .85*np.maximum(arm*.8, patch*.7)), 0, 1).astype('f'); log('닳음')

# ---------- 흠집 ----------
PX, PY = PEN
def fp(s, f): return PX+s*.545+f*.839, PY-s*.839+f*.545
def curve(r, x, y, ang, ln, bend, n=14):
    t = np.linspace(0, 1, n); a = ang+bend*t+.02*np.cumsum(r.standard_normal(n))
    return np.stack([x+np.cumsum(np.cos(a))*ln/n, y+np.cumsum(np.sin(a))*ln/n], 1)
def strokes(seed, n, len_mm, wid, smin, smax, angs=None):
    r = np.random.default_rng(seed); im, d = canvas()
    for _ in range(n):
        ang = r.uniform(0, 2*np.pi) if angs is None or r.random() < .35 else r.normal(angs, .35)
        p = curve(r, r.uniform(0, W), r.uniform(0, H), ang, r.gamma(2, len_mm/2)*P, r.normal(0, .25)); s = r.uniform(smin, smax)
        w = int(r.integers(wid[0], wid[1]+1))
        for k in range(len(p)-1):
            e = np.sin(np.pi*(k+.7)/len(p))**.5; d.line([tuple(p[k]), tuple(p[k+1])], fill=float(s*e*r.uniform(.6, 1)), width=w)
    return np.asarray(im).copy()
hair = blur(strokes(31, 5200, 22, (1, 1), .2, .9), .55)*1.5
med = blur(strokes(32, 240, 26, (2, 3), .3, 1, .3), .8)
deep_raw = strokes(33, 26, 30, (4, 7), .5, 1)
im = Image.fromarray(deep_raw); d = ImageDraw.Draw(im); r = np.random.default_rng(35)
for s0, f0, s1, f1, w, st in [(-52, 6, -20, -13, 5, 1), (-90, -10, -58, 4, 4, .8), (66, -14, 104, -2, 6, 1), (28, 8, 46, 26, 5, .9), (96, 4, 112, 24, 5, .9), (-30, -22, 22, -26, 4, .8), (-110, 8, -84, 22, 5, .9), (80, 30, 124, 24, 4, .8)]:   # 초점면 위 흠집
    q = np.linspace(0, 1, 24); e = np.cumsum(r.normal(0, .10, 24)); x, y = fp(s0+(s1-s0)*q+e, f0+(f1-f0)*q+e*.6); p = np.stack(px(x, y), 1)
    for k in range(23): d.line([tuple(p[k]), tuple(p[k+1])], fill=float(st*np.sin(np.pi*(k+.8)/24.6)**.5), width=w)
deep_raw = np.asarray(im).copy(); deep = blur(deep_raw, 1.6); rim = np.clip(blur(deep_raw, 5)-deep*.6, 0, 1)
r = np.random.default_rng(34); dent = np.zeros((H, W), 'f')
for _ in range(120):
    x, y, s, h = r.uniform(20, W-20), r.uniform(20, H-20), r.uniform(3, 13), r.uniform(.2, 1)
    R = int(s*3); x0, y0 = int(x)-R, int(y)-R; X, Y = np.meshgrid(np.arange(2*R), np.arange(2*R)); e = r.uniform(.5, 1)
    m = h*np.exp(-(((X-R)/s)**2+((Y-R)/(s*e))**2)); a0, b0 = max(0, y0), max(0, x0)
    sub = dent[a0:y0+2*R, b0:x0+2*R]; sub[:] = np.maximum(sub, m[a0-y0:a0-y0+sub.shape[0], b0-x0:b0-x0+sub.shape[1]])
log('흠집')

# ---------- 연필 자국 (글자처럼 보이는 모양은 넣지 않음) ----------
r = np.random.default_rng(41); im, d = canvas(); PX, PY = PEN
def pline(pts, s, w):
    for k in range(len(pts)-1): d.line([tuple(pts[k]), tuple(pts[k+1])], fill=float(np.clip(s*r.uniform(.75, 1.1), 0, 1)), width=w)
def seg(x0, y0, x1, y1, s, w, wob=.12, n=40):
    t = np.linspace(0, 1, n); q = np.cumsum(r.normal(0, wob, (n, 2)), 0); a, b = px(x0+(x1-x0)*t+q[:, 0], y0+(y1-y0)*t+q[:, 1]); pline(np.stack([a, b], 1), s, w)
def zig(cx, cy, lw, lh, ang, n, s, w):
    k = np.arange(n); u = (k/n-.5)*lw+r.normal(0, .35, n); v = np.where(k % 2, .5, -.5)*lh*(1+r.normal(0, .13, n)); ca, sa = np.cos(ang), np.sin(ang)
    pts = np.stack(px(cx+u*ca-v*sa, cy+u*sa+v*ca), 1); f = []
    for a, b in zip(pts[:-1], pts[1:]):
        for t in np.linspace(0, 1, 6)[:-1]: f.append(a+(b-a)*t+r.normal(0, .5, 2))
    pline(np.array(f), s, w)
# 초점면 위(화면에서 또렷한 자리)에 남긴 자국. f=카메라 쪽 앞뒤, s=화면 오른쪽
def fl(s0, f0, s1, f1, st, w): seg(*fp(s0, f0), *fp(s1, f1), st, w, .05)
def hatch(s, f, L, D, ang, n, st, w):          # 색칠하듯 문지른 평행선 (지그재그는 낮은 각도에서 글자처럼 보여 쓰지 않음)
    for k in range(n):
        q = (k/(n-1)-.5)*D+r.normal(0, .25); a = ang+r.normal(0, .05); l = L*r.uniform(.75, 1.1)/2; o = r.normal(0, 1.4)
        x, y = s-q*np.sin(ang)+o*np.cos(ang), f+q*np.cos(ang)+o*np.sin(ang); fl(x-l*np.cos(a), y-l*np.sin(a), x+l*np.cos(a), y+l*np.sin(a), st*r.uniform(.7, 1.05), w)
hatch(54, -7, 27, 24, .55, 30, 1, 6); hatch(52, -4, 20, 18, .95, 16, .8, 5); hatch(96, 14, 24, 17, .38, 20, .9, 5); hatch(-70, -16, 26, 20, .4, 22, .95, 6)
fl(-76, -24, 100, 6, .95, 6); fl(-70, -29, 102, 0, .7, 5); fl(26, -34, 64, 50, .95, 6); fl(-40, 26, 34, 42, .8, 5); fl(78, -22, 98, 14, .9, 6); fl(-22, -14, 8, -20, .9, 7); fl(-100, -4, -46, 12, .8, 6); fl(36, 22, 118, 8, .9, 6)
hatch(-60, 90, 30, 24, .6, 24, .8, 5); hatch(20, 120, 34, 22, .35, 24, .7, 5)
seg(PX-62, PY+18, PX+74, PY+92, .55, 4, .03); seg(PX-55, PY+25, PX+90, PY+101, .35, 4, .03); seg(PX+20, PY-118, PX+66, PY+30, .5, 4, .03)
for _ in range(26):
    x, y, a, l = r.uniform(-200, 200), r.uniform(-300, 300), r.uniform(0, 6.28), r.gamma(2, 14); seg(x, y, x+l*np.cos(a), y+l*np.sin(a), r.uniform(.2, .6), int(r.integers(3, 6)), .1)
for _ in range(20):
    x, y, a, l = PX+r.normal(10, 38), PY+r.normal(25, 42), r.uniform(0, 6.28), r.gamma(2, 6); seg(x, y, x+l*np.cos(a), y+l*np.sin(a), r.uniform(.3, .75), int(r.integers(3, 6)), .1)
for cx, cy, R, a0, a1, s in [(PX+70, PY+20, 46, 2.2, 4.4, .42), (40, 60, 60, 0, 2.4, .35)]:
    t = np.linspace(a0, a1, 60); pline(np.stack(px(cx+R*np.cos(t), cy+R*np.sin(t)), 1), s, 4)
raw = blur(np.asarray(im).copy(), .9)
erase = np.exp(-((c-(PX+52))/20)**2-((g-(PY+2))/30)**2)+np.exp(-((c-(PX-30))/16)**2-((g-(PY+44))/24)**2); erase = np.clip(erase*(1+.25*wn), 0, 1)   # 지우개로 문지른 자리
tooth = .5+.28*noise(14, 3, 42)+.22*noise(3, 2, 43)
gr = np.clip(raw*1.7-np.clip(tooth, 0, 1)*.55, 0, 1)*(1-.8*erase)*(1-.7*pores)
smudge = np.clip(blur(raw, (26, 34))*1.5*(1+.4*noise(240, 30, 44))+.30*erase*(1+.5*noise(120, 24, 45)), 0, 1); log('연필')

# ---------- 합치기 ----------
v = np.clip(.16+.72*ring+.055*fib+.05*n_mid*.5, 0, 1)
col = lerp(S(192, 150, 102), S(120, 80, 48), v)
col *= (1+tone+.045*noise(900, 260, 15)+.03*fib)[..., None]
col = lerp(col, S(84, 50, 28), pores*.55)
rawwood = lerp(S(202, 168, 124), S(150, 112, 76), np.clip(v*.9, 0, 1))*(1+.06*wn)[..., None]
col = lerp(col, rawwood, wear*.72)
edge_dirt = np.clip(4*wear*(1-wear), 0, 1)*smooth(-.2, 1.2, wn)
grime = np.clip(.35*edge_dirt+.45*wear*pores+.75*deep*.8+.35*med*.7+.4*smooth(.3, 1, dent)*.6, 0, 1)
col = lerp(col, S(66, 45, 30), grime)
col = lerp(col, S(224, 190, 142), np.clip(hair*.22+rim*.25, 0, .5))
col = lerp(col, S(112, 100, 88), smudge*.42); col = lerp(col, S(52, 51, 54), gr*.92)
rough = .27+.05*noise(700, 420, 16)+.035*noise(60, 34, 17)+.27*wear+.10*hair+.12*smudge+.07*pores; rough = rough+(.40-rough)*gr*.6
hgt = -.040*pores-.020*hair-.065*med-.15*deep+.035*rim-.20*dent-.018*wear*(1+.5*wn)-.012*ring+.0018*noise(34, 26, 18)+.0035*noise(170, 120, 19)-.012*gr
log('높이 범위', hgt.min(), hgt.max())
sv(col, 'top_col.png'); sv(np.clip(rough, .16, .85), 'top_rgh.png')
Image.fromarray((np.clip((hgt+.5)/.6, 0, 1)*65535).astype('u2')).save('tex/top_hgt.png', compress_level=2); log('상판 저장')

