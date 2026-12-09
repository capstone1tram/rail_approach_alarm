# 라즈베리파이용: HQ 카메라(IMX477 + 16mm)로 찍어서 RDK X5로 보내는 코드
#   - 0.2초마다(5 fps) 2028×1520 프레임을 JPEG로 만들어 [촬영 시각 + JPEG]로 보냄 (RDK X5가 접속해 오면)
#   - 노출·화이트밸런스는 시작 2초 뒤 고정 (밝기가 바뀌면 배경이 '움직인 것'처럼 보여 오경보가 남)
#   - RDK X5가 보내는 경보 신호(A = 경보, N = 해제)로 부저·LED를 켬 (선택, --buzzer-pin / --led-pin)
#   - --focus: 보내지 않고 초점 선명도만 출력 (16mm 렌즈 초점 맞출 때)
# 실행: python3 pi_camera_sender.py            (콘솔 출력은 영어)
import argparse, socket, struct, threading, time      # 기본 도구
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
a = ap.parse_args()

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
time.sleep(2.0)                                        # 자동 노출·화이트밸런스가 자리 잡을 시간
md = cam.capture_metadata()                            # 지금 카메라 값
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

def set_alarm(on):                                     # 부저·LED 켜고 끄기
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
            st = req.get_metadata().get('SensorTimestamp')   #     센서가 찍은 시각 (나노초)
        finally:
            req.release()                              #     버퍼 돌려줌
        ts = st / 1e9 if st else time.monotonic()      #   초 단위 촬영 시각 (없으면 지금 시각)
        ok, jpg = cv2.imencode('.jpg', f, [cv2.IMWRITE_JPEG_QUALITY, a.quality])   #   JPEG
        if not ok: continue                            #   실패하면 건너뜀
        with cond:                                     #   최신으로 교체
            latest['id'] += 1; latest['ts'] = ts; latest['jpg'] = jpg.tobytes()
            cond.notify_all()                          #   보내는 쪽 깨움

threading.Thread(target=capture_loop, daemon=True).start()   # 촬영 시작

# ---------- 받는 스레드: RDK X5의 경보 신호 ----------
def alarm_loop(conn):                                  # 연결 하나에 대해
    try:
        while True:
            b = conn.recv(1)                           #   1바이트씩
            if not b: break                            #   끊김
            if b == b'A': set_alarm(True)              #   경보
            elif b == b'N': set_alarm(False)           #   해제
    except Exception: pass                             #   끊기면 끝

# ---------- 보내기: RDK X5 접속을 기다렸다가 계속 보냄 ----------
srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)   # 서버 소켓
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # 재시작 때 포트 바로 다시 씀
srv.bind(('0.0.0.0', a.port)); srv.listen(1)           # 모든 주소에서 접속 받음
print(f'[NET] waiting for RDK X5 on port {a.port} ...')

try:
    while True:                                        # 접속마다
        conn, addr = srv.accept()                      #   RDK X5 접속
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   #   작은 경보 신호도 바로 보냄
        print(f'[NET] RDK X5 connected from {addr[0]}')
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
            set_alarm(False)                           #   경보 장치 끔
            try: conn.close()
            except Exception: pass
except KeyboardInterrupt:                              # Ctrl+C
    print('[NET] stopped')
finally:
    set_alarm(False); srv.close(); cam.stop()          # 정리
