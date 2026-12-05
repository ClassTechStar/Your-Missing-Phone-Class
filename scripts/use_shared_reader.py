#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把模板里最大的内联脚本替换为 {{READER_I18N}} / {{READER_JS}} 占位符。

只做结构替换；脚本内容由 scripts/build_reader.py 生成的共享运行时提供。
用法：
    python scripts/use_shared_reader.py            # 20 份模板
    python scripts/use_shared_reader.py --only v1.9
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RE_SCRIPT = re.compile(r'<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>')
PLACEHOLDER = '<script>{{READER_JS}}</script>'


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default=None, help='只处理 v1.9 或某个语言代码')
    args = ap.parse_args()

    done = 0
    for tpl in sorted(ROOT.glob('source/**/template/shell.html')):
        rel = tpl.relative_to(ROOT).as_posix()
        lang = 'zh-CN'
        if '/translations/' in rel:
            lang = rel.split('/translations/')[1].split('/')[0]
        if args.only:
            if args.only == 'v1.9':
                if not rel.startswith('source/v1.9/'):
                    continue
            elif lang != args.only:
                continue
        raw = tpl.read_text(encoding='utf-8')
        if '{{READER_JS}}' in raw:
            print('skip(already):', rel)
            continue
        matches = list(RE_SCRIPT.finditer(raw))
        if not matches:
            print('!! 无内联脚本:', rel)
            continue
        main = max(matches, key=lambda m: len(m.group(1)))
        new = raw[:main.start()] + PLACEHOLDER + raw[main.end():]
        tpl.write_text(new, encoding='utf-8', newline='\n')
        done += 1
        print('ok:', rel, f'removed {len(main.group(1))} bytes')
    print('done:', done)
    return 0


if __name__ == '__main__':
    sys.exit(main())
