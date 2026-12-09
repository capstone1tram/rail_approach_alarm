# 열차 접근 경보(new_train_capture) 작동 설명서 — A4 가로 PDF
#   사용: ~/tram_pi/.venv/bin/python build_pdf2.py 출력.pdf   (그림은 make_figs2.py가 만듦)
import os, sys
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage

os.chdir(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '열차접근경보_작동설명_가로.pdf'
pdfmetrics.registerFont(TTFont('NG', '/usr/share/fonts/truetype/nanum/NanumGothic.ttf'))
pdfmetrics.registerFont(TTFont('NGB', '/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf'))
pdfmetrics.registerFont(TTFont('MONO', '/usr/share/fonts/truetype/nanum/NanumGothicCoding.ttf'))
BLUE = colors.HexColor('#0f4a96'); GRAY = colors.HexColor('#555555'); LIGHT = colors.HexColor('#edf4fd')

H1 = ParagraphStyle('h1', fontName='NGB', fontSize=20, leading=26, textColor=BLUE, spaceAfter=3)
SUB = ParagraphStyle('sub', fontName='NG', fontSize=10, leading=14, textColor=GRAY, spaceAfter=8)
H2 = ParagraphStyle('h2', fontName='NGB', fontSize=14, leading=19, textColor=BLUE, spaceBefore=4, spaceAfter=5)
H3 = ParagraphStyle('h3', fontName='NGB', fontSize=11.5, leading=16, spaceBefore=5, spaceAfter=3)
P = ParagraphStyle('p', fontName='NG', fontSize=10, leading=15, spaceAfter=4)
B = ParagraphStyle('b', parent=P, leftIndent=12, bulletIndent=2, spaceAfter=2)
CAP = ParagraphStyle('cap', fontName='NG', fontSize=8.5, leading=12, textColor=GRAY, spaceBefore=2, spaceAfter=6)
TB = ParagraphStyle('tb', fontName='NG', fontSize=9, leading=13)
TBH = ParagraphStyle('tbh', fontName='NGB', fontSize=9, leading=13)
CODE = ParagraphStyle('code', fontName='MONO', fontSize=9, leading=13, backColor=colors.HexColor('#f4f4f4'),
                      borderColor=colors.HexColor('#d0d0d0'), borderWidth=0.5, borderPadding=6, spaceBefore=4, spaceAfter=10)
BOX = ParagraphStyle('box', parent=P, backColor=LIGHT, borderColor=colors.HexColor('#257de0'), borderWidth=0.8,
                     borderPadding=7, spaceBefore=6, spaceAfter=10)

PW, PH = landscape(A4); M = 14 * mm; W = PW - 2 * M

def img(path, width=W, cap=None, max_h=None):
    w, h = PILImage.open(path).size; hh = width * h / w
    if max_h and hh > max_h: width, hh = width * max_h / hh, max_h
    out = [Image(path, width=width, height=hh)]
    if cap: out.append(Paragraph(cap, CAP))
    return KeepTogether(out)
def bl(items, style=B): return [Paragraph(t, style, bulletText='•') for t in items]
def table(rows, widths, head=True):
    data = [[Paragraph(c, TBH if (i == 0 and head) else TB) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#c8c8c8')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
          ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]
    if head: st.append(('BACKGROUND', (0, 0), (-1, 0), LIGHT))
    t.setStyle(TableStyle(st)); return t
def cols(left, right, lw=0.5, gap=8 * mm):          # 두 단 배치
    unwrap = lambda x: [y for e in (x if isinstance(x, list) else [x]) for y in (e._content if isinstance(e, KeepTogether) else [e])]   # 표 칸 안에서는 KeepTogether를 풀어 씀
    left, right = unwrap(left), unwrap(right)
    l, r = (W - gap) * lw, (W - gap) * (1 - lw)
    t = Table([[left, right]], colWidths=[l + gap / 2, r + gap / 2])
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                           ('RIGHTPADDING', (0, 0), (0, 0), gap / 2), ('LEFTPADDING', (1, 0), (1, 0), gap / 2)]))
    return t
def code(txt): return Paragraph(txt.replace('&', '&amp;').replace('<', '&lt;').replace('\n', '<br/>').replace('  ', '&nbsp;&nbsp;'), CODE)

