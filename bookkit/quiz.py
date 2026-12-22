# -*- coding: utf-8 -*-
"""题库数据契约 v2：题型表、判题纯函数、解析质量判定。

题型表出处：题库数据契约方案 §8.3「数据契约 v3」（题型扩展 + 判题纯函数 + 解析规范）。
本模块是契约的**单一事实源**：schema 校验（bookkit.schema.validate_quiz_v2）与
题库 lint（scripts/quiz_lint.py）都从这里取题型表与解析口径，避免两处各写一份。

题型表（schemaVersion=2；schemaVersion=1 的旧题库缺省 single，与 v1 逐字等价）：

    type        用途       结构（在 q 之上）
    ---------   --------   ------------------------------------------------
    single      单选       options: [str]，answer: int（下标）
    multi       多选       options: [str]，answers: [int]（下标列表，非空）
    bool        是非题     options 可省略；answer: bool
    order       排序题     items: [str]，order: [int]（items 的下标排列）
    scenario    情景题     scenario: str + options/answer（单选）或 options/answers（多选）
    checklist   自查清单   items: [{text: str, priority: int}]（priority ∈ 1..3）

判题口径（check_answer）：
- 纯函数：只读 question / given，不改入参、不读全局、不写文件。
- 未知题型 → 抛 ValueError（fail-closed，绝不猜题型）。
- given 的类型不对 → 返回 False（是「答错了」，不是「题库坏了」）。
- 题库自身字段缺失或类型不对 → 抛 ValueError（题库坏了）。

解析规范（explain_quality）：
- v2 题库强制：解析必须含一句理由。只有章节指针（见第 X 章 / 见「X」/ 回到「X」开头看看）
  这类空解析算不合格。
- v1 题库不追溯：scripts/quiz_lint.py 只统计弱解析题数并打印，不失败。

纯标准库，无第三方依赖。
"""
from __future__ import annotations

import re

# 题型表（顺序即方案里的顺序，别随意改）
QUIZ_TYPES = ("single", "multi", "bool", "order", "scenario", "checklist")

# 旧题库（schemaVersion=1）没有 type 字段，缺省按 single 判
DEFAULT_QUIZ_TYPE = "single"

# 解析最短字数：低于此长度且没有理由句 → 空解析
MIN_EXPLAIN_LEN = 8

# 弱解析分类
WEAK_EMPTY = "empty"      # 解析为空
WEAK_SHORT = "short"      # 太短且没有理由
WEAK_POINTER = "pointer"  # 只有章节指针，没有理由句

# 章节指针：见「章标题」/ 见第 X 章 / 回到「章标题」开头看看
# 捕获 reason = 指针之后的剩余内容（可能是空）
RE_REF = re.compile(
    r'^\s*(?:见|参见|详见|参阅|参照|参考|回到)?\s*'
    r'(?:第\s*[0-9〇零一二三四五六七八九十百千两]+\s*[章節节篇部]'
    r'|[「『](?:[^」』「『]|[「『][^」』]*[」』])*[」』])'
    r'\s*(?:[：:])?\s*'
    r'(?P<reason>.*)$',
    re.S)

# 指针后面只跟「开头看看」这类没有信息量的引导语 → 仍算空解析
RE_FILLER = re.compile(
    r'^(?:开头看看|开头|开篇|部分|部分内容)?\s*[。．.！!？?，,、；;：:\s]*$')


def _is_index(value) -> bool:
    """是不是合法的下标整数（bool 是 int 的子类，必须单独排除）。"""
    return isinstance(value, int) and not isinstance(value, bool)


def _as_index_set(given):
    """把 given 收成下标集合；不是下标集合就返回 None（= 答错）。"""
    if isinstance(given, (set, frozenset, list, tuple)):
        items = list(given)
    else:
        return None
    if any(not _is_index(i) for i in items):
        return None
    return set(items)


def _split_ref(explain: str):
    """拆出（章节指针, 指针之后的理由）。认不出指针时指针为空串。"""
    m = RE_REF.match(explain)
    if not m:
        return '', explain.strip()
    return explain[:m.start('reason')].strip(), m.group('reason').strip()


def explain_weak_category(explain) -> str:
    """解析的弱解析分类：'empty' / 'short' / 'pointer' / ''（合格）。"""
    if not isinstance(explain, str):
        return WEAK_EMPTY
    text = explain.strip()
    if not text:
        return WEAK_EMPTY
    ref, reason = _split_ref(text)
    if ref:
        # 有章节指针：指针后面必须跟一句实质理由
        if not reason or RE_FILLER.match(reason):
            return WEAK_POINTER
        return ''
    # 没有指针：整句就是理由，太短不算合格
    if len(text) < MIN_EXPLAIN_LEN:
        return WEAK_SHORT
    return ''


