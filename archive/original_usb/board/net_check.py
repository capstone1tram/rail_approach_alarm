# RDK X5용 연결 점검: 모델 없이 라즈베리파이 프레임이 잘 오는지만 확인
#   10초 동안 받아서 초당 장수, 프레임 간격, 크기를 출력하고 마지막 그림을 net_check.jpg로 저장
# 실행: python3 net_check.py                 (주소가 다르면 --host 10.42.0.1 등)
import argparse, socket, struct, time                 # 기본 도구
import numpy as np, cv2                                # 그림 풀기·저장

ap = argparse.ArgumentParser()                         # 옵션
ap.add_argument('--host', default='192.168.127.1')     #   라즈베리파이 주소 (랜선 직결. 핫스팟이면 10.42.0.1)
ap.add_argument('--port', type=int, default=5000)      #   포트
ap.add_argument('--secs', type=float, default=10)      #   몇 초 동안 볼지
a = ap.parse_args()

def recvn(s, n):                                       # 정확히 n바이트 받기
    b = bytearray()
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c: raise ConnectionError('closed')     #   끊김
        b.extend(c)
    return bytes(b)

s = socket.create_connection((a.host, a.port), timeout=5)   # 접속
print(f'[CHECK] connected to {a.host}:{a.port}')
ts_list = []; sizes = []; t0 = time.time(); f = None   # 기록
while time.time() - t0 < a.secs:                       # 정해진 시간 동안
    magic, ts, n = struct.unpack('!4sdI', recvn(s, 16))   #   머리
    if magic != b'RCAM': raise SystemExit('[CHECK] bad header - is pi_camera_sender.py running?')
    jpg = recvn(s, n); ts_list.append(ts); sizes.append(n)   #   JPEG, 기록
    f = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)   #   그림
s.close()                                              # 닫기
if len(ts_list) < 2: raise SystemExit('[CHECK] fewer than 2 frames received')
gaps = np.diff(ts_list)                                # 촬영 시각 간격
print(f'[CHECK] frames {len(ts_list)} in {a.secs:g} s = {len(ts_list)/a.secs:.1f} fps')
print(f'[CHECK] capture gap mean {gaps.mean():.3f} s, max {gaps.max():.3f} s (want ~0.200, max < 0.5)')
print(f'[CHECK] jpeg avg {np.mean(sizes)/1e3:.0f} KB, frame {f.shape[1]}x{f.shape[0]}')
cv2.imwrite('net_check.jpg', f); print('[CHECK] saved net_check.jpg')
