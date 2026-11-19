#!/bin/bash
# 把用户实拍录屏合成进拼豆屏的实拍窗框（Skill 不支持嵌视频，成片 finalize 后执行）。
# 窗框在屏幕坐标 (717,350)-(1047,790)，内缩 16 px 放 298x408；录屏 0.2-5.4 s 从成片 17.8 s 起播，
# 播完停在最后一帧，25.3-25.6 s 淡出，25.62 s 前收掉（26.06 s 换页的滑动转场从约 25.65 s 开始）。音轨原样复制。
set -e
JOB="${1:?job dir}"
cd "$JOB"
ffmpeg -v error -y -i outputs/film.mp4 -i inputs/source/footage/实拍-放元件.mp4 -filter_complex \
 "[1:v]trim=start=0.2:end=5.4,setpts=PTS-STARTPTS,crop=720:986:0:147,scale=298:408,setsar=1,tpad=stop_mode=clone:stop_duration=2.6,format=yuva420p,fade=t=out:st=7.5:d=0.3:alpha=1,setpts=PTS+17.8/TB[fg];[0:v][fg]overlay=733:366:enable='between(t,17.8,25.62)':eof_action=pass[v]" \
 -map "[v]" -map 0:a -c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p -r 30 -c:a copy -movflags +faststart outputs/film-with-footage.mp4
