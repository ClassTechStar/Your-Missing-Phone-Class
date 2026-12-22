#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""题库/结构数据 lint（P0-2）：quiz 包清单 + schema 校验，纯标准库。

- quiz/manifest.json：题库包清单（版本/语言清单与实际 JSON 对齐）
- quiz/*.json：schemaVersion 与题目结构（bookkit/schema.validate_quiz）
- source/book.json + source/translations/*/book.json：schema_version
- 弱解析统计（bookkit/quiz.explain_quality）：v1 题库只统计不失败，v2 题库强制合格
失败时写入 quiz/_failures.json（CI artifact 可展示），退出码 1。
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bookkit import schema as S  # noqa: E402
from bookkit import quiz as Q  # noqa: E402

QUIZ_DIR = ROOT / 'quiz'


def weak_explain_report(bank: dict) -> tuple:
    """统计一份题库的解析质量。

    返回 (总题数, 不合格题数, {不合格原因: 题数})。
    口径来自 bookkit.quiz.explain_quality（契约 v2 §8.3 的解析规范）。
    """
    total = 0
    weak = 0
    cats = {}
    for ch in bank.get('chapters') or []:
        if not isinstance(ch, dict):
            continue
        for q in ch.get('questions') or []:
            total += 1
            explain = q.get('explain', '') if isinstance(q, dict) else ''
            ok, why = Q.explain_quality(explain)
            if not ok:
                weak += 1
                cats[why] = cats.get(why, 0) + 1
    return total, weak, cats


def main() -> int:
    problems = []

    # ---- 包清单 ----
    mf_path = QUIZ_DIR / 'manifest.json'
    mf = {}
    if not mf_path.is_file():
        problems.append('quiz/manifest.json 缺失（题库包清单）')
    else:
        try:
            mf = json.loads(mf_path.read_text(encoding='utf-8'))
            for key in ('name', 'version', 'languages'):
                if key not in mf:
                    problems.append(f'manifest 缺 {key!r}')
            langs = mf.get('languages') or []
            if isinstance(langs, str):
                langs = [langs]
            actual = sorted(f.stem for f in QUIZ_DIR.glob('*.json')
                         if f.name not in ('manifest.json', '_failures.json'))
            missing = [l for l in langs if l not in actual]
            extra = [a for a in actual if a not in langs]
            if missing:
                problems.append(f'manifest 声明了不存在的语言题库：{missing}')
            if extra:
                problems.append(f'存在未在 manifest 声明的题库：{extra}')

            # ---- 每个题库必须登记它对齐的书籍版本 ----
            # 章节 id 是书页锚点：题库与书的版本错位，读者点进去就是死链。
            banks = mf.get('banks') or {}
            if not banks:
                problems.append('manifest 缺 banks（每个语言题库必须登记 bookVersion）')
            for lang in langs:
                spec = banks.get(lang)
                if not spec:
                    problems.append(f'manifest.banks 缺语言 {lang} 的登记')
                    continue
                f = QUIZ_DIR / f'{lang}.json'
                if not f.is_file():
                    continue
                try:
                    bank = json.loads(f.read_text(encoding='utf-8'))
                except Exception as e:
                    problems.append(f'{lang}.json 解析失败：{e}')
                    continue
                bv = bank.get('bookVersion')
                if not bv:
                    problems.append(f'{lang}.json 缺 bookVersion（题库必须声明对齐的书籍版本）')
                elif bv != spec.get('bookVersion'):
                    problems.append(
                        f'{lang}.json 的 bookVersion={bv} 与 manifest 登记的 '
                        f'{spec.get("bookVersion")} 不一致')
                nch = len(bank.get('chapters') or [])
                nq = sum(len(c.get('questions') or []) for c in bank.get('chapters') or [])
                if 'chapters' in spec and nch != spec['chapters']:
                    problems.append(f'{lang}.json 章数 {nch} 与 manifest 登记的 '
                                    f"{spec['chapters']} 不一致")
                if 'questions' in spec and nq != spec['questions']:
                    problems.append(f'{lang}.json 题数 {nq} 与 manifest 登记的 '
                                    f"{spec['questions']} 不一致")
                # 题库章节 id 必须真的存在于该版本的书页里
                book_html = ROOT / (spec.get('bookVersion') or '') / f'{lang}.html'
                if book_html.is_file():
                    anchors = set(re.findall(r'id="([^"]+)"',
                                             book_html.read_text(encoding='utf-8')))
                    miss = [c.get('id') for c in bank.get('chapters') or []
                            if c.get('id') not in anchors]
                    if miss:
                        problems.append(
                            f'{lang}.json 有 {len(miss)} 个章节 id 在 '
                            f'{spec.get("bookVersion")}/{lang}.html 里不存在：{miss[:5]}')
        except Exception as e:
            problems.append(f'manifest 解析失败：{e}')

    # ---- 各语言题库 schema ----
    for f in sorted(QUIZ_DIR.glob('*.json')):
        if f.name in ('manifest.json', '_failures.json'):
            continue
        problems.extend(S.validate_quiz_file(f))

    # ---- 弱解析统计（v1 只统计不追溯；v2 强制合格）----
    for f in sorted(QUIZ_DIR.glob('*.json')):
        if f.name in ('manifest.json', '_failures.json'):
            continue
        try:
            bank = json.loads(f.read_text(encoding='utf-8'))
        except Exception:
            continue          # JSON 解析失败已由上面的 schema 组报过
        total, weak, cats = weak_explain_report(bank)
        print(f'弱解析题：{f.stem} {total} 题中 {weak} 题不合格')
        for why, n in sorted(cats.items(), key=lambda kv: (-kv[1], kv[0])):
            print(f'  明细：{why} {n} 题')
        if bank.get('schemaVersion') == 2 and weak:
            problems.append(
                f'{f.stem}.json 有 {weak} 题解析不合格（v2 题库强制要求解析含理由）')

    # ---- 失败留痕 ----
    out = ROOT / 'quiz' / '_failures.json'
    if problems:
        out.write_text(json.dumps({'problems': problems}, ensure_ascii=False, indent=1),
                       encoding='utf-8', newline='\n')
        print(f'✗ quiz lint：{len(problems)} 条问题')
        for pr in problems:
            print('   -', pr)
        return 1
    if out.exists():
        out.unlink()
    print('✓ quiz lint：全部通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
