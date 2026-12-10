#!/usr/bin/env bash
# 逐语言生成 LaTeX 并编译 PDF（P2-2：可移植路径 + 编译错误门禁 + TOC 收敛）
#
# - 仓库根由脚本位置推导，不再写死作者个人目录
# - 每遍检查退出码与日志中的 `!` / `file.tex:行号:` 错误，非零即中断
# - 日志仍提示 Rerun（目录未收敛）时自动补第三遍，三遍仍不收敛视为失败
set -u
cd "$(dirname "$0")/.." || exit 2

if [ "$#" -eq 0 ]; then
  echo "用法: scripts/build_pdfs.sh <lang> [lang...]" >&2
  exit 2
fi

fail=0
for lang in "$@"; do
  echo "===== $lang: generate ====="
  if ! python -m bookkit latex --lang "$lang" --out "latex/$lang"; then
    echo "!! $lang: LaTeX 源稿生成失败" >&2
    fail=1
    continue
  fi

  dir="latex/$lang"
  pass=1
  while [ "$pass" -le 3 ]; do
    echo "===== $lang: xelatex pass $pass ====="
    (cd "$dir" && xelatex -interaction=nonstopmode -file-line-error main.tex \
      > "pass$pass.log" 2>&1)
    code=$?
    log="$dir/pass$pass.log"
    if [ "$code" -ne 0 ]; then
      echo "!! $lang: xelatex 第 $pass 遍退出码 $code（见 $log）" >&2
      fail=1
      break
    fi
    if grep -Eq '^! |^!$|\.tex:[0-9]+:' "$log"; then
      echo "!! $lang: 第 $pass 遍存在排版错误：" >&2
      grep -En '^! |^!$|\.tex:[0-9]+:' "$log" | head -20 >&2
      fail=1
      break
    fi
    if ! grep -q 'Rerun' "$log"; then
      break
    fi
    pass=$((pass + 1))
  done
  if [ "$pass" -eq 4 ]; then
    echo "!! $lang: 三遍后目录仍未收敛（见 $dir/pass3.log）" >&2
    fail=1
  fi
done

if [ "$fail" -ne 0 ]; then
  echo "FAILED" >&2
  exit 1
fi
echo ALL_DONE
