# -*- coding: utf-8 -*-
"""学习卡（learn）数据契约的单元测试。

覆盖三块：validate_learn 的每个校验分支、find_prereq_cycles 的环检测、
card_html 的按语言渲染（含「未登记语言不漏中文」这条硬要求）。
"""
import json

from bookkit import learn as L
from bookkit import lint
from bookkit import markdown as M


# ------------------------------------------------------------ 测试夹具

def _valid_learn(**over):
    """一份合法的 learn 数据（各用例只覆盖自己关心的字段）。"""
    data = {
        'objectives': ['看懂运行存与存储的区别', '判断一条中奖短信真假'],
        'prereq': [],
        'level': 1,
        'minutes': 25,
        'costs_money': False,
        'needs_network': False,
        'devices': ['android', 'ios'],
        'tags': ['storage', 'backup'],
    }
    data.update(over)
    return data


def _write_chapter(root, src_rel, cid, filename, learn=None, extras=None):
    """在临时源稿目录里写一章（front matter 里带 extras.learn）。"""
    lines = ['---', f'id: {cid}', 'nav: 测试章', 'kind: chapter']
    if extras is not None:
        lines.append('extras: ' + json.dumps(extras, ensure_ascii=False))
    elif learn is not None:
        lines.append('extras: ' + json.dumps({'learn': learn}, ensure_ascii=False))
    lines += ['---', '', '正文一段。', '']
    path = root / src_rel / 'chapters' / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines), encoding='utf-8')
    return path


def _write_book(root, src_rel, version, ids):
    """在临时源稿目录里写一份最小 book.json。"""
    book = {
        'schema_version': 1, 'version': version, 'lang': 'zh-CN',
        'title': '测试书', 'template': 'template/shell.html',
        'parts': [{'id': 'p0', 'group': 'g0', 'nav': '一、测试', 'short': '测试',
                   'file': 'parts/p0.md', 'chapters': list(ids),
                   'orphans': [], 'toc': list(ids)}],
        'chapters': [{'id': cid, 'file': f'chapters/{i:02d}-{cid}.md',
                      'part': 'p0', 'kind': 'chapter', 'comment': ''}
                     for i, cid in enumerate(ids)],
    }
    path = root / src_rel / 'book.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(book, ensure_ascii=False, indent=2), encoding='utf-8')
    return path


def _make_repo(tmp_path, version='v1.9', cards=None):
    """造一个最小仓库根：book.json + 若干章（cards = {章 id: learn 数据}）。"""
    src_rel = 'source/v1.9' if version == 'v1.9' else 'source'
    cards = cards or {}
    ids = list(cards) or ['a', 'b']
    _write_book(tmp_path, src_rel, version, ids)
    for i, cid in enumerate(ids):
        _write_chapter(tmp_path, src_rel, cid, f'{i:02d}-{cid}.md',
                       learn=cards.get(cid))
    return tmp_path


def _problems(learn, label='a', chapter_ids=None, chapter_id=None):
    ids = chapter_ids if chapter_ids is not None else {'a', 'b'}
    return L.validate_learn(learn, chapter_ids=ids, label=label,
                            chapter_id=chapter_id)


# ------------------------------------------------------------ validate_learn

def test_validate_learn_accepts_valid_card():
    problems = _problems(_valid_learn())
    assert problems == [], f'合法学习卡不该有问题，实际：{problems}'


def test_validate_learn_rejects_too_few_objectives():
    problems = _problems(_valid_learn(objectives=['只有一条']))
    assert any('objectives' in p and '2' in p for p in problems), \
        f'目标少于 2 条应报错，实际：{problems}'


def test_validate_learn_rejects_too_many_objectives():
    problems = _problems(_valid_learn(objectives=['一', '二', '三', '四', '五']))
    assert any('objectives' in p and '5' in p for p in problems), \
        f'目标多于 4 条应报错，实际：{problems}'


def test_validate_learn_rejects_blank_objective():
    problems = _problems(_valid_learn(objectives=['有内容', '   ']))
    assert any('objectives[1]' in p for p in problems), \
        f'空目标应报错，实际：{problems}'


def test_validate_learn_rejects_unknown_prereq():
    problems = _problems(_valid_learn(prereq=['not-a-chapter']))
    assert any('不存在的章' in p for p in problems), \
        f'先修指向不存在的章应报错，实际：{problems}'


def test_validate_learn_rejects_self_prereq():
    problems = _problems(_valid_learn(prereq=['a']), label='a', chapter_id='a')
    assert any('引用了自己' in p for p in problems), \
        f'把自己列为先修应报错，实际：{problems}'


def test_validate_learn_rejects_level_out_of_range():
    for bad in (0, 4, '1', 2.0, True):
        problems = _problems(_valid_learn(level=bad))
        assert any('level' in p for p in problems), \
            f'level={bad!r} 应报错，实际：{problems}'


def test_validate_learn_rejects_non_positive_minutes():
    for bad in (0, -5, '25', 25.0, True):
        problems = _problems(_valid_learn(minutes=bad))
        assert any('minutes' in p for p in problems), \
            f'minutes={bad!r} 应报错，实际：{problems}'


