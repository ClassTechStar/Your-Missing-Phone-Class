"""i18n：翻译覆盖率与版本同步状态（堵 ERR-01/07/12 这类"某语言少几章"的漏洞）。"""

import hashlib
import json
import re
from pathlib import Path

from . import textutil as T
from .model import ERROR, WARN, Issue

# ---- 译文标点空格缺陷（方案 W2）----
# 机翻流水线曾把 ASCII 逗号/冒号后的空格吞掉（en: "markers,these"），
# 18 个语种累计数百处。这里用"屏蔽保护 + 安全子集"扫描：
# 代码块/行内代码/HTML/URL/模板表达式/链接目标/前置元数据一律不判，
# 只认散文里"字母,字母"与"字母:字母"；数字千分位/时间、商品名
# （Termux:API 这类大写开头）、chown user:group、堆栈里的
# "at ... file:line" 记法都排除，避免改坏代码与专名。
RE_FENCE = re.compile(r'^\s*(?:```|~~~)')
RE_YAML_FRONT = re.compile(r'^---\s*$')
RE_YAML_KEY = re.compile(r'^\s*[\w-]+:\s')
RE_HTML = re.compile(r'<[^>]*>')
RE_INLINE = re.compile(r'`[^`\n]*`')
RE_URL = re.compile(r'(?:https?|ftp)://[^\s)>\]}"]+')
RE_TMPL = re.compile(r'\{[^{}]*\}')
RE_LINK = re.compile(r'\]\([^)]*\)')
RE_SPACING = re.compile(r'(?<=[\w\)\]\u201d\u2019])[,:](?=[^\W\d_])', re.UNICODE)
RE_STACK = re.compile(r'\bat\s+(?:\.\.\.|…)\s+\S*$')

# 只有这几处是"词内被塞了逗号"，加空格反而更错；修复脚本会直接还原成词。
WORD_FIXES = {
    'se,padan': 'sepadan',      # ms：sepadan 被劈开
    'se,dang': 'sedang',        # id：sedang 被劈开
    'เบสแ,บนด์': 'เบสแบนด์',      # th：เบสแบนด์（band）被劈开
}
SKIP_TOKENS = {'user:group'}


def _mask(line: str) -> str:
    """把受保护片段替换成等长空格，保持列号不变。"""
    for rx in (RE_INLINE, RE_URL, RE_HTML, RE_TMPL, RE_LINK):
        line = rx.sub(lambda m: ' ' * len(m.group(0)), line)
    return line


def _token(line: str, start: int, end: int) -> str:
    s, e = start, end
    while s > 0 and (line[s - 1].isalnum() or line[s - 1] in '_-'):
        s -= 1
    while e < len(line) and (line[e].isalnum() or line[e] in '_-'):
        e += 1
    return line[s:e]


def spacing_defects(root: Path, langs=None) -> list:
    """扫描 source/translations 的散文标点缺陷，返回逐处明细。"""
    base = Path(root) / 'source' / 'translations'
    if not base.is_dir():
        return []
    out = []
    targets = [base / l for l in langs] if langs else sorted(
        p for p in base.iterdir() if p.is_dir())
    for lang_dir in targets:
        if not lang_dir.is_dir():
            continue
        for md in sorted(lang_dir.rglob('*.md')):
            in_fence = in_front = False
            for lineno, raw in enumerate(md.read_text(encoding='utf-8').splitlines(), 1):
                if RE_FENCE.match(raw):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                if not in_front and RE_YAML_FRONT.match(raw):
                    in_front = True
                    continue
                if in_front:
                    if RE_YAML_FRONT.match(raw):
                        in_front = False
                    continue
                if raw.startswith(('    ', '\t')) or raw.lstrip().startswith(':::'):
                    continue
                if RE_YAML_KEY.match(raw):
                    continue
                masked = _mask(raw)
                for m in RE_SPACING.finditer(masked):
                    before, after = masked[m.start() - 1], masked[m.end()]
                    if before.isdigit() and after.isdigit():
                        continue
                    if m.group() == ':' and after.isupper():
                        continue
                    token = _token(masked, m.start(), m.end())
                    if token in SKIP_TOKENS:
                        continue
                    if RE_STACK.search(masked[max(0, m.start() - 32):m.start()]):
                        continue
                    out.append({
                        'lang': lang_dir.name,
                        'file': str(md.relative_to(Path(root))),
                        'line': lineno,
                        'col': m.start() + 1,
                        'punct': m.group(),
                        'token': token,
                        'context': masked[max(0, m.start() - 28):m.end() + 28].strip(),
                    })
    return out


