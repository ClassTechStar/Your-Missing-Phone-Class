# AGENTS.md — 给 AI 协作者的仓库地图与红线

> 本文件是**给 AI 代理与新人看的入口**：先读这里，再读 `VOICE.md`（怎么写）与
> `docs/style-guide.md`（排版体例）。改代码前请读完本文件的「红线」与「Ask first」。

## 一、项目画像

- **这是什么**：一本面向**普通人与长辈**的开源手机素养教材。简体中文版 120 章 / 371.3 万字
  （`source/v1.9/`），另有 19 种语言版本（`source/translations/` + `v1.8/*.html`）。
- **读者的第一读者画像**：给爸妈看的人 —— 手机卡顿、存储满了、收到可疑短信、
  想知道「AI 到底能帮我做什么」的人。**不是**程序员。
- **形态**：Markdown 源稿 → 单文件 HTML（19 语）→ XeLaTeX PDF（93 本）→ Android APK（19 个）
  → PWA → 题库 → MCP 服务器。全部开源、离线可用。
- **源稿唯一事实源**：`source/`。**成品是派生物**，由 `bookkit` 生成，不许手改（见「禁改生成物」）。
- **读者看到的与门禁看到的是同一份东西**：改源稿 → 重建 → 门禁比对 → 发布，链条完整。

## 二、红线（违反即回退）

1. **不许虚构事实**。机型、版本号、价格、日期、群聊、新闻、读者故事，一律不许编。
   没实测过的写「没实测过」；这是 `VOICE.md` 与 `evidence_spec.md` 的核心。
2. **不许把「机翻」说成「已审校」**。`manifest/languages.json` 的 `quality.stars/label`
   是对外承诺，改它等于改承诺，必须有对应的实际投入。
3. **不许把检测器分数变成门禁**。`scripts/ai_flavor_score.py` 只用于**找最差的章**；
   一旦用它当验收阈值，模型就会去优化分数而不是优化文风（Goodhart）。
4. **不许删门禁**。方案 §5 原则 8：门禁只增不减。要加检查就加，要改行为先改测试。
5. **不许手术成品 HTML**。成品由 `bookkit build` / `bookkit split` 生成；改内容回源稿再重建。
6. **不许在成品里塞英文残留或中文泄漏到译文页**。`bookkit lint` 的 `residual` 规则管这个。

## 三、证据标签（写进 PR 描述与报告）

| 标签 | 含义 |
|---|---|
| `EXECUTED-FULL` | 完整跑过，命令与输出贴出来了 |
| `EXECUTED-SMOKE` | 只跑了冒烟/子集，**没覆盖全量** |
| `STATIC-ONLY` | 只做了静态阅读/推理，**没运行过** |
| `NOT RUN` | 没跑（并说明为什么，比如需要真机、需要外部服务） |

**不许把 `STATIC-ONLY` 写成 `EXECUTED-FULL`。** 说「跑过了」之前先把命令和输出贴出来。

## 四、Ask first（这些动作要先问过人）

- 改流水线（`bookkit/build.py`、`bookkit/split.py`、`bookkit/latex.py`、`scripts/build_all_sites.py`）
- 改数据契约（`bookkit/schema.py`、`manifest/languages.json` 的结构、`quiz/manifest.json`）
- 删章 / 删语言 / 删版本
- 动 `.github/`（CI、模板、发布流程）
- 改题库 schema 或题库生成逻辑（`scripts/gen_quiz.py`）—— 会让 CI 的「题库与源稿同步」全红
- 动阅读器运行时（`source/shared/reader*.js`、各语言模板）—— 字符串槽位跨 19 语位置对齐，
  改一处要重建 19 个单文件 + v1.9 + 124 个分章页
- 改站点发布链路（`scripts/sync_site.py`）

## 五、仓库地图（每行一句）

```
source/                 Markdown 源稿（唯一事实源）
  chapters/             v1.8 中文 84 章
  v1.9/chapters/        v1.9 中文 120 章（当前主版本）
  v1.9/parts/           v1.9 各篇导语
  translations/<lang>/  18 种译文源稿 + 各自的 template/shell.html
  parts/                v1.8 各篇导语
  template/             模板（shell.html 为结构源，各语言各一份）
  shared/               共享阅读器运行时快照（生成物，见第六节）
  docs/ legacy/         源稿附属文档与历史遗留
bookkit/                零依赖工具链（21 模块）：build/split/lint/check/index/i18n/tm/quick/latex/release…
scripts/                门禁与构建脚本（57 个）：lint/audit/sync_site/quiz/gen_cover/…
tests/                  pytest（13 个文件）：纯函数断言为主
mcp/                    MCP 服务器：AI 客户端直查全书结构与正文
quiz/                   题库（quiz/zh-CN.json 600 题、quiz/ja.json 260 题）+ 包清单
manifest/               languages.json = 语言单一真源；path.json = 策展路径；tm/ = 翻译记忆（不入库）
latex/                  19 语 LaTeX 书稿源文件
v1.8/ v1.9/             已发布成品 HTML（生成物）
manifest.webmanifest    PWA 清单（站点根与仓库根各一份语义）
sw.js                   Service Worker（缓存策略；改策略要 bump VERSION）
index.html              仓库门户页（多语言入口）
quiz.html errata.html languages.html pdf.html   独立治理页（各带自己的样式，不共享阅读器运行时）
VOICE.md                声音基准：怎么写、什么算 AI 味
docs/style-guide.md     排版体例：标点、tone、结构、UI token
docs/deai/              去 AI 味工程记录（诊断/证据规范/朗读清单/诚实清单）
docs/optimization/PLAN.md  深度优化方案的执行清单与状态
scripts/README.md       脚本速查表（每个脚本一行）
```

