# 열차 접근 경보 — 라즈베리파이 + RDK X5 실행 방법

## 구성
| 장치 | 역할 | 올릴 파일 |
|---|---|---|
| 라즈베리파이 + HQ 카메라 | 0.2초마다 촬영 → 와이파이로 RDK X5에 전송, 경보가 오면 부저·LED | `pi/pi_camera_sender.py`, `pi/pi_hotspot.sh` |
| RDK X5 | PWC-Net + YOLO11m(BPU)로 판정 → 화면 표시, 경보를 라즈베리파이로 전송 | `board/` 폴더 전체 (`rail_alarm_core.py`, `rail_alarm_T1.py`, `rail_alarm_T2.py`, `net_check.py`, `setup_board.sh`) |

연결: 라즈베리파이가 인터넷 없는 와이파이 `RAILCAM`(비밀번호 `railcam1234`)을 켜고, RDK X5가 여기에 접속. 라즈베리파이 주소는 항상 `10.42.0.1`.

## 1. 설치 (한 번만, 인터넷 필요)
### 라즈베리파이
```bash
mkdir -p ~/railcam && cd ~/railcam            # 파일 2개를 여기에 복사
sudo apt update
sudo apt install -y python3-picamera2 python3-opencv python3-gpiozero
rpicam-hello --list-cameras                   # HQ 카메라(imx477)가 보이면 OK
```
### RDK X5
`board/` 파일을 `~/rail_alarm`에 복사하고 모델 설치 (별도 안내문 "YOLO11m, PWC-Net 설치" 참고):
```bash
cd ~/rail_alarm && bash setup_board.sh
```

## 2. 와이파이 연결 (한 번만, 설치가 끝난 뒤)
### 라즈베리파이: 핫스팟 켜기 (이후 부팅 때마다 자동)
```bash
cd ~/railcam && sudo bash pi_hotspot.sh
```
### RDK X5: 핫스팟에 접속 (이후 자동 재접속)
```bash
sudo nmcli dev wifi connect RAILCAM password railcam1234
ping -c 3 10.42.0.1                           # 응답이 오면 OK
```
5GHz가 안 보이면 `pi_hotspot.sh`에서 `BAND=bg`, `CH=6`으로 바꿔 다시 실행.

## 3. 카메라 맞추기 (현장마다)
라즈베리파이에서 (모니터 없으면 `focus.jpg`를 확인하며):
```bash
python3 pi_camera_sender.py --focus
```
렌즈 초점링을 돌려 `sharpness` 숫자가 가장 클 때 고정. 조리개도 이때 맞춤. Ctrl+C로 끝.

## 4. 실행 (매번)
### ① 라즈베리파이: 카메라 송신 시작
```bash
cd ~/railcam
python3 pi_camera_sender.py --buzzer-pin 17 --led-pin 27      # 부저·LED 없으면 옵션 빼고 실행
```
`[NET] waiting for RDK X5 on port 5000 ...` 이 나오면 대기 상태.

### ② RDK X5: 연결 점검 (처음 한 번)
```bash
cd ~/rail_alarm && python3 net_check.py
```
`5.0 fps`, `capture gap mean ~0.200`이면 OK. `net_check.jpg`로 화면 확인.

### ③ RDK X5: 경보 실행 (T=2 또는 T=1)
```bash
python3 rail_alarm_T2.py --source net --select-roi    # 처음: 첫 화면에서 선로 먼 곳을 드래그 → Enter (roi.json 저장)
python3 rail_alarm_T2.py --source net                 # 다음부터: 저장된 ROI 사용
python3 rail_alarm_T1.py --source net                 # T=1 버전
```
- 모니터가 없으면 `--no-show` 추가, 결과 영상 저장은 `--save-video demo.mp4`
- 끝내기: 화면에서 `q`, 또는 터미널에서 Ctrl+C
- 기록: `alarm_log_T2.csv` / `alarm_log_T1.csv`
- 확정 경보(5번 중 3번)가 나면 화면에 `TRAIN APPROACHING`, 라즈베리파이 부저·LED 켜짐

## 5. 부저·LED 배선 (선택)
| 부품 | 라즈베리파이 핀 |
|---|---|
| 부저 + | GPIO17 (물리 11번 핀) |
| LED + (220Ω 저항 거쳐) | GPIO27 (물리 13번 핀) |
| 부저 −, LED − | GND (물리 9번 또는 14번 핀) |
능동 부저(전원만 넣으면 소리 나는 것) 기준.

## 6. 문제 해결
| 증상 | 확인 |
|---|---|
| RDK에 `[NET] no link ... retry` 반복 | 라즈베리파이 송신 코드가 켜져 있는지, `ping 10.42.0.1` |
| `net_check`가 5 fps보다 낮음 / 라즈베리파이에 `skipped`가 계속 늘어남 | 와이파이가 느린 것: 두 기기를 가까이, 5GHz 확인, 그래도 안 되면 `--quality 85` |
| 화면이 너무 밝거나 어두움 | 노출이 시작 2초 동안 자동으로 정해져 고정됨 → 장면을 맞춘 뒤 송신 코드 다시 시작, 또는 `--exposure-us 5000` 처럼 직접 지정 |
| `[WARN] no calib.json` | RDK에서 `python3 rail_alarm_T2.py --selftest --source net` 한 번 실행 |
