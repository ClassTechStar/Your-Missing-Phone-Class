#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_map.py — 变更路径 → 必跑检查的映射（优化方案 §14.2）。

用法:
  python scripts/check_map.py --list
  python scripts/check_map.py --changed source/v1.9/chapters/00-x.md docs/optimization/PLAN.md
  python scripts/check_map.py --from-git-diff main...HEAD
  python scripts/check_map.py --changed <路径…> --run
  python scripts/check_map.py --validate

退出码: 0 通过 / 1 有问题（--validate 发现悬空映射、--run 有检查失败）

为什么要有这个：CI 现有三个 job 是恒定全跑的——改了什么都不影响它跑什么，
漏检要等出事才发现。这份映射把「改了哪条路径 → 必跑哪些检查」写死，
--validate 再回头核对「映射里说必跑的检查，CI 里真的有人在跑」，两边都不悬空。
按方案 §5 原则 8「门禁只增不减」，这里不关任何现有 job，只加校验与映射。
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_REL = Path('tests') / 'manifest.json'
CI_REL = Path('.github') / 'workflows' / 'ci.yml'

# 检查名 → 实际命令（argv 列表；用当前解释器跑，不写死 python 路径）
CHECK_COMMANDS = {
    'pytest': [['-m', 'pytest', 'tests/', '-q']],
    'lint': [['-m', 'bookkit', 'lint', '--all-versions']],
    'claims': [['-m', 'bookkit', 'check', '--claims']],
    'index-check': [['-m', 'bookkit', 'index', '--check']],
    'build-verify': [['-m', 'bookkit', 'build', '--verify']],
    'quiz-lint': [['scripts/quiz_lint.py']],
    'quiz-sync': [['scripts/gen_quiz.py', '--out', 'dist/quiz-check.json']],
    'i18n-align': [['scripts/i18n_align_check.py']],
    'i18n-spacing': [['-m', 'bookkit', 'i18n', '--check-spacing', '--fail-on', 'error']],
    'map-validate': [['scripts/check_map.py', '--validate']],
    'translation-status': [['scripts/gen_translation_status.py', '--check',
                             '--out', 'docs/translation-status.md']],
}

# 检查名 → CI 里必须出现的命令特征串：用来核对「CI 里真的有人在跑这个检查」。
# 与 CHECK_COMMANDS 一一对应；取值是本地命令的前缀，CI 的实际命令行可以更长
# （例如 CI 的 build 步骤是 python -m bookkit build --lang "$L" --verify）。
CI_TOKENS = {
    'pytest': 'python -m pytest',
    'lint': 'python -m bookkit lint',
    'claims': 'python -m bookkit check --claims',
    'index-check': 'python -m bookkit index --check',
    'build-verify': 'python -m bookkit build',
    'quiz-lint': 'python scripts/quiz_lint.py',
    'quiz-sync': 'python scripts/gen_quiz.py',
    'i18n-align': 'python scripts/i18n_align_check.py',
    'i18n-spacing': 'python -m bookkit i18n --check-spacing',
    'map-validate': 'python scripts/check_map.py --validate',
    'translation-status': 'python scripts/gen_translation_status.py --check',
}


# ---- 映射清单 ----

def manifest_path() -> Path:
    return ROOT / MANIFEST_REL


def load_map() -> dict:
    """读 tests/manifest.json。"""
    path = manifest_path()
    if not path.is_file():
        raise SystemExit('找不到映射清单：%s' % path)
    return json.loads(path.read_text(encoding='utf-8'))


def load_rules() -> list:
    return load_map().get('rules') or []


# ---- 路径匹配 ----

def glob_to_regex(pattern: str):
    """glob → 正则：'**' 跨目录，'*' 不跨 '/'，'?' 匹配单个字符。

    不用 fnmatch：它把 '*' 当成能跨 '/'，且在 Windows 上大小写不敏感，
    跟 CI（Linux）会对不上。
    """
    out = ['^']
    i, n = 0, len(pattern)
    while i < n:
        if pattern[i:i + 3] == '**/':
            out.append('(?:[^/]+/)*')
            i += 3
        elif pattern[i:i + 2] == '**':
            out.append('.*')
            i += 2
        elif pattern[i] == '*':
            out.append('[^/]*')
            i += 1
        elif pattern[i] == '?':
            out.append('[^/]')
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    out.append('$')
    return re.compile(''.join(out))


def norm_path(path: str) -> str:
    """统一成仓库相对、posix 风格；绝对路径先转成相对。"""
    raw = str(path).replace('\\', '/').strip()
    if not raw:
        return ''
    p = Path(raw)
    if p.is_absolute():
        try:
            raw = p.resolve().relative_to(ROOT.resolve()).as_posix()
        except (OSError, ValueError):
            raw = p.as_posix()
    else:
        raw = p.as_posix()
    while raw.startswith('./'):
        raw = raw[2:]
    return raw