def test_validate_learn_rejects_unknown_device():
    problems = _problems(_valid_learn(devices=['android', 'ios', 'symbian']))
    assert any('symbian' in p for p in problems), \
        f'未知设备应报错，实际：{problems}'


def test_validate_learn_rejects_non_string_tag():
    problems = _problems(_valid_learn(tags=['storage', 7]))
    assert any('tags[1]' in p for p in problems), \
        f'tags 含非字符串应报错，实际：{problems}'


def test_validate_learn_rejects_non_boolean_flags():
    problems = _problems(_valid_learn(costs_money='no'))
    assert any('costs_money' in p for p in problems), \
        f'costs_money 非布尔应报错，实际：{problems}'
    problems = _problems(_valid_learn(needs_network=1))
    assert any('needs_network' in p for p in problems), \
        f'needs_network 非布尔应报错，实际：{problems}'


def test_validate_learn_reports_missing_keys():
    problems = _problems({'objectives': ['一', '二']})
    for key in ('prereq', 'level', 'minutes', 'costs_money',
                'needs_network', 'devices', 'tags'):
        assert any(key in p for p in problems), \
            f'缺 {key} 应报错，实际：{problems}'


def test_validate_learn_reports_unknown_key():
    problems = _problems(_valid_learn(difficulty=3))
    unknown = [p for p in problems if L.LEARN_UNKNOWN_MARK in p]
    assert len(unknown) == 1, f'未知键应单独成一条，实际：{problems}'
    assert 'difficulty' in unknown[0], f'未知键应点名，实际：{unknown[0]}'


def test_validate_learn_rejects_non_dict():
    problems = _problems('not-a-dict')
    assert len(problems) == 1 and '必须是对象' in problems[0], \
        f'learn 不是对象应报一条，实际：{problems}'


# ------------------------------------------------------------ front matter 通道

def test_chapter_learn_reads_single_line_extras_json(tmp_path):
    path = _write_chapter(tmp_path, 'source', 'a', '00-a.md',
                          learn=_valid_learn())
    meta, _body = M.split_front_matter(path.read_text(encoding='utf-8'))
    learn = L.chapter_learn(meta)
    assert learn is not None, '单行 JSON 的 extras.learn 应能读出来'
    assert learn['minutes'] == 25, f'读到的 learn 数据不对：{learn}'


def test_chapter_learn_returns_none_without_extras(tmp_path):
    path = _write_chapter(tmp_path, 'source', 'a', '00-a.md')
    meta, _body = M.split_front_matter(path.read_text(encoding='utf-8'))
    assert L.chapter_learn(meta) is None, '没有 extras 时应返回 None'
    assert L.chapter_learn({}) is None, '空元数据应返回 None'
    assert L.chapter_learn({'extras': {'learn': 'x'}}) is None, \
        'learn 不是 dict 时应返回 None'


# ------------------------------------------------------------ find_prereq_cycles

def test_find_prereq_cycles_without_cycle():
    cycles = L.find_prereq_cycles({'a': ['b'], 'b': [], 'c': ['a']})
    assert cycles == [], f'无环时不应报环，实际：{cycles}'


def test_find_prereq_cycles_two_node_cycle():
    cycles = L.find_prereq_cycles({'a': ['b'], 'b': ['a']})
    assert len(cycles) == 1, f'应报一个环，实际：{cycles}'
    assert cycles[0][0] == cycles[0][-1], f'环路径应首尾相接，实际：{cycles[0]}'
    assert set(cycles[0]) == {'a', 'b'}, f'环应含 a、b，实际：{cycles[0]}'


def test_find_prereq_cycles_three_node_cycle():
    cycles = L.find_prereq_cycles({'a': ['b'], 'b': ['c'], 'c': ['a']})
    assert len(cycles) == 1, f'应报一个环，实际：{cycles}'
    assert set(cycles[0]) == {'a', 'b', 'c'}, f'环应含 a、b、c，实际：{cycles[0]}'


def test_find_prereq_cycles_ignores_dangling_prereq():
    cycles = L.find_prereq_cycles({'a': ['not-a-chapter']})
    assert cycles == [], f'悬空引用不成环，实际：{cycles}'


# ------------------------------------------------------------ card_html

def test_card_html_zh_cn_contains_labels():
    card = L.card_html(_valid_learn(prereq=['a']), lang='zh-CN')
    assert card, 'zh-CN 有文案，应渲染出学习卡'
    for label in ('本章目标', '先修', '难度', '预计时长',
                  '需要付费', '需要联网', '适用设备'):
        assert label in card, f'学习卡应含标签「{label}」，实际：{card[:200]}'
    assert '<dl' in card and '<ul' in card, '学习卡内容应使用 dl/ul'
    assert 'style=' not in card, '学习卡不应带内联 style'


def test_card_html_zh_cn_uses_stars_from_label_table():
    card = L.card_html(_valid_learn(level=2), lang='zh-CN')
    assert L.CARD_LABELS['zh-CN']['levels'][2] in card, \
        f'难度应显示文案表里的星号，实际：{card[:200]}'


