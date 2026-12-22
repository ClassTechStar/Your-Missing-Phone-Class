# -*- coding: utf-8 -*-
"""bookkit.search_index 的用例（方案 §12.1 分词口径 / §12.6 体积与性能硬指标）。

纯函数用例用小样本章跑；体积与性能用例用真实源稿（v1.9 中文 120 章），
索引在 session 级 fixture 里只建一次。
"""
import json
import time
from pathlib import Path

import pytest

from bookkit import content as C
from bookkit import search_index as SI

ROOT = Path(__file__).resolve().parents[1]
SIZE_BUDGET = 2 * 1000 * 1000   # 方案 §12.6：序列化后 < 2MB
P95_BUDGET_MS = 100             # 方案 §12.6：查询 p95 < 100ms


@pytest.fixture(scope='session')
def sample_chapters():
    """小样本：一章中文（含多级小节标题），一章英文。"""
    return [
        {'id': 'di-yi-zhang', 'title': '第一章：先认识这台机器',
         'markdown': (
             '### 第一章：先认识这台机器\n\n'
             '这是一段章导读。\n\n'
             '#### 一、硬件\n\n'
             'SoC 是手机的大脑，芯片里集成了 CPU 与 GPU。\n\n'
             '##### 缓存\n\n'
             '缓存命中率决定手机跟手不跟手。\n\n'
             '#### 二、电池\n\n'
             '电池是消耗品，两三年就明显老化，充电也变慢。\n')},
        {'id': 'di-er-zhang', 'title': '第二章：隐私与安全',
         'markdown': (
             '### 第二章：隐私与安全\n\n'
             '#### 隐私政策\n\n'
             '隐私政策要逐项审阅，权限管理也是门学问。\n')},
    ]


@pytest.fixture(scope='session')
def sample_index(sample_chapters):
    return SI.build_index(sample_chapters, version='v1.9', lang='zh-CN',
                          terms=('隐私政策',))


@pytest.fixture(scope='session')
def real_index():
    """真实源稿（v1.9 中文 120 章）建索引：体积与性能用例共用，构建一次。"""
    chapters = []
    for meta in C.chapters('zh-CN', version='v1.9'):
        data = C.load_chapter(meta['id'], 'zh-CN', 'v1.9')
        if data.get('error'):
            continue
        chapters.append({'id': data['id'], 'title': data.get('title') or meta['title'],
                         'markdown': data.get('markdown') or ''})
    return SI.build_index(chapters, version='v1.9', lang='zh-CN')


# ---------------------------------------------------------------- 结构

def test_index_shape(sample_index):
    """索引是 JSON-able 的倒排结构：chapters + postings。"""
    idx = sample_index
    assert idx['version'] == 'v1.9'
    assert idx['lang'] == 'zh-CN'
    assert set(idx['chapters']) == {'di-yi-zhang', 'di-er-zhang'}
    sec = idx['chapters']['di-yi-zhang']['sections'][0]
    assert set(sec) == {'anchor', 'title', 'text'}
    for term, per_chapter in idx['postings'].items():
        assert isinstance(term, str) and term
        for cid, idxs in per_chapter.items():
            assert cid in idx['chapters']
            assert isinstance(idxs, list) and idxs
            assert all(isinstance(i, int) for i in idxs)
    # 必须能原样序列化（脚本与前端都靠这一条）
    assert json.loads(json.dumps(idx)) == idx


def test_sections_split_by_heading(sample_index):
    """按 #### 切小节：章导读单独一节，##### 子标题并入所属小节。"""
    secs = sample_index['chapters']['di-yi-zhang']['sections']
    titles = [s['title'] for s in secs]
    assert titles[0] == '第一章：先认识这台机器'     # #### 之前的章导读
    assert '一、硬件' in titles
    assert '二、电池' in titles
    assert '缓存' not in titles                    # ##### 不单独成节
    hardware = secs[titles.index('一、硬件')]
    assert '缓存命中率' in hardware['text']        # 子标题正文并入上一节


# ---------------------------------------------------------------- 检索

def test_chinese_bigram_query(sample_index):
    """中文按二元组命中：二元组命中 + 未命中时整词短语加成也能找到。"""
    hits = SI.search(sample_index, '缓存', limit=10)
    assert hits, '“缓存”应当命中'
    assert any('缓存' in h['section_title'] or '缓存' in h['snippet'] for h in hits)
    hits2 = SI.search(sample_index, '命中率', limit=10)
    assert hits2, '“命中率”应当命中（命中/中率 两个二元组）'


def test_english_word_query(sample_index):
    """英文按词命中并小写化；长度 < 2 的纯 ASCII 词被丢弃。"""
    hits = SI.search(sample_index, 'SoC', limit=10)
    assert hits, '“SoC”应当命中'
    assert any('soc' in h['snippet'].lower() for h in hits)
    assert 'soc' in sample_index['postings']
    assert 'a' not in sample_index['postings']
    # the/and 属于停用词，不进索引
    assert 'the' not in sample_index['postings']


