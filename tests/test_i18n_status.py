# -*- coding: utf-8 -*-
"""translation_status / render_status_markdown 的边界用例（方案 §13.2）。

重点守住两条：
  1. 四种状态（人工审校 / 待译 / 翻译中 / 机翻）判定稳定；
  2. 机翻永远不会被说成「人工审校」——口径漂移的重灾区。
"""
import json

import pytest

from bookkit.i18n import render_status_markdown, translation_status
from bookkit.manifest import load_manifest

# 基线章清单故意用非字母序：缺章必须按 book.json 顺序，不是按 id 排序
BASE_IDS = ['gamma', 'alpha', 'beta']
BASE_FILES = {
    'gamma': 'chapters/00-gamma.md',
    'alpha': 'chapters/01-alpha.md',
    'beta': 'chapters/02-beta.md',
}

# 各语言的质量声明（写法照抄 manifest/languages.json）
QUALITY = {
    'zh-CN': {'stars': '★★★★★', 'label': '人工审校版', 'note': '作者逐章审校'},
    'en': {'stars': '★★', 'label': '机器翻译版，质量不承诺',
           'note': '机器翻译 + 术语表统一，未做逐章人工校对'},
    'ja': {'stars': '★★', 'label': '机器翻译版，质量不承诺',
           'note': '机器翻译 + 术语表统一，未做逐章人工校对'},
    'de': {'stars': '★★★★', 'label': '人工审校版', 'note': '人工审校：逐章重写'},
    'ko': {'stars': '★', 'label': '机器翻译版，质量不承诺', 'note': '还没开始翻'},
}


def _write_book(base, ids, files, version='v1.8', lang='zh-CN'):
    """写一个基线 book.json 和它的章文件。"""
    chapters = [{'id': i, 'file': files[i]} for i in ids]
    base.mkdir(parents=True, exist_ok=True)
    (base / 'book.json').write_text(json.dumps({
        'schema_version': 1, 'version': version, 'lang': lang,
        'title': '测试书', 'parts': [], 'chapters': chapters,
    }, ensure_ascii=False), encoding='utf-8')
    for i in ids:
        p = base / files[i]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('# %s\n' % i, encoding='utf-8')


def _write_lang(base, lang, present_ids, files, version='v1.8'):
    """写一个译文目录：book.json 登记全部章，但只有 present_ids 里的章落地。"""
    chapters = [{'id': i, 'file': files[i]} for i in BASE_IDS]
    base.mkdir(parents=True, exist_ok=True)
    (base / 'book.json').write_text(json.dumps({
        'schema_version': 1, 'version': version, 'lang': lang,
        'title': lang, 'parts': [], 'chapters': chapters,
    }, ensure_ascii=False), encoding='utf-8')
    for i in present_ids:
        p = base / files[i]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('# %s\n' % i, encoding='utf-8')


@pytest.fixture()
def fake_repo(tmp_path):
    """造一个假仓库：3 章基线 + 5 个语言。

    zh-CN 基线 3/3（人工审校版）｜en 3/3（机翻）｜ja 1/3（翻译中）
    de 3/3（label 声明人工审校）｜ko 一章没落地（待译）
    """
    langs = {}
    for code, q in QUALITY.items():
        langs[code] = {
            'name': '语言-' + code, 'html_lang': code, 'og_locale': code,
            'dir': 'ltr', 'script': 'Latn', 'priority': len(langs) + 1,
            'quality': q,
        }
    manifest = {
        'schema_version': 2,
        'description': '测试用清单',
        'default_version': 'v1.8',
        'languages': langs,
        'versions': {
            'v1.8': {'baseline': 'zh-CN', 'expect_sections': 3,
                     'checks': {'coverage': 'error'}},
            'v1.9': {'baseline': 'zh-CN', 'checks': {'coverage': 'error'}},
        },
    }
    (tmp_path / 'manifest').mkdir(parents=True, exist_ok=True)
    (tmp_path / 'manifest' / 'languages.json').write_text(
        json.dumps(manifest, ensure_ascii=False), encoding='utf-8')

    # 基线：v1.8 的中文源稿在 source/ 根下，v1.9 在 source/v1.9/
    _write_book(tmp_path / 'source', BASE_IDS, BASE_FILES)
    _write_book(tmp_path / 'source' / 'v1.9', BASE_IDS, BASE_FILES, version='v1.9')

    trans = tmp_path / 'source' / 'translations'
    _write_lang(trans / 'en', 'en', BASE_IDS, BASE_FILES)      # 全译完 → 机翻
    _write_lang(trans / 'ja', 'ja', ['alpha'], BASE_FILES)     # 译一半 → 翻译中
    _write_lang(trans / 'de', 'de', BASE_IDS, BASE_FILES)      # 全译完但声明人工审校
    # ko 目录整个不建 → 待译
    return tmp_path


