# 기준 논문 방식(광학흐름 + YOLO) 열차 접근 경보 — RDK X5 보드용 실시간 판정 코드 (핵심)
# 실행은 rail_alarm_T2.py 또는 rail_alarm_T1.py 로 (이 파일은 두 실행 파일이 같이 쓰는 본체)
# 판정 규칙 (Colab v4 노트북과 같음):
#   1초 전 프레임 vs 지금 프레임 → ROI를 잘라 512×384로 확대 → PWC-Net(.bin, BPU)로 흐름
#   → 흐름을 원본 픽셀 단위로 되돌림 → T를 넘는 픽셀만 남김 → YOLO(.bin, BPU)가 찾은 '열차가 아닌 물체' 상자 안은 지움
#   → 남은 넓이(원본 픽셀)가 A를 넘으면 경보 → 최근 5번 중 3번 경보면 '확정 경보'
# 입력: net(라즈베리파이가 와이파이로 보내는 HQ 카메라 프레임) / mipi(보드 카메라) / usb(USB 카메라) / folder(저장된 프레임 폴더로 검증, 정답 CSV가 있으면 거리도 출력)
# 처음 한 번: --selftest 로 모델 입출력 확인 + PWC-Net 흐름 단위 자동 보정(calib.json 저장)
# 콘솔 출력은 영어 (보드 터미널 한글 깨짐 방지)
import os, sys, re, glob, json, time, argparse, collections   # 기본 도구
import socket, struct, threading                       # 네트워크 수신 (net 입력)
import numpy as np                                     # 배열 계산
import cv2                                             # 이미지 처리·화면 표시

# ===================== 기본 설정 (실행 파일에서 T를 바꿈) =====================
CFG = dict(
    T=2.0,                                             # 흐름 문턱 (원본 픽셀/1초) — 실행 파일에서 1 또는 2로 덮어씀
    A=50.0,                                            # 넓이 문턱 (원본 픽셀)
    DT_S=1.0,                                          # 비교 간격 (초): 지금 vs 1초 전
    PROCESS_HZ=5.0,                                    # 1초에 몇 번 판정할지 (5 = 실험과 같은 0.2초 간격)
    CONFIRM_N=5, CONFIRM_K=3,                          # 확정 경보: 최근 5번 중 3번 경보
    REF_W=2028, REF_H=1520,                            # ROI 좌표를 잰 기준 해상도 (시뮬레이션 HQ16)
    ROI=(996, 663, 1169, 793),                         # ROI (기준 해상도 좌표) — 다른 해상도면 자동으로 비율 맞춤, --select-roi 로 다시 그릴 수 있음
    FLOW_W=512, FLOW_H=384,                            # PWC-Net 입력 크기 (보드 공식 모델 384×512)
    YOLO_SIZE=640,                                     # YOLO 입력 크기 (보드 공식 모델 640×640)
    YOLO_CONF=0.25,                                    # YOLO 신뢰도 문턱
    NO_ERASE=(),                                       # (추가) 움직임을 지우지 않을 YOLO 클래스 (--screen-demo: 62 tv, 63 laptop — 모니터 촬영 시연용)
    TRAIN_CLASS=6,                                     # COCO에서 'train' 번호 (이 상자는 안 지움)
    PWC_BIN='models/pwcnet.hbm',                       # PWC-Net 모델 파일 (보드 예제 config/model.hbm 복사본. 없으면 TROS mono_pwcnet 예제 폴더에서 자동으로 찾음)
    YOLO_BIN='models/yolo11m_detect_bayese_640x640_nv12.bin',   # YOLO11m 모델 파일 (보드 Model Zoo에서 받은 .bin, 이름 그대로)
    CALIB='calib.json',                                # PWC-Net 흐름 단위 보정값 저장 파일 (--selftest가 만듦)
    ROI_FILE='roi.json',                               # 다시 그린 ROI 저장 파일 (있으면 CFG['ROI'] 대신 씀)
    SOURCE='mipi',                                     # 입력: net / mipi / usb / folder
    NET_HOST='192.168.127.1',                          # net 입력: 라즈베리파이 주소 (랜선 직결 주소. 와이파이 핫스팟이면 10.42.0.1)
    NET_PORT=5000,                                     # net 입력: 포트 (pi_camera_sender.py와 같아야 함)
    NET_DT_TOL=0.3,                                    # net 입력: '1초 전' 프레임 허용 오차 (초) — 와이파이로 프레임이 빠질 수 있어 폴더보다 넉넉히
    NET_KEEP_S=2.5,                                    # net 입력: 받은 프레임을 몇 초치 보관할지
    CAM_W=2028, CAM_H=1520, CAM_FPS=30,                # 카메라 해상도·fps (보드 카메라 모드에 맞춰 바꿀 것)
    USB_INDEX=0,                                       # USB 카메라 번호
    FOLDER='', GT_CSV='', TC_S=0.1,                    # folder 모드: 프레임 폴더, 정답 CSV(선택), 프레임 번호 1 = 0.1초
    SHOW=True,                                         # 화면에 결과 표시 (모니터 없으면 False)
    SAVE_VIDEO='',                                     # 결과 영상 저장 경로 (빈칸이면 저장 안 함)
    LOG_CSV='alarm_log.csv',                           # 판정 기록 파일
)

