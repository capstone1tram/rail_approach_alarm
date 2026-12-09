#!/bin/bash
# 발표 슬라이드(HTML) → PDF. 사용: build_deck_pdf.sh <슬라이드 project 폴더> <출력.pdf>
S=$1; OUT=$2; cd "$(dirname "$0")"
python3 - "$S" <<'PY'
import sys, re
S = sys.argv[1]
order = ["cover","setup","method","cond","blue","bluechart","red","redchart","compare","findings","next"]
blob = {"e90d0747af5b80cd4b0701fdf47c02b4":"fig_pipeline.png","a5860df82e3ec59c77e6e64475ec6e94":"area_blue.png","f510ab6f31468fd5ba00e426c2a99ab1":"area_red.png",
        "131d1e54af03c224e66e50a11f7ca3b3":"still_blue.jpg","cd2b6cd944793289454cf50dc2b841d7":"still_red.jpg"}
css = open(f"{S}/deck.css", encoding="utf-8").read().replace("'Noto Sans KR'", "'Noto Sans CJK KR', 'Noto Sans KR'").replace("'Space Grotesk', 'Noto Sans KR'", "'Noto Sans CJK KR'").replace("'Space Grotesk', Arial", "'Noto Sans CJK KR', Arial")
body = []
for sid in order:
    h = open(f"{S}/slides/{sid}.html", encoding="utf-8").read()
    h = re.sub(r"<aside>.*?</aside>", "", h, flags=re.S); h = re.sub(r'\s*data-video="[^"]*"', "", h)
    for k, v in blob.items(): h = h.replace(f"/_blob/{k}", v)
    body.append(h)
open("deck.html", "w", encoding="utf-8").write('<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>@page{size:1920px 1080px;margin:0}html,body{margin:0;padding:0}section{width:1920px;height:1080px;box-sizing:border-box;overflow:hidden;break-after:page}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}' + css + '</style></head><body>' + ''.join(body) + '</body></html>')
PY
chromium --headless=new --no-sandbox --disable-gpu --no-pdf-header-footer --print-to-pdf="$OUT" --virtual-time-budget=5000 "file://$PWD/deck.html" 2>/dev/null
