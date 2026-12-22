# -*- coding: utf-8 -*-
"""题库数据契约 v2（方案 §8.3）：题型判分、解析质量、v2 schema 校验、v1 回归网。"""
import json
from pathlib import Path

import pytest

from bookkit import quiz as Q
from bookkit import schema as S

ROOT = Path(__file__).resolve().parents[1]

# 一条合格解析（gen_quiz.py 的产出形式：章节指针 + 定义句）
OK_EXPLAIN = '见「第一章：先说三句实话」：会打开应用、连 Wi-Fi、发文件'


def _v2_bank(*questions):
    """造一份 v2 题库（每题都要显式写 type）。"""
    return {
        'schemaVersion': 2,
        'lang': 'zh-CN',
        'chapters': [{'id': 'ch1', 'title': '第一章', 'questions': list(questions)}],
    }


GOOD_SINGLE = {'type': 'single', 'q': '「CPU」在书中指的是什么？',
               'options': ['负责计算', '负责显示', '负责拍照', '负责充电'],
               'answer': 0, 'explain': OK_EXPLAIN}


class TestCheckAnswer:
    """每种题型各一个对/错用例。"""

    def test_single(self):
        q = {'type': 'single', 'options': ['a', 'b'], 'answer': 1}
        assert Q.check_answer(q, 1) is True
        assert Q.check_answer(q, 0) is False

    def test_single_without_type_defaults_to_single(self):
        """v1 题库没有 type 字段，缺省按 single 判。"""
        q = {'options': ['a', 'b'], 'answer': 0}
        assert Q.check_answer(q, 0) is True
        assert Q.check_answer(q, 1) is False

    def test_single_rejects_bool_given(self):
        """bool 是 int 的子类，但 True 不能当下标 1 用。"""
        q = {'type': 'single', 'options': ['a', 'b'], 'answer': 1}
        assert Q.check_answer(q, True) is False

    def test_multi(self):
        q = {'type': 'multi', 'options': ['a', 'b', 'c', 'd'], 'answers': [0, 2]}
        assert Q.check_answer(q, [0, 2]) is True
        assert Q.check_answer(q, [2, 0]) is True
        assert Q.check_answer(q, {0, 2}) is True
        assert Q.check_answer(q, [0]) is False
        assert Q.check_answer(q, [0, 1, 2]) is False

    def test_bool(self):
        q = {'type': 'bool', 'answer': True}
        assert Q.check_answer(q, True) is True
        assert Q.check_answer(q, False) is False
        assert Q.check_answer(q, 1) is False      # int 不是 bool

    def test_order(self):
        q = {'type': 'order', 'items': ['a', 'b', 'c'], 'order': [2, 0, 1]}
        assert Q.check_answer(q, [2, 0, 1]) is True
        assert Q.check_answer(q, [0, 2, 1]) is False
        assert Q.check_answer(q, [2, 0]) is False   # 长度不等

    def test_scenario_single(self):
        q = {'type': 'scenario', 'scenario': '你在地铁里收到一条陌生链接。',
             'options': ['a', 'b'], 'answer': 0}
        assert Q.check_answer(q, 0) is True
        assert Q.check_answer(q, 1) is False

    def test_scenario_multi(self):
        q = {'type': 'scenario', 'scenario': '你要给长辈解释为什么换手机。',
             'options': ['a', 'b', 'c'], 'answers': [1, 2]}
        assert Q.check_answer(q, [1, 2]) is True
        assert Q.check_answer(q, [1]) is False

    def test_checklist_requires_all_priority_one_items(self):
        q = {'type': 'checklist',
             'items': [{'text': '必做', 'priority': 1},
                       {'text': '可选', 'priority': 2},
                       {'text': '必做二', 'priority': 1}]}
        assert Q.check_answer(q, {0, 2}) is True
        assert Q.check_answer(q, {0, 1, 2}) is True    # 多勾不扣分
        assert Q.check_answer(q, {0}) is False
        assert Q.check_answer(q, set()) is False

    def test_unknown_type_raises_value_error(self):
        """未知题型 fail-closed：抛异常，绝不猜。"""
        with pytest.raises(ValueError) as ei:
            Q.check_answer({'type': 'judge', 'options': ['a', 'b'], 'answer': 0}, 0)
        assert 'judge' in str(ei.value)

    def test_broken_question_raises_value_error(self):
        """题库自身字段坏了也要炸，不能静默判错。"""
        with pytest.raises(ValueError):
            Q.check_answer({'type': 'single', 'options': ['a', 'b']}, 0)
        with pytest.raises(ValueError):
            Q.check_answer({'type': 'multi', 'options': ['a', 'b'], 'answers': []}, [0])


