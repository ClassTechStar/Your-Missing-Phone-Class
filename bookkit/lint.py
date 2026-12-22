"""lint：跨版本结构与元数据一致性检查。

每个检查的等级由 manifest 中该版本的 ``checks`` 配置决定（error / warn / off）。
"""

import hashlib
import json
import re
from pathlib import Path

from . import textutil as T
from .model import ERROR, Issue, OFF, WARN

CHECK_ORDER = [
    "structure", "coverage", "toc", "orphan", "anchors",
    "title_version", "lang", "nul", "residual", "source_sync", "social", "perf",
]


def _meta(raw: str, attr: str, key: str) -> str:
    """取 <meta attr="key" content="…"> 的取值（无则空串）。"""
    m = re.search(rf'<meta {attr}="{re.escape(key)}" content="([^"]*)"', raw)
    return m.group(1) if m else ''


def _rel(root: Path, p: Path) -> str:
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return str(p)


def _norm_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def _emit(issues, version, check, level, message, file="", line=0, detail=""):
    if level == OFF:
        return
    issues.append(Issue(check=check, severity=level, message=message,
                        file=file, line=line, detail=detail))


# 每个版本的源稿位置（学习卡数据在 front matter 里，不在成品 HTML 里）：
# v1.9 有自己的源稿目录，v1.8 用 source/ 根。
_LEARN_SOURCE = {
    "v1.8": ("source/book.json", "source"),
    "v1.9": ("source/v1.9/book.json", "source/v1.9"),
}


