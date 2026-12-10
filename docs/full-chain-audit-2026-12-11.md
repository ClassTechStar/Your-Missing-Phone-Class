# 全链路审计修复记录与验收报告（2026-12-11）

依据：《你缺失的那门手机课-全链路审计与修复方案》（2026-12-11）
基线：`main` @ `b824c46`（2026-12-05 大修后）+ 本轮 6 个修复提交
范围：方案第三节 P2-1～P2-4、P3-5、P3-6，共 6 个问题；CI 既有门禁全量回归。

## 1. 任务清单（可追踪 / 可验收）

| ID | 优先级 | 任务 | 输入 | 输出 | 验收标准 | 方案预估 | 状态 |
|---|---|---|---|---|---|---|---|
| AUD-01 | P2 | LaTeX PDF 元数据生成化 + 一致性断言 | `source/book.json`、`bookkit/latex.py` | 自动生成的 `pdfsubject`/`pdfkeywords`；`consistency_lint` 新门禁 | `pdfinfo` 的 Subject 与 book.json 章数/附录数/篇数一致；手写漂移被 lint 拦截 | 0.5 天 | 完成 |
| AUD-02 | P2 | `build_pdfs.sh` 路径可移植 + 编译错误门禁 | 方案 P2-2 | 位置推导的仓库根；逐遍检查 exit/`^!`；TOC 未收敛补第三遍 | 干净机器可无干预运行；注入排版错误时非零退出 | 0.5 天 | 完成 |
| AUD-03 | P2 | 公告横幅去 innerHTML | 20 份 `shell.html` | `textContent` + DOM 构造；冒烟注入断言 | 恶意 feed 的 `<img onerror>` 按纯文本显示、不执行；模板无 `bar.innerHTML` | 0.5 天 | 完成 |
| AUD-04 | P2 | MCP 正文检索缓存 + 返回上限 | `bookkit/content.py`、`mcp/server.py` | `(path, mtime)` LRU；`max_results`（默认 20，1–200） | 同查询二次读盘命中缓存；改稿后按 mtime 失效；返回不超过上限 | 0.5 天 | 完成 |
| AUD-05 | P3 | README 行为宣称修正 + 行为门禁 | `README.md`、`bookkit/claims.py` | 删除“按浏览器语言跳转”；新增 `BEHAVIOR_FORBIDDEN`；APK 链接升 r6 | `check --claims` 0 error；旧说法再次出现即报错 | 0.5 天 | 完成 |
| AUD-06 | P3 | 单文件阅读引导 + 日语题库提示 | `bookkit/build.py`、`split.py`、`quiz.html` | v1.9 单文件页顶 `<details>` 分章版入口；日语题库版本提示 | 提示只在 v1.9 单文件出现、分章页被剥掉；`?lang=ja` 显示 v1.8（77 章）提示 | 0.5 天 | 完成 |
| AUD-07 | 交付 | 全量回归、文档与发布 | 上述改动 | 本报告 + 6 个提交 + 推送 | 既有 CI 门禁全绿、构建幂等、1654 页预算不退化 | 0.5 天 | 完成 |
| AUD-08 | 交付 | r6 离线包同步 | `dist/apk_build/build_apks.py`、正式 keystore | 19 语 `versionCode 6 / 1.8-r6` APK + Release | 签名/元数据/校验和全通过；内嵌 HTML 含公告修复；r5 可覆盖升级 | 0.5 天 | 完成 |

说明：AUD-06 中的“懒搜索索引”在基线 `reader-canonical.js` 已按方案 W5 实现（`sec.__search` 按章首次访问才构建、命中 20 章即停），本轮未重复改造，只补页面提示并做实测。

## 2. 实现说明

### 2.1 AUD-01 LaTeX 元数据

- `bookkit/latex.py`：`n_total = len(book['chapters'])` 作为章数（84 / 120，与 README 一致），附录数单列；
  `pdfsubject={84 chapters (8 appendices) · 11 parts}`，新增 `pdfkeywords={smartphone, mobile, tutorial, v1.8}`。
  v1.8 封面统计同步改为“84 章（含 8 附录）”，消除 70+8=78 与 84 的旧口径。
- `scripts/consistency_lint.py`：新增 `check_latex_meta()`，解析 `latex/zh-CN/main.tex` 的 `pdfsubject`
  并与 `source/book.json` 的章数/附录数/篇数逐项比对，缺 `pdfkeywords` 也报错。
- 19 语 `latex/<lang>/main.tex` 已全部重新生成；图片 PDF 的 4 字节非确定性差异已还原，不纳入提交。

### 2.2 AUD-02 编译脚本

