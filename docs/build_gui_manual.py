# 열차 접근 경보 제어판 사용법 — A4 가로 PDF
#   사용: ~/tram_pi/.venv/bin/python docs/build_gui_manual.py [출력.pdf]
#   그림: docs/제어판/*.png (제어판 캡처, 카메라 화면 자리는 2026-12-02 시연 화면 녹화 프레임)
import os, sys
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), '열차접근경보_제어판_사용법_가로.pdf')
FN = '/usr/share/fonts/truetype/nanum/'
pdfmetrics.registerFont(TTFont('NG', FN + 'NanumGothic.ttf'))
pdfmetrics.registerFont(TTFont('NGB', FN + 'NanumBarunGothicBold.ttf'))
pdfmetrics.registerFontFamily('NG', normal='NG', bold='NGB', italic='NG', boldItalic='NGB')
pdfmetrics.registerFont(TTFont('MONO', FN + 'NanumGothicCoding.ttf'))
BLUE = colors.HexColor('#0f4a96'); GRAY = colors.HexColor('#555555'); LIGHT = colors.HexColor('#edf4fd')
WARN = colors.HexColor('#fff4e5')

H1 = ParagraphStyle('h1', fontName='NGB', fontSize=20, leading=26, textColor=BLUE, spaceAfter=3)
SUB = ParagraphStyle('sub', fontName='NG', fontSize=10, leading=14, textColor=GRAY, spaceAfter=8)
H2 = ParagraphStyle('h2', fontName='NGB', fontSize=14, leading=19, textColor=BLUE, spaceBefore=2, spaceAfter=5)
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
WBOX = ParagraphStyle('wbox', parent=BOX, backColor=WARN, borderColor=colors.HexColor('#e08a00'))

PW, PH = landscape(A4); M = 14 * mm; W = PW - 2 * M

def img(path, width=W, cap=None, max_h=None):
    w, h = PILImage.open(path).size; hh = width * h / w
    if max_h and hh > max_h: width, hh = width * max_h / hh, max_h
    out = [Image(path, width=width, height=hh)]
    if cap: out.append(Paragraph(cap, CAP))
    return KeepTogether(out)
def CW(frac, gap=8 * mm): return (W - gap) * frac   # 두 단 중 한 단 너비
def bl(items, style=B): return [Paragraph(t, style, bulletText='•') for t in items]
def nl(items):
    return [Paragraph(t, B, bulletText=f'{i}.') for i, t in enumerate(items, 1)]
def table(rows, widths, head=True):
    data = [[Paragraph(c, TBH if (i == 0 and head) else TB) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#c8c8c8')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
          ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]
    if head: st.append(('BACKGROUND', (0, 0), (-1, 0), LIGHT))
    t.setStyle(TableStyle(st)); return t
def cols(left, right, lw=0.5, gap=8 * mm):
    unwrap = lambda x: [y for e in (x if isinstance(x, list) else [x]) for y in (e._content if isinstance(e, KeepTogether) else [e])]
    left, right = unwrap(left), unwrap(right)
    l, r = (W - gap) * lw, (W - gap) * (1 - lw)
    t = Table([[left, right]], colWidths=[l + gap / 2, r + gap / 2])
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                           ('RIGHTPADDING', (0, 0), (0, 0), gap / 2), ('LEFTPADDING', (1, 0), (1, 0), gap / 2)]))
    return t
def code(txt): return Paragraph(txt.replace('&', '&amp;').replace('<', '&lt;').replace('\n', '<br/>').replace('  ', '&nbsp;&nbsp;'), CODE)

def footer(c, d):
    c.saveState(); c.setFont('NG', 8); c.setFillColor(GRAY)
    c.drawString(M, 7 * mm, '열차 접근 경보 제어판 사용법 · new_train_capture · 2026-12-03')
    c.drawRightString(PW - M, 7 * mm, f'{d.page}'); c.restoreState()

