# -*- coding: utf-8 -*-
"""结构化数据 schema 校验与迁移入口（P0-1）。

中央校验模块：book.json（zh/翻译）/ manifest / quiz 题库。
- validate_book(data)      schema_version=1
- validate_quiz(data)      按题库 schemaVersion 分支：1 → v1 规则，2 → v2 题型规则
- manifest 校验仍在 manifest.validate_manifest（schema_version=2），此处做转发包装。

设计：纯标准库、只读校验（返回 problems 列表，不抛异常），
供 bookkit lint 与 scripts/quiz_lint.py 共用。
"""
import re
from pathlib import Path

from . import quiz as Q

SCHEMA_BOOK = 1
SCHEMA_MANIFEST = 2
SCHEMA_QUIZ = 1
SCHEMA_QUIZ_V2 = 2

BOOK_REQUIRED_KEYS = ("version", "lang", "title", "template", "parts", "chapters")
CHAPTER_REQUIRED_KEYS = ("id", "file")
PART_REQUIRED_KEYS = ("id", "file", "nav")
RE_SAFE_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
RE_SAFE_FILE = re.compile(r"^(?!/)(?!.*\.\.(?:/|$)).+\.md$")

QUIZ_REQUIRED_KEYS = ("lang", "chapters")
QUIZ_CHAPTER_KEYS = ("id", "title", "questions")
QUIZ_QUESTION_KEYS = ("q", "options", "answer")


def validate_book(data: dict, *, label: str = "book.json") -> list:
    """校验 book.json（zh-CN 与翻译版同构）。返回问题列表。"""
    problems = []
    if not isinstance(data, dict):
        return [f"{label}: 顶层不是对象（{type(data).__name__}）"]
    if data.get("schema_version") != SCHEMA_BOOK:
        problems.append(f"{label}: schema_version 期望 {SCHEMA_BOOK}，"
                        f"实际 {data.get('schema_version')!r}")
        return problems
    for key in BOOK_REQUIRED_KEYS:
        if key not in data:
            problems.append(f"{label}: 缺少必填键 {key!r}")
    # parts 先归一化，供章节归属校验使用（可能是缺失/None/非数组）
    parts = data.get("parts") or []
    if not isinstance(parts, list):
        problems.append(f"{label}: parts 必须是数组")
        parts = []
    part_ids = {p.get("id") for p in parts if isinstance(p, dict)}
    chapters = data.get("chapters")
    if not isinstance(chapters, list) or not chapters:
        problems.append(f"{label}: chapters 缺失或为空")
        chapters = []
    ids = [c.get("id") for c in chapters
           if isinstance(c, dict) and isinstance(c.get("id"), str)]
    for i, c in enumerate(chapters):
        if not isinstance(c, dict):
            problems.append(f"{label}: chapters[{i}] 不是对象")
            continue
        for key in CHAPTER_REQUIRED_KEYS:
            if key not in c:
                problems.append(f"{label}: chapters[{i}] ({c.get('id', '?')}) 缺 {key!r}")
        for key in ("part", "after_part"):
            if c.get(key) and c.get(key) not in part_ids:
                problems.append(f"{label}: chapters[{i}] 的 {key}={c[key]!r} 不在 parts 中")
                break
    dup = sorted({x for x in ids if ids.count(x) > 1})
    if dup:
        problems.append(f"{label}: 章节id重复 {dup}")
    for i, p in enumerate(parts):
        if isinstance(p, dict):
            for key in PART_REQUIRED_KEYS:
                if key not in p:
                    problems.append(f"{label}: parts[{i}] ({p.get('id', '?')}) 缺 {key!r}")
    # id / 路径安全（审计方案 P1-7）：id 会进 HTML 属性与 querySelector，file/template 会拼路径
    for i, c in enumerate(chapters):
        if not isinstance(c, dict):
            continue
        cid = c.get("id")
        if isinstance(cid, str) and not RE_SAFE_ID.match(cid):
            problems.append(f"{label}: chapters[{i}] 的 id 非法：{cid!r}（只允许字母开头 [A-Za-z0-9_-]）")
        f = c.get("file")
        if isinstance(f, str) and not RE_SAFE_FILE.match(f):
            problems.append(f"{label}: chapters[{i}] 的 file 非法：{f!r}")
    tpl = data.get("template")
    if isinstance(tpl, str) and (tpl.startswith(("/", "\\")) or ".." in tpl.replace("\\", "/").split("/")):
        problems.append(f"{label}: template 必须是版本目录内的相对路径：{tpl!r}")
    return problems


