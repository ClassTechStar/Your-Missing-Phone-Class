#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把非 html 代码围栏里手工预转义的实体还原成裸字符（审计方案 S3）。

背景：渲染器现在会对非 html 围栏做 `html.escape()`。源稿里历史上存在两套写法：
  - 81 个围栏写裸 `<`（旧渲染器原样输出 → 页面残缺）；
  - 230 个围栏手工写成 `&lt;`（旧渲染器原样输出 → 页面正常）。
若不统一，修复渲染器后第二类会被二次转义、页面显示 `&lt;`。本脚本只处理
非 html 围栏的正文，按 `&lt; → <`、`&gt; → >`、`&quot; → "`、最后 `&amp; → &`
的顺序还原；围栏外的正文、html 围栏、行内代码都不动。

用法：
    python scripts/normalize_fences.py            # 只报告
    python scripts/normalize_fences.py --apply    # 写回
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RE_FENCE = re.compile(r'^(\s*)(```+|~~~+)\s*([^\s`]*)\s*$')
ORDER = [('&lt;', '<'), ('&gt;', '>'), ('&quot;', '"'), ('&#39;', "'"), ('&amp;', '&')]


def process(path: Path):
    lines = path.read_text(encoding='utf-8').split('\n')
    out, changes = [], []
    i = 0
    in_fence = False
    fence = ''
    info = ''
    while i < len(lines):
        line = lines[i]
        m = RE_FENCE.match(line)
        if m and not in_fence:
            in_fence, fence, info = True, m.group(2), m.group(3)
            out.append(line)
            i += 1
            continue
        if in_fence and m and m.group(2) == fence:
            in_fence = False
            out.append(line)
            i += 1
            continue
        if in_fence and info != 'html':
            new = line
            for src, dst in ORDER:
                new = new.replace(src, dst)
            if new != line:
                changes.append((i + 1, line, new))
            out.append(new)
        else:
            out.append(line)
        i += 1
    return out, changes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    files = sorted((ROOT / 'source').rglob('*.md'))
    hit_files, hit_lines = 0, 0
    for f in files:
        out, changes = process(f)
        if not changes:
            continue
        hit_files += 1
        hit_lines += len(changes)
        rel = f.relative_to(ROOT)
        print(f'{rel}: {len(changes)} 行')
        for lineno, old, new in changes[:2]:
            print(f'    L{lineno}: {old.strip()[:70]}')
            print(f'        → {new.strip()[:70]}')
        if args.apply:
            f.write_text('\n'.join(out), encoding='utf-8', newline='')
    print(f'\n共 {hit_files} 个文件、{hit_lines} 行需要归一化'
          + ('（已写回）' if args.apply else '（未写盘，确认后加 --apply）'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
