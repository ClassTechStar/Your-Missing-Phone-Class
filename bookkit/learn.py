# -*- coding: utf-8 -*-
"""学习卡（learn）数据契约：校验、先修依赖环检测、学习卡 HTML 渲染。

学习卡描述「读者打开这一章先看到什么」：学完能做什么、先修哪几章、
多难、多久、要不要花钱与联网、哪些设备能做、属于哪类问题。
数据落在章节 front matter 既有的 ``extras`` 槽位里——不新增 front matter
顶层键，否则要同时改 20 份语言模板。

    extras: {"learn": {"objectives": ["看懂运行存与存储的区别"],
                       "prereq": ["di-ling-zhang"], "level": 1, "minutes": 25,
                       "costs_money": false, "needs_network": false,
                       "devices": ["android", "ios"], "tags": ["storage"]}}

extras 必须写成**单行 JSON**：``bookkit.content.chapter_meta()`` 用正则取这一行，
多行写法 MCP 通道读不到（解析失败即当作没有 extras）。

约定：
- 纯标准库、只读；校验函数返回 problems 列表、不抛异常（与 bookkit/schema.py 同风格）。
- 文案按语言登记在 CARD_LABELS：未登记语言一律返回空串（不渲染），
  免得中文文案漏进 18 语译文页（lint 的 residual 检查会判红）。
"""
import html
import json

# ---- 契约常量 ----
LEARN_DEVICES = ("android", "ios", "harmony")
LEARN_LEVELS = (1, 2, 3)
LEARN_MAX_OBJECTIVES = 4
LEARN_MIN_OBJECTIVES = 2

#: extras.learn 的合法键（顺序即文档顺序）
LEARN_KEYS = ("objectives", "prereq", "level", "minutes",
              "costs_money", "needs_network", "devices", "tags")

#: 未知键提示的固定措辞（lint 据此把这条降级成 warning）
LEARN_UNKNOWN_MARK = "未知键"

# ---- 学习卡文案表（按语言登记；未登记语言不渲染） ----
CARD_LABELS = {
    "zh-CN": {
        "title": "学习卡",
        "objectives": "本章目标",
        "prereq": "先修",
        "level": "难度",
        "minutes": "预计时长",
        "costs_money": "需要付费",
        "needs_network": "需要联网",
        "devices": "适用设备",
        "tags": "分类",
        # 难度星号放在文案表里，渲染逻辑不硬编码
        "levels": {1: "★", 2: "★★", 3: "★★★"},
        "minutes_unit": "分钟",
        "yes": "是",
        "no": "否",
        "device_names": {"android": "安卓", "ios": "iOS", "harmony": "鸿蒙"},
    },
}

# ---- 学习卡样式钩子（只用模板里已编译好的工具类，不写内联 style） ----
CARD_CLASS = ("learn-card mb-4 rounded-lg border border-gray-200 bg-gray-50 p-4 "
              "text-sm dark:bg-gray-800 dark:border-gray-700")
CARD_TITLE_CLASS = "learn-card-title font-semibold text-gray-700 dark:text-gray-300"
CARD_DL_CLASS = "learn-card-fields mt-2 grid grid-cols-2 gap-2"
CARD_DT_CLASS = "learn-card-key font-medium text-gray-600 dark:text-gray-400"
CARD_DD_CLASS = "learn-card-value text-gray-700 dark:text-gray-300"
CARD_UL_CLASS = "learn-card-list list-disc pl-4"
CARD_LINK_CLASS = "learn-card-link text-primary hover:underline"


def parse_extras(raw) -> dict | None:
    """把 front matter 里的 extras JSON 文本解析成 dict；不是对象或解析失败返回 None。"""
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        data = json.loads(raw)
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def chapter_learn(meta) -> dict | None:
    """从章节元数据里取 learn 数据；没有或不是 dict 返回 None。

    meta 既可以是 content.chapter_meta() 的返回（extras 已是 dict），
    也可以是 markdown.split_front_matter() 的返回（extras 还是 JSON 文本），
    两种都认。
    """
    if not isinstance(meta, dict):
        return None
    extras = parse_extras(meta.get("extras"))
    if extras is None:
        return None
    learn = extras.get("learn")
    return learn if isinstance(learn, dict) else None


def learn_problems(extras, *, chapter_ids, label, chapter_id=None) -> list:
    """按章校验 extras 里的 learn 数据；没有 learn 数据返回空列表。

    这是 lint 那条规则与单元测试共用的判定入口：
    extras 里没有 learn 键 → 什么都不报（向后兼容：今天没有任何章填学习卡）。
    """
    extras = parse_extras(extras)
    if not isinstance(extras, dict) or "learn" not in extras:
        return []
    learn = extras.get("learn")
    if not isinstance(learn, dict):
        return [f"{label}: learn 必须是对象（实际 {type(learn).__name__}）"]
    return validate_learn(learn, chapter_ids=chapter_ids, label=label,
                          chapter_id=chapter_id)


