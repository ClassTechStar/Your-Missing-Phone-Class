# -*- coding: utf-8 -*-
"""P2-4：MCP 正文检索按 mtime 缓存，并限制返回章节数。"""
import importlib.util
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bookkit import content as C  # noqa: E402


def _load_mcp():
    path = ROOT / 'mcp' / 'server.py'
    spec = importlib.util.spec_from_file_location('phoneclass_mcp_server', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_text_cache_invalidates(tmp_path):
    C._read_text.cache_clear()
    p = tmp_path / 'x.md'
    p.write_text('第一版', encoding='utf-8')
    assert C.read_text(p) == '第一版'
    p.write_text('第二版', encoding='utf-8')
    st = p.stat()
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    assert C.read_text(p) == '第二版'
    C._read_text.cache_clear()


def test_search_max_results():
    hits = C.search('的', version='v1.9', in_body=True, max_results=3)
    assert 0 < len(hits) <= 3
    assert C.search('   ', version='v1.9') == []


def test_mcp_passes_and_validates_limit(monkeypatch):
    server = _load_mcp()
    seen = {}

    def fake(query, lang='zh-CN', in_body=False, version='v1.8', limit=20):
        seen['limit'] = limit
        return []

    monkeypatch.setattr(server.C, 'search', fake)
    out = server.t_search({'query': '手机', 'max_results': 5})
    assert out['hits'] == [] and seen['limit'] == 5
    for bad in (0, 201, True, '10'):
        with pytest.raises(ValueError):
            server.t_search({'query': '手机', 'max_results': bad})
