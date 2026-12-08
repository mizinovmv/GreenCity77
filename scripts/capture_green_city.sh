#!/usr/bin/env bash
# Capture the entire physical display only when the fullscreen viewer owns it.
set -euo pipefail
: "${DISPLAY:=:1}" "${XAUTHORITY:=/run/user/1000/gdm/Xauthority}"
export DISPLAY XAUTHORITY
window=$(xprop -root _NET_ACTIVE_WINDOW | awk '{print $NF}')
xprop -id "$window" WM_NAME | grep -q 'Isaac Sim'
xprop -id "$window" _NET_WM_STATE | grep -qw _NET_WM_STATE_FULLSCREEN
size=$(xdpyinfo | awk '/dimensions:/ {print $2}')
ffmpeg -nostdin -loglevel error -n -f x11grab -draw_mouse 0 -video_size "$size" -i "$DISPLAY" -frames:v 1 -q:v 2 "${1:?screenshot path required}"
