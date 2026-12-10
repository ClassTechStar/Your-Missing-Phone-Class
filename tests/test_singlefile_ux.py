# -*- coding: utf-8 -*-
"""P3-6：13MB 单文件分章版提示与日语题库版本提示。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bookkit import build as B  # noqa: E402
from bookkit import split as S  # noqa: E402


class TestSingleFileHint:
    def test_hint_only_v19(self):
        v18 = B.build(ROOT, 'zh-CN')['html']
        v19 = B.build(ROOT, 'zh-CN',
                      book_path=ROOT / 'source' / 'v1.9' / 'book.json')['html']
        assert 'singlefile-hint' not in v18
        assert 'singlefile-hint' in v19
        assert '分章版' in v19

    def test_split_strips_hint(self):
        sample = '<body><details id="singlefile-hint">提示</details><main>正文</main></body>'
        assert S.RE_SINGLEFILE_HINT.sub('', sample) == '<body><main>正文</main></body>'


class TestQuizJaNotice:
    def test_notice_markup_and_condition(self):
        html = (ROOT / 'quiz.html').read_text(encoding='utf-8')
        assert 'id="quizNotice"' in html
        assert "lang === 'ja'" in html
        assert 'v1.8' in html and 'v1.9' in html