def spacing_issues(root: Path, limit: int = 200) -> list:
    """把标点缺陷转成 Issue（ERROR），用于 CI 门禁。"""
    defects = spacing_defects(root)
    issues = [Issue('i18n-spacing', ERROR,
                    f'{d["lang"]} 译文 ASCII 标点后缺空格：{d["token"]}',
                    file=d['file'], line=d['line'], detail=d['context'])
              for d in defects[:limit]]
    if len(defects) > limit:
        issues.append(Issue('i18n-spacing', ERROR,
                            f'另有 {len(defects) - limit} 处未逐条列出',
                            detail='运行 scripts/fix_i18n_spacing.py 查看全部'))
    return issues


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8', errors='replace') if path.is_file() else ''


def coverage(mf, version: str) -> dict:
    """返回 {lang: {sections, missing, toc_missing, toc_extra, status}}。"""
    base_code = mf.baseline_lang(version)
    base_path = mf.version_dir(version) / f'{base_code}.html'
    base_raw = _read(base_path)
    base_ids = T.section_ids(base_raw)
    base_toc = T.toc_anchors(base_raw)
    base_toc_set = set(base_toc)
    expect = mf.expect_sections(version) or len(base_ids)

    out = {}
    for code, path in mf.html_files(version):
        raw = _read(path)
        ids = T.section_ids(raw)
        toc = T.toc_anchors(raw)
        id_set, toc_set = set(ids), set(toc)
        missing = [i for i in base_ids if i not in id_set]
        toc_missing = [a for a in base_toc if a not in toc_set]
        toc_extra = [a for a in toc if a not in base_toc_set]
        if code == base_code:
            status = 'baseline'
        elif not missing and not toc_missing:
            status = 'full'
        else:
            status = 'partial'
        out[code] = {
            'sections': len(ids),
            'expected': expect,
            'missing': missing,
            'toc_missing': toc_missing,
            'toc_extra': toc_extra,
            'status': status,
        }
    return out


def sync_status(mf) -> dict:
    """全部版本的覆盖率快照。"""
    result = {}
    for version in mf.versions:
        if mf.html_files(version):
            result[version] = coverage(mf, version)
    return result


def issues(mf, versions=None) -> list:
    """缺章即报 Issue；等级取自 manifest 的 coverage 配置。"""
    issues = []
    versions = versions or [v for v in mf.versions if mf.html_files(v)]
    for version in versions:
        level = mf.check_level(version, 'coverage')
        if level in ('off', None):
            continue
        for code, cov in coverage(mf, version).items():
            if cov['missing']:
                issues.append(Issue(
                    'coverage', level,
                    f'{version}/{code}.html 缺 {len(cov["missing"])} 个章节',
                    file=f'{version}/{code}.html',
                    detail=f'{cov["missing"][:6]}'))
            elif cov['toc_missing']:
                issues.append(Issue(
                    'coverage', WARN,
                    f'{version}/{code}.html 目录缺 {len(cov["toc_missing"])} 个条目',
                    file=f'{version}/{code}.html',
                    detail=f'{cov["toc_missing"][:6]}'))
    return issues


