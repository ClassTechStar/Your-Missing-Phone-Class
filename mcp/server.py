#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《你缺失的那门手机课》结构 MCP 服务器（stdio JSON-RPC，零依赖）。

让 AI 客户端（Claude Code / Claude Desktop 等）直连查询本书结构：
- list_parts / list_chapters / get_chapter / search / stats

用法（Claude Code）：
    claude mcp add phoneclass -- python mcp/server.py
或写入 .mcp.json：
    {"mcpServers": {"phoneclass": {"command": "python", "args": ["mcp/server.py"]}}}

协议：MCP（initialize / tools/list / tools/call），标准输入输出 JSON-RPC。
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bookkit import content as C  # noqa: E402  （P1-1：数据访问统一走门面）

TOOLS = [
    {
        "name": "list_parts",
        "description": "列出全书分篇（篇名与章节范围）；version 可选 v1.8（默认，19 语言版）/ v1.9（最新中文版）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "version": {"type": "string", "description": "默认 v1.8；传 v1.9 查最新中文版"},
            },
        },
    },
    {
        "name": "list_chapters",
        "description": "列出章节（可按篇 part_id 过滤；返回 id/序号/篇/标题/文件）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "part": {"type": "string",
                         "description": "篇 id（如 ji-chu-pian / ai-biancheng-pian / fu-lu）"},
                "version": {"type": "string", "description": "默认 v1.8；传 v1.9 查最新中文版"},
            },
        },
    },
    {
        "name": "get_chapter",
        "description": "读取一章正文（Markdown 源稿）。chapter_id 可传章节 id、''第20章'' 或 ''20''；lang 可选，默认 zh-CN；version 默认 v1.8，传 v1.9 读最新中文版（371.3 万字深编稿）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "chapter_id": {"type": "string",
                               "description": "章节 id，如 di-san-shi-qi-zhang / fu-lu-a"},
                "lang": {"type": "string", "description": "语言代码（默认 zh-CN）"},
                "version": {"type": "string", "description": "默认 v1.8；传 v1.9 读最新中文版"},
            },
            "required": ["chapter_id"],
        },
    },
    {
        "name": "search",
        "description": "全文检索章节标题（OR 匹配 + 相关度排序，自然语言查询如''Termux 附录''可用）。设 in_body=true 同时检索正文",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "lang": {"type": "string", "description": "默认 zh-CN"},
                "version": {"type": "string", "description": "默认 v1.8；传 v1.9 检索最新中文版"},
                "in_body": {"type": "boolean",
                            "description": "同时检索正文（默认仅标题）"},
                "max_results": {"type": "integer", "minimum": 1, "maximum": 200,
                                "default": 20,
                                "description": "最多返回章节数（默认 20，防止一次拉全量）"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "stats",
        "description": "全书统计（语言数/章节数/篇数/PDF 版本）",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

# ---------------------------------------------------------------- 数据访问

# 中文序号 → 阿拉伯数字（用于「第20章」「第二十章」这类查询）
CN_NUM = {'零': 0, '〇': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5,
          '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}


def _cn_to_int(s):
    """中文数字转整数：十/十一/二十/二十一/一百。无法解析返回 None。

    同时接受「第20章」「第二十章」「20」这类带前后缀的写法。
    """
    if not s:
        return None
    s = str(s).strip()
    m = re.fullmatch(r'第\s*([零〇一二两三四五六七八九十百\d]+)\s*章', s)
    if m:
        s = m.group(1)
    else:
        # 「第二十章附」这类带后缀的写法：取出其中的「第X章」部分
        m = re.search(r'第\s*([零〇一二两三四五六七八九十百\d]+)\s*章', s)
        if m:
            s = m.group(1)
    if not s:
        return None
    if s.isdigit():
        return int(s)
    total, section, num = 0, 0, 0
    for ch in s:
        if ch in CN_NUM:
            d = CN_NUM[ch]
            if d == 10:
                section = (num or 1) * 10
                num = 0
            else:
                num = d
        elif ch == '百':
            section = (num or 1) * 100
            num = 0
        else:
            return None
    return section + num


def _chapter_number(meta):
    """从章节标题（nav）里提取章节序号（阿拉伯数字）。"""
    n = _cn_to_int(meta.get('title') or '')
    return n


def _resolve_chapter_id(raw, lang='zh-CN', version='v1.8'):
    """把 id /「第20章」/「20」解析为章节 id；无法解析返回 None。"""
    raw = str(raw).strip()
    metas = C.chapters(lang=lang, version=version)
    for m in metas:
        if m['id'] == raw:
            return m['id']
    n = _cn_to_int(raw)
    if n is None:
        return None
    for m in metas:
        if _chapter_number(m) == n:
            return m['id']
    # 标题里没有中文序号的版本：按「chapter 类」章节在书中的顺序兜底（第零章=0）
    numbered = [m for m in metas if m['kind'] == 'chapter']
    if 0 <= n < len(numbered):
        return numbered[n]['id']
    return None


# ---------------------------------------------------------------- 工具实现（P1-1：转调 bookkit.content 门面）


def t_list_parts(args):
    ver = args.get('version', 'v1.8')
    parts = C.parts(ver)
    all_chapters = C.chapters(version=ver)
    for part in parts:
        part['chapters'] = [m['id'] for m in all_chapters if m['part'] == part['title']]
    return parts


def t_list_chapters(args):
    return C.chapters(lang=args.get('lang', 'zh-CN'), part=args.get('part'),
                      version=args.get('version', 'v1.8'))


def t_get_chapter(args):
    raw = args.get('chapter_id')
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError('chapter_id 必填，且必须是章节 id、「第20章」或「20」这样的字符串')
    lang = args.get('lang', 'zh-CN')
    version = args.get('version', 'v1.8')
    cid = _resolve_chapter_id(raw, lang, version)
    if cid is None:
        raise ValueError(f'未找到章节：{raw!r}（可用 list_chapters 查询）')
    return C.load_chapter(cid, lang, version)


def t_search(args):
    query = args.get('query')
    if not isinstance(query, str) or not query.strip():
        raise ValueError('query 必填，且必须是非空字符串')
    raw_limit = args.get('max_results', 20)
    if isinstance(raw_limit, bool) or not isinstance(raw_limit, int) \
            or not 1 <= raw_limit <= 200:
        raise ValueError('max_results 必须是 1–200 的整数')
    return {'query': query, 'lang': args.get('lang', 'zh-CN'),
            'hits': C.search(query, args.get('lang', 'zh-CN'),
                             bool(args.get('in_body', False)),
                             args.get('version', 'v1.8'), raw_limit)}


def t_stats(_):
    st = C.stats()
    st['pdf_releases'] = ['latex-pdf-v1.8-final', 'latex-pdf-v1.7',
                          'latex-pdf-v1.6', 'latex-pdf-v1.5']
    st['versions'] = {'v1.8': C.stats('v1.8')}
    try:
        st['versions']['v1.9'] = C.stats('v1.9')
    except LookupError:
        st['versions']['v1.9'] = {'available': False}
    return st



IMPL = {'list_parts': t_list_parts, 'list_chapters': t_list_chapters,
        'get_chapter': t_get_chapter, 'search': t_search, 'stats': t_stats}


# ---------------------------------------------------------------- MCP 协议


def send(msg):
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + '\n')
    sys.stdout.flush()


def _tool_error(rid, msg):
    """工具级错误：按 MCP 约定以 isError 结果返回，便于客户端展示而非中断会话。"""
    send({'jsonrpc': '2.0', 'id': rid, 'result': {
        'content': [{'type': 'text', 'text': f'错误：{msg}'}], 'isError': True}})


def handle(req):
    if not isinstance(req, dict):
        send({'jsonrpc': '2.0', 'id': None,
              'error': {'code': -32600, 'message': '请求必须是 JSON 对象'}})
        return
    method = req.get('method')
    rid = req.get('id')
    if method == 'initialize':
        send({'jsonrpc': '2.0', 'id': rid, 'result': {
            'protocolVersion': '2024-11-05',
            'capabilities': {'tools': {}},
            'serverInfo': {'name': 'phoneclass', 'version': '1.0.0'},
        }})
    elif method == 'notifications/initialized':
        pass
    elif method == 'tools/list':
        send({'jsonrpc': '2.0', 'id': rid, 'result': {'tools': TOOLS}})
    elif method == 'tools/call':
        params = req.get('params') or {}
        name = params.get('name')
        args = params.get('arguments') or {}
        fn = IMPL.get(name)
        if fn is None:
            send({'jsonrpc': '2.0', 'id': rid,
                  'error': {'code': -32601, 'message': f'unknown tool: {name}'}})
            return
        if not isinstance(args, dict):
            _tool_error(rid, f'{name} 的 arguments 必须是对象')
            return
        try:
            result = fn(args)
            text = json.dumps(result, ensure_ascii=False, indent=1)
            send({'jsonrpc': '2.0', 'id': rid, 'result': {
                'content': [{'type': 'text', 'text': text}]}})
        except (ValueError, LookupError) as e:
            _tool_error(rid, str(e))
        except Exception as e:
            _tool_error(rid, f'{type(e).__name__}: {e}')
    elif method == 'ping':
        send({'jsonrpc': '2.0', 'id': rid, 'result': {}})
    elif rid is not None:
        send({'jsonrpc': '2.0', 'id': rid,
              'error': {'code': -32601, 'message': f'unknown method: {method}'}})


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            send({'jsonrpc': '2.0', 'id': None,
                  'error': {'code': -32700, 'message': 'JSON 解析失败'}})
            continue
        try:
            handle(req)
        except Exception as e:  # 兜底：单条请求异常不影响整个会话
            rid = req.get('id') if isinstance(req, dict) else None
            send({'jsonrpc': '2.0', 'id': rid,
                  'error': {'code': -32603, 'message': f'{type(e).__name__}: {e}'}})


if __name__ == '__main__':
    main()
