# T = 1 버전 (공격형: 시뮬레이션 약 700m, 흐림·안개에서 오경보 늘어남) — 실행: python3 rail_alarm_T1.py [옵션]
from rail_alarm_core import main                       # 판정 본체
main(T=1.0, LOG_CSV='alarm_log_T1.csv')                # 흐름 문턱 1px, 기록 파일 이름만 다르게