def validate_quiz(data: dict, *, label: str = "quiz") -> list:
    """校验题库 JSON。按 schemaVersion 分支：1 → v1 规则，2 → v2 题型规则。

    未知 schemaVersion 一律报错（fail-closed），不静默放过。
    v1 规则逐字保留，保证既有题库的判定不变。
    """
    problems = []
    if not isinstance(data, dict):
        return [f"{label}: 顶层不是对象（{type(data).__name__}）"]
    sv = data.get("schemaVersion")
    if sv == SCHEMA_QUIZ_V2:
        return validate_quiz_v2(data, label=label)
    if sv is None and "schema_version" in data:
        sv = SCHEMA_QUIZ          # 旧题库用 snake_case 键，等价 v1
    if sv != SCHEMA_QUIZ:
        if sv is None:
            problems.append(f"{label}: 缺 schemaVersion={SCHEMA_QUIZ}")
        else:
            problems.append(f"{label}: 未知 schemaVersion={sv!r}"
                            f"（支持 {SCHEMA_QUIZ} / {SCHEMA_QUIZ_V2}）")
        return problems
    for key in QUIZ_REQUIRED_KEYS:
        if key not in data:
            problems.append(f"{label}: 缺少必填键 {key!r}")
    chapters = data.get("chapters") or []
    if not isinstance(chapters, list):
        problems.append(f"{label}: chapters 必须是数组")
        chapters = []
    for ci, ch in enumerate(chapters):
        if not isinstance(ch, dict):
            problems.append(f"{label}: chapters[{ci}] 不是对象")
            continue
        cid = ch.get("id", f"#{ci}")
        for key in QUIZ_CHAPTER_KEYS:
            if key not in ch:
                problems.append(f"{label}: chapters[{ci}] ({cid}) 缺 {key!r}")
        qs = ch.get("questions", [])
        if not isinstance(qs, list):
            problems.append(f"{label}: chapters[{ci}] ({cid}) questions 必须是数组")
            qs = []
        if not qs:
            problems.append(f"{label}: chapters[{ci}] ({cid}) 无题（题量偏好由 gen_quiz 自检提示）")
        for qi, q in enumerate(qs):
            if not isinstance(q, dict):
                problems.append(f"{label}: {cid} 第{qi + 1}题不是对象")
                continue
            for key in QUIZ_QUESTION_KEYS:
                if key not in q:
                    problems.append(f"{label}: {cid} 第{qi + 1}题缺 {key!r}")
            opts = q.get("options")
            ans = q.get("answer")
            if not isinstance(opts, list) or len(opts) < 2:
                problems.append(f"{label}: {cid} 第{qi + 1}题 options 不足 2 项")
            elif isinstance(ans, bool) or not isinstance(ans, int) or not (0 <= ans < len(opts)):
                problems.append(f"{label}: {cid} 第{qi + 1}题 answer 越界：{ans!r}")
    return problems


def validate_quiz_v2(data: dict, *, label: str = "quiz") -> list:
    """校验 schemaVersion=2 题库：题型表 + 解析规范。返回问题列表。

    v2 相对 v1 的差别：每题必须显式写 type（不许靠缺省蒙混），按题型校验字段，
    并强制解析必须含一句理由（口径见 bookkit.quiz.explain_quality）。
    """
    problems = []
    if not isinstance(data, dict):
        return [f"{label}: 顶层不是对象（{type(data).__name__}）"]
    sv = data.get("schemaVersion")
    if sv != SCHEMA_QUIZ_V2:
        problems.append(f"{label}: schemaVersion 期望 {SCHEMA_QUIZ_V2}，实际 {sv!r}")
        return problems
    for key in QUIZ_REQUIRED_KEYS:
        if key not in data:
            problems.append(f"{label}: 缺少必填键 {key!r}")
    chapters = data.get("chapters") or []
    if not isinstance(chapters, list):
        problems.append(f"{label}: chapters 必须是数组")
        chapters = []
    for ci, ch in enumerate(chapters):
        if not isinstance(ch, dict):
            problems.append(f"{label}: chapters[{ci}] 不是对象")
            continue
        cid = ch.get("id", f"#{ci}")
        for key in QUIZ_CHAPTER_KEYS:
            if key not in ch:
                problems.append(f"{label}: chapters[{ci}] ({cid}) 缺 {key!r}")
        qs = ch.get("questions", [])
        if not isinstance(qs, list):
            problems.append(f"{label}: chapters[{ci}] ({cid}) questions 必须是数组")
            qs = []
        if not qs:
            problems.append(f"{label}: chapters[{ci}] ({cid}) 无题（题量偏好由 gen_quiz 自检提示）")
        for qi, q in enumerate(qs):
            problems.extend(_validate_v2_question(q, label=f"{label}: {cid} 第{qi + 1}题"))
    return problems