class TestExplainQuality:
    """解析规范：必须含一句理由，只有章节指针的不合格。"""

    def test_gen_quiz_form_is_qualified(self):
        ok, why = Q.explain_quality(OK_EXPLAIN)
        assert ok is True
        assert why

    def test_table_form_is_qualified(self):
        ok, _ = Q.explain_quality('见「第一章」的表格：行 · 列 = 值')
        assert ok is True

    def test_see_chapter_only_is_unqualified(self):
        for s in ('见第 3 章', '见第3章', '见第三章', '见「第三章」',
                  '回到「第三章」开头看看。'):
            ok, why = Q.explain_quality(s)
            assert ok is False, s
            assert why

    def test_empty_is_unqualified(self):
        for s in ('', '   '):
            ok, why = Q.explain_quality(s)
            assert ok is False
            assert why

    def test_short_without_reason_is_unqualified(self):
        ok, why = Q.explain_quality('因为')
        assert ok is False
        assert why

    def test_weak_category_names(self):
        assert Q.explain_weak_category('') == Q.WEAK_EMPTY
        assert Q.explain_weak_category('见第 3 章') == Q.WEAK_POINTER
        assert Q.explain_weak_category('因为') == Q.WEAK_SHORT
        assert Q.explain_weak_category(OK_EXPLAIN) == ''


class TestValidateQuizV2:
    """v2 题库校验：题型字段 + 解析规范。"""

    def test_valid_bank_has_no_problems(self):
        assert S.validate_quiz(_v2_bank(GOOD_SINGLE), label='t') == []

    def test_all_six_types_are_valid(self):
        qs = [
            GOOD_SINGLE,
            {'type': 'multi', 'q': '题干？', 'options': ['a', 'b', 'c', 'd'],
             'answers': [0, 2], 'explain': OK_EXPLAIN},
            {'type': 'bool', 'q': '题干？', 'answer': True, 'explain': OK_EXPLAIN},
            {'type': 'order', 'q': '题干？', 'items': ['a', 'b', 'c'],
             'order': [2, 0, 1], 'explain': OK_EXPLAIN},
            {'type': 'scenario', 'q': '题干？', 'scenario': '情景文本',
             'options': ['a', 'b'], 'answer': 0, 'explain': OK_EXPLAIN},
            {'type': 'checklist', 'q': '题干？',
             'items': [{'text': '做这个', 'priority': 1}], 'explain': OK_EXPLAIN},
        ]
        assert S.validate_quiz(_v2_bank(*qs), label='t') == []

    def test_missing_type_is_reported(self):
        """v2 必须显式写 type，不许靠缺省蒙混。"""
        q = dict(GOOD_SINGLE)
        del q['type']
        problems = S.validate_quiz(_v2_bank(q), label='t')
        assert any("缺 'type'" in p for p in problems)

    def test_illegal_type_is_reported(self):
        problems = S.validate_quiz(_v2_bank(dict(GOOD_SINGLE, type='judge')), label='t')
        assert any('type 非法' in p for p in problems)

    def test_multi_empty_answers_is_reported(self):
        q = {'type': 'multi', 'q': '题干？', 'options': ['a', 'b', 'c', 'd'],
             'answers': [], 'explain': OK_EXPLAIN}
        problems = S.validate_quiz(_v2_bank(q), label='t')
        assert any('answers 必须是非空' in p for p in problems)

    def test_order_length_mismatch_is_reported(self):
        q = {'type': 'order', 'q': '题干？', 'items': ['a', 'b', 'c'],
             'order': [0, 1], 'explain': OK_EXPLAIN}
        problems = S.validate_quiz(_v2_bank(q), label='t')
        assert any('与 items 数量' in p for p in problems)

    def test_checklist_priority_out_of_range_is_reported(self):
        q = {'type': 'checklist', 'q': '题干？',
             'items': [{'text': '做这个', 'priority': 4}], 'explain': OK_EXPLAIN}
        problems = S.validate_quiz(_v2_bank(q), label='t')
        assert any('priority 越界' in p for p in problems)

    def test_weak_explain_is_reported(self):
        problems = S.validate_quiz(_v2_bank(dict(GOOD_SINGLE, explain='见第 3 章')),
                                   label='t')
        assert any('explain 不合格' in p for p in problems)

    def test_missing_explain_is_reported(self):
        q = dict(GOOD_SINGLE)
        del q['explain']
        problems = S.validate_quiz(_v2_bank(q), label='t')
        assert any("缺 'explain'" in p for p in problems)


