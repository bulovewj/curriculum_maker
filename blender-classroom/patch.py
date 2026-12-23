"""깜빡이는 부분만 고화질로 다시 렌더한 조각을 원래 장면에 부드럽게 끼움. 사용: python patch.py base=out/cloud crop=out/patch out=out/cloud2 box=0,0.22,0.46,0.56"""
from smooth import *
a = dict(base='', crop='', out='', box='')
for k in sys.argv[1:]: k, v = k.split('=', 1); a[k] = v
os.makedirs(D+a['out'], exist_ok=True); x0, x1, y0, y1 = map(float, a['box'].split(','))
for n in sorted(os.listdir(D+a['crop'])):
    if not n.startswith('b_') or os.path.exists(D+a['out']+'/'+n): continue
    b, p = load(D+a['base']+'/'+n), load(D+a['crop']+'/'+n); H, W = b.shape[:2]; h, w = p.shape[:2]; oy, ox = round(y0*H), round(x0*W); e = np.abs(tone(b[oy:oy+h, ox:ox+w])-tone(p)).mean()   # 위치는 고정(장면마다 흔들리지 않게)
    m = np.ones((h, w), 'f'); r = np.arange(16)/16; m[:16] *= r[:, None]; m[-16:] *= r[::-1, None]; m[:, -16:] *= r[::-1]
    if ox > 0: m[:, :16] *= r
    b[oy:oy+h, ox:ox+w] += (p-b[oy:oy+h, ox:ox+w])*m[..., None]
    im = bpy.data.images.new('p', W, H, float_buffer=True); c = np.ones((H, W, 4), 'f'); c[..., :3] = b[::-1]; im.pixels.foreach_set(c.ravel()); im.file_format = 'OPEN_EXR'; im.filepath_raw = D+a['out']+'/'+n; im.save(); bpy.data.images.remove(im); print('[patch]', n, '위치', oy, ox, '차이 %.4f' % e, flush=True)
