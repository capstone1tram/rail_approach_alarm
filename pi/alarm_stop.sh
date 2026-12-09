#!/bin/bash
# 경보 멈춤 (Ctrl+C를 보내 기록·결과 영상을 정리하고 끝냄) 후 결과 영상을 파이로 가져옴
ssh rdk 'tmux send-keys -t alarm C-c 2>/dev/null; for i in $(seq 20); do tmux has -t alarm 2>/dev/null || break; sleep 0.5; done; tmux kill-session -t alarm 2>/dev/null; true'
d=$(ssh rdk 'ls -td ~/rail_alarm/runs/live_* | head -1')
mkdir -p ~/railcam/results && scp -q "rdk:$d/result.mp4" ~/railcam/results/$(basename $d).mp4 && scp -q "rdk:$d/alarm_log_T2.csv" ~/railcam/results/$(basename $d).csv && echo "[ALARM] 멈춤. 결과: ~/railcam/results/$(basename $d).mp4 / .csv"
