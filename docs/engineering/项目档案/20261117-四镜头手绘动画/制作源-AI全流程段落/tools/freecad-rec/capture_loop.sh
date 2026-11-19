#!/bin/zsh
# 与 rec2.FCMacro 配合：等 ready_i → 截 FreeCAD 主窗口 → 写 ack_i
R=$HOME/CodexLocal/fcrec-20261119; SY=$R/sync; OUT=$1; N=$(cat $SY/N)
for t in $(seq 1 300); do [ -f $SY/setup_ok ] && break; sleep 0.2; done
WID=$($R/bin/wid | awk '$2==0 && $3>1000 {print $1; exit}')
echo "wid=$WID"; $R/bin/wid
[ -z "$WID" ] && { echo no window; exit 1; }
for i in $(seq 0 $((N-1))); do
  f=$(printf "%04d" $i)
  for t in $(seq 1 1500); do [ -f $SY/ready_$f ] && break; sleep 0.02; done
  screencapture -x -o -l$WID $OUT/f$f.png
  touch $SY/ack_$f
done
for t in $(seq 1 200); do [ -f $SY/done ] && break; sleep 0.1; done
echo captured $(ls $OUT | wc -l)
