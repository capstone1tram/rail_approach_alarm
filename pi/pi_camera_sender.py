# 라즈베리파이용: HQ 카메라(IMX477 + 16mm)로 찍어서 RDK X5로 보내는 코드
#   - 0.2초마다(5 fps) 2028×1520 프레임을 JPEG로 만들어 [촬영 시각 + JPEG]로 보냄 (RDK X5가 접속해 오면)
#   - 노출·화이트밸런스는 시작 2초 뒤 고정 (밝기가 바뀌면 배경이 '움직인 것'처럼 보여 오경보가 남)
#   - RDK X5가 보내는 경보 신호(A = 경보, N = 해제)로 부저·LED를 켬 (선택, --buzzer-pin / --led-pin)
#   - --focus: 보내지 않고 초점 선명도만 출력 (16mm 렌즈 초점 맞출 때)
# 실행: python3 pi_camera_sender.py            (콘솔 출력은 영어)
import os, json, argparse, socket, struct, threading, time      # 기본 도구
import cv2                                            # JPEG 만들기, 선명도 계산
from picamera2 import Picamera2                        # 라즈베리파이 공식 카메라 라이브러리

ap = argparse.ArgumentParser()                         # 명령줄 옵션
ap.add_argument('--port', type=int, default=5000)      #   RDK X5가 접속할 포트 (rail_alarm 쪽 NET_PORT와 같게)
ap.add_argument('--width', type=int, default=2028)     #   가로 (HQ 카메라 2×2 비닝 모드, 실험과 같은 해상도)
ap.add_argument('--height', type=int, default=1520)    #   세로
ap.add_argument('--hz', type=float, default=5.0)       #   1초에 몇 장 (5 = 0.2초 간격, 실험과 같음)
ap.add_argument('--quality', type=int, default=90)     #   JPEG 화질 (와이파이가 느리면 80으로 낮춤)
ap.add_argument('--exposure-us', type=int, default=0)  #   노출 시간(마이크로초). 0이면 자동으로 2초 맞춘 뒤 그 값으로 고정
ap.add_argument('--gain', type=float, default=0.0)     #   아날로그 게인. 0이면 자동 값으로 고정 (--exposure-us를 줬을 때만 1.0 기본)
ap.add_argument('--buzzer-pin', type=int, default=-1)  #   부저 GPIO 번호 (BCM 번호, 예: 17). -1이면 안 씀
ap.add_argument('--led-pin', type=int, default=-1)     #   LED GPIO 번호 (BCM 번호, 예: 27). -1이면 안 씀
ap.add_argument('--focus', action='store_true')        #   초점 맞추기 모드
ap.add_argument('--view', action='store_true')         #   (추가) 파이 모니터에 카메라 화면 + 경보 상태 계속 표시
ap.add_argument('--record-view', action='store_true')   #   (추가) 화면(ROI·경보 표시 포함)을 켜자마자 mp4로 녹화. 창에서 v 키로도 시작/정지
ap.add_argument('--view-dir', default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'results'))   #   (추가) 화면 녹화 저장 폴더: 이 폴더 위의 results/ (new_train_capture/results)
ap.add_argument('--gui-dir', default='')               #   (추가) 제어판 모드: 창 없이 화면을 이 폴더(view.ppm)에 쓰고, cmd 파일로 녹화 등을 받음
ap.add_argument('--record', default='')                #   (추가) 보낸 프레임 저장 폴더. 'auto'면 ~/railcam/recordings/rec_시각
                                                       #     파일 이름 f_번호.jpg (번호 1 = 0.1초) → X5 --folder로 그대로 다시 돌릴 수 있음
a = ap.parse_args()
import signal
def _term(*_): raise KeyboardInterrupt          # (추가) kill(SIGTERM)도 Ctrl+C처럼 정리하고 끝냄
signal.signal(signal.SIGTERM, _term)

# ---------- 카메라 켜기 ----------
cam = Picamera2()                                      # HQ 카메라
fd = int(1e6 / a.hz)                                   # 프레임 간격 (마이크로초) — 카메라를 정확히 5 fps로 돌림
cfg = cam.create_video_configuration(                  # 영상 모드 설정
    main={'size': (a.width, a.height), 'format': 'RGB888'},   #   RGB888 = 메모리 순서가 B,G,R → OpenCV에 그대로 씀
    buffer_count=4,                                    #   버퍼 4개
    controls={'FrameDurationLimits': (fd, fd)})        #   프레임 간격 고정
cam.configure(cfg); cam.start()                        # 적용, 시작
print(f'[CAM] started {a.width}x{a.height} @ {a.hz:g} fps')   # 알림

