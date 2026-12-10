# -*- coding: utf-8 -*-
"""P3-5：行为类宣称门禁能识别过期说法。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bookkit import claims as CL  # noqa: E402


def test_forbidden_behavior_claim_detected():
    rx = [r for r, _ in CL.BEHAVIOR_FORBIDDEN]
    assert any(r.search('入口（按浏览器语言跳转）') for r in rx)
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    assert not any(r.search(readme) for r in rx)
