# -*- coding: utf-8 -*-
"""S22 共享 LaTeX 版式序言：单一源稿、双管线接入与宏接口。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREAMBLE = ROOT / 'latex' / '_preamble.tex'


def test_shared_preamble_exists_and_has_no_document_class():
    text = PREAMBLE.read_text(encoding='utf-8')
    body = '\n'.join(l for l in text.splitlines() if not l.lstrip().startswith('%'))
    assert r'\documentclass' not in body, '序言由管线装载 documentclass'
    for macro in (r'\bookchapter', r'\bookchapterone', r'\bookpart',
                  r'\chapterintro', r'\chapterintrolabel'):
        assert macro in text, macro


def test_both_pipelines_input_the_shared_preamble():
    bk = (ROOT / 'bookkit' / 'latex.py').read_text(encoding='utf-8')
    ts = (ROOT / '手机课-LaTeX-PDF' / 'typeset.py').read_text(encoding='utf-8')
    assert r"\input{_preamble.tex}" in bk
    assert r"\input{_preamble.tex}" in ts
    # 两条管线都要把共享序言放到编译目录
    assert "'_preamble.tex'" in bk
    assert "'_preamble.tex'" in ts


def test_bookkit_generates_preamble_copy(tmp_path):
    from bookkit import latex as L

    out = tmp_path / 'tex'
    L.build(ROOT, out, 'zh-CN')
    copy = out / '_preamble.tex'
    assert copy.is_file()
    assert copy.read_bytes() == PREAMBLE.read_bytes()
    main = (out / 'main.tex').read_text(encoding='utf-8')
    assert r'\input{_preamble.tex}' in main
    assert main.count(r'\documentclass') == 1
    assert r'\bookpart{' in main
    chapter = next((out / 'chapters').glob('*.tex'))
    assert r'\bookchapterone{' in chapter.read_text(encoding='utf-8')