def footer(c, d):
    c.saveState(); c.setFont('NG', 8); c.setFillColor(GRAY)
    c.drawString(M, 8 * mm, '열차 접근 경보 new_train_capture · 작동 설명 · 2026-12-02')
    c.drawRightString(PW - M, 8 * mm, f'{d.page}'); c.restoreState()

s = []
# ---------------- 1쪽: 한눈에 보기 + 구성 ----------------
s.append(Paragraph('열차 접근 경보 (new_train_capture): 어떻게 작동하나', H1))
s.append(Paragraph('라즈베리파이 5 + HQ 카메라 → 랜선 → RDK X5 (PWC-Net 광학 흐름 + YOLO11m) · 2026-12-02 모니터 기차 영상 시연 기준', SUB))
s.append(cols(
    [Paragraph('한눈에 보기', H2)] + bl([
        '기차를 "알아보는" 방식이 아니라, <b>고정된 카메라 화면의 선로 끝(ROI)에서 1초 동안 움직인 넓이</b>로 다가오는 물체를 찾는다.',
        '라즈베리파이는 <b>찍어서 보내고 화면에 보여 주기만</b> 하고, 판정은 <b>RDK X5의 BPU</b>가 0.2초마다 한다.',
        '파이 화면에서 <b>ROI 상자 색</b>으로 상태를 본다: <font color="#1e9e3c"><b>초록</b></font> 정상 → <font color="#c9a400"><b>노랑</b></font> 움직임 감지 → <font color="#d62728"><b>빨강</b></font> 확정 경보.',
        '시연 결과: 기차가 없을 때 넓이 약 6,500 px(초록), 기차가 오면 10,000~19,000 px(빨강). <b>문턱 A = 8,800 px</b>.',
        '<b>노출 고정(30 ms)이 중요</b>: 자동 노출로 하늘이 하얗게 날아가면 기차가 없어도 16,000 px가 나와 계속 경보.',
        '창에서 <b>v</b> 키를 누르면 표시되는 화면 그대로 mp4로 녹화된다.']),
    [Paragraph('켜고 끄기', H2), code('~/Desktop/new_train_capture/pi/start_all.sh\n~/Desktop/new_train_capture/pi/stop_all.sh'),
     Paragraph('처음부터 화면을 녹화하려면:', P), code('start_all.sh --record-view'),
     Paragraph('조작 키 (RAILCAM live 창)', H3),
     table([['키', '하는 일'], ['v', '화면 녹화 시작 / 정지'], ['r', '초점 최고값(best) 초기화'], ['q', '창만 닫기 (송신·판정은 계속)']], [18 * mm, 95 * mm])],
    lw=0.58))
s.append(Spacer(1, 4))
s.append(img('fig_pipeline.png', cap='그림 1. 전체 구성. 초록 = 라즈베리파이, 파랑 = RDK X5. 파이가 보낸 사진으로 X5가 판정하고, 결과를 다시 파이 화면으로 돌려보낸다.', max_h=78 * mm))
s.append(PageBreak())

# ---------------- 2쪽: 화면 보는 법 ----------------
s.append(Paragraph('1. 화면 보는 법', H2))
s.append(cols(
    img('fig_view.jpg', width=(W - 8 * mm) * 0.62, cap='그림 2. 같은 카메라 위치에서 기차가 없을 때(왼쪽, 6,833 px → 초록)와 기차가 ROI에 들어왔을 때(오른쪽, 18,746 px → 빨강·ALARM). 아래는 ROI 주변 확대. 녹화 프레임과 판정 기록으로 다시 그린 그림.', max_h=150 * mm),
    [Paragraph('화면 요소', H3),
     table([['표시', '뜻'],
            ['맨 위 시각', '카메라 사진이 찍힌 시각. <b>멈춰 있으면 카메라 신호가 끊긴 것</b> (케이블 확인 후 다시 켜기)'],
            ['X5 connected / waiting', 'X5가 사진을 받고 있는지'],
            ['REC 번호', '사진 저장 중 (~/railcam/recordings/rec_시각/)'],
            ['ROI 상자 (색)', '판정 영역. 초록 정상 · 노랑 이번 판정만 경보 · 빨강 확정 경보(5번 중 3번)'],
            ['ROI move ○○px (A&gt;8800)', 'ROI 안에서 움직인 넓이와 문턱. 원본 2028×1520 기준 픽셀 수'],
            ['파란 상자 train 0.xx', 'YOLO가 찾은 기차와 신뢰도. 멀리 작은 기차는 못 찾는 경우가 많음'],
            ['ALARM (빨강 글자)', '확정 경보. 부저·LED를 연결했으면 같이 켜짐'],
            ['SCREEN REC', '화면 녹화 중 (v 키)'],
            ['SHARP / best', '가운데 회색 상자 선명도. 초점 링을 돌려 가장 높은 곳에 맞춤']],
           [42 * mm, (W - 8 * mm) * 0.38 - 42 * mm]),
     Paragraph('ROI 상자 표시는 X5가 판정할 때마다 보내는 결과로 그린다. 2초 넘게 결과가 오지 않으면 상자를 그리지 않는다.', CAP)],
    lw=0.62))
