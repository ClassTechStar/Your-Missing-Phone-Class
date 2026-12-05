#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S9：把 20 份模板的主脚本收敛为一份 reader.js + 每语言字符串表。

做法（可复现，不手改 58KB 脚本）：
1. 以 v1.9 模板的主脚本为规范源，扫描出全部字符串/模板字符串槽位；
2. 用行级 diff 把其余 19 份模板的槽位对齐到规范槽位，生成
   source/shared/reader-i18n/<lang>.json（缺失槽位回退规范文案）；
3. 规范脚本中的槽位替换为 __R[n] / __T(n)([...])，输出 source/shared/reader.js；
4. 模板只保留 <script>{{READER_I18N}}</script><script>{{READER_JS}}</script>，
   由 bookkit build 在渲染时内联，split 仍照常外置为 assets/book.js。

用法：
    python scripts/build_reader.py            # 生成 reader.js 与 19/20 份字符串表
    python scripts/build_reader.py --check    # 只检查槽位与差异，不写盘
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / 'source' / 'shared'

CANONICAL = ROOT / 'source' / 'v1.9' / 'template' / 'shell.html'
CANONICAL_JS = SHARED / 'reader-canonical.js'
I18N_DIR = SHARED / 'reader-i18n'

# v1.9 新增、旧模板没有对应槽位的用户可见文案：给出各语言译文
COPY_FAIL = '复制失败，请手动选择文本'
COPY_FAIL_I18N = {
    'zh-CN': COPY_FAIL,
    'zh-TW': '複製失敗，請手動選取文字',
    'yue': '複製失敗，請自己揀文字',
    'lzh': '抄錄未成，請自擇其文',
    'ja': 'コピーに失敗しました。テキストを手動で選択してください',
    'ko': '복사하지 못했습니다. 텍스트를 직접 선택해 주세요',
    'en': 'Copy failed. Please select the text manually.',
    'de': 'Kopieren fehlgeschlagen. Bitte den Text manuell auswählen.',
    'fr': 'Échec de la copie. Veuillez sélectionner le texte manuellement.',
    'es': 'No se pudo copiar. Selecciona el texto manualmente.',
    'pt': 'Falha ao copiar. Selecione o texto manualmente.',
    'it': 'Copia non riuscita. Seleziona il testo manualmente.',
    'ru': 'Не удалось скопировать. Выделите текст вручную.',
    'ar': 'فشل النسخ. يرجى تحديد النص يدويًا.',
    'he': 'ההעתקה נכשלה. נא לבחור את הטקסט ידנית.',
    'th': 'คัดลอกไม่สำเร็จ โปรดเลือกข้อความด้วยตนเอง',
    'id': 'Gagal menyalin. Pilih teks secara manual.',
    'ms': 'Gagal menyalin. Sila pilih teks secara manual.',
    'el': 'Η αντιγραφή απέτυχε. Επιλέξτε το κείμενο χειροκίνητα.',
}


def _decode_js(raw: str) -> str:
    """把 JS 字符串字面量内容解码为普通字符串（不处理 ES 新语法之外的转义）。"""
    out = []
    i, n = 0, len(raw)
    simple = {'n': '\n', 'r': '\r', 't': '\t', 'b': '\b', 'f': '\f',
              'v': '\v', '0': '\0', '\\': '\\', "'": "'", '"': '"', '`': '`',
              '\n': ''}
    while i < n:
        c = raw[i]
        if c != '\\':
            out.append(c)
            i += 1
            continue
        i += 1
        if i >= n:
            break
        e = raw[i]
        if e in simple:
            out.append(simple[e])
            i += 1
        elif e == 'x' and i + 2 < n:
            try:
                out.append(chr(int(raw[i + 1:i + 3], 16)))
                i += 3
            except ValueError:
                out.append('\\x')
                i += 1
        elif e == 'u':
            if i + 1 < n and raw[i + 1] == '{':
                j = raw.find('}', i + 2)
                if j > 0:
                    try:
                        out.append(chr(int(raw[i + 2:j], 16)))
                        i = j + 1
                        continue
                    except ValueError:
                        pass
            try:
                out.append(chr(int(raw[i + 1:i + 5], 16)))
                i += 5
            except ValueError:
                out.append('\\u')
                i += 1
        else:
            out.append(e)
            i += 1
    return ''.join(out)


