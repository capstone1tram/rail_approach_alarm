from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage

pdfmetrics.registerFont(TTFont('NG', '/usr/share/fonts/truetype/nanum/NanumGothic.ttf'))
pdfmetrics.registerFont(TTFont('NGB', '/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf'))
BLUE = colors.HexColor('#0f4a96'); GRAY = colors.HexColor('#555555'); LIGHT = colors.HexColor('#edf4fd')

H1 = ParagraphStyle('h1', fontName='NGB', fontSize=20, leading=26, textColor=BLUE, spaceAfter=4)
SUB = ParagraphStyle('sub', fontName='NG', fontSize=10, leading=14, textColor=GRAY, spaceAfter=10)
H2 = ParagraphStyle('h2', fontName='NGB', fontSize=14, leading=19, textColor=BLUE, spaceBefore=10, spaceAfter=6)
H3 = ParagraphStyle('h3', fontName='NGB', fontSize=11.5, leading=16, spaceBefore=6, spaceAfter=3)
P = ParagraphStyle('p', fontName='NG', fontSize=10, leading=15.5, spaceAfter=5)
B = ParagraphStyle('b', parent=P, leftIndent=12, bulletIndent=2, spaceAfter=2)
CAP = ParagraphStyle('cap', fontName='NG', fontSize=8.5, leading=12, textColor=GRAY, spaceBefore=2, spaceAfter=8)
TB = ParagraphStyle('tb', fontName='NG', fontSize=9, leading=13)
TBH = ParagraphStyle('tbh', fontName='NGB', fontSize=9, leading=13)
BOX = ParagraphStyle('box', parent=P, backColor=LIGHT, borderColor=colors.HexColor('#257de0'), borderWidth=0.8, borderPadding=8, spaceBefore=6, spaceAfter=12)

W = A4[0] - 36 * mm
def img(path, width=W, cap=None):
    w, h = PILImage.open(path).size
    out = [Image(path, width=width, height=width * h / w)]
    if cap: out.append(Paragraph(cap, CAP))
    return KeepTogether(out)
def bl(items): return [Paragraph(t, B, bulletText='•') for t in items]
def table(rows, widths):
    data = [[Paragraph(c, TBH if i == 0 else TB) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), LIGHT), ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#c8c8c8')),
                           ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
    return t

s = []
s.append(Paragraph('열차 접근 경보: 어떻게 인식하고, 왜 이런 결과가 나왔나', H1))
s.append(Paragraph('2026-12-02 실험 정리 · 라즈베리파이 5 + HQ 카메라 → RDK X5 (PWC-Net + YOLO11m)', SUB))

s.append(Paragraph('한눈에 보기', H2))
s += bl(['이 시스템은 기차를 "알아보는" 방식이 아니라, <b>고정된 카메라 화면에서 1초 동안 움직인 부분의 넓이</b>로 다가오는 물체를 찾는 방식이다.',
         '흔들림을 보정한(고정 카메라처럼 만든) 실제 기차 영상에서는 <b>멀리 있는 기차 위에서만 움직임이 잡혔고, 1.1초에 첫 경보</b>가 났다. (같은 영상에서 YOLO만으로는 14.6초에 처음 검출 — 11월 25일 실험, 모델 다름)',
         '손으로 찍은 원본 영상, 카메라가 움직인 구간, 노트북 화면 촬영은 <b>배경 전체가 움직이거나(→ 항상 경보) 노트북이 물체로 잡혀(→ 반응 0)</b> 판단이 불가능했다.',
         '결론: 시스템이 "인식을 못 한" 것이 아니라 <b>"카메라 고정"이라는 전제가 깨져서</b> 나온 결과. 수원역 실촬영에서는 삼각대 고정이 가장 중요하다.'])