# ===================== BPU 모델 실행 (보드 실행 라이브러리) =====================
# RDK OS 3.5 이상: hbm_runtime (공식 Model Zoo 방식) → 없으면 예전 hobot_dnn(pyeasy_dnn)으로 자동 전환
try:
    import hbm_runtime                                 # 새 실행 라이브러리
except Exception:
    hbm_runtime = None                                 #   없으면 None
try:
    from hobot_dnn import pyeasy_dnn as dnn            # 예전 실행 라이브러리
except Exception:
    dnn = None                                         #   없으면 None

class BPU:                                             # .bin 모델 하나를 같은 방식으로 다루는 포장
    def __init__(self, path):                          # 불러오기
        if not os.path.exists(path): raise SystemExit(f'[ERR] model not found: {path}')   #   파일 없으면 멈춤
        hm = None                                      #   (수정) hbm_runtime이 못 읽는 모델(예: mono_pwcnet의 model.hbm)은 hobot_dnn으로 넘어감
        if hbm_runtime is not None:
            try: hm = hbm_runtime.HB_HBMRuntime(path)  #     불러오기 (공식 예제와 같은 방법)
            except Exception as e: print(f'[BPU] hbm_runtime cannot load {os.path.basename(path)} ({e}) - trying hobot_dnn')
        if hm is not None:                             #   새 라이브러리로 읽혔으면
            self.kind = 'hbm'                          #     종류
            self.m = hm
            self.name = self.m.model_names[0]          #     모델 이름
            self.in_names = list(self.m.input_names[self.name]); self.out_names = list(self.m.output_names[self.name])   #     입출력 이름
            self.in_shape = tuple(self.m.input_shapes[self.name][self.in_names[0]])   #     입력 모양
            osh = getattr(self.m, 'output_shapes', {}).get(self.name, {}) if hasattr(self.m, 'output_shapes') else {}   #     출력 모양 (있으면)
            self.out_shapes = [tuple(osh[n]) if n in osh else None for n in self.out_names]   #     출력 모양 목록
        elif dnn is not None:                          #   예전 라이브러리 (또는 hbm_runtime이 실패했을 때)
            self.kind = 'dnn'                          #     종류
            self.m = dnn.load(path)[0]                 #     불러오기
            self.in_shape = tuple(self.m.inputs[0].properties.shape)   #     입력 모양
            self.out_shapes = [tuple(o.properties.shape) for o in self.m.outputs]   #     출력 모양
        else:
            raise SystemExit('[ERR] neither hbm_runtime nor hobot_dnn is available - run on RDK X5 (RDK OS)')   #   둘 다 없으면 멈춤
        self.dtype = None                              #   입력 숫자 형식 (처음 실행 때 맞춤)

    def describe(self, tag):                           # 입출력 모양 출력 (selftest용)
        print(f'[{tag}] runtime={self.kind} input shape={self.in_shape}')
        for i, sh in enumerate(self.out_shapes): print(f'[{tag}] output{i} shape={sh}')

    def run(self, x):                                  # 입력 배열 → 출력 배열 목록 (실수)
        if int(np.prod(self.in_shape)) == x.size: x = x.reshape(self.in_shape)   #   크기가 같으면 모델 입력 모양으로 맞춤 (예: NV12 한 줄 → 모델 모양)
        tries = [self.dtype] if self.dtype is not None else [np.uint8, np.float32]   #   숫자 형식 (모르면 8비트 먼저, 안 되면 실수)
        err = None
        for dt in tries:                               #   형식마다 시도
            try:
                xi = np.ascontiguousarray(x.astype(dt))   #     형식 맞춤
                if self.kind == 'hbm':                 #     새 라이브러리
                    o = self.m.run({self.name: {self.in_names[0]: xi}})[self.name]   #       실행
                    outs = [np.asarray(o[n]) for n in self.out_names]   #       출력 순서대로
                else:                                  #     예전 라이브러리
                    outs = [out_float(t) for t in self.m.forward(xi)]   #       실행 (양자화면 되돌림)
                self.dtype = dt                        #     되는 형식 기억
                if self.out_shapes and self.out_shapes[0] is None: self.out_shapes = [tuple(a.shape) for a in outs]   #     출력 모양 기록
                return [a.astype(np.float32) for a in outs]   #     실수로
            except Exception as e:
                err = e                                #     실패하면 다음 형식
        raise SystemExit(f'[ERR] model run failed: {err}')   #   다 실패하면 멈춤

def out_float(o):                                      # (예전 라이브러리) 출력 텐서 → float 배열 (양자화된 정수면 scale을 곱해 되돌림)
    a = np.array(o.buffer)                             #   값
    if a.dtype.kind in 'iu':                           #   정수면
        sc = getattr(o.properties, 'scale_data', None)  #     채널별 scale
        if sc is not None and np.size(sc) > 0:          #     있으면
            sc = np.asarray(sc, np.float32)             #       배열로
            shp = [1] * a.ndim                          #       곱하기 모양
            ax = int(np.argmax([d == sc.size for d in a.shape])) if sc.size > 1 else 0   #       scale 개수와 같은 축
            if sc.size > 1: shp[ax] = sc.size           #       그 축에 맞춰
            return a.astype(np.float32) * sc.reshape(shp)   #       되돌림
    return a.astype(np.float32)                        #   이미 실수면 그대로