class Slot:
    __slots__ = ('start', 'end', 'kind', 'line', 'ord', 'value', 'chunks', 'exprs')

    def __init__(self, start, end, kind, line, ordinal):
        self.start, self.end, self.kind = start, end, kind
        self.line, self.ord = line, ordinal
        self.value = ''
        self.chunks = []
        self.exprs = []


def _skip_string(src, i):
    q = src[i]
    i += 1
    while i < len(src):
        if src[i] == '\\':
            i += 2
            continue
        if src[i] == q:
            return i + 1
        i += 1
    return i


def _skip_template(src, i):
    i += 1
    while i < len(src):
        c = src[i]
        if c == '\\':
            i += 2
            continue
        if c == '`':
            return i + 1
        if c == '$' and i + 1 < len(src) and src[i + 1] == '{':
            i = _skip_expr(src, i + 2)
            continue
        i += 1
    return i


def _skip_expr(src, i):
    depth = 1
    while i < len(src) and depth:
        c = src[i]
        if c in ('"', "'"):
            i = _skip_string(src, i)
        elif c == '`':
            i = _skip_template(src, i)
        elif c == '/' and i + 1 < len(src) and src[i + 1] == '/':
            j = src.find('\n', i)
            i = len(src) if j < 0 else j
        elif c == '/' and i + 1 < len(src) and src[i + 1] == '*':
            j = src.find('*/', i + 2)
            i = len(src) if j < 0 else j + 2
        elif c == '{':
            depth += 1
            i += 1
        elif c == '}':
            depth -= 1
            i += 1
        else:
            i += 1
    return i


def _regex_allowed(prev):
    return prev in '([{=,:;!&|?+-*%^~<>' or prev == ''


def scan(src: str) -> list:
    """扫描脚本，返回字符串槽位（跳过注释与正则字面量）。"""
    slots = []
    i, n, line, ordinal = 0, len(src), 1, 0
    prev = ''
    while i < n:
        c = src[i]
        if c == '\n':
            line += 1
            ordinal = 0
            i += 1
            prev = c
            continue
        if c == '/' and i + 1 < n and src[i + 1] == '/':
            j = src.find('\n', i)
            i = n if j < 0 else j
            continue
        if c == '/' and i + 1 < n and src[i + 1] == '*':
            j = src.find('*/', i + 2)
            end = n if j < 0 else j + 2
            line += src.count('\n', i, end)
            if '\n' in src[i:end]:
                ordinal = 0
            i = end
            continue
        if c in ('"', "'"):
            end = _skip_string(src, i)
            s = Slot(i, end, 'str', line, ordinal)
            s.value = _decode_js(src[i + 1:end - 1])
            slots.append(s)
            ordinal += 1
            line += src.count('\n', i, end)
            prev = c
            i = end
            continue
        if c == '`':
            end = _skip_template(src, i)
            s = Slot(i, end, 'tpl', line, ordinal)
            chunks, exprs = _parse_template(src, i, end)
            s.chunks = [_decode_js(x) for x in chunks]
            s.exprs = exprs
            slots.append(s)
            ordinal += 1
            line += src.count('\n', i, end)
            prev = '`'
            i = end
            continue
        if c == '/' and _regex_allowed(prev):
            j = i + 1
            in_class = False
            while j < n:
                ch = src[j]
                if ch == '\\':
                    j += 2
                    continue
                if ch == '[':
                    in_class = True
                elif ch == ']':
                    in_class = False
                elif ch == '/' and not in_class:
                    j += 1
                    break
                elif ch == '\n':
                    break
                j += 1
            while j < n and src[j].isalpha():
                j += 1
            prev = '/'
            i = j
            continue
        if not c.isspace():
            prev = c
        i += 1
    return slots