# ---------- 번호 붙인 그림 ----------
def badges(src, dst, marks):                           # marks: [(번호, x, y)] — 캡처 픽셀 좌표
    im = PILImage.open(src).convert('RGB'); dr = ImageDraw.Draw(im)
    f = ImageFont.truetype(FN + 'NanumBarunGothicBold.ttf', 26); r = 20
    for n, x, y in marks:
        dr.ellipse((x - r, y - r, x + r, y + r), fill=(230, 40, 120), outline='white', width=3)
        dr.text((x, y + 1), str(n), font=f, fill='white', anchor='mm')
    im.save(dst); return dst
MAIN = badges('제어판/01_main_alarm.png', '제어판/01_main_badges.png', [
    (1, 470, 480), (2, 1300, 58), (3, 1400, 150), (4, 1400, 300), (5, 1258, 369),
    (6, 998, 397), (7, 1278, 560), (8, 300, 712)])

# ---------- 본문 ----------
s = []
s += [Paragraph('열차 접근 경보 제어판 사용법', H1),
      Paragraph('라즈베리파이 5 + HQ 카메라 → 랜선 → RDK X5 (PWC-Net + YOLO11m) · 실행·설정·녹화를 이 창 하나로', SUB)]
s.append(cols(
    [img(MAIN, width=CW(0.56), cap='제어판 전체 (카메라 화면 자리는 2026-12-02 모니터 시연 화면 녹화 장면: 기차가 ROI에 들어와 확정 경보, 녹화 중)')],
    [Paragraph('켜는 방법', H3),
     *bl(['바탕화면 <b>열차경보_제어판</b> 아이콘 더블클릭',
          '또는 터미널에서 <font face="MONO">~/Desktop/new_train_capture/gui.sh</font>',
          '창이 뜨면 마지막에 쓴 설정 묶음(처음엔 <b>simulation</b>)이 자동으로 채워짐']),
     Paragraph('화면 구성', H3),
     table([['번호', '이름', '하는 일'],
            ['1', '카메라 화면', 'ROI 상자 색으로 경보 상태, 파란 상자 = YOLO 기차, 가운데 회색 상자 = 초점 재는 곳'],
            ['2', '설정 묶음', '저장된 설정 고르기 · 저장 · 다른 이름으로 · 삭제'],
            ['3', '경보 설정', '넓이 문턱 A, 흐름 문턱 T, 모니터 시연 모드, 녹화 때 원본 저장'],
            ['4', 'ROI', '감시 영역 좌표, 화면에서 드래그로 그리기'],
            ['5', '고급 설정', '노출·게인·전송·보정값·GPIO (평소엔 접어 둠)'],
            ['6', '실행 버튼', '카메라 켜기, 경보 시작/정지, 녹화, 설정 적용, 모두 끄기'],
            ['7', '상태·기록', '지금 상태, 확정 경보 횟수, 전송 속도, 실행 기록'],
            ['8', '초점 선명도', '렌즈 초점을 맞출 때 보는 숫자']],
           [10 * mm, 22 * mm, 82 * mm])],
    lw=0.56))
s.append(PageBreak())