s.append(PageBreak())

# ---------------- 3쪽: 판정 방식과 임계값 ----------------
s.append(Paragraph('2. 판정 방식과 임계값을 정한 이유', H2))
s.append(cols(
    [Paragraph('0.2초마다 하는 일 (X5)', H3)] + bl([
        '<b>ROI 자르기</b>: 선로가 모이는 점 주변 160×120 px만 잘라 512×384로 3.2배 확대. 멀리 있는 작은 기차를 크게 보기 위해서다.',
        '<b>PWC-Net</b>: 지금 사진과 1초 전 사진을 비교해 픽셀마다 움직인 거리를 구한다. 초당 2 px(<b>T</b>) 넘게 움직인 픽셀이 "움직임".',
        '<b>YOLO11m</b>: 사람·차 등 <b>기차가 아닌 물체 상자 안의 움직임은 지운다</b>(사람이 지나가서 울리는 오경보 방지). 기차 상자는 남긴다.',
        '<b>넓이 판정</b>: 남은 움직임 넓이가 <b>A</b>(8,800 px)를 넘으면 경보, 최근 5번 중 3번이면 확정 경보.',
        '<b>결과 보내기</b>: 확정 경보 켜짐/꺼짐(A/N 신호)과 판정 결과 한 줄(ROI, 넓이, 기차 상자)을 파이로 보낸다.']),
    [Paragraph('왜 기차가 없어도 6,500 px가 나오나', H3),
     img('fig_heat.jpg', width=(W - 8 * mm) * 0.38, cap='그림 3. ROI를 확대한 사진(왼쪽)과 <b>똑같은 사진 두 장</b>을 넣었을 때 PWC-Net 흐름(오른쪽, 밝을수록 큼). 정상이면 전부 검정이어야 하지만 <b>무늬 없는 하늘</b>에서 큰 흐름이 나온다.'),
     Paragraph('PWC-Net은 무늬가 없는 곳에서 움직임을 지어낸다. 그래서 하늘이 들어간 ROI에서는 기차가 없어도 약 1/3(6,500 px 안팎)이 "움직임"으로 잡힌다. '
               'T를 올려도 이 부분은 사라지지 않았고(T=10에서도 경보 100%), 대신 <b>넓이 문턱 A를 그 위로 올려</b> 해결했다.', P)],
    lw=0.55))
s.append(img('fig_area.png', cap='그림 4. 시간에 따른 ROI 움직임 넓이와 문턱 A = 8,800 px(빨간 점선), 빨간 배경 = 확정 경보(A=8,800 기준). 왼쪽: 노출 30 ms 고정 — 기차가 지나갈 때만 문턱을 넘는다. 오른쪽: 송신기를 다시 켜며 자동 노출이 48 ms로 잡힌 구간 — 하늘이 하얗게 날아가 넓이가 16,000 px에 머물러 계속 경보.', max_h=50 * mm))
s.append(table([['구간 (노출 30 ms, ROI 960,685~1120,805)', '움직임 넓이', '결과 (A = 8,800)'],
                ['기차 없음', '4,902 ~ 7,483 px (보통 6,500 안팎)', '초록'],
                ['기차가 ROI에 들어오는 순간', '약 8,000 px', '노랑 → 곧 빨강'],
                ['기차 통과 중', '10,137 ~ 18,480 px', '빨강 (확정 경보)']],
               [W * 0.4, W * 0.35, W * 0.25]))