def validate_learn(learn, *, chapter_ids, label, chapter_id=None) -> list:
    """校验一章的 learn 数据，返回问题列表（风格对齐 bookkit/schema.py）。

    chapter_ids：全书已知章 id 集合（用于验证 prereq 存在性）。
    label：显示用标签（lint 传「章 id（源稿相对路径）」）。
    chapter_id：本章 id（用于验证 prereq 不含自己）；缺省时若 label 本身
    就是一个已知章 id，则按 label 判定。
    """
    problems = []
    if not isinstance(learn, dict):
        return [f"{label}: learn 必须是对象（实际 {type(learn).__name__}）"]

    ids = set(chapter_ids or ())
    own = chapter_id if chapter_id is not None else (label if label in ids else None)

    unknown = sorted(k for k in learn if k not in LEARN_KEYS)
    if unknown:
        problems.append(f"{label}: learn {LEARN_UNKNOWN_MARK} {unknown}"
                        f"（可用键：{', '.join(LEARN_KEYS)}）")

    # objectives：2–4 条非空字符串
    objectives = learn.get("objectives")
    if objectives is None:
        problems.append(f"{label}: 缺 objectives（本章目标，"
                        f"{LEARN_MIN_OBJECTIVES}–{LEARN_MAX_OBJECTIVES} 条）")
    elif not isinstance(objectives, list):
        problems.append(f"{label}: objectives 必须是数组（实际 {type(objectives).__name__}）")
    else:
        if not (LEARN_MIN_OBJECTIVES <= len(objectives) <= LEARN_MAX_OBJECTIVES):
            problems.append(f"{label}: objectives {len(objectives)} 条，"
                            f"期望 {LEARN_MIN_OBJECTIVES}–{LEARN_MAX_OBJECTIVES} 条")
        for i, item in enumerate(objectives):
            if not isinstance(item, str) or not item.strip():
                problems.append(f"{label}: objectives[{i}] 必须是非空字符串（实际 {item!r}）")

    # prereq：已存在的章 id，且不含自己
    prereq = learn.get("prereq")
    if prereq is None:
        problems.append(f"{label}: 缺 prereq（先修章 id 列表，没有先修写空数组）")
    elif not isinstance(prereq, list):
        problems.append(f"{label}: prereq 必须是数组（实际 {type(prereq).__name__}）")
    else:
        for item in prereq:
            if not isinstance(item, str) or not item.strip():
                problems.append(f"{label}: prereq 含非法条目 {item!r}（应为章 id 字符串）")
            elif item not in ids:
                problems.append(f"{label}: prereq 引用了不存在的章 {item!r}")
            elif own is not None and item == own:
                problems.append(f"{label}: prereq 引用了自己 {item!r}"
                                f"（本章不能把自己列为先修）")

    # level：1/2/3
    level = learn.get("level")
    if level is None:
        problems.append(f"{label}: 缺 level（难度 1/2/3）")
    elif isinstance(level, bool) or not isinstance(level, int) or level not in LEARN_LEVELS:
        problems.append(f"{label}: level 非法 {level!r}（应为 {'/'.join(map(str, LEARN_LEVELS))}）")

    # minutes：正整数
    minutes = learn.get("minutes")
    if minutes is None:
        problems.append(f"{label}: 缺 minutes（预计阅读+练习时长，正整数）")
    elif isinstance(minutes, bool) or not isinstance(minutes, int) or minutes <= 0:
        problems.append(f"{label}: minutes 非法 {minutes!r}（应为正整数）")

    # costs_money / needs_network：布尔声明
    for key in ("costs_money", "needs_network"):
        value = learn.get(key)
        if value is None:
            problems.append(f"{label}: 缺 {key}（应为布尔值）")
        elif not isinstance(value, bool):
            problems.append(f"{label}: {key} 必须是布尔值（实际 {value!r}）")

    # devices：枚举子集
    devices = learn.get("devices")
    if devices is None:
        problems.append(f"{label}: 缺 devices（适用设备列表）")
    elif not isinstance(devices, list):
        problems.append(f"{label}: devices 必须是数组（实际 {type(devices).__name__}）")
    else:
        for item in devices:
            if item not in LEARN_DEVICES:
                problems.append(f"{label}: devices 含未知设备 {item!r}"
                                f"（可用：{', '.join(LEARN_DEVICES)}）")

    # tags：字符串列表
    tags = learn.get("tags")
    if tags is None:
        problems.append(f"{label}: 缺 tags（分类标签列表）")
    elif not isinstance(tags, list):
        problems.append(f"{label}: tags 必须是数组（实际 {type(tags).__name__}）")
    else:
        for i, item in enumerate(tags):
            if not isinstance(item, str) or not item.strip():
                problems.append(f"{label}: tags[{i}] 必须是非空字符串（实际 {item!r}）")

    return problems


