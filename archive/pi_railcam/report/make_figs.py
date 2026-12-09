import csv, cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
FONT = '/usr/share/fonts/truetype/nanum/NanumGothic.ttf'
FONTB = '/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf'
fm.fontManager.addfont(FONT); plt.rcParams['font.family'] = fm.FontProperties(fname=FONT).get_name()
plt.rcParams['axes.unicode_minus'] = False
FR = '/home/bim-tram/railcam/frames_real'; ST = '/home/bim-tram/railcam/stab'

def label(im, txt, size=34, pos=(12, 8)):
    p = Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)); d = ImageDraw.Draw(p); f = ImageFont.truetype(FONTB, size)
    x, y = pos; w, h = d.textbbox((0, 0), txt, font=f)[2:]
    d.rectangle((x - 6, y - 4, x + w + 8, y + h + 10), fill=(0, 0, 0)); d.text((x, y), txt, font=f, fill=(255, 230, 0))
    return cv2.cvtColor(np.array(p), cv2.COLOR_RGB2BGR)

# 1. 처리 흐름 그림
W, H = 1800, 520; p = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(p)
fb, fs = ImageFont.truetype(FONTB, 30), ImageFont.truetype(FONT, 22)
boxes = [('① 카메라', '라즈베리파이 + HQ 카메라\n0.2초마다 1장 (5 fps)\n노출·밝기 고정'),
         ('② ROI 자르기', '선로 먼 끝 작은 상자만\n잘라서 확대\n(512×384)'),
         ('③ 움직임 (PWC-Net)', '지금 vs 1초 전 장면\n픽셀마다 몇 px\n움직였는지 계산'),
         ('④ 물체 지우기 (YOLO)', '사람·차·노트북 등\n기차가 아닌 물체 상자\n안의 움직임은 지움'),
         ('⑤ 판정', '움직인 넓이 > 50px → 경보\n최근 5번 중 3번 → 확정\n→ 파이로 신호(부저·LED)')]
bw, gap, y0 = 310, 42, 120
for i, (t, s) in enumerate(boxes):
    x = 30 + i * (bw + gap)
    d.rounded_rectangle((x, y0, x + bw, y0 + 300), 18, fill=(237, 244, 253), outline=(37, 125, 224), width=3)
    d.text((x + 18, y0 + 20), t, font=fb, fill=(15, 74, 150))
    d.multiline_text((x + 18, y0 + 90), s, font=fs, fill=(30, 30, 30), spacing=12)
    if i < 4: ax = x + bw + 6; d.polygon([(ax, y0 + 140), (ax + gap - 14, y0 + 150), (ax, y0 + 160)], fill=(37, 125, 224))
d.text((30, 30), '라즈베리파이 (촬영·전송)', font=fb, fill=(90, 90, 90)); d.text((420, 30), 'RDK X5 (BPU에서 두 모델 실행, 판정 1번 약 160~180ms)', font=fb, fill=(90, 90, 90))
d.line((395, 25, 395, 440), fill=(180, 180, 180), width=2)
d.text((30, 460), '핵심 가정: 카메라는 고정 → 배경은 안 움직임 → "1초 동안 움직인 것" = 다가오는 물체', font=fs, fill=(200, 60, 20))
p.save('fig_pipeline.png')

# 2. 원본 영상 장면 + ROI
roi = (770, 420, 1010, 600); ims = []
for t in [1, 150, 260, 300]:
    im = cv2.imread(f'{FR}/f_{t:05d}.jpg'); cv2.rectangle(im, roi[:2], roi[2:], (0, 255, 255), 5)
    ims.append(label(cv2.resize(im[250:850, 400:1467], (640, 360)), f'{t/10:.0f}초', 30))
cv2.imwrite('fig_scene.jpg', np.vstack([np.hstack(ims[:2]), np.hstack(ims[2:])]), [cv2.IMWRITE_JPEG_QUALITY, 88])

