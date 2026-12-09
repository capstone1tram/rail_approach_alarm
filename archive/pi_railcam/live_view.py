# 실시간 카메라 화면 (송신기와 따로 실행. 언제든 다시 열 수 있음)
#   송신기가 --record로 저장 중인 가장 최근 녹화 폴더에서 최신 프레임을 계속 보여 줌
#   경보(X5 확정 경보)면 빨간 테두리 + ALARM. q = 닫기 (송신·녹화에는 영향 없음)
#   사용: ~/tram_pi/.venv/bin/python live_view.py [녹화 폴더]
import glob, os, sys, time
import cv2

d = sys.argv[1] if len(sys.argv) > 1 else max(glob.glob(os.path.expanduser('~/railcam/recordings/rec_*/')), key=os.path.getmtime)
W, H = 912, 684
win = 'RAILCAM live view  [r] reset best  [q] close'
cv2.namedWindow(win, cv2.WINDOW_NORMAL); cv2.resizeWindow(win, W, H); cv2.moveWindow(win, 0, 40)
csv = os.path.join(d, 'frames.csv'); shown = None; v = None; best = 0.0

def last_row():
    with open(csv, 'rb') as f:
        f.seek(0, 2); f.seek(max(0, f.tell() - 400))
        return f.read().decode(errors='ignore').strip().split('\n')[-1].split(',')

while True:
    try:
        r = last_row()                                 # id,file_no,sensor_ts,clock,x5_connected,alarm
        if r[0] != 'id' and r[1] != shown:
            img = cv2.imread(os.path.join(d, f'f_{int(r[1]):06d}.jpg'))
            if img is not None:
                shown = r[1]; alarm = r[5] == '1'
                v = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
                fh, fw = img.shape[:2]; x0, y0 = fw // 2 - 200, fh // 2 - 150   # 초점: 가운데 400x300 선명도
                sharp = cv2.Laplacian(cv2.cvtColor(img[y0:y0 + 300, x0:x0 + 400], cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
                best = max(best, sharp); sx, sy = W / fw, H / fh
                cv2.rectangle(v, (int(x0 * sx), int(y0 * sy)), (int((x0 + 400) * sx), int((y0 + 300) * sy)), (0, 255, 255), 2)
                cv2.rectangle(v, (0, H - 50), (520, H), (0, 0, 0), -1)
                cv2.putText(v, f'SHARP {sharp:6.1f}  best {best:6.1f}', (10, H - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                if alarm: cv2.rectangle(v, (0, 0), (W - 1, H - 1), (0, 0, 255), 14)
                cv2.rectangle(v, (0, 0), (W, 46), (0, 0, 0), -1)
                cv2.putText(v, f'{r[3]}  ' + ('X5 connected' if r[4] == '1' else 'X5 waiting') + f'  REC {r[0]}', (10, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
                if alarm: cv2.putText(v, 'ALARM', (W - 170, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
    except (OSError, ValueError, IndexError):
        pass
    if v is not None: cv2.imshow(win, v)
    k = cv2.waitKey(40) & 0xFF
    if k == ord('r'): best = 0.0
    if k in (ord('q'), 27): break
cv2.destroyAllWindows()