def explain_quality(explain: str) -> tuple[bool, str]:
    """判定解析是否合格，返回（是否合格, 原因说明）。

    口径：解析必须含一句理由。「见「章标题」：定义句」这类有理由的合格；
    纯「见第 X 章」「见「章标题」」「回到「章标题」开头看看」这类只有指针的
    不合格；空串、太短且没理由的也不合格。
    """
    cat = explain_weak_category(explain)
    if not cat:
        return True, '含理由句'
    if cat == WEAK_EMPTY:
        return False, '解析为空'
    if cat == WEAK_SHORT:
        n = len(explain.strip()) if isinstance(explain, str) else 0
        return False, f'解析过短（{n} 字），没有给出理由'
    return False, '只有章节指针，没有理由句'


def _check_single(question: dict, given) -> bool:
    ans = question.get('answer')
    if not _is_index(ans):
        raise ValueError(f"single 题的 answer 必须是下标整数，实际 {ans!r}")
    if not _is_index(given):
        return False
    return given == ans


def _check_multi(question: dict, given) -> bool:
    answers = question.get('answers')
    if not isinstance(answers, list) or not answers:
        raise ValueError(f"multi 题的 answers 必须是非空下标列表，实际 {answers!r}")
    if any(not _is_index(a) for a in answers):
        raise ValueError(f"multi 题的 answers 含非整数下标：{answers!r}")
    picked = _as_index_set(given)
    if picked is None:
        return False
    return picked == set(answers)


def _check_bool(question: dict, given) -> bool:
    ans = question.get('answer')
    if not isinstance(ans, bool):
        raise ValueError(f"bool 题的 answer 必须是布尔值，实际 {ans!r}")
    if not isinstance(given, bool):
        return False
    return given == ans


def _check_order(question: dict, given) -> bool:
    order = question.get('order')
    if not isinstance(order, list) or any(not _is_index(o) for o in order):
        raise ValueError(f"order 题的 order 必须全是下标整数，实际 {order!r}")
    if not isinstance(given, (list, tuple)):
        return False
    picked = list(given)
    if len(picked) != len(order) or any(not _is_index(g) for g in picked):
        return False
    return picked == list(order)


def _check_scenario(question: dict, given) -> bool:
    """情景题内嵌单选或多选语义：带 answers 走多选，带 answer 走单选。"""
    if 'answers' in question:
        return _check_multi(question, given)
    if 'answer' in question:
        return _check_single(question, given)
    raise ValueError("scenario 题缺 answer（单选）或 answers（多选）")


def _check_checklist(question: dict, given) -> bool:
    """自查清单：判「必做项（priority=1）是否全勾」。多勾不扣分。"""
    items = question.get('items')
    if not isinstance(items, list) or not items:
        raise ValueError(f"checklist 题的 items 必须是非空列表，实际 {items!r}")
    required = set()
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            raise ValueError(f'checklist 题的 items[{i}] 不是对象')
        priority = it.get('priority')
        if not _is_index(priority):
            raise ValueError(
                f'checklist 题的 items[{i}] priority 必须是整数，实际 {priority!r}')
        if priority == 1:
            required.add(i)
    checked = _as_index_set(given)
    if checked is None:
        return False
    return required.issubset(checked)


def check_answer(question: dict, given) -> bool:
    """按题型判分（纯函数）。未知题型 fail-closed：抛 ValueError。"""
    if not isinstance(question, dict):
        raise ValueError(f'题目不是对象（{type(question).__name__}）')
    qtype = question.get('type', DEFAULT_QUIZ_TYPE)
    if qtype not in QUIZ_TYPES:
        raise ValueError(
            f'未知题型 {qtype!r}；支持：{", ".join(QUIZ_TYPES)}')
    if qtype == 'single':
        return _check_single(question, given)
    if qtype == 'multi':
        return _check_multi(question, given)
    if qtype == 'bool':
        return _check_bool(question, given)
    if qtype == 'order':
        return _check_order(question, given)
    if qtype == 'scenario':
        return _check_scenario(question, given)
    return _check_checklist(question, given)


def score_summary(questions: list, given_list: list) -> dict:
    """汇总判分结果：{total, correct, by_type: {type: {total, correct}}}。

    given_list 比 questions 短时，缺的按未作答（错）算；长出的多余作答忽略。
    题目里有未知题型时 check_answer 抛 ValueError，这里不吞（fail-closed）。
    """
    questions = list(questions or [])
    given_list = list(given_list or [])
    by_type = {}
    correct = 0
    for i, question in enumerate(questions):
        qtype = (question.get('type', DEFAULT_QUIZ_TYPE)
                 if isinstance(question, dict) else DEFAULT_QUIZ_TYPE)
        given = given_list[i] if i < len(given_list) else None
        ok = check_answer(question, given)
        bucket = by_type.setdefault(qtype, {'total': 0, 'correct': 0})
        bucket['total'] += 1
        if ok:
            bucket['correct'] += 1
            correct += 1
    return {'total': len(questions), 'correct': correct, 'by_type': by_type}
