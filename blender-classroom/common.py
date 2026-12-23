"""공통 치수(단위 mm)와 책상 상판 둘레 함수. 책상 좌표: lx=앞뒤(450), ly=좌우(650)."""
import numpy as np
LX, LY = 450.0, 650.0          # 상판 깊이, 너비
TH = 20.0                      # 상판 두께
RC = 22.0                      # 모서리(평면) 반지름
PEN = (-106.0, -196.0)          # 몽당연필 중심 (lx, ly)

A, B = LX/2-RC, LY/2-RC
SEG = [2*B, np.pi/2*RC, 2*A, np.pi/2*RC, 2*B, np.pi/2*RC, 2*A, np.pi/2*RC]
CUM = np.concatenate([[0], np.cumsum(SEG)])
PERIM = CUM[-1]

def perim(s):
    """둘레 길이 s -> (x, y, nx, ny). 앞(-x) 변에서 시작."""
    s = np.asarray(s, float) % PERIM
    x = np.zeros_like(s); y = np.zeros_like(s); nx = np.zeros_like(s); ny = np.zeros_like(s)
    # 0:-x변(y -B->B) 1:모서리 2:+y변(x -A->A) 3 4:+x변 5 6:-y변 7
    corners = {1: (-A, B, np.pi), 3: (A, B, np.pi/2), 5: (A, -B, 0.0), 7: (-A, -B, -np.pi/2)}
    for i in range(8):
        m = (s >= CUM[i]) & (s < CUM[i+1]); t = s[m]-CUM[i]
        if i == 0: x[m], y[m], nx[m], ny[m] = -LX/2, -B+t, -1, 0
        elif i == 2: x[m], y[m], nx[m], ny[m] = -A+t, LY/2, 0, 1
        elif i == 4: x[m], y[m], nx[m], ny[m] = LX/2, B-t, 1, 0
        elif i == 6: x[m], y[m], nx[m], ny[m] = A-t, -LY/2, 0, -1
        else:
            cx, cy, a0 = corners[i]; a = a0-t/RC
            nx[m], ny[m] = np.cos(a), np.sin(a)
            x[m], y[m] = cx+RC*nx[m], cy+RC*ny[m]
    return x, y, nx, ny

def noise1d(s, cell, seed):
    """둘레를 한 바퀴 도는 부드러운 1차원 잡음(표준편차 1 근처)."""
    n = max(4, int(round(PERIM/cell))); r = np.random.default_rng(seed).standard_normal(n)
    p = (np.asarray(s) % PERIM)/PERIM*n; i = np.floor(p).astype(int); f = p-i; f = f*f*(3-2*f)
    return r[i % n]*(1-f)+r[(i+1) % n]*f

CORNER_S = [(CUM[i]+CUM[i+1])/2 for i in (1, 3, 5, 7)]
def cornerness(s):
    s = np.asarray(s) % PERIM; o = np.zeros_like(s, float)
    for c in CORNER_S:
        d = np.abs(s-c); d = np.minimum(d, PERIM-d); o = np.maximum(o, np.exp(-(d/34)**2))
    return o

def edge_radius(s):
    """윗모서리 라운드 반지름(mm). 많이 닿는 모서리일수록 크게 닳음."""
    r = 2.6+0.9*noise1d(s, 60, 11)+0.45*noise1d(s, 14, 12)+3.2*cornerness(s)
    return np.clip(r, 1.6, 7.0)

def chips(s):
    """모서리 찍힘 깊이(mm)."""
    r = np.random.default_rng(21); d = np.zeros_like(np.asarray(s, float))
    n = 46
    for c, w, h in zip(r.uniform(0, PERIM, n), r.uniform(1.2, 6, n), r.uniform(.25, 1.25, n)):
        t = np.abs((s-c+PERIM/2) % PERIM-PERIM/2)/w
        d = np.maximum(d, h*np.clip(1-t**2, 0, 1)**1.2)
    return d

def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
