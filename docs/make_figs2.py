# 새 설명서 그림 만들기 (~/railcam/report2)
import csv, cv2, numpy as np, glob, os
from PIL import Image, ImageDraw, ImageFont
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
R = os.path.expanduser('~/railcam/report2'); REC = os.path.expanduser('~/railcam/recordings/rec_1202_211606')
FONT = '/usr/share/fonts/truetype/nanum/NanumGothic.ttf'; FONTB = '/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf'
fm.fontManager.addfont(FONT); plt.rcParams['font.family'] = fm.FontProperties(fname=FONT).get_name(); plt.rcParams['axes.unicode_minus'] = False
ROI = (960, 685, 1120, 805); VW, VH = 912, 684

# 판정 기록 (노출 30 ms 구간 / 48 ms 구간)
def load(p): return [(float(r['t']), float(r['area_px']), int(r['alarm']), int(r['confirmed'])) for r in csv.DictReader(open(p))]
good = load(os.path.expanduser('~/railcam/results/live_1202_211609.csv'))
bad = [r for r in load(os.path.expanduser('~/railcam/results/live_1202_211900.csv')) if 1789 < r[0] < 1934]
def reconf(d, A=8800):                                  # A=8800 기준으로 확정 경보 다시 계산 (5번 중 3번)
    out = []
    for i, r in enumerate(d): out.append((r[0], r[1], int(r[1] > A), int(sum(x[1] > A for x in d[max(0, i - 4):i + 1]) >= 3)))
    return out
good, bad = reconf(good), reconf(bad)

