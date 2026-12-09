#!/bin/bash
# 한 번에 끄기: X5 판정 멈춤(결과 영상·CSV를 ~/railcam/results로 가져옴) + 파이 송신기 끔(화면 녹화 mp4 마무리)
cd "$(dirname "$0")" || exit 1
./alarm_stop.sh
P=$(pgrep -f '[p]ython -u pi_camera_sender')
if [ -n "$P" ]; then
  kill $P; for i in $(seq 20); do kill -0 $P 2>/dev/null || break; sleep 0.25; done; kill -9 $P 2>/dev/null
  grep -E "VIEW-REC\] saved|REC\] saved" sender.log
fi
echo "[STOP] 끝"