def test_states_four_kinds(fake_repo):
    """四种状态判定：人工审校 / 待译 / 翻译中 / 机翻。"""
    mf = load_manifest(fake_repo)
    states = {c: i['state'] for c, i in translation_status(mf, 'v1.8')['languages'].items()}
    assert states['zh-CN'] == '人工审校'   # 基线，label 明写人工审校
    assert states['de'] == '人工审校'     # 译文里 label 明写人工审校
    assert states['en'] == '机翻'         # 全译完，但来源是机翻
    assert states['ja'] == '翻译中'       # 只译了 1/3
    assert states['ko'] == '待译'         # 一章都没落地


def test_chapter_counts(fake_repo):
    """章数按基线算，落地章数按实际文件算。"""
    mf = load_manifest(fake_repo)
    langs = translation_status(mf, 'v1.8')['languages']
    assert langs['ja']['chapters_total'] == 3
    assert langs['ja']['chapters_present'] == 1
    assert langs['en']['chapters_present'] == 3
    assert langs['ko']['chapters_present'] == 0


def test_missing_follows_book_json_order(fake_repo):
    """缺章按 book.json 顺序，不是按 id 排序。"""
    mf = load_manifest(fake_repo)
    langs = translation_status(mf, 'v1.8')['languages']
    # 基线顺序是 gamma, alpha, beta；ja 只有 alpha 落地
    assert langs['ja']['missing'] == ['gamma', 'beta']
    assert langs['ko']['missing'] == ['gamma', 'alpha', 'beta']


def test_translation_of_other_version_not_counted(fake_repo):
    """v1.8 的译文不算 v1.9 的进度。"""
    mf = load_manifest(fake_repo)
    langs = translation_status(mf, 'v1.9')['languages']
    assert langs['zh-CN']['chapters_present'] == 3
    assert langs['zh-CN']['state'] == '人工审校'
    assert langs['en']['chapters_present'] == 0
    assert langs['en']['state'] == '待译'
    assert langs['en']['missing'] == ['gamma', 'alpha', 'beta']


def test_render_contains_names_states_and_gaps(fake_repo):
    """渲染结果要含语言名、状态标签与缺章清单。"""
    mf = load_manifest(fake_repo)
    text = render_status_markdown(translation_status(mf, 'v1.8'))
    assert '语言-en' in text
    assert '机翻' in text
    assert '人工审校' in text
    assert '翻译中' in text
    assert '待译' in text
    assert '`gamma`' in text          # 逐章明细里的章 id
    assert '语言-ko' in text          # 缺章清单


def test_machine_translation_never_claimed_proofread(fake_repo):
    """机翻不被说成「人工审校」——防止口径漂移。"""
    mf = load_manifest(fake_repo)
    status = translation_status(mf, 'v1.8')
    assert status['languages']['en']['state'] == '机翻'
    rows = [ln for ln in render_status_markdown(status).splitlines()
            if '`en`' in ln and '机翻' in ln]
    assert rows, '汇总表里找不到 en 这一行'
    assert '人工审校' not in rows[0]
    assert '审校' not in rows[0]


def test_render_has_no_generation_date(fake_repo):
    """正文默认不写生成日期：日期每天变会让幂等门禁（--check）每天红。"""
    mf = load_manifest(fake_repo)
    status = translation_status(mf, 'v1.8')
    assert '生成于' not in render_status_markdown(status)
    assert '2026-12-22' in render_status_markdown(status, generated_at='2026-12-22')


def test_fingerprint_only_tracks_structure(fake_repo):
    """改章正文不该让状态表失效；改了落地情况才该失效。"""
    mf = load_manifest(fake_repo)
    before = render_status_markdown(translation_status(mf, 'v1.8'))
    md = fake_repo / 'source' / 'translations' / 'en' / 'chapters' / '00-gamma.md'
    md.write_text('# gamma（改过字）\n', encoding='utf-8')
    after = render_status_markdown(translation_status(mf, 'v1.8'))
    assert before == after
    md.unlink()
    assert render_status_markdown(translation_status(mf, 'v1.8')) != after