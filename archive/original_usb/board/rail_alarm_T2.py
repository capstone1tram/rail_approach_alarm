# T = 2 버전 (안전형: 맑음·흐림에서 오경보 거의 0, 시뮬레이션 약 500m) — 실행: python3 rail_alarm_T2.py [옵션]
from rail_alarm_core import main                       # 판정 본체
main(T=2.0, LOG_CSV='alarm_log_T2.csv')                # 흐름 문턱 2px, 기록 파일 이름만 다르게
