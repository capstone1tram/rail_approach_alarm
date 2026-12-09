#!/bin/bash
# RDK X5 보드에서 한 번만 실행: 모델 두 개를 받아 models/ 폴더에 넣음
# 실행: bash setup_board.sh   (보드가 인터넷에 연결돼 있어야 함)
set -e                                                     # 중간에 실패하면 멈춤
mkdir -p models                                            # 모델 폴더
# 1) YOLO11m (보드 공식 Model Zoo, COCO 학습 그대로, 640×640 NV12 입력)
if [ ! -f models/yolo11m_detect_bayese_640x640_nv12.bin ]; then
  wget -nc -P models https://archive.d-robotics.cc/downloads/rdk_model_zoo/rdk_x5/ultralytics_YOLO/yolo11m_detect_bayese_640x640_nv12.bin   # 받기
fi
# 2) PWC-Net (보드 공식 광학흐름 예제 mono_pwcnet, 입력 1×6×384×512)
if [ ! -d /opt/tros/humble/lib/mono_pwcnet ]; then
  sudo apt update && sudo apt install -y tros-humble-mono-pwcnet   # 예제 설치 (TogetheROS가 깔려 있어야 함)
fi
M=$(find /opt/tros/humble/lib/mono_pwcnet/config -name "*.bin" -o -name "*.hbm" | head -n 1)   # 예제 안의 모델 파일 찾기
if [ -n "$M" ]; then cp "$M" models/pwcnet.bin; echo "[setup] PWC-Net model: $M -> models/pwcnet.bin"; else echo "[setup] PWC-Net model not found in mono_pwcnet config"; fi
pip3 install --user opencv-python numpy 2>/dev/null || true   # 필요한 파이썬 도구 (보통 이미 있음)
ls -la models                                               # 확인
echo "[setup] done - next: python3 rail_alarm_T2.py --selftest"