def required_checks(paths) -> list:
    """给定变更路径，返回必跑检查名（去重、保序：按规则顺序，再按规则内顺序）。"""
    rules = load_rules()
    out = []
    for rule in rules:
        pats = [glob_to_regex(p) for p in (rule.get('paths') or [])]
        hit = False
        for raw in paths:
            norm = norm_path(raw)
            if norm and any(rx.match(norm) for rx in pats):
                hit = True
                break
        if not hit:
            continue
        for name in (rule.get('checks') or []):
            if name not in out:
                out.append(name)
    return out


# ---- CI 解析 ----

def parse_ci_jobs(text: str) -> dict:
    """从 CI YAML 里抽出 {job 名: 该 job 全部 run 文本}。

    纯标准库、不引 PyYAML，只认仓库这种规整写法：
    jobs 下的 job 在 2 空格缩进，run: 在 step 里，块标量（run: |）正文跟着缩进走。
    """
    jobs = {}
    cur = None
    in_jobs = False
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip())
        if indent == 0 and stripped == 'jobs:':
            in_jobs = True
            i += 1
            continue
        if in_jobs and indent == 2 and re.match(r'^[A-Za-z0-9_-]+:\s*$', stripped):
            cur = stripped[:-1]
            jobs.setdefault(cur, [])
            i += 1
            continue
        if cur is not None and stripped.startswith('run:'):
            head = stripped[len('run:'):].strip()
            if head in ('|', '|-', '|+', '>', '>-'):
                body = []
                j = i + 1
                while j < len(lines):
                    nxt = lines[j]
                    if not nxt.strip():
                        body.append('')
                        j += 1
                        continue
                    if len(nxt) - len(nxt.lstrip()) <= indent:
                        break
                    body.append(nxt.strip())
                    j += 1
                jobs[cur].append('\n'.join(body))
                i = j
                continue
            jobs[cur].append(head)
            i += 1
            continue
        i += 1
    return {k: '\n'.join(v) for k, v in jobs.items()}


def ci_jobs() -> dict:
    path = ROOT / CI_REL
    if not path.is_file():
        return {}
    return parse_ci_jobs(path.read_text(encoding='utf-8'))


def ci_coverage(jobs=None) -> dict:
    """{检查名: [跑它的 CI job…]}；空列表 = CI 里没人跑。"""
    jobs = ci_jobs() if jobs is None else jobs
    return {name: [job for job, body in jobs.items() if token in body]
            for name, token in CI_TOKENS.items()}


# ---- 命令 ----

def command_text(argv) -> str:
    return 'python ' + ' '.join(argv)


# ---- 子命令 ----

def list_rules() -> int:
    """打印规则表。"""
    rules = load_rules()
    print('变更路径 → 必跑检查（%s）' % MANIFEST_REL.as_posix())
    for rule in rules:
        names = rule.get('checks') or []
        print('  %-52s → %s' % ('、'.join(rule.get('paths') or []),
                                '、'.join(names) if names else '（不参与门禁）'))
    return 0


def git_changed_paths(ranges) -> list:
    """从 git diff --name-only 取变更路径。"""
    rng = ranges[0] if len(ranges) == 1 else '...'.join(ranges)
    try:
        proc = subprocess.run(['git', 'diff', '--name-only', rng],
                              cwd=str(ROOT), capture_output=True, text=True)
    except FileNotFoundError:
        print('[FAIL] 找不到 git 命令，无法取 --from-git-diff 的路径')
        return []
    if proc.returncode != 0:
        print('[FAIL] git diff 失败：%s' % (proc.stderr or '').strip())
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def run_checks(names) -> int:
    """按映射实际执行必跑检查，逐个跑并汇总结果。"""
    results = []
    for name in names:
        ok = True
        for argv in CHECK_COMMANDS.get(name) or []:
            cmd = [sys.executable] + list(argv)
            print('$ ' + ' '.join(cmd))
            if subprocess.call(cmd, cwd=str(ROOT)) != 0:
                ok = False
                break
        results.append((name, ok))
    print('')
    print('必跑检查结果：')
    for name, ok in results:
        print('  %-18s %s' % (name, 'PASS' if ok else 'FAIL'))
    failed = [n for n, ok in results if not ok]
    if failed:
        print('失败：%s' % '、'.join(failed))
        return 1
    return 0


