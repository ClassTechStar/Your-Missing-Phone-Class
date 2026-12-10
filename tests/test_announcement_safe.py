# -*- coding: utf-8 -*-
"""P2-3：20 份模板的公告文本只走 textContent。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_templates_have_no_innerhtml_sink():
    tpls = sorted(ROOT.glob('source/**/template/shell.html'))
    assert len(tpls) == 20
    for tpl in tpls:
        text = tpl.read_text(encoding='utf-8')
        assert 'bar.innerHTML' not in text, tpl
        assert 'span.textContent = top.text' in text, tpl