s.append(PageBreak())

# ---------------- 4쪽: 실행 방법 ----------------
s.append(Paragraph('3. 실행 방법', H2))
s.append(cols(
    [Paragraph('기본 (한 번에)', H3),
     code('cd ~/Desktop/new_train_capture/pi\n./start_all.sh                 # 송신기 + 화면 + X5 판정\n./start_all.sh --record-view   # 위 + 화면 녹화\n./alarm_status.sh              # 판정 상황·경보 횟수\n./stop_all.sh                  # 모두 끄기'),
     Paragraph('<b>start_all.sh</b>가 하는 일: ① 송신기를 노출 30 ms·게인 1.87로 고정해 켬(화면 창 포함, 사진 저장) → ② X5에서 판정을 tmux 세션 "alarm"으로 시작(A=8,800, T=2). '
               '값을 바꾸려면 <font name="MONO">A=9500 ./start_all.sh</font>처럼 앞에 붙인다(EXPO, GAIN, A, T).', P),
     Paragraph('<b>stop_all.sh</b>: X5 판정을 멈추고 결과 영상·CSV를 <font name="MONO">~/railcam/results/</font>로 가져온 뒤, 송신기를 끄고 화면 녹화 파일을 마무리한다.', P),
     Paragraph('따로 켜기', H3),
     code('# 파이: 송신기 (s 누르면 시작하는 초점 화면 없이 바로)\n./run_sender.sh --no-preview --view --record auto \\\n    --exposure-us 30000 --gain 1.87 [--record-view]\n# X5 판정 (파이에서 실행)\n./alarm_start.sh --A 8800 --T 2'),
     Paragraph('<font name="MONO">run_sender.sh</font>를 옵션 없이 켜면 먼저 초점 확인 화면이 뜨고, <b>s</b>를 눌러야 송신이 시작된다.', CAP)],
    [Paragraph('화면 녹화', H3)] + bl([
        '창에서 <b>v</b>: 녹화 시작, 다시 <b>v</b>: 정지. 시작할 때부터 녹화하려면 <font name="MONO">--record-view</font>.',
        '저장: <font name="MONO">~/railcam/view_videos/view_월일_시분초.mp4</font> (912×684, 5 fps). 화면에 보이는 ROI 색·기차 상자·ALARM이 그대로 들어간다.',
        '송신기를 끄면(stop_all.sh, Ctrl+C) 파일이 자동으로 마무리된다. 창을 q로 닫아도 마무리된다.',
        '원본 사진만 영상으로: <font name="MONO">./rec_to_mp4.sh [녹화 폴더]</font>. X5가 만든 판정 영상(흐름 색칠)은 stop_all.sh가 results 폴더로 가져온다.']) + [
     Paragraph('처음 설치·장면이 바뀌었을 때', H3)] + bl([
        '<b>초점</b>: 화면의 SHARP가 가장 높게 렌즈를 맞추고 고정 나사를 잠근다. 링을 돌릴 때 카메라 몸체를 잡는다(케이블이 흔들리면 신호가 끊김).',
        '<b>ROI</b>: <font name="MONO">./select_roi.sh</font>로 선로가 모이는 점 주변을 다시 그린다. <b>하늘은 되도록 적게</b> 넣는다.',
        '<b>문턱 A 다시 재기</b>: 기차 없이 1~2분 켜 두고 <font name="MONO">alarm_status.sh</font>나 결과 CSV에서 넓이를 본 뒤, 평상시 최대값보다 여유 있게(약 1.2배) 잡는다. '
        'X5 <font name="MONO">tools/tune.py</font>로 T별 넓이를 잴 수 있다.',
        '<b>노출</b>: 실제 현장 밝기에 맞춰 EXPO·GAIN을 정하되, <b>자동 노출로 두지 않는다</b>.']),
    lw=0.5))
s.append(PageBreak())

