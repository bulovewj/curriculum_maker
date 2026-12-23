#!/bin/sh
# 렌더 뒤 마무리: 깜빡임 줄이기 → (한 장 걸러 렌더했으면) 사이 채우기 → 먼지·빛줄기 합성 → 깜빡임 재기 → mp4
# 사용: sh finish.sh <파이썬> <out폴더> <step 1|2> <결과.mp4>
set -e; PY="$1"; O="$2"; ST="$3"; MP4="$4"; cd "$(dirname "$0")"
for r in "0 30" "30 60" "60 90" "90 120"; do set -- $r; "$PY" smooth.py out=$O start=$1 end=$2 step=$ST > $O/log_s$1.txt 2>&1 & done; wait
if [ "$ST" = 2 ]; then "$PY" smooth.py out=$O start=119 end=120 step=1 > $O/log_s119.txt 2>&1; "$PY" fill.py out=$O > $O/log_f.txt 2>&1; fi
for r in "0 30" "30 60" "60 90" "90 120"; do set -- $r; "$PY" render_all.py mode=comp w=1920 h=1080 out=$O start=$1 end=$2 > $O/log_c$1.txt 2>&1 & done; wait
N=$(ls $O/c_*.png | wc -l); echo "합성 $N장"; [ "$N" -eq 120 ]
"$PY" flicker.py out=$O kind=b step=$ST 2>&1 | grep flicker & "$PY" flicker.py out=$O kind=g step=1 2>&1 | grep flicker & wait
FF=$("$PY" -c "import imageio_ffmpeg as i; print(i.get_ffmpeg_exe())")
"$FF" -y -loglevel error -framerate 24 -i $O/c_%04d.png -c:v libx264 -preset slow -crf 14 -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -vf "scale=out_color_matrix=bt709:out_range=tv" -movflags +faststart "$MP4"; ls -la "$MP4"
