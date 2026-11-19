#!/bin/zsh
# 第四版成片合成：finalize 后的 outputs/film.mp4 + 5 段真实素材，放进手绘窗框内框（坐标取自 inputs/art/*.geometry.json
# + work/timeline.json 的插画位置；时间取自 work/timeline.json 页面起止与 inputs/narration/words.json 关键词，+0.5 s 开口）。
# 每段在下一次转场开始前淡出（转场约在下一页起点前 0.41–0.47 s 开始）；音轨 -c:a copy 原样复制。
set -e
JOB=${0:A:h:h}; cd $JOB; FT=inputs/source/footage
ffmpeg -v error -y -i outputs/film.mp4 \
 -i $FT/实拍-放元件.mp4 -i $FT/录屏-FreeCAD建模-20261119.mp4 -i $FT/实拍-3D打印.mp4 -i $FT/动画-PACK_V03装配.mp4 \
 -i $FT/录屏-网页上位机-模拟数据.mp4 -loop 1 -framerate 30 -t 47.8 -i inputs/art/w04-web-line.png -filter_complex "
 [1:v]trim=start=0.2:end=5.4,setpts=PTS-STARTPTS,crop=720:986:0:147,scale=298:408,setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=2.7,format=yuva420p,fade=t=out:st=7.49:d=0.3:alpha=1,setpts=PTS+20.66/TB[s];
 [2:v]setpts=PTS-STARTPTS,scale=740:479:flags=lanczos,setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=1.0,format=yuva420p,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st=6.55:d=0.3:alpha=1,setpts=PTS+30.45/TB[a];
 [3:v]setpts=PTS-STARTPTS,crop=720:960:0:150,scale=430:573:flags=lanczos,setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=1.0,format=yuva420p,fade=t=in:st=0:d=0.2:alpha=1,fade=t=out:st=4.39:d=0.3:alpha=1,setpts=PTS+32.61/TB[b];
 [4:v]trim=start=6.0:end=12.0,setpts=(PTS-STARTPTS)/1.65,crop=540:720:370:0,scale=430:573:flags=lanczos,setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=0.5,format=yuva420p,fade=t=in:st=0:d=0.2:alpha=1,fade=t=out:st=3.29:d=0.3:alpha=1,setpts=PTS+33.71/TB[c];
 [5:v]trim=start=4.0:end=9.0,setpts=PTS-STARTPTS,crop=990:570:0:0,scale=488:281:flags=lanczos,setsar=1,fps=30,format=yuva420p,fade=t=in:st=0:d=0.3:alpha=1,setpts=PTS+43.15/TB[d];
 [6:v]format=gray,negate,format=gray[al];color=c=0x22262B:s=520x350:r=30:d=47.8,format=rgba[ink];[ink][al]alphamerge,format=yuva420p,fade=t=in:st=43.0:d=0.3:alpha=1[fr];
 [0:v][s]overlay=733:366:enable='between(t,20.66,28.47)':eof_action=pass[v1];
 [v1][a]overlay=107:413:enable='between(t,30.45,37.32)':eof_action=pass[v2];
 [v2][b]overlay=107:1058:enable='between(t,32.61,37.32)':eof_action=pass[v3];
 [v3][c]overlay=743:1058:enable='between(t,33.71,37.32)':eof_action=pass[v4];
 [v4][fr]overlay=600:1306:enable='gte(t,43.0)':eof_action=pass[v5];
 [v5][d]overlay=616:1366:enable='gte(t,43.15)':eof_action=repeat,trim=end_frame=$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 outputs/film.mp4)[v]" \
 -map "[v]" -map 0:a -c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p -r 30 -c:a copy -movflags +faststart outputs/film-with-footage.mp4
a=$(ffmpeg -v error -i outputs/film.mp4 -map 0:a -c copy -f md5 - ); b=$(ffmpeg -v error -i outputs/film-with-footage.mp4 -map 0:a -c copy -f md5 - )
echo "audio $a / $b"; [ "$a" = "$b" ] && echo "audio identical"
ffprobe -v error -show_entries format=duration -of csv=p=0 outputs/film-with-footage.mp4
