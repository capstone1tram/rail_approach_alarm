#!/bin/bash
# 열차 접근 경보 제어판 실행
cd "$(dirname "$0")" || exit 1
[ -z "$DISPLAY" ] && [ -z "$WAYLAND_DISPLAY" ] && export DISPLAY=:0
exec python3 control_gui.py "$@"