def _parse_template(src, start, end):
    """解析模板字符串为文本片段与 ${} 表达式。"""
    i = start + 1
    chunks, exprs, buf = [], [], []
    while i < end - 1:
        c = src[i]
        if c == '\\':
            buf.append(src[i:i + 2])
            i += 2
            continue
        if c == '$' and i + 1 < end - 1 and src[i + 1] == '{':
            chunks.append(''.join(buf))
            buf = []
            j = _skip_expr(src, i + 2)
            exprs.append(src[i + 2:j - 1])
            i = j
            continue
        buf.append(c)
        i += 1
    chunks.append(''.join(buf))
    return chunks, exprs


def _clean_line(text: str) -> str:
    """去掉行内注释与空白，供 diff 对齐。"""
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '/' and i + 1 < n and text[i + 1] == '/':
            break
        out.append(text[i])
        i += 1
    return re.sub(r'\s+', ' ', ''.join(out)).strip()


def _lines(src: str, slots: list):
    """把槽位替换成 STR/TPL 后按行输出，并返回每个槽位在输出中的行号。

    多行模板串会被折叠为一行，所以槽位行号必须按折叠后的文本重新计算，
    否则其后的所有槽位都会与 diff 行号错位。
    """
    buf, pos, line, slot_lines = [], 0, 1, []
    for s in slots:
        seg = src[pos:s.start]
        buf.append(seg)
        line += seg.count('\n')
        slot_lines.append(line)
        buf.append('STR' if s.kind == 'str' else 'TPL')
        pos = s.end
    buf.append(src[pos:])
    text = ''.join(buf)
    # 去掉块注释（保留换行）
    text = re.sub(r'/\*[\s\S]*?\*/', lambda m: '\n' * m.group(0).count('\n'), text)
    return [_clean_line(x) for x in text.splitlines()], slot_lines


def _slots_by_line(slots: list, slot_lines: list) -> dict:
    out = {}
    for s, ln in zip(slots, slot_lines):
        out.setdefault(ln, []).append(s)
    for v in out.values():
        v.sort(key=lambda x: x.ord)
    return out


def main_script(path: Path) -> str:
    raw = path.read_text(encoding='utf-8')
    scripts = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>', raw)
    if not scripts:
        raise SystemExit(f'找不到内联脚本：{path}')
    return max(scripts, key=len)


def lang_key(path: Path) -> str:
    rel = path.relative_to(ROOT).as_posix()
    if '/translations/' in rel:
        return rel.split('/translations/')[1].split('/')[0]
    if rel.startswith('source/v1.9/'):
        return 'zh-CN-v1.9'
    return 'zh-CN'