def report(mf, path: Path = None) -> str:
    """生成 Markdown 覆盖率报告，返回文本（可选写盘）。"""
    lines = ['# 翻译覆盖率报告', '',
             f'数据来源：`manifest/languages.json`（最新版本 `{mf.latest_version()}`）；'
             '由 `python -m bookkit i18n` 生成。', '']
    for version in [v for v in mf.versions if mf.html_files(v)]:
        rows = coverage(mf, version)
        total = sum(1 for c in rows.values() if c['status'] in ('full', 'baseline'))
        lines += [f'## {version}', '',
                  f'- 语言数：{len(rows)}；完整对齐（含基准）：{total}；'
                  f'基准：`{mf.baseline_lang(version)}`；期望区块数：{next(iter(rows.values()))["expected"] if rows else 0}',
                  '', '| 语言 | 区块数 | 状态 | 缺章 | 目录缺项 |', '| --- | --- | --- | --- | --- |']
        for code, cov in rows.items():
            missing = '、'.join(cov['missing'][:3]) + ('…' if len(cov['missing']) > 3 else '')
            toc_missing = '、'.join(cov['toc_missing'][:3]) + ('…' if len(cov['toc_missing']) > 3 else '')
            lines.append(f'| `{code}` | {cov["sections"]}/{cov["expected"]} | {cov["status"]} | '
                         f'{missing or "—"} | {toc_missing or "—"} |')
        lines.append('')
    text = '\n'.join(lines) + '\n'
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text, encoding='utf-8', newline='\n')
    return text


# ---- 翻译状态表（方案 §13.2 / §13.5）----

# 状态取值固定这五个；判定口径写在 _state() 里，可逐条复核。
STATE_TODO = '待译'        # 一章都没落地
STATE_DOING = '翻译中'     # 落地了一部分，还缺章
STATE_MT = '机翻'          # 全部落地，但来源是机器翻译（不写成「已审校」）
STATE_SPOT = '已抽查'      # 枚举保留值，当前 manifest 未触发（见 _state 注释）
STATE_PROOF = '人工审校'   # manifest 的 quality.label 明写人工审校

# 抽检比例只从 manifest 原文取，不推算：例如「每篇 1 章」「未做逐章人工校对」
RE_SPOT_EVERY = re.compile(r'每(?P<unit>[篇章])[^0-9]{0,8}(?P<n>\d+)\s*章')


def _source_dir(mf, version: str) -> Path:
    """某版本基线语言的源稿目录：优先 source/<version>/，否则 source/。

    v1.8 的中文源稿在 source/，v1.9 在 source/v1.9/——由目录实际内容决定，
    不写死版本映射；将来加版本只要把源稿放对目录就能用。
    """
    root = Path(mf.root)
    cand = root / 'source' / version
    if (cand / 'book.json').is_file():
        return cand
    return root / 'source'


def _load_book(path: Path) -> dict:
    """读一个 book.json；不存在或读不动就当空目录（状态表要出得来，别在这炸）。"""
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _chapter_ids(book: dict) -> list:
    """book.json 里的章 id 列表（保持 book.json 顺序）。"""
    return [c.get('id') for c in (book.get('chapters') or []) if c.get('id')]


def _chapter_files(book: dict) -> dict:
    """{章 id: 相对文件路径}。"""
    return {c.get('id'): c.get('file')
            for c in (book.get('chapters') or []) if c.get('id')}


def _lang_source(mf, version: str, code: str, baseline: str,
                 base_dir: Path, base_book: dict):
    """该语言该版本的源稿目录与 book.json。

    基线语言用自己的源稿目录；译文在 source/translations/<code>/，
    且 book.json 的 version 必须与目标版本一致——v1.8 的译文不算 v1.9 的进度。
    """
    if code == baseline:
        return base_dir, base_book
    d = Path(mf.root) / 'source' / 'translations' / code
    book = _load_book(d / 'book.json')
    declared = book.get('version')
    if declared:
        if declared != version:
            return None, {}
    elif version != (mf.default_version or version):
        # 没声明版本的译文只认默认版本，免得把 v1.8 译文算成 v1.9 的进度
        return None, {}
    return d, book


def _present_ids(base_ids: list, base_files: dict, lang_dir, lang_book: dict) -> list:
    """该语言实际存在的章 id（以基线章清单为准，逐个看文件在不在）。

    多出来的孤儿 .md 不算「已译」，少掉的按缺章记。
    """
    if lang_dir is None:
        return []
    files = _chapter_files(lang_book) or base_files
    present = []
    for cid in base_ids:
        rel = files.get(cid) or base_files.get(cid)
        if rel and (lang_dir / rel).is_file():
            present.append(cid)
    return present