def test_card_html_unregistered_lang_returns_empty_string():
    card = L.card_html(_valid_learn(), lang='en')
    assert card == '', f'未登记语言应返回空串，实际：{card!r}'


def test_card_html_unregistered_lang_does_not_leak_chinese():
    for lang in ('en', 'ja', 'ar', 'yue', 'lzh', 'zh-TW'):
        card = L.card_html(_valid_learn(), lang=lang)
        assert card == '', f'{lang} 未登记文案，不该渲染卡片'
        assert '学习卡' not in card, f'{lang} 不该漏出中文文案'


def test_card_html_escapes_objective_text():
    card = L.card_html(_valid_learn(objectives=['<b>x</b>', '正常']), lang='zh-CN')
    assert '<b>x</b>' not in card, '目标文本应被转义'
    assert '&lt;b&gt;' in card, f'目标文本应转义成实体，实际：{card[:300]}'


# ------------------------------------------------------------ lint 规则

def test_lint_learn_rule_is_silent_without_learn_data(tmp_path):
    root = _make_repo(tmp_path, 'v1.9', cards={})
    issues = lint._lint_learn(root, 'v1.9', 'error')
    assert issues == [], f'没有学习卡数据时不该报问题，实际：{issues}'


def test_lint_learn_rule_reports_invalid_card(tmp_path):
    root = _make_repo(tmp_path, 'v1.9', cards={'a': _valid_learn(objectives=['只有一条'])})
    issues = lint._lint_learn(root, 'v1.9', 'error')
    assert len(issues) == 1, f'非法学习卡应报一条，实际：{issues}'
    assert 'objectives' in issues[0].message, f'报错要说清问题，实际：{issues[0].message}'
    assert issues[0].file.endswith('00-a.md'), f'报错要带源稿路径，实际：{issues[0].file}'
    assert 'a' in issues[0].message, f'报错要带章 id，实际：{issues[0].message}'


def test_lint_learn_rule_reports_prereq_cycle(tmp_path):
    root = _make_repo(tmp_path, 'v1.9', cards={
        'a': _valid_learn(prereq=['b']),
        'b': _valid_learn(prereq=['a']),
    })
    issues = lint._lint_learn(root, 'v1.9', 'error')
    assert any('成环' in i.message for i in issues), f'应报先修成环，实际：{issues}'


# ------------------------------------------------------------ build 集成

def _build_root(tmp_path):
    """造一个能跑 bookkit.build() 的最小仓库根（模板 + 篇 + 章）。"""
    src = tmp_path / 'source' / 'v1.9'
    (src / 'template').mkdir(parents=True, exist_ok=True)
    (src / 'template' / 'shell.html').write_text(
        '<html><head><title>{{TITLE}} {{VERSION}}</title></head>'
        '<body>{{TOC}}{{BODY}}</body></html>', encoding='utf-8')
    (src / 'parts').mkdir(parents=True, exist_ok=True)
    (src / 'parts' / 'p0.md').write_text('篇前言。\n', encoding='utf-8')
    return tmp_path


def test_build_inserts_learn_card_before_body(tmp_path):
    from bookkit import build as B
    root = _build_root(tmp_path)
    _write_book(root, 'source/v1.9', 'v1.9', ['a', 'b'])
    _write_chapter(root, 'source/v1.9', 'a', '00-a.md',
                   learn=_valid_learn(prereq=['b']))
    _write_chapter(root, 'source/v1.9', 'b', '01-b.md')
    html = B.build(root, lang='zh-CN',
                   book_path=root / 'source' / 'v1.9' / 'book.json')['html']
    assert html.count('<section class="learn-card') == 1, \
        '只有写了学习卡的章才该有卡片'
    sec = html.index('<div id="a" class="mb-10 content-section">')
    card = html.index('<section class="learn-card')
    body = html.index('正文一段')
    assert sec < card < body, '学习卡应在本章区块内、正文之前'


def test_build_without_learn_data_has_no_card(tmp_path):
    from bookkit import build as B
    root = _build_root(tmp_path)
    _write_book(root, 'source/v1.9', 'v1.9', ['a', 'b'])
    _write_chapter(root, 'source/v1.9', 'a', '00-a.md')
    _write_chapter(root, 'source/v1.9', 'b', '01-b.md')
    html = B.build(root, lang='zh-CN',
                   book_path=root / 'source' / 'v1.9' / 'book.json')['html']
    assert 'learn-card' not in html, '没有学习卡数据时产物不该出现学习卡'


def test_lint_learn_rule_keeps_unknown_key_as_warning(tmp_path):
    root = _make_repo(tmp_path, 'v1.9', cards={'a': _valid_learn(difficulty=3)})
    issues = lint._lint_learn(root, 'v1.9', 'error')
    assert len(issues) == 1, f'未知键应只报一条，实际：{issues}'
    assert issues[0].severity == 'warn', f'未知键应是 warning，实际：{issues[0].severity}'