def find_prereq_cycles(learn_by_chapter) -> list:
    """在「章 id → 先修列表」映射上找环，返回环路径列表（DFS + 三色标记）。

    环路径是首尾相接的闭路，例如 ["a", "b", "a"] 表示 a→b→a。
    指向没有 learn 数据的章视为叶子（不成环），悬空引用由 validate_learn 负责。
    """
    graph = {}
    for cid, prereq in (learn_by_chapter or {}).items():
        items = prereq if isinstance(prereq, list) else []
        graph[cid] = [p for p in items if isinstance(p, str)]

    color = {}          # 0=未访问 1=在栈上 2=已完成
    cycles = []
    seen = set()

    def dfs(node, stack):
        color[node] = 1
        stack.append(node)
        for nxt in graph.get(node, ()):
            if nxt not in graph:
                continue
            state = color.get(nxt, 0)
            if state == 0:
                dfs(nxt, stack)
            elif state == 1:
                cycle = stack[stack.index(nxt):] + [nxt]
                key = tuple(sorted(set(cycle)))
                if key not in seen:
                    seen.add(key)
                    cycles.append(cycle)
        stack.pop()
        color[node] = 2

    for cid in graph:
        if color.get(cid, 0) == 0:
            dfs(cid, [])
    return cycles


def _str_list(value) -> list:
    """取字符串列表；不是列表返回空列表（渲染只认能安全显示的项）。"""
    if not isinstance(value, list):
        return []
    return [v for v in value if isinstance(v, str) and v.strip()]


def _esc(text: str, quote: bool = False) -> str:
    """HTML 转义（属性值用 quote=True）。"""
    return html.escape(str(text), quote=quote)


def _ul(items, labels=None) -> str:
    """渲染无序列表（列表项已转义）。"""
    lis = "".join(f"<li>{item}</li>" for item in items)
    return f'<ul class="{CARD_UL_CLASS}">{lis}</ul>'


def card_html(learn, *, lang: str) -> str:
    """渲染学习卡 HTML；该语言没有登记文案时返回空串（不渲染）。

    不渲染比渲染半中文更安全：18 语译文页里混进汉字会被 lint 的
    residual 检查判红，宁可这一版只有中文站有学习卡。
    """
    labels = CARD_LABELS.get(lang)
    if not labels or not isinstance(learn, dict):
        return ""

    rows = []

    objectives = _str_list(learn.get("objectives"))
    if objectives:
        rows.append((labels["objectives"],
                     _ul([_esc(o) for o in objectives])))

    prereq = _str_list(learn.get("prereq"))
    if prereq:
        lis = "".join(
            f'<li><a class="{CARD_LINK_CLASS}" href="#{_esc(p, True)}">{_esc(p)}</a></li>'
            for p in prereq)
        rows.append((labels["prereq"], f'<ul class="{CARD_UL_CLASS}">{lis}</ul>'))

    level = learn.get("level")
    if isinstance(level, int) and not isinstance(level, bool) and level in labels["levels"]:
        rows.append((labels["level"], _esc(labels["levels"][level])))

    minutes = learn.get("minutes")
    if isinstance(minutes, int) and not isinstance(minutes, bool) and minutes > 0:
        rows.append((labels["minutes"],
                     _esc(f"{minutes} {labels['minutes_unit']}")))

    for key in ("costs_money", "needs_network"):
        value = learn.get(key)
        if isinstance(value, bool):
            rows.append((labels[key], _esc(labels["yes"] if value else labels["no"])))

    devices = _str_list(learn.get("devices"))
    if devices:
        names = labels.get("device_names") or {}
        rows.append((labels["devices"],
                     _ul([_esc(names.get(d, d)) for d in devices])))

    tags = _str_list(learn.get("tags"))
    if tags:
        rows.append((labels["tags"], _ul([_esc(t) for t in tags])))

    if not rows:
        return ""

    body = "\n".join(
        f'<dt class="{CARD_DT_CLASS}">{_esc(key)}</dt>\n'
        f'<dd class="{CARD_DD_CLASS}">{value}</dd>'
        for key, value in rows)
    title = _esc(labels["title"])
    return (f'<section class="{CARD_CLASS}" aria-label="{_esc(labels["title"], True)}">\n'
            f'<h2 class="{CARD_TITLE_CLASS}">{title}</h2>\n'
            f'<dl class="{CARD_DL_CLASS}">\n{body}\n</dl>\n'
            f'</section>')
