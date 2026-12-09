p="rail_alarm_core.py"; s=open(p,encoding="utf-8").read()
old="""    def read(self):                                    # 프레임 하나"""
new="""    def send_info(self, info):                         # (추가) 판정마다 결과 한 줄을 파이 화면용으로 보냄: J + JSON + 줄바꿈
        if self.kind != 'net' or self.sock is None: return
        try: self.sock.sendall(b'J' + json.dumps(info, separators=(',', ':')).encode() + b'\\n')
        except Exception: pass

""" + old
assert s.count(old)==1; s=s.replace(old,new)
old="""                 for c, s, bx1, by1, bx2, by2 in yolo.detect(frame):   #         YOLO 상자마다"""
new="""                 dets = yolo.detect(frame)              #         (수정) 상자 목록을 화면 전송에도 씀
                 for c, s, bx1, by1, bx2, by2 in dets:  #         YOLO 상자마다"""
assert s.count(old)==1; s=s.replace(old,new)
old="""                 src.notify(confirmed)                  #         라즈베리파이로 경보 상태 전송 (net일 때만 실제로 보냄)
"""
new=old+"""                 src.send_info({'roi': list(map(int, roi)), 'area': round(float(area)), 'alarm': int(alarm), 'conf': int(confirmed), 'A': CFG['A'], 'T': CFG['T'],   # (추가) 파이 화면용
                                'trains': [[round(float(sc), 2), int(bx1), int(by1), int(bx2), int(by2)] for c, sc, bx1, by1, bx2, by2 in dets if c == CFG['TRAIN_CLASS']]})
"""
assert s.count(old)==1; s=s.replace(old,new)
open(p,"w",encoding="utf-8").write(s)
