# 두 열차 시연 결과 그림 (발표·보고서용)
import csv, os, subprocess, cv2, numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
R = os.path.expanduser('~/railcam/report3'); REC = os.path.expanduser('~/railcam/recordings/rec_1202_213236')
FONT = '/usr/share/fonts/truetype/nanum/NanumGothic.ttf'; fm.fontManager.addfont(FONT)
plt.rcParams['font.family'] = fm.FontProperties(fname=FONT).get_name(); plt.rcParams['axes.unicode_minus'] = False
log = [(float(r['t']), float(r['area_px'])) for r in csv.DictReader(open(f'{R}/live_1202_213307.csv'))]
fr = {float(r['sensor_ts']): int(r['file_no']) for r in csv.DictReader(open(f'{REC}/frames.csv'))}
RUNS = {'blue': dict(name='파랑·검정 200 km/h', arr=2792.9, ev=[(2782.3, '기차 처음 보임'), (2787.1, '첫 경보'), (2787.5, '확정 경보'), (2790.7, 'YOLO 기차 검출')], col='#2F6FD6'),
        'red': dict(name='빨강·노랑 150 km/h', arr=3237.3, ev=[(3229.5, '재생 시작·첫 경보'), (3229.9, '기차 점으로 보임·확정 경보'), (3234.5, 'YOLO 기차 검출')], col='#E0662B')}
ROI = (960, 685, 1120, 805)
def frame(ts):
    k = min(fr, key=lambda x: abs(x - ts)); return cv2.imread(f'{REC}/f_{fr[k]:06d}.jpg')
for key, r in RUNS.items():
    # 1) 장면 4장: ROI 주변 확대
    pts = {'blue': [2784.5, 2787.5, 2790.7, 2792.3], 'red': [3229.5, 3232.3, 3234.7, 3236.7]}[key]
    ims = []
    for ts in pts:
        im = frame(ts); x1, y1, x2, y2 = ROI; cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        c = im[cy - 300:cy + 300, cx - 400:cx + 400].copy()
        cv2.rectangle(c, (x1 - cx + 400, y1 - cy + 300), (x2 - cx + 400, y2 - cy + 300), (255, 255, 255), 3)
        ims.append(cv2.resize(c, (800, 600)))
    cv2.imwrite(f'{R}/scene_{key}.jpg', np.hstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(key, ['%.1f s' % (r['arr'] - t) for t in pts])
    # 2) 넓이 그래프 (x = 도착까지 남은 시간)
    d = [(t - r['arr'], a) for t, a in log if r['arr'] - 16 <= t <= r['arr'] + 0.2]
    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.fill_between([x for x, _ in d], [y for _, y in d], color=r['col'], alpha=0.15, lw=0)
    ax.plot([x for x, _ in d], [y for _, y in d], color=r['col'], lw=2.4)
    ax.axhline(8800, color='#C0392B', ls='--', lw=1.6); ax.text(-15.8, 7400, '경보 문턱 A = 8,800 px', color='#C0392B', fontsize=13)
    for i, (t, lab) in enumerate(r['ev']):
        x = t - r['arr']; ax.axvline(x, color='#333', lw=1, alpha=0.6)
        ax.text(x - 0.12 if x > -6 else x + 0.12, 20300 - i * 1600, f'{lab} ({-x:.1f}초 전)', fontsize=12.5, color='#222', ha='right' if x > -6 else 'left', bbox=dict(fc='white', ec='none', alpha=0.85, pad=1.5))
    ax.axvline(0, color='#111', lw=2); ax.text(0.1, 1000, '도착', fontsize=13)
    ax.set_xlim(-16, 0.8); ax.set_ylim(0, 21500); ax.set_xlabel('기차가 카메라에 닿기까지 남은 시간 (초, 영상 기준)', fontsize=13)
    ax.set_ylabel('ROI 움직임 넓이 (px)', fontsize=13); ax.tick_params(labelsize=12); ax.grid(alpha=0.25)
    for s in ('top', 'right'): ax.spines[s].set_visible(False)
    plt.tight_layout(); plt.savefig(f'{R}/area_{key}.png', dpi=150); plt.close()
