# 열차 접근 경보 시연 결과 보고서 — A4 가로 PDF (온라인 보고서와 같은 내용)
import os, sys
sys.path.insert(0, os.path.expanduser('~/railcam/report2'))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
import importlib.util
spec = importlib.util.spec_from_file_location('b', os.path.expanduser('~/railcam/report2/build_pdf2.py'))
src = open(spec.origin, encoding='utf-8').read().split("s = []")[0].replace("os.chdir(os.path.dirname(os.path.abspath(__file__)))", "")
exec(src)                                   # 글꼴·스타일·img/table/cols/code/footer 재사용
OUT = sys.argv[1]
def foot(c, d):
    c.saveState(); c.setFont('NG', 8); c.setFillColor(GRAY)
    c.drawString(M, 8 * mm, '열차 접근 경보 시연 결과 보고서 · 2026-12-02 · T2, A = 8,800 px'); c.drawRightString(PW - M, 8 * mm, f'{d.page}'); c.restoreState()
s = []
s.append(Paragraph('열차 접근 경보 시연 결과 보고서', H1))
s.append(Paragraph('2026-12-02 · 2.4 km에서 출발한 두 열차(200·150 km/h) · 라즈베리파이 5 + HQ 카메라 → RDK X5 (rail_alarm_T2)', SUB))
s.append(cols(
  [Paragraph('요약', H2),
   Paragraph('파랑·검정 열차(200 km/h)는 카메라 도착 <b>5.4초 전</b>에 확정 경보가 났고, YOLO 검출(2.2초 전)보다 3.2초 빨랐습니다. '
             '빨강·노랑 열차(150 km/h)는 영상 재생과 동시에(7.8초 전) 경보가 나서, 기차 때문인지 재생 시작 때문인지 구분할 수 없었습니다.', P)] + bl([
   '두 열차 모두 2.4 km 지점에서 출발하는 시뮬레이션 영상을 모니터에 띄워 촬영했습니다. 시간은 모두 기차가 카메라에 닿기까지 남은 시간(영상 기준)입니다.',
   '판정 설정은 T2(흐름 문턱 초당 2 px), 넓이 문턱 A = 8,800 px, 5번 중 3번 확정입니다.',
   '장면의 하늘이 밋밋하면 기차 없이도 움직임 넓이가 6,500 px 안팎으로 올라갑니다. 빨강·노랑 영상의 오경보 가능성은 이 때문입니다.']),
  [Paragraph('두 열차 비교', H2),
   table([['도착까지 남은 시간', '파랑·검정 200 km/h', '빨강·노랑 150 km/h'],
          ['기차가 처음 보임', '10.6초 전', '약 7.4초 전 (재생 직후)'],
          ['첫 경보', '<b>5.8초 전</b>', '<b>7.8초 전</b> (재생 시작과 같은 순간)'],
          ['확정 경보', '<b>5.4초 전</b>', '<b>7.4초 전</b>'],
          ['YOLO 기차 검출', '2.2초 전', '2.8초 전'],
          ['확정 경보가 YOLO보다 앞선 시간', '3.2초', '4.6초'],
          ['기차 없을 때 넓이', '0~2,600 px', '5,800~8,200 px'],
          ['판정', '기차 때문에 난 경보', '재생 시작과 겹쳐 구분 어려움']],
         [44 * mm, 38 * mm, (W - 8 * mm) * 0.52 - 82 * mm])], lw=0.48))
s.append(PageBreak())
s.append(Paragraph('1. 시험 구성과 판정 방식', H2))
s.append(cols(
  [table([['항목', '설정'],
          ['카메라', '라즈베리파이 HQ 카메라, 2028×1520, 5 fps (0.2초 간격)'],
          ['노출', '30 ms, 게인 1.87 고정 (자동 노출이면 하늘이 하얗게 날아가 오경보)'],
          ['전송', '랜선 직결, 사진 1장 약 250 KB'],
          ['판정 장치', 'RDK X5 BPU, 판정 1번 약 170 ms'],
          ['판정 프로그램', 'rail_alarm_T2.py (T = 초당 2 px)'],
          ['넓이 문턱 A', '8,800 px (원본 2028×1520 기준)'],
          ['ROI', '(960, 685) ~ (1120, 805), 160×120 px'],
          ['화면', '파이 모니터의 RAILCAM live 창, v 키로 화면 녹화']],
         [32 * mm, (W - 8 * mm) * 0.45 - 32 * mm])],
  [Paragraph('기차를 알아보는 방식이 아니라, 고정된 카메라 화면의 선로 끝(ROI)에서 1초 동안 움직인 넓이로 다가오는 물체를 찾습니다. X5가 0.2초마다 반복합니다.', P)] +
  [Paragraph(t, B, bulletText=f'{i + 1}.') for i, t in enumerate([
   'ROI(선로가 모이는 점 주변 160×120 px)를 잘라 512×384로 3.2배 확대합니다.',
   'PWC-Net으로 지금 장면과 1초 전 장면을 비교해 픽셀마다 움직인 거리를 구합니다. 초당 2 px(T)를 넘으면 움직임입니다.',
   'YOLO11m이 찾은 물체 중 기차가 아닌 것의 상자 안 움직임은 지웁니다. 기차 상자는 남깁니다.',
   '남은 움직임 넓이가 A(8,800 px)를 넘으면 이번 판정 경보(노랑)입니다.',
   '최근 5번 중 3번이 경보면 확정 경보(빨강)이고, 파이로 신호를 보내 부저·LED를 켭니다.'])] +
  [Paragraph('측정 방법', H3),
   Paragraph('녹화 프레임(0.2초 간격)과 X5 판정 기록을 같은 시각으로 맞춰 쟀고, 기차가 처음 보인 시점과 도착 시점은 프레임을 눈으로 확인했습니다. 오차는 약 ±0.2초입니다. 거리(m)는 계산하지 않았습니다.', P)],
  lw=0.45))