# 2쪽: 기본 순서
s.append(Paragraph('기본 사용 순서', H2))
s.append(cols(
    [*nl(['<b>제어판 켜기</b> — 바탕화면 아이콘. 랜선으로 X5가 연결돼 있어야 함 (X5 전원 먼저)',
          '<b>설정 묶음 고르기</b> — 모니터 시연이면 <b>simulation</b>, 현장이면 그곳에 맞춰 저장한 묶음',
          '<b>◎ 카메라 켜기</b> — 판정 없이 화면만 나옴. 카메라 방향을 맞춤',
          '<b>렌즈 맞추기 (손으로)</b> — 조리개링: 화면이 너무 어둡거나 하늘이 하얗게 날아가지 않게. '
          '초점링: 아래 <b>초점 선명도</b> 숫자가 가장 커지는 곳. 다시 잴 땐 <b>최고값 초기화</b>',
          '<b>ROI 정하기</b> — <b>화면에서 ROI 그리기</b> → 카메라 화면에서 선로(기차가 다가올 곳)를 드래그. 4:3으로 자동 맞춤',
          '<b>▶ 경보 시작</b> — X5 판정 시작. 상태가 “● 경보 판정 중 확정 경보 N번”으로 바뀜',
          '<b>● 녹화 시작 / ■ 녹화 정지</b> — 필요할 때만. 화면(ROI·기차 상자 포함) mp4 + 원본 프레임',
          '<b>모두 끄기</b> — 경보·카메라·녹화를 정리하고 결과를 가져옴. 창을 닫을 때도 끌지 물어봄']),
     Paragraph('렌즈의 초점·조리개는 손으로 돌리는 수동 렌즈라 전기 연결이 없어 프로그램이 값을 읽을 수 없습니다. '
               '대신 화면 밝기와 <b>초점 선명도</b> 숫자로 결과를 확인합니다. 노출(30 ms)·게인(1.87)은 프로그램이 고정합니다.', BOX),
     Paragraph('바꾼 값이 마음에 들면 <b>저장</b>(지금 묶음 덮어쓰기) 또는 <b>다른 이름으로</b>(예: 현장_오후)를 눌러 두세요. '
               '저장하지 않으면 창을 닫을 때 사라집니다.', P)],
    [img('제어판/03_roi_draw.png', width=CW(0.5), cap='ROI 그리기 중: 버튼이 “드래그하세요…”로 바뀌고, 드래그한 곳에 분홍 상자가 그려짐 (Esc = 취소). '
         '놓으면 4:3으로 맞춘 좌표가 ROI 칸에 들어감. 경보 판정 중이면 새 ROI로 다시 시작할지 물어봄.', max_h=105 * mm)],
    lw=0.5))
s.append(PageBreak())

# 3쪽: 화면 읽기 + 버튼
s.append(Paragraph('카메라 화면 읽는 법 · 버튼 설명', H2))
s.append(cols(
    [table([['표시', '뜻'],
            ['<font color="#00aa00"><b>초록</b></font> ROI 상자', '정상 (움직임 넓이가 A 이하)'],
            ['<font color="#cc9900"><b>노랑</b></font> ROI 상자', '이번 판정 한 번만 경보 (넓이 &gt; A)'],
            ['<font color="#dd0000"><b>빨강 굵은</b></font> ROI 상자', '<b>확정 경보</b>: 최근 5번 판정 중 3번 경보 → 위에 ALARM 표시, 부저·LED(연결 시) 켜짐'],
            ['<font color="#0088ff"><b>파란</b></font> 상자 train 0.77', 'YOLO가 찾은 기차와 신뢰도. 기차 상자 안 움직임은 지우지 않음'],
            ['하늘색 점선', '제어판에 지금 적힌 ROI (판정 중 ROI와 같으면 겹쳐 보임)'],
            ['회색 큰 상자', '초점 선명도를 재는 화면 가운데 400×300 영역'],
            ['ROI move 1677px (A&gt;8800)', 'ROI 안에서 움직인 넓이 / 경보 문턱'],
            ['위 검은 줄', '시각, X5 연결 여부, REC = 원본 프레임 저장 중, SCREEN REC = 화면 녹화 중'],
            ['SHARP 7.2 best 13.9', '지금 초점 선명도 / 지금까지 최고값']],
           [44 * mm, 86 * mm])],
    [table([['버튼', '하는 일', '언제'],
            ['◎ 카메라 켜기', '카메라 화면만 켬 (판정 없음)', '방향·초점·조리개·ROI 맞출 때'],
            ['▶ 경보 시작', '카메라가 꺼져 있으면 같이 켜고, ROI·보정값을 X5에 보낸 뒤 판정 시작', '맞추기가 끝난 뒤'],
            ['‖ 경보 정지', 'X5 판정만 멈춤 (화면은 계속), 결과 영상·CSV를 파이로 가져옴', '설정을 바꿔 다시 볼 때'],
            ['● 녹화 시작<br/>■ 녹화 정지', '화면 mp4 녹화 (+ 설정에 따라 원본 프레임 저장)', '시연·실험 기록'],
            ['설정 적용', '바뀐 값으로 다시 시작. 경보는 다시 시작, 노출 등 카메라 값이 바뀌었으면 카메라도 다시 켬', 'A·T·ROI 등을 고친 뒤'],
            ['모두 끄기', '전부 끄고 결과 정리', '끝날 때'],
            ['경보 결과 폴더', '~/railcam/results (X5 판정 결과 mp4·CSV)', ''],
            ['녹화 폴더', 'new_train_capture/results (화면 녹화 mp4)', '']],
           [27 * mm, 70 * mm, 37 * mm])],
    lw=0.49))
