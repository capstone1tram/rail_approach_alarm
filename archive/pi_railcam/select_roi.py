# 파이 모니터에서 ROI(감시 영역) 드래그 → roi.json 저장 (rail_alarm_core.select_roi와 같은 4:3 규칙)
#   사용: python select_roi.py 그림.jpg [출력 roi.json]
import json, sys
import cv2

img = cv2.imread(sys.argv[1]); out = sys.argv[2] if len(sys.argv) > 2 else 'roi.json'
H, W = img.shape[:2]; s = min(1280 / W, 960 / H)       # 화면에 맞게 축소해서 보여 줌
view = cv2.resize(img, (int(W * s), int(H * s)))
win = 'ROI: drag the rail area, then Enter (c = cancel)'
r = cv2.selectROI(win, view, showCrosshair=True); cv2.destroyAllWindows()
x, y, w, h = [v / s for v in r]                        # 원래 해상도로
if w < 2 or h < 2: print('[ROI] 취소'); sys.exit(1)
ar = 512 / 384                                         # PWC-Net 입력 비율 4:3
cx, cy = x + w / 2, y + h / 2
if w / h < ar: w = h * ar
else: h = w / ar
roi = [int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2)]
json.dump({'roi': roi}, open(out, 'w')); print('[ROI] saved', roi, f'({roi[2]-roi[0]}x{roi[3]-roi[1]}px, frame {W}x{H})')