def _lint_learn(root: Path, version: str, lvl: str) -> list:
    """校验源稿 front matter 里的 extras.learn（学习卡数据契约）。

    只在写了 learn 数据的章节上检查；今天没有任何章填这张卡，
    所以这条规则对现有 120 章是空转的（向后兼容，不动既有产物）。
    """
    from . import learn as L
    from . import markdown as M

    issues = []
    spec = _LEARN_SOURCE.get(version)
    if spec is None:
        return issues
    book_rel, src_rel = spec
    book_path = root / book_rel
    if not book_path.is_file():
        return issues
    try:
        book = json.loads(book_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return issues
    chapters = [c for c in (book.get("chapters") or []) if isinstance(c, dict)]
    ids = {c.get("id") for c in chapters if isinstance(c.get("id"), str)}

    learn_by_chapter = {}
    for ch in chapters:
        cid, rel_file = ch.get("id"), ch.get("file")
        if not cid or not rel_file:
            continue
        path = root / src_rel / rel_file
        if not path.is_file():
            continue
        meta, _body = M.split_front_matter(path.read_text(encoding="utf-8"))
        extras_raw = meta.get("extras")
        if extras_raw is None:
            continue
        rel = path.relative_to(root).as_posix()
        extras = L.parse_extras(extras_raw)
        if extras is None:
            _emit(issues, version, "learn", WARN,
                  f"{cid}（{rel}）: extras 不是合法 JSON，学习卡数据无法校验",
                  file=rel)
            continue
        for problem in L.learn_problems(extras, chapter_ids=ids,
                                        label=f"{cid}（{rel}）", chapter_id=cid):
            # 未知键只是提示，不该卡住发布；其余按本规则等级走
            sev = WARN if L.LEARN_UNKNOWN_MARK in problem else lvl
            _emit(issues, version, "learn", sev, problem, file=rel)
        learn = L.chapter_learn({"extras": extras})
        if learn is not None:
            learn_by_chapter[cid] = learn.get("prereq") or []

    for cycle in L.find_prereq_cycles(learn_by_chapter):
        _emit(issues, version, "learn", lvl,
              "先修依赖成环：" + " → ".join(cycle),
              detail="先修关系必须是有向无环图")
    return issues


def lint_version(root: Path, mf, version: str) -> list:
    """检查单个版本目录下的全部语言文件。"""
    issues = []
    files = mf.html_files(version)
    if not files:
        lvl = mf.check_level(version, "structure")
        _emit(issues, version, "structure", lvl or WARN,
              f"{version}/ 目录不存在或无可识别的语言文件")
        return issues

    baseline_code = mf.baseline_lang(version)
    baseline_path = root / version / f"{baseline_code}.html"
    base_raw = baseline_path.read_text(encoding="utf-8") if baseline_path.is_file() else ""
    base_ids = T.section_ids(base_raw)
    base_toc = T.toc_anchors(base_raw)
    expect = mf.expect_sections(version)
    if expect is None:
        expect = len(base_ids)

    for code, path in files:
        rel = _rel(root, path)
        raw = path.read_text(encoding="utf-8", errors="replace")
        meta = mf.lang_meta(code)

        # --- structure：内容区块数量 ---
        lvl = mf.check_level(version, "structure")
        if lvl != OFF:
            n = len(T.section_ids(raw))
            if n != expect:
                _emit(issues, version, "structure", lvl,
                      f"{code} 内容区块数 {n}，期望 {expect}",
                      file=rel, detail=f"相差 {n - expect:+d}")

        # --- nul：NUL 字节 ---
        lvl = mf.check_level(version, "nul")
        if lvl != OFF:
            n = T.nul_count(path.read_bytes())
            if n:
                _emit(issues, version, "nul", lvl, f"{code} 含 {n} 个 NUL 字节", file=rel)

        # --- title_version：<title> 中的版本串 ---
        lvl = mf.check_level(version, "title_version")
        if lvl != OFF:
            t = T.title(raw)
            if not t:
                _emit(issues, version, "title_version", lvl, f"{code} 缺少 <title>", file=rel)
            elif not re.search(r'(^|[^\w])' + re.escape(version) + r'([^\w]|$)', t):
                found = re.findall(r'v\d+\.\d+', t)
                _emit(issues, version, "title_version", lvl,
                      f"{code} 标题不含 {version}",
                      file=rel, detail=f"标题={t[:60]!r} 其中版本串={found}")

        # --- lang：html lang 与 RTL 方向 ---
        lvl = mf.check_level(version, "lang")
        if lvl != OFF:
            want = meta.get("html_lang", "")
            got = T.html_lang(raw)
            if want and got != want:
                _emit(issues, version, "lang", lvl, f"{code} html lang={got!r}，期望 {want!r}", file=rel)
            want_rtl = meta.get("dir") == "rtl"
            if want_rtl != T.has_rtl_marker(raw):
                _emit(issues, version, "lang", lvl,
                      f"{code} dir=\"rtl\" {'缺失' if want_rtl else '不应存在'}", file=rel)

        # --- anchors：页内锚点双向闭合 ---
        lvl = mf.check_level(version, "anchors")
        if lvl != OFF:
            ids = T.all_ids(raw)
            for a in sorted(T.href_anchors(raw) - ids):
                idx = raw.find(f'href="#{a}"')
                _emit(issues, version, "anchors", lvl,
                      f"{code} 断链 #{a}", file=rel,
                      line=T.line_of(raw, idx) if idx >= 0 else 0)

        # --- toc：侧边栏目录与基线一致 ---
        lvl = mf.check_level(version, "toc")
        if lvl != OFF and base_toc:
            toc = T.toc_anchors(raw)
            missing = [a for a in base_toc if a not in toc]
            extra = [a for a in toc if a not in base_toc]
            if missing or extra:
                _emit(issues, version, "toc", lvl,
                      f"{code} 目录锚点与 {baseline_code} 不一致",
                      file=rel,
                      detail=f"缺 {len(missing)} 项{missing[:4]}，多 {len(extra)} 项{extra[:4]}")

        # --- orphan：章节存在但无任何入口 ---
        lvl = mf.check_level(version, "orphan")
        if lvl != OFF:
            refs = T.href_anchors(raw)
            orphans = [s for s in T.section_ids(raw) if s not in refs]
            if orphans:
                _emit(issues, version, "orphan", lvl,
                      f"{code} 有 {len(orphans)} 个区块无任何链接入口",
                      file=rel, detail=f"{orphans[:6]}")

        # --- coverage：相对基线的章节缺口 ---
        lvl = mf.check_level(version, "coverage")
        if lvl != OFF and base_ids:
            own = T.section_ids(raw)
            own_set = set(own)
            missing = [s for s in base_ids if s not in own_set]
            if missing and code != baseline_code:
                if len(own) >= len(base_ids):
                    # 区块数不缺，仅 id 命名与基线不同（如 v1.6/yue 使用 ch1 风格 id）
                    _emit(issues, version, "coverage", lvl,
                          f"{code} 有 {len(missing)} 个基线 id 未出现（区块数相同，疑为 id 命名差异）",
                          file=rel, detail=f"未出现的基线 id={missing[:6]}")
                else:
                    _emit(issues, version, "coverage", lvl,
                          f"{code} 相对 {baseline_code} 缺 {len(missing)} 个章节",
                          file=rel, detail=f"{missing[:6]}")

        # --- residual：残留字形 ---
        lvl = mf.check_level(version, "residual")
        if lvl != OFF:
            script = meta.get("script", "")
            text = T.visible_text(raw)
            if script in T.NON_CJK_SCRIPTS:
                leak = T.cjk_chars(text)
                allow = mf.cjk_allowance(code)
                if len(leak) > allow:
                    sample = ''.join(dict.fromkeys(leak))[:20]
                    _emit(issues, version, "residual", lvl,
                          f"{code} 可见文本含 {len(leak)} 个汉字（上限 {allow}）",
                          file=rel, detail=f"样例={sample}")
            elif script == "Jpan":
                bad = sorted({c for c in text if c in T.SIMP_VS_JA})
                if bad:
                    _emit(issues, version, "residual", lvl,
                          f"{code} 残留疑似简体字", file=rel, detail=f"{bad[:10]}")
            elif script == "Hant":
                bad = sorted({c for c in text if c in T.SIMP_ONLY_HANT})
                if bad:
                    _emit(issues, version, "residual", lvl,
                          f"{code} 残留仅简体字形", file=rel, detail=f"{bad[:10]}")

        # --- perf：单文件体积与 DOM 规模预算（防膨胀回归护栏） ---
        lvl = mf.check_level(version, "perf")
        budget = mf.version_spec(version).get("budget") or {}
        if lvl != OFF and budget:
            size_kb = path.stat().st_size // 1024
            tags = len(re.findall(r'<[a-zA-Z][\w:-]*', raw))
            cap_kb = budget.get("max_html_kb")
            if cap_kb is not None and size_kb > cap_kb:
                _emit(issues, version, "perf", lvl,
                      f"{code} 单文件 {size_kb}KB 超出预算 {cap_kb}KB",
                      file=rel, detail=f"超 {size_kb - cap_kb:+d}KB（分章化/裁剪后才可上调预算）")
            cap_tags = budget.get("max_dom_tags")
            if cap_tags is not None and tags > cap_tags:
                _emit(issues, version, "perf", lvl,
                      f"{code} DOM 开标签数 {tags} 超出预算 {cap_tags}",
                      file=rel, detail=f"超 {tags - cap_tags:+d}")

        # --- social：分享卡片元数据（og / twitter） ---
        # 渠道分发时用户只看到这张卡片：图缺了就没有缩略图，locale 错了会被推到错的地区，
        # 标题里的版本串旧了会指向不存在的版本（历史上 v3.2 / 69 章就是这么留下来的）。
        lvl = mf.check_level(version, "social")
        if lvl != OFF:
            og_img = _meta(raw, 'property', 'og:image')
            og_locale = _meta(raw, 'property', 'og:locale')
            og_title = _meta(raw, 'property', 'og:title')
            tw_img = _meta(raw, 'name', 'twitter:image')
            want = meta.get("og_locale", "")
            if not og_img.startswith(("https://", "http://")):
                _emit(issues, version, "social", lvl,
                      f"{code} og:image 缺失或非绝对地址", file=rel, detail=f"og:image={og_img!r}")
            if want and og_locale != want:
                _emit(issues, version, "social", lvl,
                      f"{code} og:locale={og_locale!r}，期望 {want!r}", file=rel)
            if og_title and version not in og_title:
                _emit(issues, version, "social", lvl,
                      f"{code} og:title 不含 {version}", file=rel, detail=f"og:title={og_title[:60]!r}")
            if not tw_img:
                _emit(issues, version, "social", lvl, f"{code} 缺 twitter:image", file=rel)

    # --- social：分享图必须真的在仓库里（部署脚本要把它拷到站点根） ---
    lvl = mf.check_level(version, "social")
    og_name = mf.data.get("og_image", "")
    if lvl != OFF and og_name:
        cover = root / "docs" / "promotion" / "assets" / og_name
        if not cover.is_file():
            _emit(issues, version, "social", lvl,
                  f"分享图不存在：{cover.relative_to(root).as_posix()}（先运行 python scripts/gen_cover.py）")

    # --- learn：学习卡数据契约（源稿 front matter 的 extras.learn） ---
    # 数据在源稿里、不在成品 HTML 里，所以这条规则单独读源稿；
    # 等级缺键即 off（与既有规则一致）。
    lvl = mf.check_level(version, "learn")
    if lvl != OFF:
        issues.extend(_lint_learn(root, version, lvl))

    # --- source_sync：根目录源文件与规范文件一致 ---
    lvl = mf.check_level(version, "source_sync")
    spec = mf.version_spec(version).get("source_sync") or {}
    if lvl != OFF and spec:
        canon = root / spec["canonical"]
        src = root / spec["source"]
        if not canon.is_file():
            _emit(issues, version, "source_sync", lvl, f"规范文件缺失：{spec['canonical']}")
        elif not src.is_file():
            _emit(issues, version, "source_sync", lvl, f"源文件缺失：{spec['source']}")
        elif _norm_hash(canon) != _norm_hash(src):
            _emit(issues, version, "source_sync", lvl,
                  "根目录源文件与规范文件不一致",
                  file=spec["source"], detail=f"应对齐 {spec['canonical']}")

    return issues


def run_lint(root: Path, mf, versions=None) -> list:
    """对指定（或全部）版本执行 lint。"""
    if versions is None:
        versions = list(mf.versions.keys())
    issues = []
    for v in versions:
        issues.extend(lint_version(root, mf, v))
    issues.extend(_lint_schema(root, mf))
    return issues


def _lint_schema(root: Path, mf) -> list:
    """结构化数据 schema 校验（P0-1）：book.json / 翻译 book.json / 题库。"""
    from . import schema as S
    issues = []
    lvl = mf.check_level(mf.default_version, "schema") if hasattr(mf, "check_level") else ERROR

    def emit(message, file=None):
        issues.append(Issue(check="schema", severity=ERROR, message=message, file=file))

    book = root / "source" / "book.json"
    if book.is_file():
        for pr in S.validate_book_file(book):
            emit(pr, "source/book.json")
    v19 = root / "source" / "v1.9" / "book.json"
    if v19.is_file():
        for pr in S.validate_book_file(v19):
            emit(pr, "source/v1.9/book.json")
    for f in S.list_translation_book_files(root):
        for pr in S.validate_book_file(f):
            emit(pr, file=str(f.relative_to(root)))
    quiz_dir = root / "quiz"
    if quiz_dir.is_dir():
        for f in sorted(quiz_dir.glob("*.json")):
            if f.name == "manifest.json":     # 包清单不是题库文件
                continue
            for pr in S.validate_quiz_file(f):
                emit(pr, file=str(f.relative_to(root)))
    return issues