- 仓库根：`cd "$(dirname "$0")/.."`，删除 `C:/Users/18948/...` 硬编码。
- 门禁：每遍检查 xelatex 退出码与日志中的 `^! ` / `*.tex:行号:`；失败立即 `exit 1`。
- 收敛：日志仍含 `Rerun` 时自动补第三遍；三遍仍未收敛判失败。
- 无参数时打印用法并退出 2；生成失败不再被管道吞掉。

### 2.3 AUD-03 公告注入

- 20 份模板统一改为：
  `var span = document.createElement('span'); span.textContent = top.text; ... bar.appendChild(span);`
  关闭按钮同样 DOM 构造，`aria-label` 保持原文。
- `scripts/web_smoke.py` 新增注入用例：全新 context 中拦截 `announcements.json` 返回
  `<img src=x onerror="window.__announceXss=1">公告`，断言 `span.textContent` 含字面 HTML、
  无 `img` 子节点、`window.__announceXss` 未定义。

### 2.4 AUD-04 MCP 检索

- `bookkit/content.py`：新增 `read_text(path)` + `@lru_cache(maxsize=256)` 的 `_read_text(path, mtime_ns)`；
  章节 front matter、`load_chapter`、`search(in_body=True)` 全部走缓存。
- `search()` 新增 `max_results`（默认 20，钳制 1–200）；空查询直接返回空列表。
- `mcp/server.py`：schema 增加 `max_results`；`t_search` 校验 1–200 的整数（拒绝 bool/字符串）。
- 缓存按 mtime 失效，内存上限 256 个文件，避免 19 语 × 84 章全量常驻。

### 2.5 AUD-05 宣称门禁

- `README.md`：多语言入口改为“19 种语言卡片入口”；APK 链接与流水线示意图统一到 `apk-v1.8-r5`；
  说明 r5 起更换正式密钥、r4 及更早版本需卸载重装。
- `bookkit/claims.py`：新增 `BEHAVIOR_FORBIDDEN`，扫描 README / index.html / languages.html；
  旧的“按浏览器语言跳转”再次出现即 ERROR。APK 旧 tag 检查扩展为 r2/r4 → 应 r5。

### 2.6 AUD-06 单文件与题库提示

- `bookkit/build.py`：仅当 `version == v1.9` 时在 skip-link 后注入 `<details id="singlefile-hint">`，
  文案为“在线阅读建议 / 单文件 13MB / 分章版每页 ≤300KB”；`verify()` 两侧剥掉该提示再比对，避免误报正文漂移。
- `bookkit/split.py`：新增 `RE_SINGLEFILE_HINT`，分章构建时从壳层剥离。
- `quiz.html`：检测 `lang === 'ja' && chapters < 100`，显示
  “日本語の章末テストは v1.8（77 章）準拠です。v1.9 日本語版は制作中です。”
- `scripts/web_smoke.py`：新增 `quiz.html?lang=ja` 目标，断言提示可见且含 `v1.8`。

## 3. 验证报告

运行环境：Windows / Python 3.15（pytest）、Git Bash + MiKTeX XeLaTeX、Playwright Chromium。

| 命令 / 场景 | 结果 |
|---|---|
| `py -m pytest tests -q` | **136 passed**（新增 12 项审计用例） |
| `bookkit build --lang <L>` + `verify`（19 语） | **19/19 PASS**（id/toc/text/struct 全一致） |
| `bookkit build --book source/v1.9/book.json` + `verify` | **PASS**（120/120 章） |
| `py scripts/consistency_lint.py` | **OK**（120 章 · 15 篇 · 372 万字 · 19 语） |
| `py -m bookkit lint --all-versions` | **0 error / 0 warn / 0 info** |
| `py -m bookkit check --claims --index` | **0 error**，index 与 manifest 一致 |
| `py scripts/build_all_sites.py --strict-budget` | **1654 页全部 ≤300KB/≤5000 标签**；sitemap 1680 条 |
| `py scripts/site_lint.py` | **OK**（中文 124 页 + 外语 1530 页） |
| `py scripts/html_audit.py` | **0 个问题文件**，9 个非阻断提示 |
| `py scripts/web_smoke.py` | **36 页 + 公告注入，失败 0** |
| `py scripts/extract_translations.py` | **18/18 语言、84/84 区块一致** |
| `py scripts/quiz_lint.py` | **全部通过** |
| `bookkit i18n --check-spacing --fail-on error` | **0 处** |
| 构建幂等（zh-CN/en/v1.9 各两次） | **SHA-256 全等** |
| `build_pdfs.sh zh-CN ar he` | **exit 0**；402 / 397 / 398 页 |
| 编译错误门禁（伪造 xelatex 写 `!` 日志） | **exit 1**（门禁生效） |
| `pdfinfo` Subject/Keywords | **84 chapters (8 appendices) · 11 parts**；`smartphone, mobile, tutorial, v1.8` |
| P3-6 单文件搜索实测 | 120 章；搜索前 `__search`=0，搜索后=20；首搜 **160ms**；提示存在；0 pageerror |
| 公告注入实测 | 字面 `<img ...>` 显示，`img`=0，`window.__announceXss` 未定义 |
| r6 APK 元数据（19 语） | `versionCode=6` / `versionName=1.8-r6`，19/19 通过 |
| r6 APK 签名（19 语） | 证书 SHA-256 与 r5 一致，19/19 通过 |
| r6 `checksums.sha256` | 19 条，实际文件逐一比对 0 失配 |
| r6 内嵌页抽查（zh-CN） | `span.textContent = top.text` 存在、`bar.innerHTML` 为 0、无分章提示 |

