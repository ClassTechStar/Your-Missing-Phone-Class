# -*- coding: utf-8 -*-
"""校验各语言 PDF 的 main.toc：章节行编号必须同风格。

用法：python scripts/verify_pdf_toc.py [--strict] [语言...]
退出码：
  - 任一已存在的 main.toc 有离群行 → 1（真实缺陷，不再静默放过）
  - 缺 main.toc → 默认打印 [SKIP] 并继续；--strict 时返回 1
  - 全部通过 → 0

旧实现只打印、不返回，CI 里永远绿（审计方案 P0-03 的“假门禁”）。
中文的 .toc 位于 latex/zh-CN/ 或历史布局的 latex/ 根目录，两处都探测。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STYLE = {
    'zh-CN': (r'^第[零〇一二三四五六七八九十百]+章', '第N章 汉字数字'),
    'zh-TW': (r'^第[零〇一二三四五六七八九十百]+章', '第N章 汉字数字'),
    'yue':   (r'^第[零〇一二三四五六七八九十百]+章', '第N章 汉字数字'),
    'lzh':   (r'^第[零〇一二三四五六七八九十百]+章', '第N章 汉字数字'),
    'ja':    (r'^第[零〇一二三四五六七八九十百]+章', '第N章 汉字数字'),
    'ko':    (r'^제\s*[0-9]+장', '제N장 数字'),
    'en':    (r'^Chapter\s+[0-9]+', 'Chapter N'),
    'ru':    (r'^Глава\s+[0-9]+', 'Глава N'),
    'de':    (r'^Kapitel\s+[0-9]+', 'Kapitel N'),
    'el':    (r'^Κεφάλαιο\s+[0-9]+', 'Κεφάλαιο N'),
    'it':    (r'^Capitolo\s+[0-9]+', 'Capitolo N'),
    'pt':    (r'^Cap[íi]tulo\s+[0-9]+', 'Capítulo N'),
    'es':    (r'^Cap[íi]tulo\s+[0-9]+', 'Capítulo N'),
    'fr':    (r'^Chapitre\s+[0-9]+', 'Chapitre N'),
    'ar':    (r'^الفصل\s+[0-9]', 'الفصل N'),
    'he':    (r'^פרק\s+[0-9]+', 'פרק N'),
    'th':    (r'^บทที่\s*[0-9]+', 'บทที่ N'),
    'id':    (r'^Bab\s+[0-9]+', 'Bab N'),
    'ms':    (r'^Bab\s+[0-9]+', 'Bab N'),
}

APPENDIX_RE = re.compile(
    r'^(付録|付錄|附录|附|Anhang|Appendix|Appendice|Annexe|Ap[áàâãéêe]ndice|Anexo|Приложение|'
    r'נספח|الملحق|ملحق|ภาคผนวก|Lampiran|Παράρτημα|Παράρτη|부록|Epilog|Epilogue|Conclusion|'
    r'Conclusão|Ep[íi]logo|おわりに|맺음말|Επίλογος|Заключение|סיום|דברי סיכום|خاتمة|'
    r'บทส่งท้าย|Penutup|Nachwort|结语|結語|参考文献)')


def toc_path(lang: str) -> Path:
    if lang == 'zh-CN':
        for p in (ROOT / 'latex' / 'zh-CN' / 'main.toc', ROOT / 'latex' / 'main.toc'):
            if p.exists():
                return p
        return ROOT / 'latex' / 'zh-CN' / 'main.toc'
    return ROOT / 'latex' / lang / 'main.toc'


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    strict = '--strict' in sys.argv
    langs = args or list(STYLE)
    missing, odd_total = [], 0
    for lang in langs:
        if lang not in STYLE:
            print(f'{lang}: 未知语言，跳过')
            continue
        toc = toc_path(lang)
        if not toc.exists():
            missing.append(lang)
            print(f'[SKIP] {lang}: main.toc 不存在（{toc.relative_to(ROOT)}）')
            continue
        pat, name = STYLE[lang]
        chapters, odd = [], []
        for line in toc.read_text(encoding='utf-8').splitlines():
            m = re.search(r'\\contentsline \{chapter\}\{(.+?)\}\{[0-9]+\}', line)
            if not m:
                continue
            t = re.sub(r'\\[a-zA-Z]+ ?', '', m.group(1)).strip()
            chapters.append(t)
            if not (re.match(pat, t) or APPENDIX_RE.match(t)):
                odd.append(t)
        print(f'{lang}: 章级目录 {len(chapters)} 条，风格[{name}]，离群 {len(odd)}')
        for t in odd[:8]:
            print(f'    [离群] {t[:60]}')
        odd_total += len(odd)

    print()
    if missing:
        print(f'缺少 main.toc：{missing}')
    if odd_total:
        print(f'目录风格离群合计：{odd_total}')
    if odd_total:
        return 1
    if missing and strict:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