def validate() -> int:
    """校验映射自身：字段齐、路径模式合法、检查名有命令，且每个非空 checks 的规则都被 CI 覆盖。"""
    data = load_map()
    problems = []
    rules = data.get('rules') or []

    if data.get('version') != 1:
        problems.append('[FAIL] 映射清单 version 应为 1，实际 %r' % (data.get('version'),))
    if not (data.get('description') or '').strip():
        problems.append('[FAIL] 映射清单缺少 description')
    if not rules:
        problems.append('[FAIL] 映射清单没有 rules')

    for idx, rule in enumerate(rules):
        paths = rule.get('paths')
        checks = rule.get('checks')
        if not isinstance(paths, list) or not paths:
            problems.append('[FAIL] 规则 #%d 缺 paths' % idx)
        else:
            for pat in paths:
                if not isinstance(pat, str) or not pat.strip():
                    problems.append('[FAIL] 规则 #%d 有空路径模式' % idx)
                elif pat.startswith('/') or '\\' in pat or '..' in pat.split('/'):
                    problems.append('[FAIL] 规则 #%d 的路径模式不合法'
                                    '（要仓库相对、posix 风格、不得含 ..）：%r' % (idx, pat))
                else:
                    try:
                        glob_to_regex(pat)
                    except re.error as e:
                        problems.append('[FAIL] 规则 #%d 的路径模式无法编译：%r（%s）' % (idx, pat, e))
        if not isinstance(checks, list):
            problems.append('[FAIL] 规则 #%d 的 checks 必须是数组' % idx)
        else:
            for name in checks:
                if name not in CHECK_COMMANDS:
                    problems.append('[FAIL] 规则 #%d 引用了未知检查名 %r（不在 CHECK_COMMANDS 里）' % (idx, name))
                if name not in CI_TOKENS:
                    problems.append('[FAIL] 检查 %r 没有 CI 特征串（CI_TOKENS 缺项）' % (name,))

    for name in CHECK_COMMANDS:
        if name not in CI_TOKENS:
            problems.append('[FAIL] 检查 %r 在 CI_TOKENS 里没有对应特征串' % (name,))
    for name in CI_TOKENS:
        if name not in CHECK_COMMANDS:
            problems.append('[FAIL] CI_TOKENS 里的 %r 在 CHECK_COMMANDS 里没有对应命令' % (name,))
        else:
            text = command_text(CHECK_COMMANDS[name][0])
            if CI_TOKENS[name] not in text:
                problems.append('[FAIL] 检查 %r 的 CI 特征串 %r 不是本地命令 %r 的前缀'
                                % (name, CI_TOKENS[name], text))

    jobs = ci_jobs()
    coverage = ci_coverage(jobs)
    for idx, rule in enumerate(rules):
        for name in (rule.get('checks') or []):
            if name in CHECK_COMMANDS and not (coverage.get(name) or []):
                problems.append('[FAIL] 悬空检查：%r 在 CI 的任何 job 里都没有被跑到（%s）'
                                % (name, CI_REL.as_posix()))

    print('变更→检查映射校验（%s）' % MANIFEST_REL.as_posix())
    print('-' * 60)
    print('规则 %d 条；检查名 %d 个；CI job %d 个（%s）'
          % (len(rules), len(CHECK_COMMANDS), len(jobs), ' / '.join(jobs) or '无'))
    print('')
    print('检查名 → CI 覆盖')
    for name in CHECK_COMMANDS:
        hit = coverage.get(name) or []
        print('  %-18s %s  %s' % (name, '✓' if hit else '✗',
                                  ' / '.join(hit) if hit else '（CI 里没人跑）'))
    print('')
    print('规则 → 必跑检查 → CI 覆盖')
    for rule in rules:
        names = rule.get('checks') or []
        ok = all((coverage.get(n) or []) for n in names)
        print('  %s %-52s → %s' % ('✓' if ok else '✗',
                                   '、'.join(rule.get('paths') or []),
                                   '、'.join(names) if names else '（不参与门禁）'))
    print('')
    if problems:
        for p in problems:
            print(p)
        print('\n共 %d 处问题' % (len(problems)))
        return 1
    print('校验通过：映射里说必跑的检查，CI 里都有 job 在跑。')
    print('（方案 §5 原则 8「门禁只增不减」：这里没关任何现有 job，只保证映射不悬空。）')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='变更路径 → 必跑检查映射（方案 §14.2）')
    ap.add_argument('--changed', nargs='+', metavar='PATH',
                    help='变更的路径（仓库相对，可多个）')
    ap.add_argument('--from-git-diff', nargs='+', metavar='RANGE',
                    help='从 git diff --name-only 取路径（如 main...HEAD，或 base head）')
    ap.add_argument('--list', action='store_true', help='打印规则表')
    ap.add_argument('--run', action='store_true', help='按映射实际执行必跑检查')
    ap.add_argument('--validate', action='store_true',
                    help='校验映射自身（含「CI 里是否真有人在跑」）')
    args = ap.parse_args(argv)

    if args.validate:
        return validate()
    if args.list:
        return list_rules()

    paths = list(args.changed or [])
    if args.from_git_diff:
        paths += git_changed_paths(args.from_git_diff)
    if not paths:
        if args.from_git_diff:
            print('该 diff 范围内没有变更文件 → 无必跑检查')
            return 0
        ap.error('要给 --changed 或 --from-git-diff（或用 --list / --validate）')

    names = required_checks(paths)
    print('变更路径 %d 个 → 必跑检查 %d 个：%s'
          % (len(paths), len(names), '、'.join(names) if names else '（无）'))
    if args.run:
        return run_checks(names)
    return 0


if __name__ == '__main__':
    sys.exit(main())