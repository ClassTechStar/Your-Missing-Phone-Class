# -*- coding: utf-8 -*-
"""S9 共享阅读器：模板占位符、字符串表完整性与构建注入的边界用例。"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / 'source' / 'shared'
TEMPLATES = sorted(ROOT.glob('source/**/template/shell.html'))
LANGS = ['ar', 'de', 'el', 'en', 'es', 'fr', 'he', 'id', 'it', 'ja',
         'ko', 'lzh', 'ms', 'pt', 'ru', 'th', 'yue', 'zh-CN', 'zh-TW']

RE_R = re.compile(r'__R\[(\d+)\]')
RE_T = re.compile(r'__T\((\d+)\)')


def test_templates_only_use_placeholder():
    assert len(TEMPLATES) == 20
    for tpl in TEMPLATES:
        raw = tpl.read_text(encoding='utf-8')
        rel = tpl.relative_to(ROOT).as_posix()
        assert raw.count('{{READER_JS}}') == 1, rel
        assert '{{READER_I18N}}' not in raw, f'{rel} 不应单独放置 I18N 占位符'
        # 主脚本已外置：模板里不应再出现阅读器的持久化键
        assert 'phoneCourse_bookmarks' not in raw, f'{rel} 仍内联主脚本'


def test_template_size_budget():
    for tpl in TEMPLATES:
        size = tpl.stat().st_size
        assert size < 400 * 1024, f'{tpl.relative_to(ROOT)} {size}B 超过 400KB'


def test_reader_references_within_i18n_tables():
    js = (SHARED / 'reader.js').read_text(encoding='utf-8')
    rmax = max(int(n) for n in RE_R.findall(js))
    tmax = max(int(n) for n in RE_T.findall(js))
    for lang in LANGS + ['zh-CN-v1.9']:
        path = SHARED / 'reader-i18n' / f'{lang}.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        assert len(data['r']) > rmax, f'{lang}: r={len(data["r"])} <= 引用 {rmax}'
        assert len(data['t']) > tmax, f'{lang}: t={len(data["t"])} <= 引用 {tmax}'
        assert all(isinstance(v, str) for v in data['r'])
        assert all(isinstance(parts, list) for parts in data['t'])


def test_reader_prelude_keeps_strict_mode():
    js = (SHARED / 'reader.js').read_text(encoding='utf-8')
    assert "'use strict'" in js
    assert '{{READER_I18N}}' in js
    # __T 按“数组实参”调用，辅助函数必须按数组取值
    assert 'function (args)' in js


def test_build_inlines_runtime_and_language_strings(tmp_path):
    from bookkit import build as B

    out = tmp_path / 'zh-CN.html'
    result = B.build(ROOT, 'zh-CN', out)
    html = result['html']
    assert '{{READER_JS}}' not in html
    assert '{{READER_I18N}}' not in html
    assert 'phoneCourse_bookmarks' in html
    # 中文页应注入中文串，而不是英文兜底
    assert '收藏此章节' in html
    assert 'Bookmark this chapter' not in html