## 六、禁改生成物清单

以下文件**由脚本生成**，手改会被下一次构建覆盖或让 CI 判定不同步：

| 生成物 | 生成者 |
|---|---|
| `v1.8/*.html`、`v1.9/zh-CN.html` | `python -m bookkit build` |
| `dist/`（含分章页 `dist/site/`） | `python -m bookkit split` / `scripts/build_all_sites.py` |
| `build/`（Tailwind / Font Awesome 中间物） | `scripts/build_font_subsets.py` 等 |
| `source/shared/reader.js`、`source/shared/reader-canonical.js` | `scripts/build_reader.py`（规范源是模板主脚本） |
| `source/translations/*/template/shell.html` 的**结构部分** | `scripts/use_shared_reader.py`（**其中的文案是人写的，要手改文案**） |
| `quiz/*.json` | `scripts/gen_quiz.py`（CI 会重新生成并做全等比对） |
| `manifest/tm/` | `python -m bookkit tm build`（约 24MB，不入库） |
| `index.html` 的 `<!-- AUTOGEN:languages-* -->` 区块 | `python -m bookkit index`（区块外的文字可以手改） |
| `latex/*/_preamble.tex`、`latex/**/*.toc` | `bookkit latex` / `typeset.py` |
| `state/`、`coverage.md` | 诊断与覆盖率产物（可再生，不入库） |

**改生成物的正确姿势**：改源 → 跑生成器 → 把产物一起提交 → 跑门禁。

## 七、门禁清单（改完至少跑这些）

```bash
py -3 scripts/deai_gate.py                 # 全量门禁（68 项：19 语言结构 + 构建等价 + lint + claims + 单测…）
py -3 -m pytest tests/ -q                  # 单测
py -3 scripts/web_smoke.py                 # 浏览器冒烟（**不在 deai_gate 里，必须单独跑**）
py -3 -m bookkit lint --all-versions       # 结构/锚点/目录/版本串/残留字/预算
py -3 -m bookkit build --book source/v1.9/book.json --verify   # v1.9 源稿↔成品等价
```

CI（`.github/workflows/ci.yml`）三个 job：`lint` / `build` / `audit`，恒定全跑。
`audit` 里跑 Playwright 冒烟与题库同步比对。

## 八、怎么改内容（内容侧流程）

1. 改 `source/v1.9/chapters/*.md`（或 `source/chapters/*.md`）。
2. 重建：`py -3 -m bookkit build --book source/v1.9/book.json --out v1.9/zh-CN.html`。
3. 重建分章页：`py -3 scripts/build_all_sites.py --strict-budget`。
4. 跑门禁（第七节）。
5. 若涉及译文：**先改中文，再刷 TM 与术语表**，机翻产物必须标注。
   见 `docs/i18n/weblate-guide.md`。

## 九、证据与诚实口径（写内容的硬要求）

- 案例框（`case-box-src`）：来源写「全书通用场景（非特定读者）」，
  除非真有素材——**不许编读者姓名、群聊、新闻、日期、金额、机型、版本号**。
- 立场框：利益声明作者没用过就写「没用过，以下是机制上的判断」。
- 版本锚点：只说「核对」，不说「实测」——全书未做逐台设备实机复测。
- 纯概念章不加锚点（加了是假话）。
- 声明类数字（字数、章数、语言数）由 `scripts/update_claims.py` 实测刷新，
  **不许手写**。

## 十、去 AI 味管线（读内容改内容时要知道）

- `scripts/ai_flavor_score.py`：逐章 AI 味诊断（**只排序找最差章，不做门禁**）。
- `scripts/voice_lint.py`：文本手术（破折号、句尾总结、三连排比、问句配额…）。
- `scripts/voice_read_test.py`：朗读体检（按每语言自身 P99.5 阈值）。
- `docs/deai/evidence_spec.md`：证据注入规范。
- `docs/deai/READ_ALOUD.md`：朗读问题清单。
- `docs/deai/DEAI_REPORT.md`：工程记录 + 每轮诚实的未完成清单。
