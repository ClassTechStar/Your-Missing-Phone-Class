# -*- coding: utf-8 -*-
"""search_index：跨章全文搜索索引（方案 §12.1）。

**索引是派生层，不是事实源。** 源稿 source/** 才是唯一真值；本模块只把源稿
切段、分词、倒排成一份 JSON，删掉它不会丢任何内容，重跑
scripts/gen_search_index.py 就能得到同样的结果（文件名带版本号，便于回滚）。

分词口径（方案 §12.1「中文二元 + 术语表优先」）：
- 中文按二元组（bigram）倒排；单字也保留（便于单字检索）
- 英文/数字按词（小写化），长度 < 2 的纯 ASCII 词（"a"、"1"）丢弃
- 停用词：中文虚词（的/了/在/和/与/或/就/都/而/及/其…）参与二元组时整条丢弃，
  避免索引膨胀；英文停用词（the/and/for…）整词丢弃
- 术语表优先：manifest/glossary/ 里的词条（如「双因素认证」「SoC（系统级芯片）」）
  除二元组外，额外按「整词」建一条倒排

体积上限 < 2MB（方案 §12.6 硬指标）：正文按小节存**截断后的可搜索片段**，
不存全文（全书正文 557 万字，UTF-8 约 11MB）。默认参数是在真实源稿上实测选的：
索引 1.84MB（预算 2MB，余量 75KB）、9317 个词条、2565 个小节、
被索引正文 11.8 万字（约全书 2.1%）、构建约 8 秒。

已知边界（重要，勿当缺陷看）：
1. 索引只覆盖每个小节的**开头若干字**（默认 45 字）与全部小节标题，
   不是全文；某个词出现在小节正文中段可能搜不到。
2. 小节按 `####` 标题切分（`#####` 子标题并入所属小节的正文）。
   切到 `#####` 会得到 9043 个小节，光元数据就超 2MB 预算。
3. 分章页 HTML 目前不给 h4/h5 生成 id，锚点片段在现有产物里不会自动滚动，
   链接仍会打开正确的章节（小节标题同时显示在结果里）。
"""
import hashlib
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------- 默认参数
DEFAULT_SNIPPET_CHARS = 45
DEFAULT_MIN_DF = 2            # 词条至少出现在 2 个小节里才进倒排（去一次性噪声）
DEFAULT_MAX_DF = 1000         # 出现在 1000 个小节以上的词条视为近虚词，不进倒排
DEFAULT_UNIGRAM_MAX_DF = 40   # 单字只在较少小节出现时才单列（否则倒排膨胀）
DEFAULT_MAX_POSTINGS = 50       # 单个词条最多保留多少条倒排（超高频词截断，不整条丢弃）
SECTION_HEADING_LEVELS = (4,)  # 只按 #### 切小节；见模块 docstring「已知边界」

# ---------------------------------------------------------------- 分词口径
# 中文虚词（参与二元组时整条丢弃）。
# 注意：**不含** 上/下/中/个 —— 「下载」「中国」「个人」「他们」是正经词，
# 把它们连坐掉会让这些词搜不到（实测「下载」命中 16 处 vs 0 处）。
STOP_CHARS = frozenset(
    '的了是在和与或就都而及其这那们不也都很更最被把从为你我他她它'
    '要没会能可让使过为以于对')

# 英文停用词（整词丢弃）
STOP_WORDS = frozenset(
    'the and for you that this with from are was were have has had not but all '
    'can will would could should its his her our their they them he she we us '
    'do does did been being there here when where what which who whom how'.split())

RE_CJK_RUN = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]+')
RE_ASCII_WORD = re.compile(r'[a-z0-9][a-z0-9\-\.\+]*')
RE_FRONT = re.compile(r'^---\s*\n[\s\S]*?\n---\s*\n')
RE_HTML_TAG = re.compile(r'<[^>]+>')
RE_MD_MARK = re.compile(r'[*_`~>#\[\]|]+')
RE_WS = re.compile(r'\s+')
RE_FENCE_LINE = re.compile(r'^\s*(?:::+|```+).*$', re.M)      # pandoc/markdown 围栏行
RE_ATTR_BLOCK = re.compile(r'\{[^{}\n]*(?:class|id|style)=[^{}\n]*\}')  # {class="…"} 属性块
RE_LINK = re.compile(r'!?\[([^\]\n]*)\]\([^)\n]*\)')       # [文字](链接) → 文字
RE_MD_HEADING = re.compile(r'^#{1,6}\s+', re.M)                # 残留的 markdown 标题记号

CJK_RE = re.compile(r'^[\u3400-\u9fff\uf900-\ufaff]$')

