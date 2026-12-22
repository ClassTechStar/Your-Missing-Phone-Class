#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_translation_status.py — 翻译状态表（优化方案 §13.2）。

用法:
  python scripts/gen_translation_status.py --out docs/translation-status.md
  python scripts/gen_translation_status.py --check --out docs/translation-status.md

退出码: 0 一致 / 1 不一致（--check 幂等门禁）

文件里为什么不写生成日期：日期每天变，--check 就会每天红（CI 每次检出文件的
mtime 都是当下时间，写 mtime 也一样会红）。正文写的是**源稿结构指纹**
（基线章清单 + 各语言落地情况）：它只随「章清单/落地情况」变，不随章正文改字变，
所以幂等门禁稳定，又能在源稿结构变了时立刻发现文档没跟上。时间戳看 CI 日志。
"""

import argparse
import difflib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))          # 复用 bookkit（纯标准库，零外部依赖）

from bookkit.i18n import render_status_markdown, translation_status  # noqa: E402
from bookkit.manifest import load_manifest                           # noqa: E402

DEFAULT_OUT = 'docs/translation-status.md'


def normalize(text: str) -> str:
    """比对前统一换行符：仓库按 autocrlf 检出（Windows 上是 CRLF），正文一律按 LF 比。"""
    return text.replace('\r\n', '\n').replace('\r', '\n')


def build(version: str) -> tuple:
    """生成状态表数据与 Markdown 正文。"""
    mf = load_manifest(ROOT)
    status = translation_status(mf, version)
    return status, render_status_markdown(status)


def summary_line(status: dict) -> str:
    """一行摘要：语言数 / 覆盖章数 / 各语言状态。"""
    langs = status.get('languages') or {}
    present = sum(i.get('chapters_present', 0) for i in langs.values())
    total = sum(i.get('chapters_total', 0) for i in langs.values())
    missing = sum(len(i.get('missing') or []) for i in langs.values())
    states = '、'.join('%s=%s' % (c, i.get('state', '')) for c, i in langs.items())
    return ('语言数 %d｜覆盖章数 %d/%d（缺 %d）｜状态 %s'
            % (len(langs), present, total, missing, states))


def resolve_out(raw: str) -> Path:
    """输出路径：相对路径按仓库根算，绝对路径照用。"""
    p = Path(raw)
    return p if p.is_absolute() else (ROOT / p)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='生成翻译状态表（方案 §13.2）')
    ap.add_argument('--version', default='v1.8',
                    help='目标版本（默认 v1.8）')
    ap.add_argument('--out', default=DEFAULT_OUT,
                    help='输出文件（默认 %s）' % DEFAULT_OUT)
    ap.add_argument('--check', action='store_true',
                    help='只比对不写盘；与磁盘文件不一致时退出码 1 并打印差异')
    args = ap.parse_args(argv)

    status, text = build(args.version)
    out = resolve_out(args.out)

    if args.check:
        if not out.is_file():
            print('[FAIL] 翻译状态表不存在：%s' % out)
            print('       先生成：python scripts/gen_translation_status.py --out %s' % args.out)
            return 1
        old = normalize(out.read_text(encoding='utf-8'))
        new = normalize(text)
        if old == new:
            print('OK: 翻译状态表与源稿一致（%s）' % out)
            return 0
        diff = list(difflib.unified_diff(old.splitlines(), new.splitlines(),
                                         fromfile='%s（仓库内）' % out,
                                         tofile='重新生成', lineterm='', n=1))
        print('[FAIL] 翻译状态表与源稿不一致：%s' % out)
        print('       差异行数：%d；前 40 行：' % len(diff))
        for line in diff[:40]:
            print('       ' + line)
        print('       修复：python scripts/gen_translation_status.py --out %s' % args.out)
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8', newline='\n')
    print(summary_line(status))
    print('已写入：%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())