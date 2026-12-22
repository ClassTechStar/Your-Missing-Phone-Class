#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成跨章全文搜索索引（search-index/<version>-<lang>.json）。

索引是**派生层**：由源稿（source/<version>/）现算，不是事实源；源稿一改，
重跑本脚本即可。生成物默认落在 dist/search-index/（与其它构建产物同区，
不入库；站点同步时再拷到站点根的 search-index/ 目录）。

用法：
    python scripts/gen_search_index.py                          # v1.9 zh-CN → dist/search-index/v1.9-zh-CN.json
    python scripts/gen_search_index.py --version v1.8 --lang ja
    python scripts/gen_search_index.py --check --out dist/search-index/v1.9-zh-CN.json
    python scripts/gen_search_index.py --check --out search-index/v1.9-zh-CN.json

--check：重新生成并与磁盘上的文件逐字节比对，不一致就打印差异摘要并以退出码 1 结束，
供 CI 做幂等门禁（源稿改了却忘记重新生成索引，应当报错而不是默默上线旧索引）。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bookkit import content as C            # noqa: E402  （P1-1：数据访问统一走门面）
from bookkit import search_index as SI      # noqa: E402


def load_chapters(lang, version):
    """按 book.json 顺序取 [(id, nav, markdown), ...]（正文走 bookkit.content 门面）。"""
    out = []
    for meta in C.chapters(lang, version=version):
        data = C.load_chapter(meta['id'], lang, version)
        if data.get('error'):
            continue
        out.append({'id': data['id'], 'title': data.get('title') or meta['title'],
                    'markdown': data.get('markdown') or ''})
    return out


def build(lang='zh-CN', version='v1.9'):
    """构建索引并返回 (index, 章数)。"""
    chapters = load_chapters(lang, version)
    index = SI.build_index(chapters, version=version, lang=lang)
    return index, len(chapters)


def _rel(path):
    """尽量给出仓库内相对路径（Python 3.8 没有 Path.is_relative_to）。"""
    try:
        return path.relative_to(ROOT)
    except ValueError:
        return path


def _diff(old_text, new_text, old_index, new_index):
    """差异摘要：供 --check 失败时定位。"""
    lines = []
    for key in ('chapter_count', 'section_count', 'term_count', 'snippet_chars',
                'indexed_chars'):
        o = (old_index.get('meta') or {}).get(key)
        n = (new_index.get('meta') or {}).get(key)
        if o != n:
            lines.append('  meta.%s: %s → %s' % (key, o, n))
    old_terms = set((old_index.get('postings') or {}).keys())
    new_terms = set((new_index.get('postings') or {}).keys())
    if old_terms != new_terms:
        added = sorted(new_terms - old_terms)
        removed = sorted(old_terms - new_terms)
        lines.append('  词条：新增 %d 个（示例 %s）、移除 %d 个（示例 %s）'
                     % (len(added), '、'.join(added[:5]) or '—',
                        len(removed), '、'.join(removed[:5]) or '—'))
    for cid in sorted(set(old_index.get('chapters', {})) |
                      set(new_index.get('chapters', {}))):
        o = len((old_index.get('chapters', {}).get(cid) or {}).get('sections', []))
        n = len((new_index.get('chapters', {}).get(cid) or {}).get('sections', []))
        if o != n:
            lines.append('  小节数变化：%s %d → %d' % (cid, o, n))
            break
    limit = min(len(old_text), len(new_text))
    pos = next((i for i in range(limit) if old_text[i] != new_text[i]), limit)
    lines.append('  首个差异位置：第 %d 字节（磁盘 %d 字节 / 现算 %d 字节）'
                 % (pos, len(old_text.encode('utf-8')), len(new_text.encode('utf-8'))))
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', default='zh-CN')
    ap.add_argument('--version', default='v1.9',
                    help='索引对齐的书籍版本：v1.9（120 章，中文）/ v1.8（84 章，19 语言）')
    ap.add_argument('--out', type=Path, default=None,
                    help='索引输出路径（默认 dist/search-index/<version>-<lang>.json）')
    ap.add_argument('--check', action='store_true',
                    help='只比对不写盘：与磁盘文件不一致时打印差异并以退出码 1 结束')
    args = ap.parse_args()
    out = args.out or (ROOT / 'dist' / 'search-index' /
                       ('%s-%s.json' % (args.version, args.lang)))

    index, nch = build(args.lang, args.version)
    text = SI.dumps(index)
    size = len(text.encode('utf-8'))
    print('索引：%s / %s' % (args.version, args.lang))
    print('  章数 %d，小节 %d，词条 %d，被索引正文 %d 字'
          % (nch, index['meta']['section_count'], index['meta']['term_count'],
             index['meta']['indexed_chars']))
    print('  序列化 %d 字节（%.2fMB，预算 2MB）' % (size, size / 1048576))

    if args.check:
        if not out.is_file():
            print('!! 索引文件不存在：%s（先跑一次不带 --check 的生成）' % _rel(out))
            sys.exit(1)
        old_text = out.read_text(encoding='utf-8')
        if old_text == text:
            print('  幂等检查通过：磁盘文件与现算结果逐字节一致')
            return
        try:
            old_index = json.loads(old_text)
        except ValueError:
            old_index = {}
        print('!! 幂等检查失败：磁盘索引与现算结果不一致')
        print(_diff(old_text, text, old_index, index))
        sys.exit(1)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8', newline='\n')
    print('  已写入 %s' % _rel(out))


if __name__ == '__main__':
    main()