s.append(Paragraph('1. 시스템 구성과 인식 방식', H2))
s.append(img('fig_pipeline.png', cap='그림 1. 처리 흐름. 라즈베리파이는 찍어서 보내기만 하고, 판정은 RDK X5의 BPU(신경망 가속기)에서 한다.'))
s.append(Paragraph('단계별 설명', H3))
s += bl(['<b>① 카메라</b>: 0.2초마다 2028×1520 사진 1장. 시작 2초 뒤 노출·화이트밸런스를 고정한다. 밝기가 바뀌면 배경이 "움직인 것"처럼 보이기 때문.',
         '<b>② ROI</b>: 화면 전체가 아니라 <b>선로 먼 끝의 작은 상자</b>만 잘라 512×384로 확대한다. 멀리 있는 작은 기차의 움직임을 크게 보기 위해서다.',
         '<b>③ PWC-Net(광학 흐름)</b>: 지금 장면과 1초 전 장면을 비교해 <b>픽셀마다 몇 px 움직였는지</b> 계산한다. 1초에 2px(T) 넘게 움직인 픽셀을 "움직임"으로 본다.',
         '<b>④ YOLO11m</b>: 사람·차 같은 물체를 찾아, <b>기차가 아닌 물체 상자 안의 움직임은 지운다</b>. 사람이 지나가서 울리는 오경보를 막기 위한 규칙.',
         '<b>⑤ 판정</b>: 남은 움직임 넓이가 <b>50px(A)</b>를 넘으면 경보, <b>최근 5번 중 3번</b> 경보면 확정 경보. 확정 경보는 파이로 신호를 보내 부저·LED를 켠다.'])
s.append(Paragraph('<b>중요한 전제</b>: 카메라가 고정되어 있으면 배경(나무·선로·하늘)은 움직임이 0이다. 그래서 "1초 동안 움직인 것" = 다가오는 물체가 된다. '
                   '반대로 카메라가 조금이라도 흔들리면 <b>화면 전체가 움직인 것</b>이 되어 ROI가 가득 차고 계속 경보가 난다. 문턱이 1초에 2px로 매우 작기 때문이다.', BOX))

s.append(Paragraph('오늘 확인한 기본 성능', H3))
s.append(table([['항목', '결과'],
                ['카메라 → X5 전송 (랜선 직결)', '5.0~5.1 fps, 프레임 간격 0.200초, 빠진 프레임 0'],
                ['판정 1번 시간', '평균 약 160~170ms (PWC 약 85 + YOLO 약 90), 0.2초 예산 안'],
                ['PWC-Net 보정값(calib)', '기차 영상에서 3.81 (정상). 교실 흰 벽에서 만든 2.12는 무늬가 없어 잘못된 값 → 교체함']],
               [55 * mm, W - 55 * mm]))

s.append(Paragraph('2. 실험 1: 실제 기차 영상을 X5에 직접 넣기', H2))
s.append(Paragraph('다운로드한 「실제 기차 접근 영상」(영국 Keynsham, 49.6초)을 0.1초 간격 사진으로 잘라 X5의 폴더 모드로 판정했다. 카메라 없이 판정 과정만 시험한 것이다.', P))
s.append(img('fig_scene.jpg', width=W * 0.7, cap='그림 2. 원본 영상과 ROI(노란 상자). 촬영자가 카메라를 손에 들고 기차를 따라 움직여서 장면이 계속 흔들린다.'))
s.append(img('fig_orig_vs_stab.jpg', cap='그림 3. 같은 8초 시점. 왼쪽(원본)은 ROI 전체가 빨강(움직임), 오른쪽(흔들림 보정)은 배경이 보라(정지)이고 멀리 있는 기차만 빨강.'))
s.append(img('fig_area.png', width=W * 0.95, cap='그림 4. 시간에 따른 움직임 넓이(로그 눈금). 원본은 처음부터 끝까지 ROI 전체(43,200px)에 붙어 있다. 보정 영상은 기차가 멀 때 수백~수천 px, 가까워질수록 커져 30초 이후 ROI를 가득 채운다.'))
s.append(table([['', '원본 (손떨림)', '흔들림 보정 (고정 카메라처럼)'],
                ['판정 횟수', '243번 중 243번 경보', '173번 중 167번 경보'],
                ['첫 경보 / 확정', '처음부터 (의미 없음)', '1.1초 / 1.5초'],
                ['움직임이 잡힌 곳', 'ROI 전체 (카메라 흔들림)', '멀리 있는 기차 위만'],
                ['해석', '판단 불가', '기차 때문에 울린 경보가 맞음']],
               [32 * mm, (W - 32 * mm) / 2, (W - 32 * mm) / 2]))