def find_pwc(path):                                    # PWC-Net 모델 파일 찾기 (지정 경로 → TROS 공식 예제 폴더)
    if os.path.exists(path): return path               #   지정한 파일이 있으면 그것
    for d in ['/opt/tros/humble/lib/mono_pwcnet/config', '/opt/tros/lib/mono_pwcnet/config', './config']:   #   공식 예제 설정 폴더 후보
        c = sorted(glob.glob(os.path.join(d, '**', '*.bin'), recursive=True) + glob.glob(os.path.join(d, '**', '*.hbm'), recursive=True))   #     모델 파일
        c = [f for f in c if 'pwc' in os.path.basename(f).lower()] or c   #     이름에 pwc가 들어간 것 우선
        if c: print('[PWC] found model', c[0]); return c[0]   #     찾으면 사용
    raise SystemExit(f'[ERR] PWC-Net model not found ({path}) - install mono_pwcnet or copy its .bin to models/')   #   없으면 멈춤

def bgr_to_nv12(bgr):                                  # BGR 이미지 → NV12 (보드 모델 입력 형식)
    h, w = bgr.shape[:2]                               #   크기
    yuv = cv2.cvtColor(bgr, cv2.COLOR_BGR2YUV_I420).reshape(-1)   #   I420 (Y, U, V 따로)
    y = yuv[:h * w]; u = yuv[h * w:h * w * 5 // 4]; v = yuv[h * w * 5 // 4:]   #   나누기
    uv = np.stack([u, v], axis=1).reshape(-1)          #   U, V 번갈아 (NV12)
    return np.concatenate([y, uv])                     #   합치기

# ===================== PWC-Net (광학흐름) =====================
class PWC:
    def __init__(self, path, calib_path):              # 준비
        self.m = BPU(find_pwc(path))                   #   모델
        self.in_shape = self.m.in_shape                #   입력 모양 (공식 1×6×384×512)
        self.k = 1.0                                   #   흐름 단위 보정 배율 (selftest로 구함)
        if os.path.exists(calib_path):                 #   보정 파일이 있으면
            self.k = float(json.load(open(calib_path))['pwc_scale'])   #     읽기
        else:
            print('[WARN] no calib.json - run --selftest once (flow scale = 1.0 for now)')   #     없으면 경고

    def _input(self, a_bgr, b_bgr):                    # 두 장 → 모델 입력 (1×6×H×W, 보드 공식 모델 형식)
        x = np.concatenate([a_bgr, b_bgr], axis=2)     #   채널로 붙이기 (H, W, 6)
        if len(self.in_shape) == 4 and self.in_shape[1] == 6:   #   NCHW 6채널이면
            x = x.transpose(2, 0, 1)[None]             #     (1, 6, H, W)
        else:                                          #   NHWC면
            x = x[None]                                #     (1, H, W, 6)
        return np.ascontiguousarray(x)                 #   메모리 정렬 (숫자 형식은 BPU.run이 맞춤)

    def raw(self, a_bgr, b_bgr):                       # 흐름 원래 출력 → (2, FLOW_H, FLOW_W), 단위 보정 전
        out = self.m.run(self._input(a_bgr, b_bgr))[0]   #   첫 출력
        f = np.squeeze(out)                            #   1 차원 빼기
        if f.ndim == 3 and f.shape[-1] == 2: f = f.transpose(2, 0, 1)   #   (h, w, 2) → (2, h, w)
        fh, fw = f.shape[1], f.shape[2]                #   출력 크기 (보통 입력의 1/4)
        u = cv2.resize(f[0], (CFG['FLOW_W'], CFG['FLOW_H']), interpolation=cv2.INTER_LINEAR)   #   입력 크기로 늘림 (가로)
        v = cv2.resize(f[1], (CFG['FLOW_W'], CFG['FLOW_H']), interpolation=cv2.INTER_LINEAR)   #   (세로)
        return np.stack([u, v])                        #   (2, H, W)

    def mag(self, a_bgr, b_bgr):                       # 흐름 크기 (입력 픽셀 단위, 보정 적용)
        f = self.raw(a_bgr, b_bgr)                     #   원래 출력
        return np.hypot(f[0], f[1]) * self.k           #   크기 × 보정 배율

    def calibrate(self, img_bgr, dx=4.0, dy=-2.0):     # 알고 있는 만큼 옮긴 그림으로 흐름 단위 보정
        M = np.float32([[1, 0, dx], [0, 1, dy]])       #   옮기기 행렬
        b = cv2.warpAffine(img_bgr, M, (img_bgr.shape[1], img_bgr.shape[0]), borderMode=cv2.BORDER_REFLECT)   #   옮긴 그림
        f = self.raw(img_bgr, b)                       #   흐름
        c = (slice(40, -40), slice(40, -40))           #   가장자리 빼고
        mu, mv = float(np.median(f[0][c])), float(np.median(f[1][c]))   #   중앙값
        meas = np.hypot(mu, mv); true = np.hypot(dx, dy)   #   잰 크기, 실제 크기
        self.k = true / max(meas, 1e-9)                #   보정 배율
        print(f'[PWC] calib: true shift ({dx},{dy}) px, raw flow ({mu:.3f},{mv:.3f}) -> scale {self.k:.4f}')   #   결과
        return self.k

# ===================== YOLO11 (보드 Model Zoo 출력 해석) =====================
class YOLO:
    def __init__(self, path):                          # 준비
        self.m = BPU(path)                             #   모델
        self.ok = True                                 #   출력을 해석할 수 있는지
        if self.m.out_shapes[0] is None: self.m.run(np.zeros(int(np.prod(self.m.in_shape)), np.uint8))   #   출력 모양을 모르면 빈 입력으로 한 번 돌려서 알아냄
        shapes = self.m.out_shapes                     #   출력 모양들
        self.layout = None                             #   출력 배치 (NHWC/NCHW)
        if len(shapes) == 6:                           #   Model Zoo YOLO11 = 크기 3단 × (클래스, 상자) 6개 출력
            self.layout = 'NHWC' if shapes[0][-1] in (80, 64) else 'NCHW'   #     마지막 축이 80/64면 NHWC
        else:
            self.ok = False                            #   모르는 형식
            print(f'[WARN] unknown YOLO output format {shapes} - non-train removal disabled (alarm still works)')   #   알림

    def detect(self, bgr):                             # 프레임 → [(클래스, 점수, x1, y1, x2, y2)] (원본 좌표)
        if not self.ok: return []                      #   해석 못 하면 빈 목록
        H, W = bgr.shape[:2]; S = CFG['YOLO_SIZE']     #   원본 크기, 입력 크기
        outs = self.m.run(bgr_to_nv12(cv2.resize(bgr, (S, S))))   #   640×640으로 줄여 실행
        cls_maps, box_maps = [], []                    #   크기 단계별 클래스·상자 지도
        for a in outs:                                 #   출력마다
            a = a[0]                                   #     배치 빼기
            if self.layout == 'NCHW': a = a.transpose(1, 2, 0)   #     (C, h, w) → (h, w, C)
            (cls_maps if a.shape[-1] == 80 else box_maps).append(a)   #     80이면 클래스, 64면 상자
        boxes, scores, labels = [], [], []             #   결과 모음
        for c, b in zip(sorted(cls_maps, key=lambda m: -m.shape[0]), sorted(box_maps, key=lambda m: -m.shape[0])):   #   큰 지도(작은 stride)부터 짝지음
            h, w = c.shape[:2]; stride = S / h         #     지도 크기, 한 칸 크기
            sc = 1 / (1 + np.exp(-c))                  #     클래스 점수 (sigmoid)
            best = sc.max(-1); lab = sc.argmax(-1)     #     칸마다 최고 점수, 클래스
            ys, xs = np.nonzero(best > CFG['YOLO_CONF'])   #     문턱 넘는 칸
            if len(ys) == 0: continue                  #     없으면 다음
            d = b[ys, xs].reshape(-1, 4, 16)           #     상자 거리 분포 (4방향 × 16칸)
            d = np.exp(d - d.max(-1, keepdims=True)); d /= d.sum(-1, keepdims=True)   #     softmax
            dist = (d * np.arange(16)).sum(-1)         #     기댓값 = 거리 (칸 단위)
            gx, gy = xs + 0.5, ys + 0.5                #     칸 가운데
            x1 = (gx - dist[:, 0]) * stride; y1 = (gy - dist[:, 1]) * stride   #     왼쪽 위
            x2 = (gx + dist[:, 2]) * stride; y2 = (gy + dist[:, 3]) * stride   #     오른쪽 아래
            for i in range(len(ys)):                   #     원본 좌표로
                boxes.append([x1[i] * W / S, y1[i] * H / S, (x2[i] - x1[i]) * W / S, (y2[i] - y1[i]) * H / S])
                scores.append(float(best[ys[i], xs[i]])); labels.append(int(lab[ys[i], xs[i]]))
        if not boxes: return []                        #   없으면 빈 목록
        keep = cv2.dnn.NMSBoxes(boxes, scores, CFG['YOLO_CONF'], 0.45)   #   겹친 상자 정리
        res = []
        for i in np.array(keep).reshape(-1):           #   남은 상자마다
            x, y, w_, h_ = boxes[i]; res.append((labels[i], scores[i], x, y, x + w_, y + h_))   #     (클래스, 점수, 좌표)
        return res

# ===================== 입력 (카메라 / 폴더) =====================
class Source:
    def __init__(self):                                # 준비
        s = CFG['SOURCE']; self.kind = s; self.i = 0   #   종류, 폴더 순번
        if s == 'mipi':                                #   보드 MIPI 카메라
            from hobot_vio import libsrcampy           #     보드 카메라 라이브러리
            self.cam = libsrcampy.Camera()             #     카메라
            r = self.cam.open_cam(0, -1, CFG['CAM_FPS'], CFG['CAM_W'], CFG['CAM_H'])   #     열기 (0번 단자)
            if r != 0: raise SystemExit(f'[ERR] MIPI camera open failed ({r}) - check cable / supported mode (CAM_W, CAM_H)')
        elif s == 'usb':                               #   USB 카메라
            self.cap = cv2.VideoCapture(CFG['USB_INDEX'])   #     열기
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, CFG['CAM_W']); self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CFG['CAM_H'])   #     해상도
            if not self.cap.isOpened(): raise SystemExit('[ERR] USB camera open failed')
        elif s == 'net':                               #   라즈베리파이가 보내는 프레임
            self.hist = collections.deque()            #     받은 프레임 (촬영 시각, BGR) — 최근 NET_KEEP_S초
            self.lock = threading.Lock()               #     수신 스레드와 같이 쓰므로 잠금
            self.new = threading.Event()               #     새 프레임 도착 신호
            self.last_t = -1e9                         #     마지막으로 넘겨준 프레임 시각
            self.sock = None; self.alive = True        #     연결, 동작 중 표시
            self.sent_state = None; self.sent_at = 0.0 #     마지막으로 보낸 경보 상태, 보낸 시각
            threading.Thread(target=self._recv_loop, daemon=True).start()   #     수신은 따로 돌림 (판정이 느려도 프레임은 계속 받음)
        elif s == 'folder':                            #   저장된 프레임
            ps = [p for p in glob.glob(os.path.join(CFG['FOLDER'], '**', '*'), recursive=True) if p.lower().endswith(('.jpg', '.png'))]
            num = lambda p: int(re.findall(r'(\d+)', os.path.basename(p))[-1])   #     파일 이름 마지막 숫자 = 프레임 번호
            self.files = sorted(ps, key=num); self.num = num   #     순서대로
            if not self.files: raise SystemExit(f'[ERR] no frames in {CFG["FOLDER"]}')
            self.gt = {}                               #     정답 거리 (있으면)
            if CFG['GT_CSV'] and os.path.exists(CFG['GT_CSV']):
                import csv
                for row in csv.DictReader(open(CFG['GT_CSV'])): self.gt[int(row['frame'])] = float(row['gt_dist_m']) if row['gt_dist_m'] not in ('', 'nan') else float('nan')
        else: raise SystemExit(f'[ERR] unknown SOURCE {s}')

    def _recvn(self, n):                               # (net) 정확히 n바이트 받기
        b = bytearray()                                #   모을 곳
        while len(b) < n:                              #   다 받을 때까지
            c = self.sock.recv(n - len(b))             #     받기
            if not c: raise ConnectionError('closed')  #     끊김
            b.extend(c)                                #     붙이기
        return bytes(b)

    def _recv_loop(self):                              # (net) 수신 스레드: 연결 → 프레임 계속 받기 → 끊기면 다시 연결
        while self.alive:                              #   프로그램이 도는 동안
            try:
                self.sock = socket.create_connection((CFG['NET_HOST'], CFG['NET_PORT']), timeout=3)   #     라즈베리파이에 연결
                self.sock.settimeout(5)                #     5초 동안 아무것도 안 오면 끊긴 걸로 봄
                print(f'[NET] connected to {CFG["NET_HOST"]}:{CFG["NET_PORT"]}')   #     알림
                while self.alive:                      #     프레임마다
                    magic, ts, n = struct.unpack('!4sdI', self._recvn(16))   #       머리: 표시(4) + 촬영 시각(8) + JPEG 길이(4)
                    if magic != b'RCAM': raise ConnectionError('bad header')   #       형식이 틀리면 다시 연결
                    f = cv2.imdecode(np.frombuffer(self._recvn(n), np.uint8), cv2.IMREAD_COLOR)   #       JPEG → BGR
                    if f is None: continue             #       깨진 그림은 건너뜀
                    with self.lock:                    #       보관
                        self.hist.append((ts, f))      #         추가
                        while self.hist and self.hist[0][0] < ts - CFG['NET_KEEP_S']: self.hist.popleft()   #         오래된 건 버림
                    self.new.set()                     #       새 프레임 알림
            except Exception as e:                     #     연결 실패·끊김
                print(f'[NET] no link to {CFG["NET_HOST"]}:{CFG["NET_PORT"]} ({e}) - retry in 1 s')   #       알림
                try: self.sock and self.sock.close()   #       닫기
                except Exception: pass
                self.sock = None; time.sleep(1)        #       1초 뒤 다시

    def history(self):                                 # (net) 보관 중인 프레임 목록 [(시각, BGR)]
        with self.lock: return list(self.hist)         #   복사해서 넘김

    def notify(self, confirmed):                       # 확정 경보 상태를 라즈베리파이로 보냄 (net일 때만, 바뀌었거나 1초 지나면)
        if self.kind != 'net' or self.sock is None: return   #   net이 아니거나 연결 없으면 안 함
        if confirmed == self.sent_state and time.time() - self.sent_at < 1.0: return   #   같은 상태는 1초에 한 번만
        try: self.sock.sendall(b'A' if confirmed else b'N'); self.sent_state = confirmed; self.sent_at = time.time()   #   A = 경보, N = 해제
        except Exception: pass                         #   실패하면 다음에 다시

    def send_info(self, info):                         # (추가) 판정마다 결과 한 줄을 파이 화면용으로 보냄: J + JSON + 줄바꿈
        if self.kind != 'net' or self.sock is None: return
        try: self.sock.sendall(b'J' + json.dumps(info, separators=(',', ':')).encode() + b'\n')
        except Exception: pass

    def read(self):                                    # 프레임 하나 → (BGR, 시간(초), 정답 거리 또는 None), 끝이면 None
        if self.kind == 'net':                         #   라즈베리파이 프레임
            while True:                                #     새 프레임이 올 때까지
                if not self.new.wait(10): print('[NET] waiting for frames...'); continue   #       10초마다 기다리는 중 표시
                with self.lock:                        #       가장 최근 프레임 (판정이 밀리면 중간 프레임은 건너뜀 → 지연이 쌓이지 않음)
                    self.new.clear()                   #         신호 지움
                    if not self.hist or self.hist[-1][0] <= self.last_t: continue   #         새 게 없으면 다시 기다림
                    ts, f = self.hist[-1]              #         최신
                self.last_t = ts; return f, ts, None   #       넘김 (시각은 라즈베리파이 촬영 시각)
        if self.kind == 'mipi':
            buf = self.cam.get_img(2, CFG['CAM_W'], CFG['CAM_H'])   #   NV12 받기
            if buf is None: return None
            nv = np.frombuffer(buf, np.uint8).reshape(CFG['CAM_H'] * 3 // 2, CFG['CAM_W'])   #   NV12 모양
            return cv2.cvtColor(nv, cv2.COLOR_YUV2BGR_NV12), time.time(), None   #   BGR로
        if self.kind == 'usb':
            ok, f = self.cap.read(); return (f, time.time(), None) if ok else None   #   읽기
        if self.i >= len(self.files): return None      #   폴더 끝
        p = self.files[self.i]; self.i += 1; n = self.num(p)   #   다음 파일
        return cv2.imread(p), n * CFG['TC_S'], self.gt.get(n)   #   그림, 시간(프레임 번호로), 정답

    def close(self):                                   # 닫기
        if self.kind == 'net':                         #   net이면
            self.notify(False); self.alive = False     #     경보 해제를 보내고 수신 멈춤
            try: self.sock and self.sock.close()
            except Exception: pass
        if self.kind == 'mipi': self.cam.close_cam()
        if self.kind == 'usb': self.cap.release()

# ===================== ROI =====================
def get_roi(W, H):                                     # 현재 해상도에 맞는 ROI (4:3 유지)
    if os.path.exists(CFG['ROI_FILE']): return tuple(json.load(open(CFG['ROI_FILE']))['roi'])   #   다시 그린 ROI가 있으면
    sx, sy = W / CFG['REF_W'], H / CFG['REF_H']        #   기준 해상도와 비율
    x1, y1, x2, y2 = CFG['ROI']                        #   기준 좌표
    cx, cy = (x1 + x2) / 2 * sx, (y1 + y2) / 2 * sy    #   가운데를 새 해상도로 옮김
    w = (x2 - x1) * sx; h = w * CFG['FLOW_H'] / CFG['FLOW_W']   #   가로는 비율대로, 세로는 4:3 유지 (흐름 입력이 찌그러지지 않게)
    return (int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2))   #   새 ROI

