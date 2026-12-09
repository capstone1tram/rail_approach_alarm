#!/bin/bash
# 라즈베리파이에서 한 번만 실행: 인터넷 없는 자체 와이파이(핫스팟)를 만들어 RDK X5가 접속하게 함
#   와이파이 이름 RAILCAM, 비밀번호 railcam1234, 라즈베리파이 주소 10.42.0.1 (부팅할 때마다 자동으로 켜짐)
# 실행: sudo bash pi_hotspot.sh
# 주의: 실행하면 라즈베리파이 와이파이가 핫스팟으로 바뀌어 기존 와이파이(인터넷) 연결이 끊김 → 필요한 설치를 먼저 끝낼 것
set -e                                                              # 실패하면 멈춤
SSID=RAILCAM                                                        # 와이파이 이름
PASS=railcam1234                                                    # 비밀번호 (8자 이상)
BAND=a                                                              # a = 5GHz (프레임 1장 약 1MB × 5fps라 빠른 쪽). 연결이 안 되면 bg(2.4GHz)로 바꿔 다시 실행
CH=36                                                               # 5GHz 채널 (bg로 바꾸면 6)
raspi-config nonint do_wifi_country KR                              # 와이파이 국가 = 한국 (5GHz 쓰려면 필요)
nmcli con delete railcam 2>/dev/null || true                        # 예전에 만든 게 있으면 지움
nmcli con add type wifi ifname wlan0 con-name railcam autoconnect yes ssid "$SSID"   # 와이파이 연결 하나 만들기
nmcli con modify railcam 802-11-wireless.mode ap 802-11-wireless.band $BAND 802-11-wireless.channel $CH   # 핫스팟(AP) 모드, 대역·채널
nmcli con modify railcam ipv4.method shared ipv4.addresses 10.42.0.1/24    # 주소 10.42.0.1, 접속한 기기에 주소 자동 배정
nmcli con modify railcam wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PASS"   # 비밀번호
nmcli con modify railcam connection.autoconnect-priority 100        # 부팅 때 이 연결을 먼저 켬
nmcli con up railcam                                                # 켜기
echo "[hotspot] SSID=$SSID PASS=$PASS band=$BAND ch=$CH  Pi address=10.42.0.1"   # 확인
echo "[hotspot] to go back to normal wifi: sudo nmcli con down railcam"