if a.exposure_us > 0:                                  # 노출을 직접 정했으면
    cam.set_controls({'AeEnable': False, 'ExposureTime': a.exposure_us, 'AnalogueGain': a.gain if a.gain > 0 else 1.0})   #   그 값으로
def wait_awb(get_md, tmax=10.0):                       # (추가) 자동 화이트밸런스가 멈출 때까지 기다림 (2초 고정 대기는 덜 맞은 색으로 잠겨 화면이 파랬음)
    t0 = time.time(); prev = None; still = 0; md = get_md()
    while time.time() - t0 < tmax:
        time.sleep(0.4); md = get_md(); g = md.get('ColourGains')
        if g and prev and abs(g[0] - prev[0]) < 0.02 and abs(g[1] - prev[1]) < 0.02: still += 1
        else: still = 0
        prev = g
        if still >= 3 and time.time() - t0 > 2.0: break   #   1.2초 동안 안 바뀌면 끝
    return md

md = wait_awb(cam.capture_metadata)                    # 지금 카메라 값 (화이트밸런스 안정된 뒤)
lock = {'AeEnable': False, 'AwbEnable': False,         # 자동 끄고
        'ExposureTime': a.exposure_us if a.exposure_us > 0 else md['ExposureTime'],   #   노출 고정
        'AnalogueGain': (a.gain if a.gain > 0 else 1.0) if a.exposure_us > 0 else md['AnalogueGain'],   #   게인 고정
        'ColourGains': md['ColourGains']}              #   화이트밸런스 고정
cam.set_controls(lock)                                 # 적용
print(f'[CAM] locked exposure {lock["ExposureTime"]} us, gain {lock["AnalogueGain"]:.2f}, colour gains {tuple(round(g, 2) for g in lock["ColourGains"])}')   # 확인

