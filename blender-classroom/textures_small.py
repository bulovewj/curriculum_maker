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
# ---------- 옆면: 합판 층 ----------
SP, ZP = 5, 12; w, h = int(PERIM*SP), int(TH*ZP); z = ((np.arange(h)+.5)/ZP)[:, None]; N = lambda a, b, s: noise(a, b, s, w, h)
zz = z+.13*N(260, 400, 71)+.05*N(60, 60, 72); b = np.concatenate([[0, .95], .95+np.cumsum(np.full(12, 1.5+.0)*np.random.default_rng(3).uniform(.86, 1.14, 12))])
idx = np.clip(np.searchsorted(b, zz.ravel()).reshape(zz.shape)-1, 0, 13); odd = idx % 2 == 1
lay = np.random.default_rng(5).uniform(-.07, .07, 14)[idx]
lg = S(200, 156, 104)*(1+.10*N(120, 2, 73)+.05*N(500, 8, 74)+lay)[..., None]; eg = S(150, 104, 64)*(1+.13*N(2.2, 5, 75)+.06*N(40, 30, 76)+lay)[..., None]
side = np.where(odd[..., None], eg, lg)
gl = np.min(np.abs(zz[..., None]-b[None, None, 1:]), -1); side = lerp(side, S(70, 44, 28), (1-smooth(.03, .16, gl))*.7)
r = np.random.default_rng(77); void = np.zeros((h, w), 'f')
for _ in range(9):
    k = r.integers(3, 12); x = int(r.uniform(0, w-80)); l = int(r.uniform(2, 9)*SP); void[int((b[k]+.15)*ZP):int((b[k+1]-.15)*ZP), x:x+l] = 1
void = smooth(.35, .75, blur(void, 2.2)+.10*N(5, 4, 83)); side = lerp(side, S(34, 22, 15), void*.9)
gm = np.clip(.18+.22*N(200, 60, 78)+.12*N(30, 18, 79), 0, .7); side = lerp(side, S(86, 58, 38), gm*.45)
sv(side, 'side_col.png'); sv(np.clip(.5+.08*N(90, 40, 80)+.12*odd, .3, .85), 'side_rgh.png')
sh = -.03*(1-smooth(.02, .2, gl))-.35*void-.015*odd+.01*N(120, 2, 81)*(~odd)+.012*N(3, 5, 82)*odd
Image.fromarray((np.clip((sh+.5)/.6, 0, 1)*65535).astype('u2')).save('tex/side_hgt.png'); log('옆면 저장')

# ---------- 연필: 옆면 펼친 그림 (가로=길이 46mm, 세로=둘레) ----------
Lp = 46.0; Q = 40; w, h = int(Lp*Q), 960; N = lambda a, b, s: noise(a, b, s, w, h)
xx = ((np.arange(w)+.5)/Q)[None, :]; th = ((np.arange(h)+.5)/h*2*np.pi)[:, None]
def rhex(th): a = (th+np.pi/6) % (np.pi/3)-np.pi/6; return np.minimum(3.5/np.cos(a), 3.5+.36+.0*a)
rc = .32+(xx)*np.tan(np.radians(11.5)); ap = 3.55
sd = (rc-rhex(th))+.045*N(60, 40, 91)+.012*N(9, 9, 92)                    # >0 이면 칠한 몸통
ridge = np.exp(-(((th % (np.pi/3))-np.pi/6)/.10)**2)                     # 육각 능선
chipm = smooth(1.55, 1.75, 1.15*ridge+.62*N(60, 26, 93)+.3*N(14, 10, 94)); chipm = np.maximum(chipm, smooth(2.5, 2.7, N(24, 20, 95)))
r = np.random.default_rng(96)
endw = smooth(Lp-1.0, Lp-.2, xx+.5*N(20, 26, 97)); chipm = np.maximum(chipm, endw)
wood = S(214, 170, 118)*(1+.07*N(150, 3, 98)+.05*N(40, 60, 99))[..., None]; wood = lerp(wood, S(120, 100, 84), np.clip(.45*smooth(9, 2, xx)+.12*N(60, 40, 100), 0, .7)*1.0)
paint = S(52, 116, 94)*(1+.05*N(80, 50, 101))[..., None]
pm = smooth(0, .035, sd); g2 = smooth(1.12, 1.02, rc+.03*N(20, 20, 102))*np.ones((h, 1))
pcol = lerp(wood, paint, pm*(1-chipm)); pcol = lerp(pcol, S(150, 118, 84), pm*chipm*.55); pcol = lerp(pcol, S(44, 43, 46), g2)
sv(pcol, 'pen_col.png'); sv(np.clip(.62-.36*pm*(1-chipm)-.24*g2+.03*N(50, 50, 103), .15, .9), 'pen_rgh.png')
ph = .055*pm*(1-chipm)+.012*N(200, 3, 104)*(1-pm)*(1-g2)+.01*N(5, 40, 105)*(1-pm)-.008*np.clip(N(90, 5, 106)-1.5, 0, 2)
Image.fromarray((np.clip((ph+.5)/.6, 0, 1)*65535).astype('u2')).save('tex/pen_hgt.png'); log('연필 저장')