def test_glossary_whole_term_hit(sample_index):
    """术语表优先：术语整词单独建一条倒排。"""
    assert '隐私政策' in sample_index['postings'], '术语整词应单独建一条'
    per = sample_index['postings']['隐私政策']
    assert 'di-er-zhang' in per
    hits = SI.search(sample_index, '隐私政策', limit=10)
    assert hits
    assert hits[0]['cid'] == 'di-er-zhang'
    # 整词命中的分数高于普通二元组
    whole = SI.search(sample_index, '隐私政策', limit=10)[0]['score']
    bigram = SI.search(sample_index, '私政策', limit=10)
    assert whole >= (bigram[0]['score'] if bigram else 0)


def test_single_char_query(sample_index):
    """单字查询：单字倒排命中；单字太常见时回退到含该字的二元组。"""
    hits = SI.search(sample_index, '电', limit=10)
    assert hits, '“电”应当命中'
    assert any('di-yi-zhang' == h['cid'] for h in hits)


def test_no_hit_returns_empty(sample_index):
    """一个词都没命中时返回空列表，不抛异常。"""
    assert SI.search(sample_index, '', limit=10) == []
    assert SI.search(sample_index, '   ', limit=10) == []
    assert SI.search(sample_index, '不存在的词', limit=10) == []
    assert SI.search(sample_index, 'zzzz', limit=10) == []


def test_limit_applies(sample_index):
    """limit 生效：返回条数不超过 limit。"""
    assert len(SI.search(sample_index, '的', limit=1)) <= 1
    assert len(SI.search(sample_index, '缓存', limit=1)) <= 1
    # 非法 limit 退回默认 20，不炸
    assert len(SI.search(sample_index, '缓存', limit=0)) <= 20
    assert len(SI.search(sample_index, '缓存', limit=-3)) <= 20


# ---------------------------------------------------------------- 锚点与 URL

def test_anchor_roundtrip_to_chapter_url(sample_index):
    """章 id → anchor → 分章页 URL 能拼回去。"""
    for cid, chap in sample_index['chapters'].items():
        for sec in chap['sections']:
            assert sec['anchor'].startswith(cid), '锚点要带章 id'
            url = SI.section_url(sample_index, cid, sec['anchor'])
            assert url == 'v1.9/zh-CN/%s.html#%s' % (cid, sec['anchor'])
            assert url.split('#')[0].endswith('/%s.html' % cid)


def test_anchor_stable_across_rebuild(sample_chapters):
    """同一份源稿重建两次，锚点必须一致（--check 幂等的前提）。"""
    a = SI.build_index(sample_chapters, version='v1.9', lang='zh-CN')
    b = SI.build_index(sample_chapters, version='v1.9', lang='zh-CN')
    assert [s['anchor'] for s in a['chapters']['di-yi-zhang']['sections']] == \
           [s['anchor'] for s in b['chapters']['di-yi-zhang']['sections']]
    assert SI.dumps(a) == SI.dumps(b)


# ---------------------------------------------------------------- 体积与性能

def test_real_index_under_2mb(real_index):
    """方案 §12.6 硬指标：真实源稿（v1.9 中文 120 章）的索引 < 2MB。"""
    size = SI.index_size_bytes(real_index)
    meta = real_index['meta']
    print('\n[体积] %d 章 / %d 小节 / %d 词条 / 被索引正文 %d 字 / 序列化 %d 字节（%.2fMB）'
          % (meta['chapter_count'], meta['section_count'], meta['term_count'],
             meta['indexed_chars'], size, size / 1048576))
    assert meta['chapter_count'] == 120
    assert meta['section_count'] > 2000
    assert size < SIZE_BUDGET, '索引 %d 字节，超出 2MB 预算' % size


def test_real_index_query_p95(real_index):
    """方案 §12.6 硬指标：100 次查询 p95 < 100ms。"""
    queries = ['隐私政策', '电池', 'SoC', '刷新率', '卫星通信', '缓存', '侧载', '刷机',
               '权限管理', '双因素认证', 'eSIM', 'NPU', '芯片', '内存', '下载']
    samples = []
    for i in range(100):
        q = queries[i % len(queries)]
        t0 = time.perf_counter()
        SI.search(real_index, q, limit=20)
        samples.append((time.perf_counter() - t0) * 1000)
    samples.sort()
    p50 = samples[49]
    p95 = samples[94]
    print('\n[性能] 100 次查询 p50=%.2fms p95=%.2fms max=%.2fms' % (p50, p95, samples[-1]))
    assert p95 < P95_BUDGET_MS, '查询 p95 %.2fms 超预算' % p95


def test_real_index_has_hits(real_index):
    """真实索引能命中常见词（索引不是空的）。"""
    for q in ('电池', '隐私政策', 'SoC'):
        hits = SI.search(real_index, q, limit=5)
        assert hits, '“%s” 在真实索引里应当有命中' % q
        for h in hits:
            assert h['url'].startswith('v1.9/zh-CN/')
            assert h['snippet']
