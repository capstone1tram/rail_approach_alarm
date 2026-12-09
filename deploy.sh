#!/bin/bash
# 이 폴더의 코드를 실제 실행 위치로 덮어쓰기: pi/ → 파이 ~/railcam/,  x5/ → RDK X5 ~/rail_alarm/
#   (모델 파일은 X5 ~/rail_alarm/models/ 에 이미 있어야 함)
cd "$(dirname "$0")" || exit 1
mkdir -p ~/railcam && cp -v pi/* ~/railcam/
tar cf - -C x5 . | ssh rdk 'mkdir -p ~/rail_alarm && tar xvf - -C ~/rail_alarm' && echo "[DEPLOY] X5 ~/rail_alarm 갱신"
