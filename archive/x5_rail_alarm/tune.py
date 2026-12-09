import glob, os, sys, numpy as np, cv2
sys.path.insert(0, os.path.expanduser('~/rail_alarm')); os.chdir(os.path.expanduser('~/rail_alarm'))
import rail_alarm_core as c
roi = tuple(c.json.load(open('roi.json'))['roi']); zoom = c.CFG['FLOW_W'] / (roi[2] - roi[0])
pwc = c.PWC(c.CFG['PWC_BIN'], c.CFG['CALIB'])
fs = {int(os.path.basename(p)[2:8]): p for p in glob.glob('tune/f_*.jpg')}
Ts = [2, 3, 4, 5, 6, 8, 10]; res = {T: [] for T in Ts}; meds = []
for n in sorted(fs):
    if n + 10 not in fs: continue
    a, b = cv2.imread(fs[n]), cv2.imread(fs[n + 10])
    mag = pwc.mag(c.crop_up(a, roi), c.crop_up(b, roi)) / zoom
    meds.append(np.median(mag))
    px = (roi[2] - roi[0]) * (roi[3] - roi[1]) / mag.size
    for T in Ts: res[T].append((mag > T).sum() * px)
print('pairs', len(meds), 'median flow px/s: min %.1f med %.1f max %.1f' % (min(meds), np.median(meds), max(meds)))
for T in Ts:
    r = np.array(res[T]); print(f'T={T:>2}: area med {np.median(r):7.0f}  min {r.min():7.0f}  >A50 {np.mean(r > 50) * 100:5.1f}%  >A500 {np.mean(r > 500) * 100:5.1f}%')
