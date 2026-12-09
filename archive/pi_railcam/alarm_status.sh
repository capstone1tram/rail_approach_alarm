#!/bin/bash
# 경보 진행 상황: 최근 출력 + 지금까지 경보 횟수
ssh rdk 'd=$(ls -td ~/rail_alarm/runs/live_* 2>/dev/null | head -1); [ -z "$d" ] && { echo "실행 기록 없음"; exit; }; echo "$d"; tmux has -t alarm 2>/dev/null && echo "상태: 실행 중" || echo "상태: 멈춤"; grep -vE "INFO|WARN|\[W\]|\[A\]" "$d/run.log" | grep -v "^\[ALARM\]" | tail -4; echo "확정 경보 줄 수: $(grep -c "^\[ALARM\]" "$d/run.log")"; grep "^\[ALARM\]" "$d/run.log" | sed -n "1p;\$p"'