def select_roi(frame):                                 # 첫 화면에서 마우스로 ROI 다시 그리기 (4:3으로 맞춤)
    r = cv2.selectROI('select ROI (drag, Enter)', frame, showCrosshair=True); cv2.destroyAllWindows()   #   드래그
    x, y, w, h = map(int, r); ar = CFG['FLOW_W'] / CFG['FLOW_H']   #   상자, 비율
    cx, cy = x + w / 2, y + h / 2                      #   가운데
    if w / max(h, 1) < ar: w = h * ar                  #   세로가 길면 가로 늘림
    else: h = w / ar                                   #   가로가 길면 세로 늘림
    roi = (int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2))   #   4:3 상자
    json.dump({'roi': roi}, open(CFG['ROI_FILE'], 'w')); print('[ROI] saved', roi)   #   저장
    return roi

def crop_up(frame, roi):                               # ROI 잘라서 흐름 입력 크기로 확대
    x1, y1, x2, y2 = roi                               #   좌표
    H, W = frame.shape[:2]                             #   크기
    c = frame[max(0, y1):min(H, y2), max(0, x1):min(W, x2)]   #   자르기
    return cv2.resize(c, (CFG['FLOW_W'], CFG['FLOW_H']), interpolation=cv2.INTER_CUBIC)   #   확대

