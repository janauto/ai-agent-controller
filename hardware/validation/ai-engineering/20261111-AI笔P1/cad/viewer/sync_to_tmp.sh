#!/bin/zsh
# 把查看页和最新 STL 同步到预览服务能读的临时目录
V="/private/tmp/claude-501/-Users-linxiansheng-Library-Mobile-Documents-com-apple-CloudDocs-----claude-worktrees-ai-pen-hardware-design-e4810e/2d53386b-a1da-4b32-ab11-34b1c64a4ce2/scratchpad/aipen-viewer"
HERE="${0:A:h}"
cp "$HERE/index.html" "$HERE/server.py" "$V/viewer/"
cp "$HERE/../out/"*.stl "$HERE/../out/parts.json" "$V/out/"
echo synced
