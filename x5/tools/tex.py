import glob, os, sys, numpy as np, cv2
os.chdir(os.path.expanduser('~/rail_alarm')); sys.path.insert(0, '.')
import rail_alarm_core as c
roi = tuple(c.json.load(open('roi.json'))['roi']); zoom = c.CFG['FLOW_W'] / (roi[2] - roi[0])
pwc = c.PWC(c.CFG['PWC_BIN'], c.CFG['CALIB']); px = 1 / zoom ** 2
fs = {int(os.path.basename(p)[2:8]): p for p in glob.glob('tune/f_*.jpg')}
def tex(img):                                         # 국소 표준편차 (31x31)
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    m = cv2.blur(g, (31, 31)); return np.sqrt(np.maximum(cv2.blur(g * g, (31, 31)) - m * m, 0))
TH = [0, 2, 3, 4, 6]
print('n   ' + ' '.join(f'tex>{t:<4}' for t in TH))
for n in sorted(fs):
    if n + 10 not in fs or n % 4 != 1: continue
    a, b = c.crop_up(cv2.imread(fs[n]), roi), c.crop_up(cv2.imread(fs[n + 10]), roi)
    mag = pwc.mag(a, b) / zoom; mv = mag > 2; t = np.maximum(tex(a), tex(b))
    print(n, ' '.join(f'{(mv & (t > th)).sum() * px:8.0f}' for th in TH))
