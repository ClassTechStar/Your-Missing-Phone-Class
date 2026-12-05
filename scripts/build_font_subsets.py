#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按语言生成 MiSans woff2 子集（OPT-1）。

此前 19 种语言共用同一份 611KB 子集：拉丁语系页面为了几个中文字形也得多下
几百 KB。这里按「该语言实际构建产物用到的字符」裁剪，输出
fonts/MiSans-subset-<lang>.woff2；模板的 @font-face 指向自己语言的文件，
同时保留 MiSans-subset.woff2 作为兜底（题库/勘误/语言页仍用统一字体）。

用法：
    python scripts/build_font_subsets.py            # 19 种语言
    python scripts/build_font_subsets.py --only en  # 只做一个
"""

import argparse
import string
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'fonts' / 'MiSans-subset.woff2'
LANGS = ['zh-CN', 'zh-TW', 'yue', 'lzh', 'ja', 'ko', 'en', 'ru', 'it', 'pt',
         'es', 'fr', 'de', 'ar', 'he', 'th', 'id', 'ms', 'el']
# 运行时生成、不一定出现在静态 HTML 里的字符：数字、标点、进度条、箭头等
EXTRA = (string.printable + '·—…“”‘’「」『』【】（）《》〈〉、。，；：！？'
         '→←↑↓★☆✓✗×÷±≤≥∞∑√≈≠°℃％‰€$¥£₽₩₹'
         '٠١٢٣٤٥٦٧٨٩')


def chars_for(lang: str) -> set:
    text = []
    paths = [ROOT / 'v1.8' / f'{lang}.html']
    if lang == 'zh-CN':
        paths.append(ROOT / 'v1.9' / 'zh-CN.html')
    for p in paths:
        if p.is_file():
            text.append(p.read_text(encoding='utf-8'))
    return set(''.join(text)) | set(EXTRA)


def make_subset(lang: str) -> tuple:
    from fontTools import subset

    out = ROOT / 'fonts' / f'MiSans-subset-{lang}.woff2'
    opts = subset.Options()
    opts.flavor = 'woff2'
    opts.layout_features = ['*']
    opts.name_IDs = ['*']
    opts.name_legacy = True
    opts.notdef_outline = True
    opts.recalc_bounds = True
    font = subset.load_font(str(SRC), opts)
    ss = subset.Subsetter(opts)
    ss.populate(text=''.join(sorted(chars_for(lang))))
    ss.subset(font)
    subset.save_font(font, str(out), opts)
    font.close()
    return out, out.stat().st_size


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', choices=LANGS)
    args = ap.parse_args()
    if not SRC.is_file():
        raise SystemExit(f'缺少字体母本：{SRC}')

    targets = [args.only] if args.only else LANGS
    total = 0
    for lang in targets:
        out, size = make_subset(lang)
        total += size
        print(f'  {lang:6s} {size / 1024:6.0f} KB  → {out.relative_to(ROOT)}')
    print(f'共 {len(targets)} 份，合计 {total / 1024 / 1024:.2f} MB')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