# 命中权重：整词 > 二元组 > 单字
WEIGHT_WHOLE = 3.0
WEIGHT_BIGRAM = 1.0
WEIGHT_UNIGRAM = 0.4
WEIGHT_PHRASE = 2.5          # 查询整串出现在片段里的加成
WEIGHT_FALLBACK = 0.25       # 单字回退（含该字的二元组）权重


def fold(text):
    """归一化：NFKC + 小写（与 bookkit.content._fold 同一口径）。"""
    return unicodedata.normalize('NFKC', text or '').lower()


def is_cjk_char(ch):
    """是不是单个汉字（用于单字查询的判定）。"""
    return bool(CJK_RE.match(ch))


def tokenize(text, terms=None):
    """把一段文本切成检索词：英文词 + 中文单字 + 中文二元组（+ 术语整词）。

    terms：术语表（整词），命中时额外产出一条整词（键为整词本身）。
    返回 [(term, kind)]，kind ∈ {'word', 'whole', 'bigram', 'unigram'}。
    """
    t = fold(text)
    out = []
    for w in RE_ASCII_WORD.findall(t):
        if len(w) < 2 or w in STOP_WORDS:
            continue
        out.append((w, 'word'))
    for run in RE_CJK_RUN.findall(t):
        for i, ch in enumerate(run):
            if ch not in STOP_CHARS:
                # 单字也保留（便于单字检索）；虚词单字没有检索价值，丢掉
                out.append((ch, 'unigram'))
            if i + 1 < len(run):
                bg = run[i:i + 2]
                if ch in STOP_CHARS or bg[1] in STOP_CHARS:
                    continue
                out.append((bg, 'bigram'))
    if terms:
        for term in terms:
            if term and term in t:
                out.append((term, 'whole'))
    return out


def clean_text(text):
    """正文清洗：去围栏/属性块/HTML 标签/Markdown 记号，压空白。

    源稿里混着 pandoc 的 `{class="…"}` 属性块、`::: div .quick-read` 围栏、
    `[文字](链接)` 与 HTML 表格；不清掉的话这些记号会漏进检索片段。
    """
    t = RE_FENCE_LINE.sub(' ', text or '')
    t = RE_ATTR_BLOCK.sub(' ', t)
    t = RE_LINK.sub(r'\1', t)
    t = RE_HTML_TAG.sub(' ', t)
    t = RE_MD_HEADING.sub('', t)
    t = RE_MD_MARK.sub('', t)
    return RE_WS.sub(' ', t).strip()


@lru_cache(maxsize=8)
def glossary_terms(lang='zh-CN', root=None):
    """取术语表词条（manifest/glossary/<lang>.json）。

    术语表 schema：{"lang": <code>, "terms": {"<中文术语>": "<该语言译法>"}}
    zh-CN 没有独立文件（它是术语表的原文语言），此时取各语言文件的**键**，
    即中文正典术语；其余语言取该语言文件里的**值**（该语言的译法）。
    """
    base = Path(root) if root else ROOT
    gdir = base / 'manifest' / 'glossary'
    out = set()
    if not gdir.is_dir():
        return frozenset()
    for path in sorted(gdir.glob('*.json')):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        terms = data.get('terms') or {}
        if path.stem == lang:
            out.update(str(v).strip().lower() for v in terms.values() if v)
        elif lang == 'zh-CN':
            out.update(str(k).strip().lower() for k in terms.keys() if k)
    return frozenset(t for t in out if t)


def split_sections(markdown, chapter_title='', levels=SECTION_HEADING_LEVELS):
    """章正文 → 小节列表 [(小节标题, 小节原文)]。

    按 levels 指定的标题层级切分（默认只切 `####`）；第一个 `####` 之前的
    章导读单独算一节，标题用章标题。
    """
    body = RE_FRONT.sub('', markdown or '')
    pat = re.compile(r'^(?:%s)\s+(.+?)\s*$' %
                     '|'.join('#{%d}' % lv for lv in levels))
    out = [[chapter_title, []]]
    for line in body.splitlines():
        m = pat.match(line)
        if m:
            out.append([m.group(1), []])
        else:
            out[-1][1].append(line)
    return [(title, '\n'.join(lines)) for title, lines in out]


def _anchor(cid, title, used):
    """小节锚点：章 id + 标题 slug，稳定可拼回 `<cid>.html#<anchor>`。

    中文标题没有 ASCII slug，退化成「章 id + 标题 sha1 前 6 位」；
    同章内标题重复时追加 -2/-3 保证唯一。
    """
    base = re.sub(r'[^a-z0-9]+', '-', fold(title)).strip('-')[:24]
    digest = hashlib.sha1(fold(title).encode('utf-8')).hexdigest()[:6]
    anchor = '%s-%s-%s' % (cid, base, digest) if base else '%s-%s' % (cid, digest)
    if anchor in used:
        n = 2
        while '%s-%d' % (anchor, n) in used:
            n += 1
        anchor = '%s-%d' % (anchor, n)
    used.add(anchor)
    return anchor


