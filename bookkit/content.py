# -*- coding: utf-8 -*-
"""内容数据访问门面（P1-1，借鉴 CW2 分域 API 门面）。

唯一内容读取入口：MCP 服务器、quiz 生成、封面/站点同步等一律经由本模块，
避免各自实现解析逻辑。纯标准库，只读。

约定：
- 源稿根：source/（zh-CN）与 source/translations/<lang>/（其余语言）
- 语言代码：'zh-CN' 为主源稿；其余语言回退规则 = 翻译缺失时回退主源稿
- 标题来自各章 front matter 的 nav 行
- 版本：version='v1.8'（默认，19 语言）与 'v1.9'（source/v1.9，仅 zh-CN）
"""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_BOOK = json.loads((ROOT / 'source' / 'book.json').read_text(encoding='utf-8'))
_LANGS = json.loads((ROOT / 'manifest' / 'languages.json').read_text(encoding='utf-8'))['languages']
_BOOKS = {'v1.8': _BOOK}


@lru_cache(maxsize=256)
def _read_text(path_str: str, mtime_ns: int) -> str:
    """按 (路径, mtime) 缓存的文本读取；mtime 变化即重新读盘。"""
    return Path(path_str).read_text(encoding='utf-8')


def read_text(path: Path) -> str:
    """MCP 连续检索的读盘入口：同一文件第二次起走缓存，改稿后按 mtime 失效。"""
    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        return ''
    return _read_text(str(path), mtime)


def _book(version: str = 'v1.8') -> dict:
    """按版本取书籍结构（v1.8 = source/book.json；v1.9 = source/v1.9/book.json）。"""
    key = version or 'v1.8'
    if key not in ('v1.8', 'v1.9'):
        # 未知版本不再静默回退 v1.8：MCP 调用方会把错版内容当成正确答案
        raise ValueError(f'未知版本 {key!r}，可选：v1.8 / v1.9')
    if key not in _BOOKS:
        rel = 'source/v1.9/book.json' if key == 'v1.9' else 'source/book.json'
        path = ROOT / rel
        if not path.is_file():
            raise ValueError(f'版本源稿不存在：{rel}')
        _BOOKS[key] = json.loads(path.read_text(encoding='utf-8'))
    return _BOOKS[key]


def src_root(lang: str, version: str = 'v1.8') -> Path:
    """该版本/语言的源稿根目录（v1.8 翻译缺失时回退 zh-CN 主源稿）。"""
    if (version or 'v1.8') == 'v1.9':
        return ROOT / 'source' / 'v1.9'
    cand = ROOT / 'source' / 'translations' / lang
    if lang != 'zh-CN' and cand.is_dir():
        return cand
    return ROOT / 'source'


def available_langs() -> list:
    out = ['zh-CN']
    t = ROOT / 'source' / 'translations'
    if t.is_dir():
        out += sorted(d.name for d in t.iterdir() if d.is_dir())
    return out


def parts(version: str = 'v1.8') -> list:
    return [{'id': p['id'], 'title': p.get('nav', p['id'])} for p in _book(version)['parts']]


def part_label(pid: str, version: str = 'v1.8') -> str:
    for p in _book(version)['parts']:
        if p['id'] == pid:
            return p.get('nav', pid)
    return pid


def chapter_meta(ch: dict, lang: str = 'zh-CN', version: str = 'v1.8') -> dict:
    """章节元数据：id/篇/kind/标题（front matter nav）/extras/文件路径。"""
    path = src_root(lang, version) / ch['file']
    if not path.is_file() and (version or 'v1.8') != 'v1.9':
        path = ROOT / 'source' / ch['file']
    title, extras = '', None
    if path.is_file():
        m = re.match(r'^---\s*\n(.*?)\n---', read_text(path), re.S)
        if m:
            nav = re.search(r'^nav:\s*(.+)$', m.group(1), re.M)
            if nav:
                title = nav.group(1).strip()
            em = re.search(r'^extras:\s*(\{.*?\})\s*$', m.group(1), re.M | re.S)
            if em:
                try:
                    extras = json.loads(em.group(1))
                except Exception:
                    extras = None
    return {'id': ch['id'],
            'part': part_label(ch.get('part') or ch.get('after_part'), version),
            'kind': ch.get('kind', 'chapter'),
            'title': title,
            'extras': extras,
            'file': str(path.relative_to(ROOT))}


def chapters(lang: str = 'zh-CN', part: str = None, version: str = 'v1.8') -> list:
    out = []
    for ch in _book(version)['chapters']:
        meta = chapter_meta(ch, lang, version)
        # part 过滤同时接受篇 id（book.json 口径）与篇标题（nav 口径）
        if part and meta['part'] != part and not (
                ch.get('part') == part or ch.get('after_part') == part):
            continue
        out.append(meta)
    return out


def load_chapter(cid: str, lang: str = 'zh-CN', version: str = 'v1.8') -> dict:
    book = _book(version)
    ch = next((c for c in book['chapters'] if c['id'] == cid), None)
    if ch is None:
        return {'error': f'章节不存在：{cid}（用 chapters() 查询）'}
    meta = chapter_meta(ch, lang, version)
    path = ROOT / meta['file']
    if not path.is_file():
        return {'error': f'该语言暂无此章源稿：{lang}/{cid}'}
    return {'id': cid, 'lang': lang, 'part': meta['part'], 'kind': meta['kind'],
            'title': meta['title'], 'extras': meta['extras'],
            'file': meta['file'], 'markdown': read_text(path)}


def _fold(s: str) -> str:
    return unicodedata.normalize('NFKC', s).lower()


def search(query: str, lang: str = 'zh-CN', in_body: bool = False,
           version: str = 'v1.8', max_results: int = 20) -> list:
    terms = [t for t in re.split(r'\s+', _fold(query)) if t]
    if not terms:
        return []
    limit = max_results if isinstance(max_results, int) and max_results > 0 else 20
    limit = min(limit, 200)
    hits = []
    for ch in _book(version)['chapters']:
        meta = chapter_meta(ch, lang, version)
        matched = []
        if all(t in _fold(meta['title']) for t in terms):
            matched.append(meta['title'])
        if in_body:
            path = ROOT / meta['file']
            if path.is_file():
                for line in read_text(path).splitlines():
                    f = _fold(line)
                    if all(t in f for t in terms):
                        matched.append(line.strip()[:120])
        if matched:
            hits.append({'chapter': meta['id'], 'title': meta['title'],
                         'matches': matched[:5]})
            if len(hits) >= limit:
                break
    return hits


def stats(version: str = 'v1.8') -> dict:
    book = _book(version)
    t = ROOT / 'source' / 'translations'
    trans = sorted(d.name for d in t.iterdir() if d.is_dir()) if t.is_dir() else []
    return {'title': book.get('title'), 'version': book.get('version'),
            'languages': len(_LANGS) if (version or 'v1.8') != 'v1.9' else 1,
            'chapters': len(book['chapters']),
            'parts': len(book['parts']), 'translation_sources': trans}
