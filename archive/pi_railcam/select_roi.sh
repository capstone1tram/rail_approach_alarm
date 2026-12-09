#!/bin/bash
# ROI 다시 그리기: 송신기가 켜져 있는 상태에서 실행
#   1) X5가 송신기에서 최신 화면 한 장을 받음(net_check)  2) 파이 모니터에서 드래그  3) roi.json을 X5로 보냄
#   그다음 X5에서 selftest를 다시 하면 새 ROI로 calib.json이 만들어짐
cd "$(dirname "$0")" || exit 1
[ -z "$DISPLAY" ] && [ -z "$WAYLAND_DISPLAY" ] && export DISPLAY=:0
ssh rdk 'cd ~/rail_alarm && python3 -u net_check.py --secs 2' | tail -2 || exit 1
rm -f roi.json
scp -q rdk:~/rail_alarm/net_check.jpg roi_frame.jpg || exit 1
~/tram_pi/.venv/bin/python -u select_roi.py roi_frame.jpg roi.json 2>&1 | grep -v "Qt\|QFont" || exit 1
[ -f roi.json ] && scp -q roi.json rdk:~/rail_alarm/roi.json && echo "[ROI] X5로 보냄: ~/rail_alarm/roi.json"
