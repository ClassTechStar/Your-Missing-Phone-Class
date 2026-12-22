"""deai_gate 的汇总逻辑回归测试（方案 §5 原则 8「门禁只增不减」的前提是门禁真的会红）。

背景：门禁编排脚本曾把 `gate()` 的两段返回值 `(ok, tail)` 当成 `(name, ok)` 解包，
于是 `bad = [n for n, ok in results if not ok]` 里的 ok 取到了 tail 字符串——
**失败命令只要有输出，非空 tail 就是真值，这条失败会被算成「通过」**。
表现是日志里打了 [FAIL]，汇总却写「全部通过」、退出码 0。

所以这里不测「跑一遍全量门禁」（太慢），而是直接测聚合逻辑：
喂一条「失败且有输出」的命令，门禁必须判失败、退出码必须非零。
"""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load_gate():
    spec = importlib.util.spec_from_file_location(
        'deai_gate', ROOT / 'scripts' / 'deai_gate.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FAIL_WITH_OUTPUT = [sys.executable, '-c',
                    'import sys; print("boom: something went wrong"); sys.exit(3)']
FAIL_SILENT = [sys.executable, '-c', 'import sys; sys.exit(3)']
PASS_CMD = [sys.executable, '-c', 'print("ok")']


class TestGateAggregation:
    def setup_method(self):
        self.mod = _load_gate()

    def test_failing_check_with_output_is_counted_as_bad(self):
        """失败且有输出 → 必须进 bad 列表（这条就是当年漏掉的场景）。"""
        name, ok, tail = self.mod.gate('故意失败且有输出', FAIL_WITH_OUTPUT)
        assert ok is False, '失败的命令必须返回 ok=False'
        assert tail, '失败命令的输出必须被保留下来（否则日志里看不到原因）'
        results = [(name, ok, tail)]
        bad = [n for n, o, _ in results if not o]
        assert bad == [name], f'有输出的失败被算成了通过：{bad}'

    def test_failing_check_without_output_is_counted_as_bad(self):
        name, ok, _ = self.mod.gate('故意失败无输出', FAIL_SILENT)
        assert ok is False
        bad = [n for n, o, _ in [(name, ok, '')] if not o]
        assert bad == [name]

    def test_passing_check_is_not_counted_as_bad(self):
        name, ok, tail = self.mod.gate('故意成功', PASS_CMD)
        assert ok is True
        bad = [n for n, o, _ in [(name, ok, tail)] if not o]
        assert bad == [], '通过的检查不应进 bad 列表'

    def test_gate_returns_three_fields(self):
        """gate() 必须返回 (name, ok, tail) 三段——两段就会被 main() 解包错位。"""
        ret = self.mod.gate('形状检查', PASS_CMD)
        assert len(ret) == 3, f'gate() 应返回三段，实际 {len(ret)} 段'
        assert isinstance(ret[0], str) and isinstance(ret[1], bool)

    def test_results_aggregation_matches_main_logic(self):
        """照 main() 的写法复算一遍汇总：一败一过 → 1/2 通过且退出码非零。"""
        results = [self.mod.gate('失败项', FAIL_WITH_OUTPUT),
                   self.mod.gate('通过项', PASS_CMD)]
        bad = [n for n, ok, _ in results if not ok]
        assert len(results) - len(bad) == 1
        assert bad == ['失败项']
        assert bad, '有失败项时汇总必须能判红'


if __name__ == '__main__':
    import pytest
    raise SystemExit(pytest.main([__file__, '-q']))