s.append(Paragraph('시험 조건', H3))
s.append(table([['열차', '속도', '출발 위치', '화면 녹화 파일 (new_train_capture/results/)'],
                ['파랑·검정', '200 km/h', '2.4 km', 'view_1202_213605_파랑검정_200kmh.mp4 (20초)'],
                ['빨강·노랑', '150 km/h', '2.4 km', 'view_1202_214335_빨강노랑_150kmh.mp4 (14초)']],
               [35 * mm, 30 * mm, 30 * mm, W - 95 * mm]))
s.append(PageBreak())
for key, title, lead, rows, note, caps in [
  ('blue', '2. 결과 1: 파랑·검정 200 km/h',
   '도착 5.8초 전에 첫 경보, 5.4초 전에 확정 경보가 났고 도착까지 경보가 이어졌습니다. 기차가 선로 끝에 처음 보인 뒤 4.8초가 지나서야 넓이가 문턱을 넘었습니다.',
   [['시점', '도착까지 남은 시간', 'ROI 움직임 넓이'], ['기차가 선로 끝에 처음 보임', '10.6초 전', '0~2,600 px'], ['첫 경보', '5.8초 전', '9,392 px'],
    ['확정 경보 (5번 중 3번)', '5.4초 전', '14,000 px 이상'], ['YOLO가 기차를 처음 검출', '2.2초 전', '18,000 px 안팎'], ['기차가 카메라에 닿음', '0초', '19,000 px 안팎']],
   '기차가 없을 때는 넓이가 0~2,600 px로 문턱과 차이가 컸습니다. 하늘에 구름 무늬가 있어 하늘 잡음이 거의 없습니다. 도착 14.5초 전의 짧은 튐(0.4초, 최대 18,600 px)은 영상 재생을 시작한 순간이며 확정 경보까지 가지 않았습니다.',
   ('그림 1. 파랑·검정, 왼쪽부터 도착 8.4·5.4·2.2·0.6초 전. 흰 상자가 ROI입니다.', '그림 2. 파랑·검정: 도착까지 남은 시간에 따른 ROI 움직임 넓이. 빨간 점선이 문턱 8,800 px입니다.')),
  ('red', '3. 결과 2: 빨강·노랑 150 km/h',
   '영상 재생을 시작한 순간(도착 7.8초 전)에 경보가 났고 도착까지 이어졌습니다. 이때 기차는 선로 끝의 점 수준이라, 이 경보가 기차 때문인지 재생 시작 때문인지는 구분할 수 없습니다.',
   [['시점', '도착까지 남은 시간', 'ROI 움직임 넓이'], ['재생 전 (정지 화면)', '—', '5,800~8,200 px'], ['재생 시작과 함께 첫 경보', '7.8초 전', '12,380 px'],
    ['확정 경보, 기차가 점으로 보임', '7.4초 전', '12,000 px 안팎'], ['기차 움직임이 뚜렷해짐, YOLO 첫 검출', '2.8초 전', '16,000 px 이상'], ['기차가 카메라에 닿음', '0초', '19,000 px 안팎']],
   '이 영상은 하늘이 밋밋해서, 재생 전 정지 화면에서도 넓이가 5,800~8,200 px로 문턱(8,800 px)에 가까웠습니다. 재생하자 8,400~13,400 px로 올라 바로 경보가 났고, 기차 자체의 움직임이 뚜렷하게 커진 건 2.8초 전부터입니다.',
   ('그림 3. 빨강·노랑, 왼쪽부터 도착 7.8·5.0·2.6·0.6초 전. 첫 장(재생 시작)에는 기차가 거의 보이지 않습니다.', '그림 4. 빨강·노랑: 재생 전에도 넓이가 문턱 가까이(5,800~8,200 px)에 있고, 재생과 동시에 문턱을 넘습니다.'))]:
    s.append(Paragraph(title, H2)); s.append(Paragraph(lead, P))
    s.append(cols([table(rows, [62 * mm, 34 * mm, (W - 8 * mm) * 0.5 - 96 * mm]), Spacer(1, 4), Paragraph(note, P)],
                  [img(f'scene_{key}.jpg', width=(W - 8 * mm) * 0.5, cap=caps[0])], lw=0.5))
    s.append(img(f'area_{key}.png', cap=caps[1], max_h=68 * mm))
    s.append(PageBreak())
