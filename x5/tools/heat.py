import glob, os, sys, numpy as np, cv2
os.chdir(os.path.expanduser('~/rail_alarm')); sys.path.insert(0, '.')
import rail_alarm_core as c
roi = tuple(c.json.load(open('roi.json'))['roi']); zoom = c.CFG['FLOW_W'] / (roi[2] - roi[0])
pwc = c.PWC(c.CFG['PWC_BIN'], c.CFG['CALIB'])
fs = {int(os.path.basename(p)[2:8]): p for p in glob.glob('tune/f_*.jpg')}
n = max(k for k in fs if k + 10 in fs)
a, b = c.crop_up(cv2.imread(fs[n]), roi), c.crop_up(cv2.imread(fs[n + 10]), roi)
mag = pwc.mag(a, b) / zoom
h = cv2.applyColorMap(np.clip(mag / 10 * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
same = pwc.mag(a, a) / zoom
h2 = cv2.applyColorMap(np.clip(same / 10 * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
print('same-frame flow: median %.2f, >2: %.0f%%' % (np.median(same), (same > 2).mean() * 100))
cv2.imwrite('tune_heat.jpg', np.vstack([np.hstack([a, h]), np.hstack([b, h2])]))