s.append(Spacer(1, 4 * mm))
s.append(Paragraph('상태 표시줄: <b>○ 모두 꺼짐</b> / <font color="#0066aa"><b>● 카메라만 켜짐</b></font> / '
                   '<font color="#008800"><b>● 경보 판정 중 확정 경보 0번</b></font> (경보가 나면 빨간색) / '
                   '<font color="#aa6600"><b>● X5 판정만 켜짐</b></font> (카메라가 꺼진 이상한 상태 → 모두 끄기 후 다시). '
                   '2초마다 갱신되며, 녹화 중이면 “● 녹화 중”이 붙습니다. 버튼은 지금 할 수 있는 것만 눌립니다.', BOX))
s.append(PageBreak())

# 4쪽: 설정값
s.append(Paragraph('설정값과 설정 묶음', H2))
s.append(cols(
    [table([['설정', '뜻', 'simulation 값'],
            ['넓이 문턱 A (px)', 'ROI 안 움직임 넓이가 이 값을 넘으면 경보. <b>오경보가 많으면 올리고, 기차를 늦게 잡으면 내림</b>', '8800'],
            ['흐름 문턱 T (px/s)', '이보다 빨리 움직인 픽셀만 넓이로 셈. 2 = 안전형', '2.0'],
            ['모니터 시연 모드', 'TV·노트북 상자 안 움직임을 지우지 않음. 모니터에 영상을 틀어 시연할 때만 켬, <b>실제 선로에선 끔</b>', '켬'],
            ['녹화 때 원본 저장', '녹화 버튼을 누르면 원본 JPEG도 저장 (X5에서 다시 돌려 볼 수 있음, 용량 큼)', '켬'],
            ['ROI', '감시 영역 (원본 2028×1520 좌표, 가로:세로 4:3)', '960,685,1120,805'],
            ['<i>고급</i> 노출 (ms)', '고정 노출. 자동이면 하늘이 날아가 오경보 → 30 ms 권장', '30.0'],
            ['<i>고급</i> 게인', '고정 아날로그 게인', '1.87'],
            ['<i>고급</i> 초당 장수 / JPEG 화질', '파이→X5 전송 (판정은 5장/초 기준)', '5.0 / 90'],
            ['<i>고급</i> PWC 보정값', '광학흐름 단위 보정 (기차 영상에서 잰 값, 보통 그대로)', '3.81'],
            ['<i>고급</i> 부저 / LED GPIO', 'BCM 번호, -1 = 안 씀', '-1 / -1']],
           [36 * mm, 76 * mm, 25 * mm])],
    [img('제어판/02_camera_only_adv.png', width=CW(0.47), cap='카메라만 켠 상태 + “고급 설정 보기”를 켠 모습', max_h=82 * mm),
     Paragraph('설정 묶음 = <font face="MONO">presets/이름.json</font> 파일 하나. 복사해서 다른 컴퓨터로 옮길 수 있음. '
               '값을 바꾼 뒤 실행 중이면 <b>설정 적용</b>을 눌러야 반영됩니다.', P)],
    lw=0.53))
