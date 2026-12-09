# 카메라 화면 미리보기 + 초점 확인. 's'를 누르면 종료 코드 0(진행), 'q'/ESC면 1(취소)
#   - 창에서 키를 눌러도 되고, 이 프로그램을 띄운 터미널에 s(또는 q) 입력 후 Enter 해도 됨
#   - 선명도는 pi_camera_sender.py --focus와 같은 방식 (가운데 400x300 Laplacian 분산)
import os, sys, threading, time
import cv2
from picamera2 import Picamera2

W, H = 2028, 1520                                      # 송신기와 같은 해상도
VIEW_W, VIEW_H = 1280, 960                             # 창 크기
WIN = 'CAMERA - focus  [s] start  [q] quit'

cam = Picamera2()
cam.configure(cam.create_video_configuration(main={'size': (W, H), 'format': 'RGB888'}, buffer_count=4))
cam.start()

key_from_tty = {'k': None}                             # 터미널에서 받은 키
def read_tty():
    for line in sys.stdin:
        c = line.strip().lower()[:1]
        if c in ('s', 'q'): key_from_tty['k'] = c; return
if sys.stdin and not sys.stdin.closed:
    threading.Thread(target=read_tty, daemon=True).start()

cv2.namedWindow(WIN, cv2.WINDOW_NORMAL); cv2.resizeWindow(WIN, VIEW_W, VIEW_H)
print('[FOCUS] 렌즈 초점 링을 돌려 SHARP 값이 가장 높게. 준비되면 창에서 s (또는 터미널에 s + Enter), 취소는 q', flush=True)

best, result, last_print = 0.0, 1, 0.0
try:
    while True:
        f = cam.capture_array('main')
        md = cam.capture_metadata()
        cy, cx = H // 2, W // 2
        center = f[cy - 150:cy + 150, cx - 200:cx + 200]
        sharp = cv2.Laplacian(cv2.cvtColor(center, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
        best = max(best, sharp)

        v = cv2.resize(f, (VIEW_W, VIEW_H), interpolation=cv2.INTER_AREA)
        s = VIEW_W / W                                 # 측정 영역 표시
        cv2.rectangle(v, (int((cx - 200) * s), int((cy - 150) * s)), (int((cx + 200) * s), int((cy + 150) * s)), (0, 255, 255), 2)
        zoom = cv2.resize(center, (480, 360), interpolation=cv2.INTER_NEAREST)   # 가운데 확대 (1.2배, 원본 픽셀 그대로)
        v[VIEW_H - 370:VIEW_H - 10, VIEW_W - 490:VIEW_W - 10] = zoom
        cv2.rectangle(v, (VIEW_W - 490, VIEW_H - 370), (VIEW_W - 10, VIEW_H - 10), (0, 255, 255), 2)
        cv2.rectangle(v, (0, 0), (700, 150), (0, 0, 0), -1)
        cv2.putText(v, f'SHARP {sharp:7.1f}', (15, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (0, 255, 0), 4)
        cv2.putText(v, f'BEST {best:.1f}  lux {md.get("Lux", 0):.0f}', (15, 105), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2)
        cv2.putText(v, '[s] start   [q] quit', (15, 140), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        cv2.imshow(WIN, v)

        if time.time() - last_print > 1:
            print(f'[FOCUS] sharpness {sharp:.1f} (best {best:.1f})', flush=True); last_print = time.time()

        k = cv2.waitKey(30) & 0xFF
        tk = key_from_tty['k']
        if k in (ord('s'), ord('S')) or tk == 's': result = 0; break
        if k in (ord('q'), ord('Q'), 27) or tk == 'q': break
        if cv2.getWindowProperty(WIN, cv2.WND_PROP_VISIBLE) < 1: break   # 창을 닫으면 취소
except KeyboardInterrupt:
    pass
finally:
    cam.stop(); cam.close(); cv2.destroyAllWindows()

print('[FOCUS] 시작합니다' if result == 0 else '[FOCUS] 취소', flush=True)
os._exit(result)