# ---------------- 5쪽: 파일 + 문제 해결 ----------------
s.append(Paragraph('4. 폴더 구성과 문제 해결', H2))
s.append(cols(
    [Paragraph('new_train_capture 폴더', H3),
     table([['파일', '하는 일'],
            ['pi/start_all.sh, stop_all.sh', '한 번에 켜기 / 끄기'],
            ['pi/pi_camera_sender.py', '카메라 촬영·전송·사진 저장, 화면(--view): ROI 색, 기차 상자, SHARP, 화면 녹화(v)'],
            ['pi/run_sender.sh', '송신기 실행 (파이 venv 사용, 초점 확인 화면 → s)'],
            ['pi/alarm_start / status / stop.sh', 'X5 판정 시작(--A, --T 전달) / 상황 / 멈추고 결과 가져오기'],
            ['pi/focus_check.py, live_view.py', '초점 확인 화면 / 저장된 사진으로 보는 화면'],
            ['pi/select_roi.sh, select_roi.py', 'ROI 마우스로 다시 그리기 → X5로 보냄'],
            ['pi/rec_to_mp4.sh', '저장된 사진 폴더 → mp4'],
            ['x5/rail_alarm_core.py', '판정 본체 (PWC-Net + YOLO, 결과를 파이로 보냄, --A/--T 옵션)'],
            ['x5/rail_alarm_T2.py, T1.py', '실행 파일 (T=2 / T=1)'],
            ['x5/calib.json, roi.json', 'PWC-Net 보정값 3.81 / ROI 960,685,1120,805'],
            ['x5/tools/', 'tune.py(T별 넓이), heat.py(흐름 그림), tex.py(무늬 마스크 시험), intervals.py(경보 구간)'],
            ['deploy.sh', '이 폴더 코드를 ~/railcam과 X5 ~/rail_alarm에 덮어쓰기']],
           [55 * mm, (W - 8 * mm) * 0.55 - 55 * mm]),
     Paragraph('모델 파일(pwcnet.hbm 8 MB, yolo11m …bin 21 MB)은 X5 <font name="MONO">~/rail_alarm/models/</font>에만 있다(폴더에 넣지 않음).', CAP)],
    [Paragraph('문제 해결', H3),
     table([['증상', '원인 / 할 일'],
            ['화면 시각이 멈춤', '카메라 신호 끊김(Camera frontend has timed out). 케이블 확인 → stop_all.sh → start_all.sh'],
            ['기차가 없는데 계속 빨강', '① 노출이 자동으로 잡혀 하늘이 날아감 → 노출 고정 ② ROI에 하늘이 많음 → ROI 다시 ③ 카메라가 흔들림 → 고정 ④ 장면이 바뀜 → A 다시 재기'],
            ['기차가 와도 초록', 'ROI가 선로 끝에서 벗어남, 또는 A가 너무 큼'],
            ['ROI 상자가 안 보임', 'X5 판정이 꺼져 있음 → alarm_status.sh 확인'],
            ['화면이 파랗거나 하얌', '송신기가 켜질 때의 장면으로 색·노출이 고정됨 → 카메라 방향을 맞춘 뒤 다시 켜기'],
            ['X5 waiting', '랜선·X5 전원 확인, ssh rdk 되는지 확인']],
           [38 * mm, (W - 8 * mm) * 0.45 - 38 * mm]),
     Paragraph('한계', H3)] + bl([
        'A = 8,800은 <b>모니터에 띄운 기차 영상</b>과 지금 ROI에서 잰 값이다. 실제 현장에서는 다시 재야 한다.',
        '기차가 없을 때 최대(7,483)와 기차가 있을 때 최소(10,137)의 차이가 크지 않아, 반사·조명 변화로 잘못된 경보가 날 수 있다.',
        '판정 1번 약 170 ms로 0.2초 예산에 빠듯하다(YOLO11s/n으로 바꾸면 여유).']),
    lw=0.55))

doc = SimpleDocTemplate(OUT, pagesize=landscape(A4), leftMargin=M, rightMargin=M, topMargin=11 * mm, bottomMargin=13 * mm,
                        title='열차 접근 경보 new_train_capture 작동 설명', author='railcam')
doc.build(s, onFirstPage=footer, onLaterPages=footer)
print('PDF:', OUT)