def _state(label: str, present: int, total: int) -> str:
    """状态判定口径（方案 §13.2 / §13.5），顺序固定、可复核：

    1. manifest 的 quality.label 明写「人工审校」→ 人工审校；
    2. label 明写「抽查」→ 已抽查（机翻 + 人工抽查；翻译主体仍是机翻，
       所以另列「抽检比例」栏，不写成已审校）；
    3. 一章都没落地（present == 0）→ 待译；
    4. 落地了一部分（0 < present < total）→ 翻译中；
    5. 全部落地（present >= total）→ 机翻。

    状态直接由 manifest 自己的 label 推出，不另设一套判断标准——
    对外承诺的措辞只有一个事实源，改 label 就改状态。
    """
    text = label or ''
    if '人工审校' in text:
        return STATE_PROOF
    if '抽查' in text:
        return STATE_SPOT
    if present <= 0:
        return STATE_TODO
    if total and present >= total:
        return STATE_MT
    return STATE_DOING


def translation_status(mf, version: str = 'v1.8') -> dict:
    """翻译状态表（方案 §13.2）：逐语 × 逐章的翻译状态。

    返回：
      {"version": 版本,
       "baseline": 基线语言,
       "chapter_ids": [基线章 id，按 book.json 顺序],
       "quality": {语言: manifest 里的 quality 段},
       "languages": {语言: {"name":…, "chapters_total": N, "chapters_present": M,
                            "missing": [章 id…], "state": …}}}
    """
    base_dir = _source_dir(mf, version)
    base_book = _load_book(base_dir / 'book.json')
    base_ids = _chapter_ids(base_book)
    base_files = _chapter_files(base_book)
    baseline = mf.baseline_lang(version)
    # 章数：基线源稿 book.json 的章数（v1.8 = 84，与 manifest 的 expect_sections 一致；
    # v1.9 = 120，manifest 暂未写 expect_sections）。源稿不在时退回 expect_sections。
    total = len(base_ids) or (mf.expect_sections(version) or 0)

    languages = {}
    quality = {}
    for code, meta in mf.languages.items():
        q = meta.get('quality') or {}
        quality[code] = q
        ldir, lbook = _lang_source(mf, version, code, baseline, base_dir, base_book)
        present = _present_ids(base_ids, base_files, ldir, lbook)
        present_set = set(present)
        languages[code] = {
            'name': meta.get('name', code),
            'chapters_total': total,
            'chapters_present': len(present),
            'missing': [cid for cid in base_ids if cid not in present_set],
            'state': _state(q.get('label') or '', len(present), total),
        }
    return {
        'version': version,
        'baseline': baseline,
        'chapter_ids': base_ids,
        'quality': quality,
        'languages': languages,
    }


def spot_ratio(quality: dict) -> str:
    """抽检比例（方案 §13.5）：只引用 manifest 里写明的口径，不推算、不美化。

    取自 quality.stars（仓库现有的质量星标）与 quality.note 的原文；
    仓库没写的地方如实写「未声明」，不换算成百分比。
    """
    q = quality or {}
    stars = (q.get('stars') or '').strip()
    label = (q.get('label') or '').strip()
    note = (q.get('note') or '').strip()
    bits = []
    if stars:
        bits.append(stars)
    m = RE_SPOT_EVERY.search(note)
    if m:
        bits.append('每%s %s 章' % (m.group('unit'), m.group('n')))
    elif '逐章审校' in note or '人工审校' in label:
        bits.append('逐章人工审校')
    elif '未做逐章人工校对' in note:
        bits.append('未做逐章人工校对')
    elif '关键章' in note:
        bits.append('关键章（未给比例）')
    else:
        bits.append('未声明')
    return ' · '.join(bits)