# 3. 원본(손떨림) 결과 vs 보정 결과
a = label(cv2.imread('orig_8s.jpg'), '원본: ROI 전체가 움직임 (빨강)')
b = label(cv2.imread('stab_8.jpg'), '흔들림 보정: 기차 위만 움직임')
cv2.imwrite('fig_orig_vs_stab.jpg', np.hstack([a, b]), [cv2.IMWRITE_JPEG_QUALITY, 88])
c = [label(cv2.imread(f'stab_{s}.jpg'), f'보정 영상 {s}초') for s in (12, 25)]
cv2.imwrite('fig_stab_seq.jpg', np.hstack(c), [cv2.IMWRITE_JPEG_QUALITY, 88])

# 4. 넓이 그래프
def load(p): r = list(csv.DictReader(open(p))); return [float(x['t']) for x in r], [float(x['area_px']) for x in r]
fig, ax = plt.subplots(figsize=(10, 4.2), dpi=160)
t1, a1 = load('orig.csv'); t2, a2 = load('stab.csv')
ax.plot(t1, a1, color='#f47230', lw=2, label='원본 (손떨림)')
ax.plot(t2, a2, color='#257de0', lw=2, label='흔들림 보정')
ax.axhline(50, color='#666', lw=1, ls='--'); ax.text(40, 50, ' 경보 문턱 50px', va='bottom', color='#444', fontsize=9)
ax.set_yscale('symlog', linthresh=100); ax.set_xlim(0, 50); ax.set_ylim(0, 80000)
ax.set_xlabel('영상 시간 (초)'); ax.set_ylabel('움직인 넓이 (원본 픽셀, 로그)')
ax.set_title('ROI 안에서 1초 동안 움직인 넓이', loc='left')
ax.text(38, 17000, '원본 (손떨림)', color='#333', fontsize=10)
ax.text(12.6, 110, '흔들림 보정', color='#333', fontsize=10)
ax.legend(loc='center right', frameon=False); ax.grid(axis='y', color='#e6e6e6'); [ax.spines[s].set_visible(False) for s in ('top', 'right')]
fig.tight_layout(); fig.savefig('fig_area.png')

# 5. 노트북 문제: 녹화 프레임에 YOLO 상자 + ROI
im = cv2.imread('/home/bim-tram/railcam/recordings/rec_1202_182110/f_002431.jpg')
for (x1, y1, x2, y2, n) in [(357, 333, 1619, 1162, 'laptop 0.92'), (1384, 77, 2027, 966, 'tv 0.92'), (3, 35, 368, 967, 'tv 0.81')]:
    cv2.rectangle(im, (x1, y1), (x2, y2), (255, 120, 0), 6); cv2.putText(im, n, (x1 + 10, y1 + 50), 0, 1.6, (255, 120, 0), 4)
cv2.rectangle(im, (910, 660), (1070, 780), (0, 255, 255), 6)
im = label(cv2.resize(im, (1014, 760)), 'YOLO 상자(파랑) 안에 ROI(노랑)가 통째로 들어감')
cv2.imwrite('fig_laptop.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 88])

# 6. 영상 속 손떨림 (녹화 1초 간격)
R = '/home/bim-tram/railcam/recordings/rec_1202_182110'
pr = [cv2.imread(f'{R}/f_{n:06d}.jpg')[450:1150, 450:1650] for n in (2501, 2511)]
pr = [label(cv2.resize(x, (800, 467)), t) for x, t in zip(pr, ('녹화 250.0초', '1초 뒤'))]
cv2.imwrite('fig_shake.jpg', np.hstack(pr), [cv2.IMWRITE_JPEG_QUALITY, 88])
r = label(cv2.imread('replay_200.jpg'), '고친 뒤 다시 돌림: ROI가 항상 빨강')
cv2.imwrite('fig_replay.jpg', r, [cv2.IMWRITE_JPEG_QUALITY, 88])
print('ok')