def build_maps():
    # 规范脚本另存一份快照：模板改成占位符后仍可重复生成
    if CANONICAL_JS.is_file():
        canon_src = CANONICAL_JS.read_text(encoding='utf-8')
    else:
        canon_src = main_script(CANONICAL)
    canon_slots = scan(canon_src)
    canon_lines, canon_slot_lines = _lines(canon_src, canon_slots)
    canon_by_line = _slots_by_line(canon_slots, canon_slot_lines)
    canon_idx = {id(s): i for i, s in enumerate(canon_slots)}
    tpls = sorted(ROOT.glob('source/**/template/shell.html'))
    result = {}
    for tpl in tpls:
        key = lang_key(tpl)
        raw_tpl = tpl.read_text(encoding='utf-8')
        if key == 'zh-CN-v1.9':
            # v1.9 自身就是规范源，直接 1:1 映射（模板可能已被替换为占位符）
            src = canon_src
            slots = canon_slots
            lines = canon_lines
            by_line = canon_by_line
        else:
            if '{{READER_JS}}' in raw_tpl:
                print(f'!! {key}: 模板已替换为占位符，无法提取原文（请从 git 恢复后再生成）')
                continue
            src = main_script(tpl)
            slots = scan(src)
            lines, slot_lines = _lines(src, slots)
            by_line = _slots_by_line(slots, slot_lines)
        sm = difflib.SequenceMatcher(None, canon_lines, lines, autojunk=False)
        mapping = {}
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ('equal', 'replace'):
                for d in range(min(i2 - i1, j2 - j1)):
                    map_line(mapping, canon_idx, canon_by_line.get(i1 + d + 1, []),
                             by_line.get(j1 + d + 1, []))
        vals, tplvals = [], []
        mapped = 0
        for k, s in enumerate(canon_slots):
            other = mapping.get(k)
            if s.kind == 'str':
                if other:
                    vals.append(other.value)
                    mapped += 1
                elif s.value == COPY_FAIL:
                    vals.append(COPY_FAIL_I18N.get(key, s.value))
                else:
                    vals.append(s.value)
            else:
                if other and len(other.chunks) == len(s.chunks):
                    tplvals.append(other.chunks)
                    mapped += 1
                else:
                    tplvals.append(s.chunks)
        result[key] = {
            'file': tpl.relative_to(ROOT).as_posix(),
            'canon': canon_src,
            'canon_slots': canon_slots,
            'vals': vals,
            'tpls': tplvals,
            'slots': len(canon_slots),
            'mapped': mapped,
            'lang_slots': len(slots),
        }
    return result, canon_src, canon_slots


def map_line(mapping, canon_idx, cslots, lslots):
    for k in range(min(len(cslots), len(lslots))):
        a, b = cslots[k], lslots[k]
        if a.kind == b.kind and id(a) in canon_idx:
            mapping[canon_idx[id(a)]] = b


def make_reader(canon_src: str, slots: list) -> str:
    out, pos = [], 0
    si = ti = 0
    for s in slots:
        out.append(canon_src[pos:s.start])
        if s.kind == 'str':
            # 指令必须保持字面量，否则严格模式失效
            out.append(canon_src[s.start:s.end] if s.value == 'use strict'
                       else f'__R[{si}]')
            si += 1
        else:
            args = ', '.join(s.exprs)
            out.append(f'__T({ti})([{args}])')
            ti += 1
        pos = s.end
    out.append(canon_src[pos:])
    prelude = """/* 共享阅读器运行时（由 scripts/build_reader.py 生成，勿手改）。
   本地化字符串在 __I18N 中，按语言由 bookkit build 注入。 */
const __I18N = {{READER_I18N}};
const __R = __I18N.r || [];
const __TPL = __I18N.t || [];
function __T(n) {
  return function (args) {
    var parts = __TPL[n] || [];
    var vals = args || [];
    var s = '';
    for (var i = 0; i < parts.length; i++) {
      s += parts[i];
      if (i < vals.length) s += String(vals[i]);
    }
    return s;
  };
}
"""
    return prelude + ''.join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()

    maps, canon_src, canon_slots = build_maps()
    print(f'规范脚本槽位：{len(canon_slots)}（{sum(1 for s in canon_slots if s.kind == "tpl")} 个模板串）')
    for key, m in maps.items():
        ratio = m['mapped'] / m['slots'] if m['slots'] else 0
        flag = 'OK' if ratio > 0.9 else 'LOW'
        print(f"  {key:12s} mapped={m['mapped']:3d}/{m['slots']:3d} "
              f"({ratio:.0%}) lang_slots={m['lang_slots']:3d} {flag}")

    if args.check:
        return 0

    I18N_DIR.mkdir(parents=True, exist_ok=True)
    for key, m in maps.items():
        data = {'r': m['vals'], 't': m['tpls']}
        (I18N_DIR / f'{key}.json').write_text(
            json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n',
            encoding='utf-8', newline='\n')
    (SHARED / 'reader.js').write_text(
        make_reader(canon_src, canon_slots), encoding='utf-8', newline='\n')
    print(f'写出 {SHARED / "reader.js"} 与 {len(maps)} 份语言字符串表')
    return 0


if __name__ == '__main__':
    sys.exit(main())