def _structure_fingerprint(status: dict) -> str:
    """源稿结构指纹（sha256 前 12 位）。

    只吃「章清单 + 每种语言的落地情况」，不吃章正文：
    改章文字不该让状态表失效，章清单或落地情况变了才该失效。
    """
    payload = {
        'version': status.get('version', ''),
        'baseline': status.get('baseline', ''),
        'chapters': status.get('chapter_ids') or [],
        'languages': {
            code: {'present': info.get('chapters_present', 0),
                   'missing': info.get('missing') or [],
                   'state': info.get('state', '')}
            for code, info in (status.get('languages') or {}).items()
        },
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()[:12]


def render_status_markdown(status: dict, *, generated_at: str = None) -> str:
    """把翻译状态表渲染成 Markdown（方案 §13.2）。

    三段：语言汇总 / 逐章明细（章 id × 语言 的 ✓–矩阵）/ 缺失章清单。
    generated_at 只有调用方显式给了才写进正文——默认不写日期，
    否则幂等门禁（--check）每天都会红。
    """
    version = status.get('version', '')
    languages = status.get('languages') or {}
    chapter_ids = status.get('chapter_ids') or []
    quality = status.get('quality') or {}

    lines = ['# 翻译状态表（%s）' % version, '']
    if generated_at:
        lines += ['> 生成于 %s' % generated_at, '']
    lines += [
        '> 数据基准：源稿结构指纹 `%s`（基线章清单 + 各语言落地情况；'
        '只改章正文不会让本表失效，章清单或落地情况变了就会）。' % _structure_fingerprint(status),
        '>',
        '> **口径**：自动翻译产物一律标「机翻」，不写成「已审校」；'
        '「人工审校」只在 `manifest/languages.json` 的 `quality.label` 明写人工审校时给出；'
        '人工抽检比例公开在「抽检比例」列，取自 `quality.stars` 与 `quality.note` 的原文口径，'
        '仓库没写的地方如实写「未声明」，不推算、不换算百分比。',
        '>',
        '> 本文件由 `scripts/gen_translation_status.py` 生成；'
        '`--check` 是幂等门禁。正文不写生成日期（日期每天变会让门禁每天红），'
        '需要时间戳看 CI 日志。',
        '',
    ]

    # ---- 一、语言汇总 ----
    lines += ['## 一、语言汇总', '',
              '| 语言 | 章数 | 缺失章数 | 状态 | 抽检比例 |',
              '| --- | --- | --- | --- | --- |']
    for code, info in languages.items():
        total = info.get('chapters_total', 0)
        present = info.get('chapters_present', 0)
        ratio = spot_ratio(quality.get(code, {})) if quality else '未声明'
        lines.append('| %s（`%s`） | %d/%d | %d | %s | %s |'
                     % (info.get('name', code), code, present, total,
                        len(info.get('missing') or []), info.get('state', ''), ratio))
    lines.append('')

    # ---- 二、逐章明细 ----
    lines += ['## 二、逐章明细（章 id × 语言）', '']
    codes = list(languages.keys())
    if chapter_ids and codes:
        lines.append('| 章 id | ' + ' | '.join('`%s`' % c for c in codes) + ' |')
        lines.append('| --- |' + ' --- |' * len(codes))
        missings = {c: set(languages[c].get('missing') or []) for c in codes}
        for cid in chapter_ids:
            cells = ['–' if cid in missings[c] else '✓' for c in codes]
            lines.append('| `%s` | ' % cid + ' | '.join(cells) + ' |')
    else:
        lines.append('_（没有基线章清单，给不出逐章明细）_')
    lines.append('')

    # ---- 三、缺失章清单 ----
    lines += ['## 三、缺失章清单', '']
    gaps = [(c, i) for c, i in languages.items() if i.get('missing')]
    if not gaps:
        lines.append('本版本没有缺章：各语言的章文件与基线章清单一一对应。')
    else:
        for code, info in gaps:
            missing = info['missing']
            lines.append('- **%s（`%s`）**：缺 %d 章 —— %s'
                         % (info.get('name', code), code, len(missing),
                            '、'.join('`%s`' % c for c in missing)))
    lines.append('')
    return '\n'.join(lines) + '\n'