def build_index(chapters, *, version, lang, terms=None,
                snippet_chars=DEFAULT_SNIPPET_CHARS,
                min_df=DEFAULT_MIN_DF, max_df=DEFAULT_MAX_DF,
                unigram_max_df=DEFAULT_UNIGRAM_MAX_DF,
                max_postings=DEFAULT_MAX_POSTINGS,
                section_levels=SECTION_HEADING_LEVELS):
    """构建倒排索引。

    chapters：章节列表，每项含 'id'、'title' 与正文（键 'markdown'/'text'/'body'）。
    返回 JSON-able dict：
      {"version":…, "lang":…, "terms":[…],
       "chapters": {cid: {"title":…, "sections":[…]}},
       "postings": {term: {cid: [section_index,…]}}, "meta": {…}}
    """
    if terms is None:
        terms = glossary_terms(lang)
    terms = sorted(t for t in terms if t)

    # 1) 切小节 + 截断片段 + 逐节分词
    sections_all = []   # [(cid, 章内小节序号, 小节标题, 锚点, 片段, 词集合)]
    df = {}
    for ch in chapters:
        cid = ch.get('id')
        if not cid:
            continue
        title = ch.get('title') or ''
        body = ch.get('markdown') or ch.get('text') or ch.get('body') or ''
        used = set()
        for si, (sec_title, sec_body) in enumerate(
                split_sections(body, title, section_levels)):
            full = clean_text(sec_body)
            snippet = full
            if len(snippet) > snippet_chars:
                snippet = snippet[:snippet_chars].rstrip() + '…'
            anchor = _anchor(cid, sec_title, used)
            toks = set(term for term, _kind in tokenize(sec_title + ' ' + snippet))
            for term in toks:
                df[term] = df.get(term, 0) + 1
            sections_all.append((cid, si, sec_title, anchor, snippet, full, toks))

    # 2) 词表准入：太稀（噪声）与太密（近虚词）的词都不进倒排
    allowed = set()
    for term, d in df.items():
        if len(term) == 1:
            if d <= unigram_max_df:
                allowed.add(term)
        elif RE_ASCII_WORD.fullmatch(term):
            allowed.add(term)          # 英文词数量少，全部保留
        elif min_df <= d <= max_df:
            allowed.add(term)

    # 3) 倒排（先收 set，最后排序成列表，保证 --check 幂等）
    postings = {}
    for cid, si, sec_title, anchor, snippet, full, toks in sections_all:
        for term in toks:
            if term not in allowed:
                continue
            postings.setdefault(term, {}).setdefault(cid, set()).add(si)
    # 4) 术语整词：二元组之外再单列一条（即便它只在一处出现也收）。
    #    术语按**整节正文**判定，不受片段截断限制——术语表是人工锁定的重点词，
    #    哪怕落在小节中段也要能被搜到。
    for term in terms:
        needle = fold(term)
        if not needle:
            continue
        for cid, si, sec_title, anchor, snippet, full, _toks in sections_all:
            if needle in fold(sec_title + ' ' + full):
                postings.setdefault(term, {}).setdefault(cid, set()).add(si)

    chapters_out = {}
    for cid, si, sec_title, anchor, snippet, full, _toks in sections_all:
        chapters_out.setdefault(cid, {'title': '', 'sections': []})
        chapters_out[cid]['sections'].append(
            {'anchor': anchor, 'title': sec_title, 'text': snippet})
    for ch in chapters:
        cid = ch.get('id')
        if cid and cid in chapters_out:
            chapters_out[cid]['title'] = ch.get('title') or ''

    # 超高频词（手机/系统/设置…）不整条丢掉，而是把倒排链截到前 N 条：
    # 丢掉会让最常搜的词一个都搜不到，截断只损失长尾，体积也可控。
    trimmed_all = {}
    for term, per in sorted(postings.items()):
        flat = []
        for cid in sorted(per):
            for si in sorted(per[cid]):
                flat.append((cid, si))
        if max_postings and len(flat) > max_postings:
            # 均匀取样而不是只取前 N 条：高频词（手机/系统/设置）也能覆盖到全书各章
            step = len(flat) / float(max_postings)
            flat = [flat[int(i * step)] for i in range(max_postings)]
        trimmed = {}
        for cid, si in flat:
            trimmed.setdefault(cid, []).append(si)
        trimmed_all[term] = trimmed
    postings = trimmed_all
    meta = {
        'chapter_count': len(chapters_out),
        'section_count': len(sections_all),
        'term_count': len(postings),
        'snippet_chars': snippet_chars,
        'indexed_chars': sum(len(s[4]) for s in sections_all),
        # 章顺序（book.json 顺序）：排序与前端保持一致用
        'chapter_order': [ch.get('id') for ch in chapters if ch.get('id')],
    }
    return {'version': version, 'lang': lang, 'terms': terms,
            'chapters': chapters_out, 'postings': postings, 'meta': meta}