s.append(Paragraph('4. 분석', H2))
s.append(Paragraph('결과를 가른 가장 큰 요인은 기차가 아니라 장면의 하늘이었습니다.', P))
s += bl(['<b>밋밋한 하늘의 잡음</b>: 무늬 없는 하늘에서는 PWC-Net이 움직임을 지어냅니다. 똑같은 사진 두 장을 넣어도 ROI의 약 3분의 1이 움직인 것으로 나왔습니다. T를 10까지 올려도 사라지지 않아, 넓이 문턱 A를 올려 대응했습니다.',
         '<b>노출</b>: 송신기를 다시 켜며 자동 노출이 48 ms로 잡혔을 때는 하늘이 하얗게 날아가 기차 없이도 넓이가 16,000 px에 머물렀습니다. 30 ms·게인 1.87로 고정하자 6,500 px 안팎으로 돌아왔습니다.',
         '<b>YOLO는 늦다</b>: 기차가 화면에서 충분히 커진 뒤(도착 2~3초 전)에야 검출했습니다. 멀리 있는 기차를 잡는 것은 움직임 판정의 역할입니다.',
         '<b>보인 뒤 경보까지 약 5초</b>: 파랑·검정은 기차가 보인 뒤 4.8초가 지나서 경보가 났습니다. 멀리 있는 작은 기차는 1초 동안 움직인 넓이가 작아서 문턱(8,800 px)에 못 미칩니다.'])
s.append(Paragraph('5. 한계와 개선 방향', H2))
s.append(Paragraph('이번 결과는 모니터에 띄운 영상 두 개, 열차당 한 번씩의 기록이라 경향을 보는 수준입니다. A = 8,800 px는 이번 장면과 ROI에서 잰 값이고, 기차 없는 시간의 오경보 횟수는 따로 세지 않았으며, 시간은 영상 기준이라 실제 거리나 실제 초로 바로 옮길 수 없습니다.', P))
s += [Paragraph(t, B, bulletText=f'{i + 1}.') for i, t in enumerate([
    'ROI에서 하늘을 줄이거나, 무늬 없는 픽셀을 판정에서 빼기 (시험에서 잡음이 약 1/3로 줄었음)',
    '장면마다 기차 없이 1~2분 켜 두고, 평상시 최대 넓이의 약 1.2배로 A를 다시 잡기',
    'ROI 확대 배율·해상도를 높여, 선로 끝에 보이기 시작한 작은 기차를 더 일찍 잡기',
    '실제 현장 시험: 삼각대 고정, 노출 고정, 기차 없는 시간의 오경보 횟수를 함께 기록',
    '판정 1번 약 170 ms로 0.2초 예산에 빠듯하니, YOLO11s/n으로 바꿔 여유 확보'])]
s.append(Paragraph('부록: 파일 위치와 재현 방법', H2))
s.append(cols([table([['위치', '내용'], ['new_train_capture/results/', '화면 녹화 mp4 (파랑검정_200kmh, 빨강노랑_150kmh)'], ['new_train_capture/pi/', '라즈베리파이 코드, start_all.sh · stop_all.sh'],
                      ['new_train_capture/x5/', 'X5 판정 코드, calib.json, roi.json, tools/'], ['X5 ~/rail_alarm/runs/live_1202_213307/', '이번 시험의 판정 기록(alarm_log_T2.csv)'],
                      ['~/railcam/recordings/rec_1202_213236/', '이번 시험의 원본 프레임(0.2초 간격)']], [62 * mm, (W - 8 * mm) * 0.62 - 62 * mm])],
              [code('cd ~/Desktop/new_train_capture/pi\n./start_all.sh   # 노출 30 ms, A=8800, T=2\n# 화면 녹화: 창에서 v (시작/정지)\n./stop_all.sh')], lw=0.62))
doc = SimpleDocTemplate(OUT, pagesize=landscape(A4), leftMargin=M, rightMargin=M, topMargin=11 * mm, bottomMargin=13 * mm, title='열차 접근 경보 시연 결과 보고서')
doc.build(s, onFirstPage=foot, onLaterPages=foot); print('PDF:', OUT)
