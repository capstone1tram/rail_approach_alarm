#!/bin/bash
# 파이 송신 실행 (apt 설치 없이 기존 venv의 picamera2/cv2/gpiozero 사용). 옵션은 그대로 전달
#   먼저 카메라 화면(초점 확인)이 뜨고, s 를 누르면 송신 시작 / q 누르면 취소
#   예) ~/railcam/run_sender.sh
#       ~/railcam/run_sender.sh --buzzer-pin 17 --led-pin 27
#       ~/railcam/run_sender.sh --no-preview      # 화면 없이 바로 송신 (자동 실행용)
cd "$(dirname "$0")" || exit 1
PY=~/tram_pi/.venv/bin/python
export QT_QPA_FONTDIR=/usr/share/fonts/truetype/dejavu   # Qt 글꼴 경고 없애기

PREVIEW=1; ARGS=()
for x in "$@"; do
  if [ "$x" = "--no-preview" ]; then PREVIEW=0; else ARGS+=("$x"); fi
done
[[ " ${ARGS[*]} " == *" --focus "* ]] && PREVIEW=0   # 옛 --focus 모드는 그대로

if [ "$PREVIEW" = 1 ]; then
  [ -z "$DISPLAY" ] && [ -z "$WAYLAND_DISPLAY" ] && export DISPLAY=:0   # ssh로 실행해도 파이 모니터에 표시
  $PY -u focus_check.py || { echo "취소됨 (송신 안 함)"; exit 1; }
  sleep 0.5                                            # 카메라가 완전히 풀릴 시간
fi
exec $PY -u pi_camera_sender.py "${ARGS[@]}"
