#!/bin/bash
# 녹화 폴더(f_번호.jpg, 5 fps) → mp4. 사용: ~/railcam/rec_to_mp4.sh [녹화 폴더]  (없으면 가장 최근 것)
d=${1:-$(ls -td ~/railcam/recordings/rec_* 2>/dev/null | head -1)}
[ -d "$d" ] || { echo "녹화 폴더 없음"; exit 1; }
ffmpeg -v error -y -framerate 5 -pattern_type glob -i "$d/f_*.jpg" -vf scale=1014:760 -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p "$d.mp4" && echo "만듦: $d.mp4 ($(ls "$d"/f_*.jpg | wc -l)장)"
