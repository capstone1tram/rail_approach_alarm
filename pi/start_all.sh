#!/bin/bash
# 한 번에 시작: 파이 송신기(카메라 화면 포함) + X5 열차 접근 판정
#   사용: ~/railcam/start_all.sh                 # 화면만
#         ~/railcam/start_all.sh --record-view   # 화면을 처음부터 mp4로 녹화 (창에서 v 키로도 시작/정지)
#   끄기: ~/railcam/stop_all.sh
#   설정: 노출 30 ms / 게인 1.87 고정 (자동 노출이면 하늘이 하얗게 날아가 오경보), 넓이 문턱 A=8800
cd "$(dirname "$0")" || exit 1
EXPO=${EXPO:-30000}; GAIN=${GAIN:-1.87}; A=${A:-8800}; T=${T:-2}; ALARM_OPTS=${ALARM_OPTS---screen-demo}; REC=${REC-auto}   # 모니터 영상 시연: TV 상자 안 움직임을 지우지 않음 (실제 현장은 ALARM_OPTS= 로 끄기)
export DISPLAY=${DISPLAY:-:0} QT_QPA_FONTDIR=/usr/share/fonts/truetype/dejavu
pgrep -f '[p]ython -u pi_camera_sender' >/dev/null && { echo "[START] 송신기가 이미 켜져 있음 (먼저 stop_all.sh)"; exit 1; }
nohup ./run_sender.sh --no-preview --view ${REC:+--record $REC} --exposure-us $EXPO --gain $GAIN "$@" > sender.log 2>&1 &
for i in $(seq 30); do grep -q "waiting for RDK" sender.log 2>/dev/null && break; sleep 0.5; done
grep -E "CAM\]|REC\]|VIEW-REC" sender.log
./alarm_start.sh --A $A --T $T $ALARM_OPTS
