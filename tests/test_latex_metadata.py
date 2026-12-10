# -*- coding: utf-8 -*-
"""P2-1/P2-2：LaTeX PDF 元数据生成化与编译脚本门禁。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

import consistency_lint as LINT  # noqa: E402


class TestLatexMetadata:
    def test_subject_uses_total_sections(self, tmp_path):
        from bookkit import latex as L
        L.build(ROOT, tmp_path / 'tex', 'zh-CN')
        main = (tmp_path / 'tex' / 'main.tex').read_text(encoding='utf-8')
        book = json.loads((ROOT / 'source' / 'book.json').read_text(encoding='utf-8'))
        n_total = len(book['chapters'])
        n_ap = sum(1 for c in book['chapters'] if c.get('kind') == 'appendix')
        assert f'pdfsubject={{{n_total} chapters ({n_ap} appendices) · ' in main
        assert 'pdfkeywords={' in main

    def test_lint_accepts_current_metadata(self):
        failures = []
        LINT.check_latex_meta(failures)
        assert failures == []

    def test_lint_rejects_formula_drift(self, tmp_path, monkeypatch):
        (tmp_path / 'latex' / 'zh-CN').mkdir(parents=True)
        (tmp_path / 'source').mkdir()
        (tmp_path / 'source' / 'book.json').write_text(
            (ROOT / 'source' / 'book.json').read_text(encoding='utf-8'),
            encoding='utf-8')
        (tmp_path / 'latex' / 'zh-CN' / 'main.tex').write_text(
            r'\hypersetup{pdfsubject={99 chapters (8 appendices) · 11 parts},'
            r'pdfkeywords={x}}', encoding='utf-8')
        monkeypatch.setattr(LINT, 'ROOT', tmp_path)
        failures = []
        LINT.check_latex_meta(failures)
        assert failures and '章数' in failures[0]


class TestBuildPdfs:
    def test_portable_root_and_gates(self):
        s = (ROOT / 'scripts' / 'build_pdfs.sh').read_text(encoding='utf-8')
        assert 'C:/Users/' not in s
        assert 'dirname "$0"' in s
        assert '^! ' in s and 'Rerun' in s
        assert 'pass' in s and '-le 3' in s
