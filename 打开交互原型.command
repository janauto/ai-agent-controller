#!/bin/zsh
set -eu
prototype_task_dir="${0:A:h}"
/usr/bin/python3 "$prototype_task_dir/prototype/desktop-loop/serve.py"
