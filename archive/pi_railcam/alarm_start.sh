#!/bin/bash
# X5에서 경보 시작 (송신기가 켜져 있어야 함). 실행마다 새 폴더 X5 ~/rail_alarm/runs/live_시각/ 에 기록·결과 영상 저장
#   추가 옵션은 그대로 전달: 예) alarm_start.sh --A 8800 --T 2   (넓이 문턱 px, 흐름 문턱 px/s)
#   tmux 세션 "alarm"에서 돌아감. 확인: ~/railcam/alarm_status.sh   멈춤: ~/railcam/alarm_stop.sh
N=live_$(date +%m%d_%H%M%S)
ssh rdk "cd ~/rail_alarm && mkdir -p runs/$N && cp calib.json runs/$N/ && { [ -f roi.json ] && cp roi.json runs/$N/ || true; } && ln -sfn ../../models runs/$N/models && tmux kill-session -t alarm 2>/dev/null; tmux new -d -s alarm 'cd ~/rail_alarm/runs/$N && python3 -u ../../rail_alarm_T2.py --source net --no-show --save-video result.mp4 $* 2>&1 | tee run.log'" && echo "[ALARM] 시작: X5 ~/rail_alarm/runs/$N"