# ---------- 초점 맞추기 모드 ----------
if a.focus:                                            # --focus 이면
    print('[FOCUS] turn the lens focus ring until "sharpness" is highest. Ctrl+C to stop. focus.jpg is saved every 2 s')
    last_save = 0.0                                    #   마지막 저장 시각
    try:
        while True:                                    #   계속
            f = cam.capture_array('main')              #     한 장
            h, w = f.shape[:2]                         #     크기
            c = cv2.cvtColor(f[h // 2 - 150:h // 2 + 150, w // 2 - 200:w // 2 + 200], cv2.COLOR_BGR2GRAY)   #     가운데 400×300
            print(f'[FOCUS] sharpness {cv2.Laplacian(c, cv2.CV_64F).var():.1f}')   #     선명도 (클수록 초점이 맞음)
            if time.time() - last_save > 2: cv2.imwrite('focus.jpg', f); last_save = time.time()   #     확인용 사진
    except KeyboardInterrupt: pass
    cam.stop(); raise SystemExit

# ---------- 경보 출력 (선택) ----------
buzzer = led = None                                    # 기본은 없음
if a.buzzer_pin >= 0 or a.led_pin >= 0:                # 핀을 줬으면
    from gpiozero import Buzzer, LED                   #   GPIO 라이브러리
    if a.buzzer_pin >= 0: buzzer = Buzzer(a.buzzer_pin)   #   부저
    if a.led_pin >= 0: led = LED(a.led_pin)            #   LED
    print(f'[GPIO] buzzer pin {a.buzzer_pin}, led pin {a.led_pin}')

info = {'t': 0.0}                                       # (추가) X5가 보낸 마지막 판정 결과
state = {'alarm': False, 'x5': False}                  # (추가) 화면·기록용 상태: 경보 중인지, X5가 접속해 있는지

def set_alarm(on):                                     # 부저·LED 켜고 끄기
    state['alarm'] = bool(on)                          #   (추가) 상태 기억
    for d in (buzzer, led):                            #   둘 다
        if d is not None: d.on() if on else d.off()    #     있으면

# ---------- 촬영 스레드: 최신 프레임 하나만 들고 있음 ----------
latest = {'id': 0, 'ts': 0.0, 'jpg': b''}              # 최신 프레임 (번호, 촬영 시각, JPEG)
cond = threading.Condition()                           # 새 프레임 알림

def capture_loop():                                    # 계속 찍기
    while True:
        req = cam.capture_request()                    #   한 장 (카메라가 5 fps라 0.2초마다 돌아옴)
        try:
            f = req.make_array('main')                 #     그림
            latest['md'] = req.get_metadata()          #     (추가) 최신 카메라 값 (색 다시 맞추기에 씀)
            st = latest['md'].get('SensorTimestamp')   #     센서가 찍은 시각 (나노초)
        finally:
            req.release()                              #     버퍼 돌려줌
        ts = st / 1e9 if st else time.monotonic()      #   초 단위 촬영 시각 (없으면 지금 시각)
        ok, jpg = cv2.imencode('.jpg', f, [cv2.IMWRITE_JPEG_QUALITY, a.quality])   #   JPEG
        if not ok: continue                            #   실패하면 건너뜀
        with cond:                                     #   최신으로 교체
            latest['id'] += 1; latest['ts'] = ts; latest['jpg'] = jpg.tobytes()
            cond.notify_all()                          #   보내는 쪽 깨움
            fid = latest['id']
        with rec_lock:                                 #   (추가) 저장: 번호 1 = 0.1초 기준이라 5 fps면 2씩 증가
            if rec['log']:
                if rec['t0'] is None: rec['t0'] = ts
                n = round((ts - rec['t0']) * 10) + 1
                try:
                    with open(os.path.join(rec['dir'], f'f_{n:06d}.jpg'), 'wb') as fp: fp.write(jpg.tobytes())
                    rec['log'].write(f'{fid},{n},{ts:.3f},{time.strftime("%H:%M:%S")},{int(state["x5"])},{int(state["alarm"])}\n'); rec['log'].flush()
                except (ValueError, OSError): pass

def relock_awb():                                      # (추가) 화이트밸런스만 잠깐 자동으로 돌렸다가 다시 고정 (노출·게인은 그대로)
    print('[CAM] AWB re-adjusting...', flush=True)
    cam.set_controls({'AwbEnable': True})
    md = wait_awb(lambda: dict(latest.get('md') or {}))
    if md.get('ColourGains'):
        cam.set_controls({'AwbEnable': False, 'ColourGains': md['ColourGains']})
        print(f'[CAM] colour gains relocked {tuple(round(g, 2) for g in md["ColourGains"])}', flush=True)

rec = {'dir': '', 'log': None, 't0': None}             # (추가) 원본 프레임 저장 상태 — 실행 중에도 켜고 끌 수 있음
rec_lock = threading.Lock()
def rec_start(path=''):                                # 저장 시작 (path 없으면 ~/railcam/recordings/rec_시각)
    with rec_lock:
        if rec['log']: return
        d = os.path.expanduser(path or time.strftime('~/railcam/recordings/rec_%m%d_%H%M%S'))
        os.makedirs(d, exist_ok=True)
        lg = open(os.path.join(d, 'frames.csv'), 'w'); lg.write('id,file_no,sensor_ts,clock,x5_connected,alarm\n')
        rec.update(dir=d, log=lg, t0=None)
    print(f'[REC] saving frames to {d}', flush=True)
def rec_stop():                                        # 저장 끝
    with rec_lock:
        if not rec['log']: return
        rec['log'].close(); rec['log'] = None; d = rec['dir']
    print(f'[REC] saved {d}', flush=True)
if a.record: rec_start('' if a.record == 'auto' else a.record)

threading.Thread(target=capture_loop, daemon=True).start()   # 촬영 시작

# ---------- 받는 스레드: RDK X5의 경보 신호 ----------
def alarm_loop(conn):                                  # 연결 하나에 대해
    try:
        while True:
            b = conn.recv(1)                           #   1바이트씩
            if not b: break                            #   끊김
            if b == b'A': set_alarm(True)              #   경보
            elif b == b'N': set_alarm(False)           #   해제
            elif b == b'J':                            #   (추가) 판정 결과 한 줄 (ROI, 넓이, 기차 상자) → 화면용
                line = b''
                while not line.endswith(b'\n'):
                    c = conn.recv(1)
                    if not c: return
                    line += c
                try: info.update(json.loads(line), t=time.time())
                except ValueError: pass
    except Exception: pass                             #   끊기면 끝

# ---------- 보내기: RDK X5 접속을 기다렸다가 계속 보냄 ----------
srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)   # 서버 소켓
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # 재시작 때 포트 바로 다시 씀
srv.bind(('0.0.0.0', a.port)); srv.listen(1)           # 모든 주소에서 접속 받음
print(f'[NET] waiting for RDK X5 on port {a.port} ...')

def serve():                                           # (추가) 보내기 루프를 함수로 (화면을 메인 스레드에서 그리기 위해)
    while True:                                        # 접속마다
        conn, addr = srv.accept()                      #   RDK X5 접속
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   #   작은 경보 신호도 바로 보냄
        print(f'[NET] RDK X5 connected from {addr[0]}'); state['x5'] = True
        threading.Thread(target=alarm_loop, args=(conn,), daemon=True).start()   #   경보 신호 받기
        sent_id = latest['id']; n = 0; nbytes = 0; drop = 0; t0 = time.time()   #   통계
        try:
            while True:                                #   프레임마다
                with cond:
                    cond.wait_for(lambda: latest['id'] != sent_id, timeout=5)   #     새 프레임 기다림
                    if latest['id'] == sent_id: continue   #     없으면 다시
                    drop += latest['id'] - sent_id - 1     #     못 보내고 건너뛴 프레임 수 (와이파이가 느리면 생김)
                    sent_id, ts, jpg = latest['id'], latest['ts'], latest['jpg']   #     최신 하나
                conn.sendall(struct.pack('!4sdI', b'RCAM', ts, len(jpg)) + jpg)   #     머리(표시·시각·길이) + JPEG
                n += 1; nbytes += len(jpg)             #     통계
                if time.time() - t0 >= 5:              #     5초마다 상태 출력
                    dt = time.time() - t0
                    print(f'[NET] sent {n/dt:.1f} fps, {nbytes/dt/1e6:.2f} MB/s, avg {nbytes/max(n,1)/1e3:.0f} KB/frame, skipped {drop}')
                    n = nbytes = drop = 0; t0 = time.time()
        except (BrokenPipeError, ConnectionResetError, OSError) as e:   #   끊김
            print(f'[NET] RDK X5 disconnected ({e}) - waiting again')
            set_alarm(False); state['x5'] = False      #   경보 장치 끔
            try: conn.close()
            except Exception: pass

vw = {'w': None, 'path': '', 'n': 0}                   # (추가) 화면 녹화 상태 (끝낼 때 정리하려고 밖에 둠)
VIEW_W, VIEW_H = 912, 684                              # (추가) 화면 크기 (2028x1520의 0.45배)
def view_loop():                                       # (추가) 카메라 화면 + 경보 상태를 계속 보여 줌 (q: 창만 닫기)
    win = 'RAILCAM live  [v] record screen  [r] reset best  [q] close view'
    def vrec(on):                                      #   (추가) 화면 녹화 켜기/끄기
        if on and vw['w'] is None:
            os.makedirs(a.view_dir, exist_ok=True)
            vw['path'] = os.path.join(a.view_dir, time.strftime('view_%m%d_%H%M%S.mp4'))
            vw['w'] = cv2.VideoWriter(vw['path'], cv2.VideoWriter_fourcc(*'mp4v'), a.hz, (VIEW_W, VIEW_H)); vw['n'] = 0
            print(f"[VIEW-REC] start {vw['path']}", flush=True)
        elif not on and vw['w'] is not None:
            vw['w'].release(); vw['w'] = None
            print(f"[VIEW-REC] saved {vw['path']} ({vw['n']} frames, {vw['n'] / a.hz:.0f} s)", flush=True)
    if a.record_view: vrec(True)
    G = a.gui_dir                                      #   (추가) 제어판 모드
    if G: os.makedirs(G, exist_ok=True)
    else: cv2.namedWindow(win, cv2.WINDOW_NORMAL); cv2.resizeWindow(win, VIEW_W, VIEW_H); cv2.moveWindow(win, 0, 40)
    shown = -1; v = None; best = 0.0; sharp = 0.0      #   best: 지금까지 가장 높은 선명도 (r 키로 초기화)
    while True:
        if latest['id'] != shown and latest['jpg']:
            shown = latest['id']
            f = cv2.imdecode(np.frombuffer(latest['jpg'], np.uint8), cv2.IMREAD_COLOR)
            v = cv2.resize(f, (VIEW_W, VIEW_H), interpolation=cv2.INTER_AREA)
            fh, fw = f.shape[:2]; x0, y0 = fw // 2 - 200, fh // 2 - 150   # 초점: 가운데 400x300 선명도 (focus_check.py와 같은 방식)
            sharp = cv2.Laplacian(cv2.cvtColor(f[y0:y0 + 300, x0:x0 + 400], cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
            best = max(best, sharp)
            sx, sy = VIEW_W / fw, VIEW_H / fh
            cv2.rectangle(v, (0, VIEW_H - 50), (520, VIEW_H), (0, 0, 0), -1)
            cv2.putText(v, f'SHARP {sharp:6.1f}  best {best:6.1f}', (10, VIEW_H - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
            if state['x5'] and time.time() - info['t'] < 2.0:   # (수정) 경보는 ROI 상자 색으로: 초록 정상, 노랑 이번 판정만, 빨강 확정
                rx1, ry1, rx2, ry2 = info['roi']; sx, sy = VIEW_W / fw, VIEW_H / fh
                col = (0, 0, 255) if info['conf'] else (0, 255, 255) if info['alarm'] else (0, 255, 0)
                cv2.rectangle(v, (int(rx1 * sx), int(ry1 * sy)), (int(rx2 * sx), int(ry2 * sy)), col, 6 if info['conf'] else 3)
                cv2.putText(v, f"ROI move {info['area']}px (A>{info['A']:g})", (int(rx1 * sx), int(ry2 * sy) + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)   # ROI 글자는 상자 아래
                for sc, bx1, by1, bx2, by2 in info['trains']:   #   YOLO가 찾은 기차 (파랑)
                    cv2.rectangle(v, (int(bx1 * sx), int(by1 * sy)), (int(bx2 * sx), int(by2 * sy)), (255, 128, 0), 3)
                    cv2.putText(v, f'train {sc:.2f}', (int(bx1 * sx), max(60, int(by1 * sy) - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 128, 0), 2)
            cv2.rectangle(v, (0, 0), (VIEW_W, 46), (0, 0, 0), -1)
            txt = time.strftime('%H:%M:%S') + ('  X5 connected' if state['x5'] else '  X5 waiting')
            if rec['log']: txt += f'  REC {shown}'
            cv2.putText(v, txt, (10, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
            if state['alarm']: cv2.putText(v, 'ALARM', (VIEW_W - 190, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
            elif rec['log']: cv2.circle(v, (VIEW_W - 30, 23), 10, (0, 0, 255), -1)
            if vw['w'] is not None:                    #   (추가) 화면 녹화: 표시 그대로 저장
                cv2.putText(v, 'SCREEN REC', (VIEW_W - 360, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                vw['w'].write(v); vw['n'] += 1
        if G:                                          #   (추가) 제어판 모드: 화면·상태는 파일로, 명령은 cmd 파일에서
            if v is not None and shown != vw.get('written'):
                cv2.imwrite(os.path.join(G, 'view_tmp.ppm'), v); os.replace(os.path.join(G, 'view_tmp.ppm'), os.path.join(G, 'view.ppm'))
                vw['written'] = shown
                st = dict(id=shown, sharp=round(sharp, 1), best=round(best, 1), x5=state['x5'], alarm=state['alarm'],
                          rec=bool(rec['log']), rec_dir=rec['dir'], vrec=vw['w'] is not None, vrec_path=vw['path'], t=time.time())
                with open(os.path.join(G, 'status_tmp.json'), 'w') as fp: json.dump(st, fp)
                os.replace(os.path.join(G, 'status_tmp.json'), os.path.join(G, 'status.json'))
            cp = os.path.join(G, 'cmd')
            if os.path.exists(cp):
                os.replace(cp, cp + '.run')
                for c in open(cp + '.run').read().split():
                    print(f'[GUI] {c}', flush=True)
                    if c == 'rec_on': vrec(True)
                    elif c == 'rec_off': vrec(False)
                    elif c == 'frames_on': rec_start()
                    elif c == 'frames_off': rec_stop()
                    elif c == 'reset_best': best = 0.0
                    elif c == 'awb': threading.Thread(target=relock_awb, daemon=True).start()   # (추가) 색 다시 맞추기
            time.sleep(0.04); continue
        if v is not None: cv2.imshow(win, v)
        k = cv2.waitKey(40) & 0xFF
        if k == ord('r'): best = 0.0
        if k == ord('v'): vrec(vw['w'] is None)          #   (추가) v: 화면 녹화 시작/정지
        if k in (ord('q'), 27) or (v is not None and cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) < 1): break
    vrec(False); cv2.destroyAllWindows(); print('[VIEW] closed (still sending)')

try:
    if a.gui_dir: a.view = True                        # (추가) 제어판 모드도 화면 루프를 씀
    if a.view:                                         # (추가) 화면을 쓰면 보내기는 따로 돌리고 화면은 여기서
        import numpy as np
        threading.Thread(target=serve, daemon=True).start()
        view_loop()
        while True: time.sleep(1)                      #   창을 닫아도 계속 보냄 (Ctrl+C로 끝)
    else:
        serve()
except KeyboardInterrupt:                              # Ctrl+C
    print('[NET] stopped')
finally:
    if vw['w'] is not None: vw['w'].release(); print(f"[VIEW-REC] saved {vw['path']} ({vw['n']} frames)")   # (추가) 화면 녹화 마무리
    set_alarm(False); srv.close(); cam.stop()          # 정리
    rec_stop()
