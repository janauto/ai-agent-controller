#!/bin/zsh
# 双击启动「AI品胜手柄工作台」：起本机服务（127.0.0.1:8930），再用 Chrome 应用模式全屏打开。
# 关掉这个终端窗口 = 关掉服务。已经在跑时会直接打开页面，不会重复起服务。
cd "${0:A:h}" || exit 1

NODE="$(command -v node 2>/dev/null)"
if [[ -z "$NODE" ]]; then
  for c in "$HOME/.local/bin/node" /opt/homebrew/bin/node /usr/local/bin/node $HOME/.nvm/versions/node/*/bin/node(N); do
    if [[ -x "$c" ]]; then NODE="$c"; break; fi
  done
fi
if [[ -z "$NODE" ]]; then
  echo "没找到 Node.js（需要 20 或更高版本）。请先安装 https://nodejs.org 后再双击。"
  read -k1 "?按任意键关闭…"
  exit 1
fi

MAJOR="$("$NODE" -p 'process.versions.node.split(".")[0]')"
if (( MAJOR < 20 )); then
  echo "Node.js 版本太旧（现在是 $("$NODE" -v)），需要 20 或更高。"
  read -k1 "?按任意键关闭…"
  exit 1
fi

exec "$NODE" server/main.mjs --open "$@"