# ===================== 화면 그리기 =====================
def draw(frame, roi, mag_o, mov, area, alarm, confirmed, fps, dist):   # 결과 표시
    out = frame.copy(); x1, y1, x2, y2 = roi           #   복사, ROI
    rw, rh = x2 - x1, y2 - y1                          #   ROI 크기
    heat = cv2.applyColorMap(np.clip(mag_o / (2 * CFG['T']) * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)   #   흐름 색칠
    heat = cv2.resize(heat, (rw, rh)); m = cv2.resize(mov.astype(np.uint8), (rw, rh), interpolation=cv2.INTER_NEAREST) > 0   #   ROI 크기로
    heat[m] = (0, 0, 255)                              #   문턱 넘은 픽셀 빨강
    sub = out[y1:y2, x1:x2]                            #   ROI 부분
    if sub.shape[:2] == heat.shape[:2]: out[y1:y2, x1:x2] = cv2.addWeighted(sub, 0.5, heat, 0.5, 0)   #   반투명 덮기
    cv2.rectangle(out, (x1, y1), (x2, y2), (0, 255, 255), 2)   #   ROI 노랑
    txt = f'T={CFG["T"]:g} A={CFG["A"]:g} | area {area:.0f}px | {fps:.1f} fps' + (f' | GT {dist:.0f} m' if dist is not None and dist == dist else '')   #   수치
    cv2.putText(out, txt, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)   #   글씨
    if confirmed: cv2.putText(out, 'TRAIN APPROACHING', (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 2.2, (0, 0, 255), 6)   #   확정 경보
    elif alarm: cv2.putText(out, 'alarm', (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 165, 255), 4)   #   한 번 경보
    return out

# ===================== 메인 =====================
def main(**over):                                      # 실행 (over: 실행 파일에서 바꾼 설정)
    CFG.update(over)                                   #   설정 덮어쓰기
    ap = argparse.ArgumentParser()                     #   명령줄 옵션
    ap.add_argument('--source', choices=['net', 'mipi', 'usb', 'folder']); ap.add_argument('--host'); ap.add_argument('--port', type=int); ap.add_argument('--folder'); ap.add_argument('--gt')   #   입력
    ap.add_argument('--screen-demo', action='store_true'); ap.add_argument('--selftest', action='store_true'); ap.add_argument('--select-roi', action='store_true')   #   점검, ROI 그리기
    ap.add_argument('--A', type=float); ap.add_argument('--T', type=float)   # (추가) 넓이 문턱, 흐름 문턱 바꾸기
    ap.add_argument('--no-show', action='store_true'); ap.add_argument('--save-video'); ap.add_argument('--realtime', action='store_true')   #   화면, 영상, 폴더 실시간 재생
    a = ap.parse_args()
    if a.source: CFG['SOURCE'] = a.source              #   옵션 반영
    if a.folder: CFG['FOLDER'] = a.folder; CFG['SOURCE'] = 'folder'
    if a.screen_demo: CFG['NO_ERASE'] = (62, 63); print('[CFG] screen demo: tv/laptop boxes do not erase motion')
    if a.gt: CFG['GT_CSV'] = a.gt
    if a.host: CFG['NET_HOST'] = a.host                #   라즈베리파이 주소를 바꿀 때
    if a.port: CFG['NET_PORT'] = a.port                #   포트를 바꿀 때
    if a.no_show: CFG['SHOW'] = False
    if a.A is not None: CFG['A'] = a.A                 # (추가)
    if a.T is not None: CFG['T'] = a.T                 # (추가)
    if a.save_video: CFG['SAVE_VIDEO'] = a.save_video
    print(f'[CFG] T={CFG["T"]} A={CFG["A"]} dt={CFG["DT_S"]}s source={CFG["SOURCE"]} hz={CFG["PROCESS_HZ"]}')   #   설정 확인

    pwc = PWC(CFG['PWC_BIN'], CFG['CALIB'])            #   광학흐름 모델
    yolo = YOLO(CFG['YOLO_BIN'])                       #   YOLO 모델
    src = Source()                                     #   입력
    first = src.read()                                 #   첫 프레임
    if first is None: raise SystemExit('[ERR] no frame')
    H, W = first[0].shape[:2]                          #   해상도
    roi = select_roi(first[0]) if a.select_roi else get_roi(W, H)   #   ROI
    zoom = CFG['FLOW_W'] / (roi[2] - roi[0])           #   확대 배율
    print(f'[ROI] {roi} ({roi[2]-roi[0]}x{roi[3]-roi[1]}px), zoom x{zoom:.2f}, frame {W}x{H}')   #   확인

    if a.selftest:                                     #   점검 모드
        pwc.m.describe('PWC'); yolo.m.describe('YOLO')     #     모델 입출력
        k = pwc.calibrate(crop_up(first[0], roi))      #     흐름 단위 보정
        json.dump({'pwc_scale': k}, open(CFG['CALIB'], 'w')); print('[PWC] saved', CFG['CALIB'])   #     저장
        t0 = time.time(); [pwc.mag(crop_up(first[0], roi), crop_up(first[0], roi)) for _ in range(10)]; print(f'[PWC] {(time.time()-t0)/10*1000:.1f} ms/pair')   #     속도
        t0 = time.time(); d = [yolo.detect(first[0]) for _ in range(10)][-1]; print(f'[YOLO] {(time.time()-t0)/10*1000:.1f} ms/frame, {len(d)} boxes:', [(c, round(s, 2)) for c, s, *_ in d][:10])   #     속도, 결과
        src.close(); return

    buf = collections.deque()                          #   최근 프레임 보관 (시간, ROI 확대 그림)
    hist = collections.deque(maxlen=CFG['CONFIRM_N'])  #   최근 판정 (확정 경보용)
    log = open(CFG['LOG_CSV'], 'w'); log.write('t,gt_dist_m,area_px,alarm,confirmed,ms\n')   #   기록 파일
    writer = None; last_proc = -1e9; fps = 0.0         #   영상 저장, 마지막 판정 시각, 속도
    first_alarm = first_conf = None                    #   처음 경보·확정 경보 거리 (folder+정답일 때)
    item = first
    try:                                               #   Ctrl+C로 멈춰도 기록·영상은 정리하고 끝냄
     while item is not None:                           #   프레임마다
         frame, t, dist = item                          #     그림, 시간, 정답
         buf.append((t, crop_up(frame, roi)))           #     보관
         while buf and buf[0][0] < t - CFG['DT_S'] - 0.5: buf.popleft()   #     1.5초보다 오래된 건 버림
         if t - last_proc >= 1.0 / CFG['PROCESS_HZ'] - 0.05:   #     판정할 때가 되면 (카메라 시각이 0.199초처럼 살짝 흔들려도 건너뛰지 않게 0.05초 여유)
             last_proc = t                              #       시각 기록
             target = t - CFG['DT_S']                   #       찾을 시각 (1초 전)
             if CFG['SOURCE'] == 'net':                 #       net: 받은 프레임 전체에서 1초 전에 가장 가까운 것 (판정 안 한 프레임도 포함)
                 ot, of = min(src.history(), key=lambda q: abs(q[0] - target))   #         가장 가까운 프레임
                 old = (ot, crop_up(of, roi)); tol = CFG['NET_DT_TOL']   #         ROI 확대, 허용 오차
             else:                                      #       나머지: 지금까지 읽은 프레임에서
                 old = min(buf, key=lambda q: abs(q[0] - target)); tol = 0.15   #         가장 가까운 프레임, 허용 오차
             if abs(old[0] - target) <= tol and t - old[0] > 0.5:   #       1초 전 프레임이 있으면 (처음 1초는 건너뜀)
                 s0 = time.time()                       #         속도 재기
                 gap = t - old[0]                       #         실제 간격 (초)
                 mag = pwc.mag(old[1], buf[-1][1]) / zoom * (CFG['DT_S'] / gap)   #         흐름 크기 (원본 픽셀, 정확히 1초 간격으로 환산 — 흐름은 간격에 비례)
                 mov = mag > CFG['T']                   #         움직임 픽셀
                 dets = yolo.detect(frame)              #         (수정) 상자 목록을 화면 전송에도 씀
                 for c, s, bx1, by1, bx2, by2 in dets:  #         YOLO 상자마다
                     if c != CFG['TRAIN_CLASS'] and c not in CFG['NO_ERASE']:        #           열차가 아니면 그 안 움직임 지움 (논문 규칙)
                         mov[max(0, int((by1 - roi[1]) * zoom)):max(0, int((by2 - roi[1]) * zoom)), max(0, int((bx1 - roi[0]) * zoom)):max(0, int((bx2 - roi[0]) * zoom))] = False
                 area = mov.sum() / zoom ** 2           #         넓이 (원본 픽셀)
                 alarm = area > CFG['A']                #         경보
                 hist.append(alarm); confirmed = sum(hist) >= CFG['CONFIRM_K']   #         확정 경보 (5번 중 3번)
                 src.notify(confirmed)                  #         라즈베리파이로 경보 상태 전송 (net일 때만 실제로 보냄)
                 src.send_info({'roi': list(map(int, roi)), 'area': round(float(area)), 'alarm': int(alarm), 'conf': int(confirmed), 'A': CFG['A'], 'T': CFG['T'],   # (추가) 파이 화면용
                                'trains': [[round(float(sc), 2), int(bx1), int(by1), int(bx2), int(by2)] for c, sc, bx1, by1, bx2, by2 in dets if c == CFG['TRAIN_CLASS']]})
                 ms = (time.time() - s0) * 1000; fps = 0.8 * fps + 0.2 * (1000 / max(ms, 1))   #         처리 속도
                 if dist is not None and dist == dist:  #         정답 거리가 있으면 처음 경보 거리 기록
                     if alarm and first_alarm is None: first_alarm = dist
                     if confirmed and first_conf is None: first_conf = dist
                 log.write(f'{t:.2f},{"" if dist is None else dist},{area:.1f},{int(alarm)},{int(confirmed)},{ms:.1f}\n'); log.flush()   #         기록 (바로 파일에 씀)
                 if confirmed: print(f'[ALARM] t={t:.1f}s area={area:.0f}px' + (f' GT={dist:.0f}m' if dist is not None and dist == dist else ''))   #         확정 경보 알림
                 if CFG['SHOW'] or CFG['SAVE_VIDEO']:   #         화면·영상
                     vis = draw(frame, roi, mag, mov, area, alarm, confirmed, fps, dist)   #           그리기
                     small = cv2.resize(vis, (vis.shape[1] // 2, vis.shape[0] // 2))   #           절반 크기
                     if CFG['SAVE_VIDEO']:              #           영상 저장
                         if writer is None: writer = cv2.VideoWriter(CFG['SAVE_VIDEO'], cv2.VideoWriter_fourcc(*'mp4v'), CFG['PROCESS_HZ'], (small.shape[1], small.shape[0]))
                         writer.write(small)
                     if CFG['SHOW']:                    #           화면
                         cv2.imshow('rail alarm', small)
                         if cv2.waitKey(1) & 0xFF == ord('q'): break   #           q 누르면 끝
         if a.realtime and CFG['SOURCE'] == 'folder': time.sleep(CFG['TC_S'])   #     폴더를 실제 속도로 재생할 때
         item = src.read()                              #     다음 프레임
    except KeyboardInterrupt:                          #   Ctrl+C
        print('[STOP] Ctrl+C')
    src.close(); log.close()                           #   마무리
    if writer: writer.release()
    if CFG['SHOW']: cv2.destroyAllWindows()
    if CFG['SOURCE'] == 'folder' and CFG['GT_CSV']:    #   정답으로 검증했으면 요약
        print(f'[RESULT] T={CFG["T"]} first alarm at GT {first_alarm} m, first confirmed (3 of 5) at GT {first_conf} m')
    print('[DONE] log ->', CFG['LOG_CSV'])