s.append(Spacer(1, 6))
s.append(img('fig_stab_seq.jpg', cap='그림 5. 보정 영상 12초(기차 멀리, 작은 빨강)와 25초(가까이, 기차 전체가 빨강). 움직임이 기차를 따라간다.'))
s.append(Paragraph('<b>한계</b>: 이 영상은 처음부터 기차가 보여서 "기차가 없을 때 조용한지(오경보)"는 확인하지 못했다. 15초·20초에 보정이 순간적으로 어긋나 크게 튄 구간도 있다.', P))

s.append(Paragraph('3. 실험 2: 노트북 화면을 카메라로 찍기', H2))
s.append(Paragraph('같은 원본 영상을 노트북에 띄우고 HQ 카메라로 촬영해, 카메라 → 전송 → X5 판정 → 경보 신호까지 전체 경로를 실시간으로 돌렸다(약 3분, 판정 944번, 평균 167ms). 동시에 카메라 화면을 녹화했다.', P))
s.append(Paragraph('무슨 일이 있었나', H3))
s += bl(['<b>처음 약 65초</b>: 카메라가 노트북이 아닌 다른 곳을 가까이 찍으며 움직여서 ROI 전체가 움직임 → 계속 경보.',
         '<b>카메라를 다시 놓은 뒤</b>: 움직임 넓이가 <b>정확히 0</b> → 경보 없음. 원인은 아래 그림.'])
s.append(img('fig_laptop.jpg', width=W * 0.68, cap='그림 6. YOLO가 노트북을 laptop(92%)으로 찾았고, 그 상자가 화면 전체를 덮는다. ROI(노랑)가 상자 안에 통째로 들어가 "기차가 아닌 물체 안의 움직임은 지운다" 규칙에 의해 화면 속 기차의 움직임까지 모두 지워졌다.'))
s.append(Paragraph('고친 것: X5 프로그램에 <b>--screen-demo</b> 옵션을 추가했다. 이 옵션을 주면 tv(62)·laptop(63) 상자는 움직임을 지우지 않는다. 모니터 시연용이며 실제 현장에서는 쓸 필요가 없다.', P))

s.append(Paragraph('4. 실험 3: 고친 뒤 녹화본 다시 돌리기', H2))
s.append(Paragraph('실험 2의 녹화본(4,788장)을 --screen-demo로 X5에서 다시 판정했다. 이번에는 노트북이 지우지 않으니 반응은 생겼지만, <b>거의 항상 ROI 전체가 움직임</b>으로 잡혔다.', P))
s.append(img('fig_replay.jpg', width=W * 0.55, cap='그림 7. 고친 뒤 결과. ROI가 항상 빨강(움직임 가득) → 계속 경보.'))
s.append(img('fig_shake.jpg', cap='그림 8. 녹화본에서 1초 간격의 두 장. 노트북은 그대로인데, 화면 속 장면(원본 영상)이 손떨림으로 크게 흔들려 있다. 이 흔들림이 ROI 전체를 움직임으로 만든다.'))
s.append(Paragraph('즉 실험 1의 "원본 = 전부 경보"와 같은 이유다. 처음에는 화면 촬영 잡음(깜빡임·반사) 탓으로 추정했으나, 녹화를 확인해 보니 그 구간에도 영상이 재생 중이었고 원본 손떨림이 더 직접적인 원인으로 보인다(화면 잡음의 영향은 따로 확인하지 못함).', P))