def section_url(index, cid, anchor):
    """小节 URL：`<version>/<lang>/<cid>.html#<anchor>`。"""
    return '%s/%s/%s.html#%s' % (index.get('version', ''), index.get('lang', ''),
                                  cid, anchor)


def search(index, query, *, limit=20):
    """在索引里检索（纯函数：只读传入的 index，不读盘、不联网）。

    返回 [{cid, chapter_title, section_title, anchor, url, snippet, score}]，
    按分数降序；一个词都没命中时返回空列表。
    """
    if not isinstance(limit, int) or limit <= 0:
        limit = 20
    q = fold(query).strip()
    if not q:
        return []
    terms = index.get('terms') or []
    tokens = tokenize(q, terms)
    if not tokens:
        return []

    # 多字查询以「二元组/整词」命中为准，单字命中只作兜底：
    # 否则查「电池」会被正文里的「电」「池」两个字带出一堆噪声。
    strong, weak = {}, {}
    for term, kind in tokens:
        weight = {'whole': WEIGHT_WHOLE, 'word': WEIGHT_WHOLE,
                  'bigram': WEIGHT_BIGRAM, 'unigram': WEIGHT_UNIGRAM}[kind]
        posting = index.get('postings', {}).get(term)
        if not posting:
            continue
        target = weak if kind == 'unigram' else strong
        for cid, idxs in posting.items():
            for si in idxs:
                key = (cid, si)
                target[key] = target.get(key, 0.0) + weight
    scores = strong if strong else weak
    if not strong and weak:
        # 只有单字命中时更严一档：查询里的实义词至少要有两个出现在同一小节，
        # 否则查「不存在的词」会被正文里孤零零一个「存」带出噪声结果。
        q_chars = set(ch for ch in q if is_cjk_char(ch) and ch not in STOP_CHARS)
        need = 1 if len(q_chars) <= 1 else 2
        filtered = {}
        for (cid, si), sc in weak.items():
            sec = index['chapters'][cid]['sections'][si]
            hay = fold(sec['title']) + ' ' + fold(sec['text'])
            if sum(1 for ch in q_chars if ch in hay) >= need:
                filtered[(cid, si)] = sc
        scores = filtered

    # 单字查询回退：单字倒排里没有（该字太常见）时，用含该字的二元组兜底
    if not scores and len(q) == 1 and is_cjk_char(q):
        for term, posting in index.get('postings', {}).items():
            if len(term) == 2 and q in term:
                for cid, idxs in posting.items():
                    for si in idxs:
                        key = (cid, si)
                        scores[key] = scores.get(key, 0.0) + WEIGHT_FALLBACK
            if len(scores) > 500:
                break

    if not scores:
        return []

    # 短语加成：查询整串出现在片段里
    if len(q) > 1:
        for (cid, si) in list(scores.keys()):
            sec = index['chapters'][cid]['sections'][si]
            hay = fold(sec['title']) + ' ' + fold(sec['text'])
            if q in hay:
                scores[(cid, si)] += WEIGHT_PHRASE

    order = {}
    for i, cid in enumerate((index.get('meta') or {}).get('chapter_order')
                           or list(index.get('chapters', {}))):
        order[cid] = i
    hits = []
    for (cid, si), score in scores.items():
        sec = index['chapters'][cid]['sections'][si]
        hits.append({
            'cid': cid,
            'chapter_title': index['chapters'][cid]['title'],
            'section_title': sec['title'],
            'anchor': sec['anchor'],
            'url': section_url(index, cid, sec['anchor']),
            'snippet': sec['text'],
            'score': round(score, 3),
        })
    hits.sort(key=lambda h: (-h['score'], order.get(h['cid'], 0),
                              h['cid'], h['anchor']))
    return hits[:limit]


def dumps(index):
    """索引的紧凑 JSON 序列化（--check 幂等比对与体积校验用同一份口径）。"""
    return json.dumps(index, ensure_ascii=False, separators=(',', ':'),
                      sort_keys=True)


def index_size_bytes(index):
    """索引序列化后的字节数（紧凑 JSON，UTF-8）——供体积预算校验。"""
    return len(dumps(index).encode('utf-8'))