def _v2_options(q: dict, *, label: str, problems: list):
    """校验 options 数组；返回选项数（不合法时返回 None）。"""
    if "options" not in q:
        problems.append(f"{label}缺 'options'")
        return None
    opts = q.get("options")
    if not isinstance(opts, list) or len(opts) < 2:
        problems.append(f"{label}options 不足 2 项")
        return None
    if any(not isinstance(o, str) or not o.strip() for o in opts):
        problems.append(f"{label}options 含空项或非字符串")
        return None
    return len(opts)


def _v2_single(q: dict, *, label: str) -> list:
    problems = []
    n = _v2_options(q, label=label, problems=problems)
    if "answer" not in q:
        problems.append(f"{label}缺 'answer'")
    else:
        ans = q.get("answer")
        if isinstance(ans, bool) or not isinstance(ans, int):
            problems.append(f"{label}answer 不是下标整数：{ans!r}")
        elif n is not None and not (0 <= ans < n):
            problems.append(f"{label}answer 越界：{ans!r}（options 共 {n} 项）")
    return problems


def _v2_multi(q: dict, *, label: str) -> list:
    problems = []
    n = _v2_options(q, label=label, problems=problems)
    if "answers" not in q:
        problems.append(f"{label}缺 'answers'")
        return problems
    answers = q.get("answers")
    if not isinstance(answers, list) or not answers:
        problems.append(f"{label}answers 必须是非空下标列表：{answers!r}")
        return problems
    if any(isinstance(a, bool) or not isinstance(a, int) for a in answers):
        problems.append(f"{label}answers 含非整数下标：{answers!r}")
        return problems
    if len(set(answers)) != len(answers):
        problems.append(f"{label}answers 有重复下标：{answers!r}")
    if n is not None:
        for a in answers:
            if not (0 <= a < n):
                problems.append(f"{label}answers 下标越界：{a!r}（options 共 {n} 项）")
                break
    return problems


def _v2_bool(q: dict, *, label: str) -> list:
    problems = []
    if "options" in q and not isinstance(q.get("options"), list):
        problems.append(f"{label}options 必须是数组")
    if "answer" not in q:
        problems.append(f"{label}缺 'answer'")
    elif not isinstance(q.get("answer"), bool):
        problems.append(f"{label}answer 必须是布尔值：{q.get('answer')!r}")
    return problems


def _v2_order(q: dict, *, label: str) -> list:
    problems = []
    items = q.get("items")
    if "items" not in q:
        problems.append(f"{label}缺 'items'")
        items = None
    elif not isinstance(items, list) or len(items) < 2:
        problems.append(f"{label}items 不足 2 项")
        items = None
    elif any(not isinstance(i, str) or not i.strip() for i in items):
        problems.append(f"{label}items 含空项或非字符串")
        items = None
    if "order" not in q:
        problems.append(f"{label}缺 'order'")
        return problems
    order = q.get("order")
    if not isinstance(order, list):
        problems.append(f"{label}order 必须是数组：{order!r}")
        return problems
    if any(isinstance(o, bool) or not isinstance(o, int) for o in order):
        problems.append(f"{label}order 含非整数下标：{order!r}")
        return problems
    if items is not None:
        if len(order) != len(items):
            problems.append(f"{label}order 长度 {len(order)} 与 items 数量 {len(items)} 不等")
        elif sorted(order) != list(range(len(items))):
            problems.append(f"{label}order 不是 items 的一个排列：{order!r}")
    return problems