# 1) 화면 예시: 녹화 프레임 위에 송신기 화면과 같은 방식으로 표시
fr = {}
for r in csv.DictReader(open(f'{REC}/frames.csv')): fr[float(r['sensor_ts'])] = int(r['file_no'])
def view(t_judge, A=8800):
    ts = min(fr, key=lambda x: abs(x - t_judge)); img = cv2.imread(f'{REC}/f_{fr[ts]:06d}.jpg')
    j = min(good, key=lambda r: abs(r[0] - t_judge)); area = j[1]
    hist = [r for r in good if t_judge - 1.0 < r[0] <= t_judge + 0.01][-5:]
    alarm = area > A; conf = sum(r[1] > A for r in hist) >= 3
    v = cv2.resize(img, (VW, VH), interpolation=cv2.INTER_AREA); sx, sy = VW / img.shape[1], VH / img.shape[0]
    col = (0, 0, 255) if conf else (0, 255, 255) if alarm else (0, 255, 0)
    cv2.rectangle(v, (int(ROI[0] * sx), int(ROI[1] * sy)), (int(ROI[2] * sx), int(ROI[3] * sy)), col, 6 if conf else 3)
    cv2.putText(v, f'ROI move {area:.0f}px (A>{A})', (int(ROI[0] * sx), int(ROI[3] * sy) + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)
    cv2.rectangle(v, (0, 0), (VW, 46), (0, 0, 0), -1)
    cv2.putText(v, 'X5 connected', (10, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    if conf: cv2.putText(v, 'ALARM', (VW - 190, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
    return v, area, conf
quiet, qa, _ = view(1592.0); train, ta, tc = view(1605.5)
def crop_zoom(v):                                       # ROI 주변 확대
    sx, sy = VW / 2028, VH / 1520; cx, cy = int((ROI[0] + ROI[2]) / 2 * sx), int((ROI[1] + ROI[3]) / 2 * sy)
    c = v[max(0, cy - 90):cy + 90, max(0, cx - 120):cx + 120]; return cv2.resize(c, (VW // 2, int(VW / 2 * c.shape[0] / c.shape[1])), interpolation=cv2.INTER_NEAREST)
top = np.hstack([quiet, train]); bot = np.hstack([crop_zoom(quiet), crop_zoom(train)])
gap = np.full((10, top.shape[1], 3), 255, np.uint8)
cv2.imwrite(f'{R}/fig_view.jpg', np.vstack([top, gap, cv2.resize(bot, (top.shape[1], int(top.shape[1] * bot.shape[0] / bot.shape[1])))]))
print('view areas', qa, ta, tc)

# 2) 넓이 그래프: 노출 30 ms vs 48 ms
fig, ax = plt.subplots(1, 2, figsize=(13, 3.6), sharey=True)
for a_, d, ttl in ((ax[0], good, '노출 30 ms 고정 (잘 된 설정)'), (ax[1], bad, '노출 자동 48 ms (하늘이 하얗게 날아감)')):
    t0 = d[0][0]; t = [r[0] - t0 for r in d]; y = [r[1] for r in d]
    a_.plot(t, y, color='#257de0', lw=1.4, label='ROI 움직임 넓이')
    for r in d:
        if r[3]: a_.axvspan(r[0] - t0 - 0.1, r[0] - t0 + 0.1, color='#e74c3c', alpha=0.15, lw=0)
    a_.axhline(8800, color='#e74c3c', ls='--', lw=1.2, label='문턱 A = 8,800 px')
    a_.set_title(ttl, fontsize=12); a_.set_xlabel('시간 (초)'); a_.grid(alpha=0.3); a_.set_ylim(0, 20000)
ax[0].set_ylabel('넓이 (px)')
ax[0].text(20, 19200, '기차 통과', fontsize=10, color='#c0392b'); ax[0].text(45, 19200, '기차 통과', fontsize=10, color='#c0392b')
ax[0].legend(loc='center right', fontsize=9)
plt.tight_layout(); plt.savefig(f'{R}/fig_area.png', dpi=160)

# 3) 하늘 잡음: 같은 프레임 두 장 → 흐름 (X5에서 만든 그림)
h = cv2.imread(os.path.expanduser('/tmp/claude-1000/-home-bim-tram/f92ee2c5-6e8e-43fc-ac2e-9430d5a2b477/scratchpad/tune_heat.jpg'))
cv2.imwrite(f'{R}/fig_heat.jpg', np.hstack([h[384:, :512], h[384:, 512:]]))

# 4) 처리 흐름 그림
W, H = 2400, 760; p = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(p)
fb, fs, fsm = ImageFont.truetype(FONTB, 32), ImageFont.truetype(FONT, 23), ImageFont.truetype(FONT, 21)
d.rounded_rectangle((20, 20, 860, 740), 24, outline=(46, 160, 67), width=4); d.text((44, 34), '라즈베리파이 5  (192.168.127.1)', font=fb, fill=(30, 120, 50))
d.rounded_rectangle((1000, 20, 2380, 740), 24, outline=(37, 125, 224), width=4); d.text((1024, 34), 'RDK X5  (192.168.127.10, BPU 신경망 가속기)', font=fb, fill=(15, 74, 150))
def box(x, y, w, h, t, s, fill=(237, 244, 253), out=(37, 125, 224)):
    d.rounded_rectangle((x, y, x + w, y + h), 16, fill=fill, outline=out, width=3); d.text((x + 16, y + 12), t, font=fb, fill=(20, 20, 20))
    d.multiline_text((x + 16, y + 58), s, font=fs, fill=(60, 60, 60), spacing=8)
G = (236, 248, 238); GO = (46, 160, 67)
box(50, 100, 380, 230, '① 카메라', 'HQ 카메라 2028×1520\n0.2초마다 1장 (5 fps)\n노출 30 ms·게인 1.87 고정', G, GO)
box(450, 100, 380, 230, '② 보내기', 'JPEG(약 250 KB)를\n랜선으로 X5에 전송\n프레임도 폴더에 저장', G, GO)
box(50, 380, 780, 330, '⑥ 화면 (pi_camera_sender --view)', 'ROI 상자 색: 초록 정상 · 노랑 이번 판정 경보 · 빨강 확정 경보\n파란 상자: YOLO가 찾은 기차 (train 0.xx)\nSHARP: 가운데 회색 상자 선명도 (초점 맞추기)\nv 키: 화면 그대로 mp4 녹화 시작/정지\n확정 경보면 부저·LED 켬 (GPIO, 선택)', G, GO)
box(1030, 100, 430, 270, '③ ROI 자르기', '선로가 모이는 점 주변\n160×120 px만 잘라\n512×384로 확대 (3.2배)')
box(1490, 100, 430, 270, '④ 움직임 (PWC-Net)', '지금 vs 1초 전 장면\n픽셀마다 움직인 거리\n초당 2 px(T) 넘으면\n"움직임"')
box(1950, 100, 410, 270, '⑤ 물체 지우기 (YOLO)', '사람·차 등 기차가\n아닌 물체 상자 안\n움직임은 지움\n(기차 상자는 남김)')
box(1030, 420, 1330, 290, '⑦ 판정', '남은 움직임 넓이(원본 px) > A(8,800) → 이번 판정 경보 (노랑)\n최근 5번 중 3번 경보 → 확정 경보 (빨강)\n→ 파이로 보냄: A/N 신호(경보 켜기/끄기) + 판정 결과 한 줄(ROI·넓이·기차 상자)\n판정 1번 약 170 ms (PWC 약 80 + YOLO 약 90), 0.2초마다')
def arrow(x1, y1, x2, y2, c=(80, 80, 80)):
    d.line((x1, y1, x2, y2), fill=c, width=6); import math; a = math.atan2(y2 - y1, x2 - x1)
    d.polygon([(x2, y2), (x2 - 22 * math.cos(a - 0.4), y2 - 22 * math.sin(a - 0.4)), (x2 - 22 * math.cos(a + 0.4), y2 - 22 * math.sin(a + 0.4))], fill=c)
arrow(430, 215, 450, 215); arrow(830, 215, 1030, 215, (37, 125, 224)); d.text((870, 150), '랜선 5 fps', font=fsm, fill=(37, 125, 224))
arrow(1460, 235, 1490, 235); arrow(1920, 235, 1950, 235); arrow(2155, 370, 2155, 420)
arrow(1030, 565, 830, 565, (200, 60, 50)); d.text((870, 500), '판정 결과', font=fsm, fill=(200, 60, 50))
p.save(f'{R}/fig_pipeline.png')