s.append(Paragraph('실제 선로로 옮길 때: ① 새 묶음을 “다른 이름으로” 만들기 → ② 모니터 시연 모드 끄기 → ③ 카메라 켜서 조리개·초점 → '
                   '④ ROI 새로 그리기 → ⑤ 기차 없을 때 경보 시작해서 “ROI move” 값 보기 → A를 그보다 넉넉히 위로 → ⑥ 저장. '
                   '(simulation의 A=8800·ROI는 모니터 시연용이라 다른 장면에선 기차 없이도 경보가 날 수 있음)', WBOX))
s.append(PageBreak())

# 5쪽: 문제 해결 + 파일
s.append(Paragraph('문제가 생겼을 때 · 파일 위치', H2))
s.append(cols(
    [table([['증상', '확인할 것'],
            ['카메라 화면이 새까맘 (선명도 0)', '렌즈 캡, 조리개가 닫혀 있는지. 노출은 30 ms로 고정이라 조리개를 열어야 밝아짐'],
            ['“카메라 켜지지 않음”', '카메라를 다른 프로그램(rpicam, 예전 start_all.sh 창 등)이 쓰는 중인지 → 모두 끄기 후 다시. 기록 창의 오류 확인'],
            ['경보 시작했는데 “X5에 ROI를 못 보냄”', '랜선, X5 전원. 터미널에서 <font face="MONO">ssh rdk</font>가 되는지'],
            ['기차 없는데 확정 경보가 계속 남', 'ROI가 장면에 맞는지, 모니터 시연 모드를 실제 선로에서 켰는지, 하늘·구름이 ROI에 많은지 → ROI 다시 그리기, A 올리기'],
            ['기차가 와도 경보가 늦음', 'A를 내리기, ROI를 기차가 먼저 보이는 먼 곳으로'],
            ['“X5 판정만 켜짐”', '카메라만 꺼진 상태 → 모두 끄기 후 ▶ 경보 시작'],
            ['바꾼 값이 반영 안 됨', '실행 중이면 설정 적용을 눌러야 함']],
           [48 * mm, 82 * mm])],
    [table([['무엇', '어디'],
            ['제어판 프로그램', 'new_train_capture/control_gui.py, gui.sh'],
            ['설정 묶음', 'new_train_capture/presets/*.json'],
            ['파이 코드 (송신기 등)', 'new_train_capture/pi/'],
            ['X5 코드 / 모델', 'X5 ~/rail_alarm/ (모델은 ~/rail_alarm/models/ 에만 있음)'],
            ['화면 녹화 mp4', 'new_train_capture/results/view_날짜_시각.mp4'],
            ['원본 프레임', '~/railcam/recordings/rec_날짜_시각/'],
            ['경보 결과 mp4·CSV', '~/railcam/results/live_날짜_시각.*'],
            ['송신기 기록', 'new_train_capture/pi/sender.log']],
           [38 * mm, 92 * mm]),
     Spacer(1, 4 * mm),
     Paragraph('다른 라즈베리파이에서 쓰려면: 폴더를 <font face="MONO">~/Desktop/new_train_capture</font>에 두고, '
               '<font face="MONO">~/tram_pi/.venv</font>(picamera2·OpenCV), <font face="MONO">ssh rdk</font> 설정, '
               'X5의 <font face="MONO">~/rail_alarm</font>(코드는 x5/ 폴더, deploy.sh로 복사)와 모델 파일이 필요합니다.', BOX)],
    lw=0.5))
s.append(Spacer(1, 3 * mm))
s.append(Paragraph('명령줄로도 쓸 수 있음 (예전 방식, 따로 뜨는 RAILCAM 창):', P))
s.append(code('cd ~/Desktop/new_train_capture/pi\n./start_all.sh        # 시작 (노출 30 ms, A=8800, T=2, 모니터 시연)\n./stop_all.sh         # 끄기'))

doc = SimpleDocTemplate(OUT, pagesize=landscape(A4), leftMargin=M, rightMargin=M, topMargin=11 * mm, bottomMargin=13 * mm,
                        title='열차 접근 경보 제어판 사용법', author='new_train_capture')
doc.build(s, onFirstPage=footer, onLaterPages=footer)
print('[PDF]', OUT)