class TestV1Regression:
    """v1 题库继续合法：既有 600 题一个字节都不许动。"""

    def test_real_zh_bank_has_no_problems(self):
        data = json.loads((ROOT / 'quiz' / 'zh-CN.json').read_text(encoding='utf-8'))
        assert data['schemaVersion'] == 1
        assert S.validate_quiz(data, label='quiz/zh-CN.json') == []

    def test_real_ja_bank_has_no_problems(self):
        data = json.loads((ROOT / 'quiz' / 'ja.json').read_text(encoding='utf-8'))
        assert S.validate_quiz(data, label='quiz/ja.json') == []

    def test_unknown_schema_version_fails_closed(self):
        problems = S.validate_quiz({'schemaVersion': 99, 'lang': 'x', 'chapters': []},
                                   label='t')
        assert problems
        assert 'schemaVersion' in problems[0]

    def test_real_zh_bank_weak_explain_count(self):
        """现状快照：zh-CN 600 题里 5 题是「只有章节指针、没有理由」的弱解析。

        这 5 题是 C 型章导读题，解析写的是「回到「X」开头看看。」——只给了位置，
        没给理由。将来批量改写解析时，这个断言要跟着更新。
        """
        data = json.loads((ROOT / 'quiz' / 'zh-CN.json').read_text(encoding='utf-8'))
        weak = [q for ch in data['chapters'] for q in ch['questions']
                if not Q.explain_quality(q.get('explain', ''))[0]]
        assert len(weak) == 5


class TestScoreSummary:
    def test_totals_and_by_type(self):
        questions = [
            {'type': 'single', 'options': ['a', 'b'], 'answer': 0},
            {'type': 'single', 'options': ['a', 'b'], 'answer': 1},
            {'type': 'multi', 'options': ['a', 'b', 'c'], 'answers': [0, 1]},
            {'type': 'bool', 'answer': True},
        ]
        s = Q.score_summary(questions, [0, 1, [0, 1], True])
        assert s['total'] == 4
        assert s['correct'] == 4
        assert s['by_type'] == {
            'single': {'total': 2, 'correct': 2},
            'multi': {'total': 1, 'correct': 1},
            'bool': {'total': 1, 'correct': 1},
        }

    def test_wrong_answers_and_missing_answer(self):
        questions = [
            {'type': 'single', 'options': ['a', 'b'], 'answer': 0},
            {'type': 'single', 'options': ['a', 'b'], 'answer': 1},
        ]
        s = Q.score_summary(questions, [1])
        assert s['total'] == 2
        assert s['correct'] == 0
        assert s['by_type']['single'] == {'total': 2, 'correct': 0}

    def test_legacy_question_without_type_is_grouped_as_single(self):
        s = Q.score_summary([{'options': ['a', 'b'], 'answer': 0}], [0])
        assert s['by_type'] == {'single': {'total': 1, 'correct': 1}}
