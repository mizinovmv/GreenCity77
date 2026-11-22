#!/usr/bin/env bash
set -eu
cd "${1:-/home/mmv/isaac_lab_arena/issue100}"
export DISPLAY=:1 XAUTHORITY=/run/user/1000/gdm/Xauthority
test -s green-quay-show.mp4
status=0
ffplay -hide_banner -loglevel warning -nostats -an -fs -noborder \
    -window_title 'Sirocco — демонстрация Green' -loop 0 green-quay-show.mp4 \
    >replay.log 2>&1 || status=$?
printf '%s\n' "$status" >replay.exit
exit "$status"