def _v2_scenario(q: dict, *, label: str) -> list:
    problems = []
    if "scenario" not in q:
        problems.append(f"{label}缺 'scenario'")
    elif not isinstance(q.get("scenario"), str) or not q.get("scenario").strip():
        problems.append(f"{label}scenario 必须是非空字符串")
    if "answers" in q:
        problems.extend(_v2_multi(q, label=label))
    elif "answer" in q:
        problems.extend(_v2_single(q, label=label))
    else:
        problems.append(f"{label}缺 'answer'（单选）或 'answers'（多选）")
    return problems


def _v2_checklist(q: dict, *, label: str) -> list:
    problems = []
    if "items" not in q:
        problems.append(f"{label}缺 'items'")
        return problems
    items = q.get("items")
    if not isinstance(items, list) or not items:
        problems.append(f"{label}items 必须是非空数组")
        return problems
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            problems.append(f"{label}items[{i}] 不是对象")
            continue
        if "text" not in it:
            problems.append(f"{label}items[{i}] 缺 'text'")
        elif not isinstance(it.get("text"), str) or not it.get("text").strip():
            problems.append(f"{label}items[{i}]的 text 必须是非空字符串")
        if "priority" not in it:
            problems.append(f"{label}items[{i}] 缺 'priority'")
            continue
        priority = it.get("priority")
        if isinstance(priority, bool) or not isinstance(priority, int):
            problems.append(f"{label}items[{i}]的 priority 必须是整数：{priority!r}")
        elif not (1 <= priority <= 3):
            problems.append(f"{label}items[{i}]的 priority 越界：{priority!r}（须在 1..3）")
    return problems


def _validate_v2_question(q, *, label: str) -> list:
    """校验单道 v2 题目。返回问题列表。"""
    problems = []
    if not isinstance(q, dict):
        return [f"{label}不是对象"]
    if "q" not in q:
        problems.append(f"{label}缺 'q'")
    elif not isinstance(q.get("q"), str) or not q.get("q").strip():
        problems.append(f"{label}的 'q' 必须是非空字符串")
    if "type" not in q:
        problems.append(f"{label}缺 'type'（v2 必须显式声明题型）")
    else:
        qtype = q.get("type")
        if qtype not in Q.QUIZ_TYPES:
            problems.append(f"{label}的 type 非法：{qtype!r}"
                            f"（支持 {', '.join(Q.QUIZ_TYPES)}）")
        else:
            checker = {
                "single": _v2_single, "multi": _v2_multi, "bool": _v2_bool,
                "order": _v2_order, "scenario": _v2_scenario,
                "checklist": _v2_checklist,
            }[qtype]
            problems.extend(checker(q, label=label))
    # explain：v2 强制必须含一句理由，不许只写「见第 X 章」
    if "explain" not in q:
        problems.append(f"{label}缺 'explain'")
    else:
        ok, why = Q.explain_quality(q.get("explain"))
        if not ok:
            problems.append(f"{label}的 explain 不合格：{why}（{q.get('explain')!r}）")
    return problems


def validate_book_file(path) -> list:
    """读文件并校验 book.json；解析失败也返回问题列表。"""
    import json
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"{path.name}: JSON 解析失败 {e}"]
    return validate_book(data, label=str(path))


def validate_quiz_file(path) -> list:
    import json
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"{path.name}: JSON 解析失败 {e}"]
    return validate_quiz(data, label=str(path))


def list_translation_book_files(root: Path) -> list:
    src = root / "source" / "translations"
    if not src.is_dir():
        return []
    return sorted(src.glob("*/book.json"))


def migrate_book(data: dict) -> dict:
    """book.json 迁移入口。当前 schema=1 为初始版本，无历史版本需迁移；
    未来字段变更时在此按旧版本补齐缺省键并提升 schema_version。"""
    return data


def migrate_quiz(data: dict) -> dict:
    """题库迁移入口：补齐 schema_version（旧题库缺失时的最小升级）。

    v2 是**可选**升级（题型扩展 + 解析规范），不做自动迁移：v1 → v2 要给每题
    显式补 type，并把弱解析改写成含理由的句子，属于内容改写，由题库作者显式提交。
    """
    if "schemaVersion" not in data:
        data["schemaVersion"] = SCHEMA_QUIZ
    return data
