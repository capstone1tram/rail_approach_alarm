# new_train_capture: 열차 접근 경보 (2026-12-02 기준)

파일 구성·옮기는 법: `파일구성_및_옮기는법.md` (모델은 `x5/models/`에 포함)

라즈베리파이 5 + HQ 카메라 → 랜선 → RDK X5(PWC-Net + YOLO11m).
자세한 설명: `열차접근경보_작동설명_가로.pdf`

## 켜고 끄기 (파이에서)
```bash
cd ~/Desktop/new_train_capture/pi
./start_all.sh                  # 송신기 + 화면 + X5 판정 (노출 30 ms, 게인 1.87, A=8800, T=2)
./start_all.sh --record-view    # 위 + 화면 녹화
./alarm_status.sh               # 판정 상황
./stop_all.sh                   # 끄기 (결과는 ~/railcam/results, 화면 녹화는 이 폴더 results/)
A=9500 ./start_all.sh           # 값 바꾸기 (EXPO, GAIN, A, T)
```

## 제어판 GUI (2026-12-03, 기본 실행 방법)
바탕화면 `열차경보_제어판` 더블클릭 (또는 `./gui.sh`). 사용법: `열차접근경보_제어판_사용법_가로.pdf` (생성: docs/build_gui_manual.py)
- 왼쪽: 카메라 화면 (ROI 색, 기차 상자, 초점 선명도). 하늘색 점선 = 지금 설정의 ROI
- 버튼: 📷 카메라 켜기(판정 없이 화면만, 방향·초점 맞출 때) / ▶ 경보 시작 / ⏸ 경보 정지 / ● 녹화 시작·정지 / ↻ 설정 적용 / ⏻ 모두 끄기
- 녹화: 화면 mp4는 `results/`, 원본 프레임은 `~/railcam/recordings/` ("녹화할 때 원본 프레임도 저장"을 켰을 때)
- ROI: "화면에서 ROI 그리기"를 누르고 카메라 화면을 드래그 (4:3 자동). 판정 중이면 새 ROI로 다시 시작할지 물어봄
- 설정 묶음: `presets/*.json`. `simulation` = 12-02 모니터 시연값. 노출·게인 등은 "고급 설정"에 접혀 있음 (렌즈 초점·조리개는 손으로 맞춤)
- 시작할 때 ROI와 PWC 보정값을 X5 `~/rail_alarm/roi.json`, `calib.json`에 씀
- 송신기의 `--gui-dir /dev/shm/railcam` 모드를 씀 (창 대신 view.ppm/status.json, cmd 파일로 녹화 명령). 원본: `pi/pi_camera_sender.py.bak_gui`
- 예전 방식 `pi/start_all.sh`(따로 뜨는 RAILCAM 창)도 그대로 돎. `REC= ./pi/start_all.sh`로 프레임 저장 끔

## 화면 (RAILCAM live 창)
- ROI 상자: 초록 정상 / 노랑 이번 판정 경보 / 빨강 확정 경보(5번 중 3번)
- 파란 상자: YOLO가 찾은 기차, SHARP: 초점 선명도
- 키: `v` 화면 녹화 시작/정지, `r` 초점 최고값 초기화, `q` 창 닫기(송신·판정은 계속)

## 폴더
- `pi/`  파이 코드 (지금 실행 위치: ~/railcam)
- `x5/`  X5 코드 (실행 위치: X5 ~/rail_alarm, 모델 사본 x5/models/), `x5/tools/` 측정 도구
- `results/` 화면 녹화(v 키) mp4가 저장되는 곳
- `docs/` PDF 그림·생성 스크립트 (~/tram_pi/.venv/bin/python으로 실행)
- `deploy.sh` 이 폴더 코드를 ~/railcam과 X5 ~/rail_alarm에 덮어쓰기

## 2026-12-02 시연 결과 (T2, A=8800)
- 발표 PDF: 열차접근경보_시연결과_발표.pdf / 보고서 PDF: 열차접근경보_시연결과_보고서.pdf
- 발표 자료(온라인): https://claude.ai/artifact/K9BvnP1q25udMzt8yV4cuk
- 보고서: https://claude.ai/artifact/XQbTuqo6QC8osLvbdFZpPx
- 그림 만든 스크립트·원자료: ~/railcam/report3/ (make_figs3.py, live_1202_213307.csv)

## 2026-12-04 실제 영상 시험 결과 (ROI 1169,629,1623,969 / T2, A=8800)
- 발표 자료(온라인): https://claude.ai/artifact/FESW5zUHfGbpoKAmJEoXVP
- 슬라이드 원본·그림: docs/실제영상결과/ (figs.py로 그래프 생성), 결과 영상: results/확정영상(…).mp4

## 2026-12-08 발표자료 수정안 (최종 설정 시뮬레이션 결과 반영, 18쪽)
- 발표 자료(온라인, 비공개): https://claude.ai/artifact/JUwAsxwnTadsC4kA59Msow
- 슬라이드 원본·미리보기 PDF: docs/실제영상결과/수정안_1208/ (12-04 공개 자료는 그대로 둠)
- 반영한 피드백: 바탕화면 `발표 자료 수정내용.txt`, 영상 `시뮬 영상 좋은 버전 파랑.mp4`