s.append(PageBreak())
s.append(Paragraph('5. 왜 이런 결과가 나왔나 (정리)', H2))
s.append(table([['상황', '결과', '이유'],
                ['고정 카메라처럼 보정한 기차 영상', '기차 위만 움직임, 1.1초 경보', '배경이 안 움직이니 기차만 남음 (설계대로)'],
                ['손으로 찍은 원본 영상', '항상 경보', '장면 전체가 1초에 2px 넘게 흔들림'],
                ['카메라가 움직인 구간', '항상 경보', '같은 이유 (카메라 자체가 흔들림)'],
                ['노트북 화면 촬영 (고치기 전)', '반응 0', 'YOLO가 노트북을 물체로 보고 그 안 움직임을 지움'],
                ['노트북 화면 촬영 (고친 뒤)', '항상 경보', '화면 속 원본 영상의 손떨림']],
               [48 * mm, 40 * mm, W - 88 * mm]))
s.append(Spacer(1, 8))
s.append(Paragraph('이 방식은 <b>"카메라는 고정, 움직이는 건 기차뿐"</b>일 때 강하다. 멀리서 작게 보이는 기차도 움직임으로 일찍 잡는다(YOLO만 쓸 때보다 빠름). 반대로 카메라·장면이 흔들리면 모든 것이 움직임이 되어 구분이 불가능해진다.', BOX))

s.append(Paragraph('6. 수원역 실촬영 체크리스트 (KTX·무궁화호)', H2))
s += bl(['<b>삼각대로 카메라를 단단히 고정</b>. 바람·사람 손에 흔들리지 않게. 오늘 결과에서 가장 중요한 교훈.',
         '선로 먼 끝(기차가 처음 나타나는 곳)이 화면 안에 들어오게 방향을 잡고, 시작 화면에서 초점(SHARP 최대)을 맞춘 뒤 s.',
         '해가 들어가거나 구름이 지나가 밝기가 크게 바뀌면 오경보 가능 → 노출은 시작 시 고정되므로 촬영 시작 시점의 밝기를 기록해 둘 것.',
         '<b>녹화</b>: <font name="NG">~/railcam/run_sender.sh --view --record auto</font> → 돌아와서 X5 폴더 모드로 ROI·문턱을 바꿔 가며 몇 번이고 다시 분석 가능.',
         '기차가 <b>없는 시간</b>도 길게 찍어 둘 것 (오경보 시험용: 사람·나무·새·밝기 변화).',
         '가능하면 기차가 지나간 시각이나 거리 기준점(신호기·전주)을 메모 → 감지 거리 검증에 사용.'])

s.append(Paragraph('7. 파일 위치', H2))
s.append(table([['내용', '위치'],
                ['이 보고서와 그림', '파이 ~/railcam/report/'],
                ['실험 1 결과 영상(보정)', '파이 ~/railcam/result_stab.mp4, X5 ~/rail_alarm/runs/stab/'],
                ['실험 2 녹화 / 실시간 결과', '파이 ~/railcam/recordings/rec_1202_182110/, ~/railcam/results/live_1202_182241.mp4'],
                ['실험 3 결과 영상', '파이 ~/railcam/results/replay1_screen_demo.mp4'],
                ['진행 기록', '파이 ~/railcam/실험준비_인계.md (X5에도 사본)']],
               [45 * mm, W - 45 * mm]))

def footer(c, d):
    c.setFont('NG', 8); c.setFillColor(GRAY); c.drawRightString(A4[0] - 18 * mm, 10 * mm, f'{d.page}')
doc = SimpleDocTemplate('열차접근경보_인식방식_실험결과_2026-12-02.pdf', pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                        topMargin=16 * mm, bottomMargin=16 * mm, title='열차 접근 경보 인식 방식과 실험 결과', author='')
doc.build(s, onFirstPage=footer, onLaterPages=footer)
print('ok')