方案验收标准逐项对照：

- 元数据：`pdfinfo` 的 Subject 与 book.json 一致；`consistency_lint` 可拦截手写漂移（单测覆盖）。
- 构建可移植：脚本不再含个人路径；注入错误时非零退出（伪造 xelatex 实测）。
- 注入：恶意 feed 不执行；20 份模板 `bar.innerHTML` 为 0。
- MCP：二次读取命中 mtime 缓存（单测）；`max_results` 上限生效；改稿 mtime 失效（单测）。
- 回归：既有 14+ 门禁、136 pytest、1654 页预算、构建幂等全绿。
- 读者体验：首搜 160ms（<300ms）；单文件提示存在；日语题库提示可见。

## 4. 完成确认清单

- [x] P2-1 PDF 元数据由 book.json 生成，`pdfinfo` 实测一致
- [x] P2-1 `consistency_lint` 新增 LaTeX 元数据断言
- [x] P2-2 `build_pdfs.sh` 去除个人路径
- [x] P2-2 编译退出码 / `!` 错误门禁 + 第三遍 TOC 收敛
- [x] P2-3 20 份模板公告文本改 `textContent`
- [x] P2-3 浏览器注入冒烟通过
- [x] P2-4 MCP 正文检索 mtime 缓存
- [x] P2-4 `max_results` 参数与校验
- [x] P3-5 README 过期行为宣称删除
- [x] P3-5 行为宣称门禁入库
- [x] P3-6 单文件分章版提示（仅 v1.9，分章页剥离）
- [x] P3-6 日语题库版本提示
- [x] 全量回归（pytest / build / split / site / browser / translations）
- [x] r6 离线包 19 语重签、校验并发布
- [x] 6 个修复提交 + 1 个成品重建提交 + r6 同步提交 + 本报告

## 5. 风险与边界

1. **公告横幅可见性**：模板 CSS 现状为 `#announce-bar { display:none }`，本轮按方案只修注入汇，
   未改变默认可见性（避免未要求的 UX 变更）。是否默认展示需单独产品决策。
2. **APK 内嵌页**：已于 2026-12-11 重建 r6 并发布，内嵌 v1.8 HTML 含本轮公告修复；
   r5 → r6 签名一致可直接覆盖升级，r4 及更早版本仍需卸载重装。
3. **真机指标**：P3-6 的 160ms 为桌面 Chromium 的 `file://` 实测；低端手机内存峰值需真机复测。
4. **MCP 缓存**：上限 256 个文件，按 `(path, mtime_ns)` 失效；不做跨进程共享，符合 stdio 单会话场景。
5. **LaTeX 字体**：`build_pdfs.sh` 依赖本机 MiKTeX 与系统字体；PDF 元数据已验证，视觉版式不在本轮范围。

## 6. r6 离线包同步（2026-12-11）

- `dist/apk_build/build_apks.py` 默认版本升为 `versionCode 6 / versionName 1.8-r6`；
  README APK 链接、claims 旧 tag 检查同步到 r6。
- 19 语全部重签：`apksigner verify` 证书 SHA-256 与 r5 一致（同一正式密钥），
  `aapt2 dump badging` 均为 `versionCode=6 / versionName=1.8-r6`，`checksums.sha256` 19 条 0 失配。
- 内嵌页抽查（zh-CN）：`span.textContent = top.text` 存在、`bar.innerHTML` 为 0、无 v1.9 分章提示。
- Release：<https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/apk-v1.8-r6>（20 个资产）。
- 升级路径：r5 → r6 可直接覆盖；r4 及更早版本因签名变更仍需卸载后重装。
