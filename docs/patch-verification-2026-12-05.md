# 修补与性能优化：开发 / 自测记录（2026-12-05）

依据《Your-Missing-Phone-Class-修补方案.md》与《Your-Missing-Phone-Class-全面修复与性能优化方案.md》执行。
本轮以「源稿是唯一事实源」为约束：所有成品（19 语 v1.8、v1.9、分章站点）均由 `bookkit` 从源稿重建，
`build --verify` 逐章比对通过后才提交。

## 1. 提交清单

| 提交 | 范围 | 主要内容 |
| --- | --- | --- |
| `26bd767` | 门禁 | 三个恒返回 0 的假门禁改为真实退出码；修复 v1.9 审计发现的 3 处内容缺陷 |
| `b13963e` | Markdown | 分隔线死循环、围栏未闭合/转义、有序列表起始值、`<pre>` 实体还原；76 个源稿围栏归一化 |
| `5d7bef2` | 阅读器 / PWA | 翻章回顶部与同章恢复、搜索 DOM 构造防注入、存储形状校验与清空范围、评分/折叠无障碍、SW 重写 |
| `343d85c` | 工具链 / 分章 | schema/CLI 边界加固、分章锚点与 title 转义、外置资源保留属性、过期页清理、sitemap lastmod、删除护栏 |
| `5f9e18f` | 题库 | 按语言加载、错题入 SM-2 队列、复习卷只收到期题、复习重做与清空修复、fetch 超时 |
| `4559a3f` | 门户 / 分享 | 120 条目录改链分章页、canonical/og 补全、删除重复主题脚本、新增自测/勘误/语言/PDF 入口、恢复 `cover-og.png` |
| `30ab535` | APK / 安全 | 口令环境变量化、WebView 加固、应用名本地化、更新包 SHA-256 校验、构建产出 `checksums.sha256` |
| `55208e3` | MCP | 补 `re` 导入、「第20章/20」解析、参数错误 `isError`、单请求异常隔离 |
| `7ddaa67` | 阅读器 / 字体 | S10 小结全部迁回源稿；S9.3/9.4/9.5 兼容性与主题三态；OPT-1 按语言字体子集 |
| `c03db99` | LaTeX / PDF | S22 RTL 编译、PDF 元数据编码、插图加载修复、重复管线清理 |

## 2. 关键修复与验收点

### 2.1 阅读器（P0-1 / P0-2 / P1 存储）

- 分章页 `<html data-reader-mode="chapter" data-chapter-id="…">`；翻章后 `scrollY=0`，同章切回恢复原偏移（浏览器实测 `scrollY=1500`）。
- 搜索索引只取正文纯文本，结果项用 DOM 构造；脚本注入的 `reader-ui` 节点不参与检索（实测注入元素 0、字面量可见、命中 1）。
- 书签/已读/评分读取做 `Array.isArray` + 字符串过滤；导入备份字号限制 12–32 并落盘；清空只删 `OWNED` 前缀键。
- 评分星标支持 Tab/Enter/空格、`aria-label`/`aria-pressed`；折叠 h4 支持键盘与 `aria-expanded`/`aria-controls`（20 份模板）。

### 2.2 分章构建与站点（P1-1 / SEO / 性能）

- 章节页页内 `#content` 不再被改写成 `index.html#content`；`<title>` 统一 HTML 转义。
- CSS/JS 外置时保留原标签属性；章节删除后旧页面自动清理；`icons/` 复制改为 `dirs_exist_ok`，不再 `rmtree`。
- sitemap 写入按源稿 mtime 计算的 `<lastmod>`（避免每次构建全站变更）。
- 页面预算硬门禁：19 语 1654 页全部 ≤300KB / ≤5000 标签。
- 部署脚本增加危险路径删除护栏（仓库根/上级目录拒绝执行）。

### 2.3 题库（P1-3 / M9）

- `?lang=ja` 或日语浏览器加载 `quiz/ja.json`，其余回退 `zh-CN`；fetch 8s 超时 + JSON 形状校验。
- 章节答题写入复习队列；复习卷只收「已答过且到期」的题，避免一次倒出 600 道未答题。
- 复习模式「重做」不再以 `idx=-1` 打开章节；清空同时删除进度与复习记录。

### 2.4 门户与分享（S6 / S23）

- 目录 120 条全部指向 `v1.9/zh-CN/<章>.html`，单文件仅保留为离线备选入口。
- 补 `canonical`、`og:url`、`og:image`、`twitter:image`（绝对地址）。
- 删除重复的主题预置与切换脚本（生成器 `build_portal.py` 同步修正，避免回归）。
- `cover-og.png` 1200×630 / PNG / 140KB，提交入库并由 `sync_site.py` 发布；CI 增加尺寸与体积校验。

### 2.5 APK 与安全（P0-4 / P1-7 / S7）

- 签名口令与 keystore 路径只经 `APK_KS_PASS` / `APK_KS_PATH` 注入；缺失即失败。
- WebView 关闭文件/内容/跨源访问；`file://` 仅允许 `android_asset`；站外链接交系统浏览器；移除明文流量。
- 各语言应用名取 `manifest/languages.json`；版本 `versionCode 4 / 1.8-r4`。
- 应用内更新：下载完成后读取 Release 资产旁的 `checksums.sha256`，缺失或不符拒绝安装；构建结束自动生成该清单。
- 实测：临时密钥构建 `zh-CN` APK（1076KB），aapt2/javac/d8/zipalign/apksigner 全通过，`aapt2 dump badging` 显示 `versionCode='4'`、`application-label:'简体中文'`；临时密钥与产物已删除。

## 3. 验证结果（本机 Windows / Python 3.15 / PowerShell 7）

| 命令 | 结果 |
| --- | --- |
| `py -m pytest tests/ -q` | 116 passed |
| `py -m bookkit build --lang <L> --verify`（19 语） | 19/19 PASS |
| `py -m bookkit build --book source/v1.9/book.json --verify` | PASS（120/120 章，可见文本 3,893,025 字符一致） |
| `py scripts/build_all_sites.py --strict-budget` | 1654 页，全部通过 300KB/5000 标签预算；sitemap 1680 条 |
| `py scripts/web_smoke.py` | 35 页，失败 0（console 零报错、锚点解析、h3 计数） |
| `py scripts/html_audit.py v1.8 v1.9` | 0 个问题文件（9 个非阻断提示） |
| `py scripts/site_lint.py` | OK（中文 124 页 + 外语 1530 页） |
| `py scripts/extract_translations.py` | 18/18 语言、84/84 个区块一致 |
| `py -m bookkit lint --all-versions` | 0 error / 0 warn / 0 info |
| `py -m bookkit check --claims` | 0 error |
| `py scripts/consistency_lint.py` | OK（120 章 · 15 篇 · 372 万字 · 19 语） |
| `py -m bookkit index --check` | 与 manifest 一致 |
| `py -m bookkit i18n --check-spacing --fail-on error` | 0 处缺空格 |
| `py scripts/i18n_align_check.py --max-hits 800` | 730 处（低于阈值 800，防回归基线） |
| `py scripts/quiz_lint.py` | 全部通过 |
| `py scripts/verify_pdf_toc.py` | 离群 0（zh-CN 缺 main.toc 按 SKIP 处理） |
| 浏览器 E2E（题库 + 门户 13 项） | 13/13 PASS |
| APK 构建（临时密钥，zh-CN） | PASS（签名校验通过，产物与密钥已清理） |
| v1.9 静态小结 | 104 → 115；模板 `summaries` 归零；反解仍为 115 |
| 19 语静态小结 | 每语 70（源稿 70），模板 `summaries` 归零 |
| 主题三态 E2E | 系统深色首帧即 dark 且不写存储；手动切换写入 light |
| 按语言字体 | en 56KB、zh-CN 393KB（统一母本 611KB）；实测只请求本语言文件 |
| LaTeX 实编译 | zh-CN 431 页、ar 437 页、he 454 页，`halt-on-error` 全通过；ar `/Title` 正常 |

浏览器 E2E 覆盖：题库按语言加载、每章 5 题、答题入复习队列、复习卷完成、复习重做不崩溃、清空双数据、
门户 120 条分章链接、canonical 正确、主题脚本各 1 份、控制台零报错；第二轮另覆盖首帧主题、
静态小结 115、en 字体子集请求与英文小结渲染。

## 4. 剩余边界与后续事项

以下事项仍未完成或需要外部条件，均已明确原因：

1. **20 份模板抽公共 `reader.js`（S9 主体）**：S9.3 兼容性降级、S9.4 主题三态、S9.5 首帧主题已完成；
   但把 58KB 主脚本抽成 `source/shared/reader.js` + 19 份 i18n 字符串表仍属结构性重构，
   需要逐语言校对字符串并全量交互回归，本轮未做。
2. **LaTeX 双管线合并（S22 剩余）**：已修复 RTL、元数据、文本层、插图与重复目录；但尚未把
   `手机课-LaTeX-PDF/typeset.py` 的完整版式序言抽成 `latex/_preamble.tex` 并让两条管线共用。
   该步骤需要同时验证封面、TikZ 扉页与 PDF Release 产物，风险高于本轮改动。
3. **官方 APK 重签发布（S7 尾巴）**：本机无正式 keystore/口令。已用临时密钥完成编译、打包、签名与元数据验证；
   正式发布需用轮换后的密钥重新构建，并把 `checksums.sha256` 与 APK 一起上传到同一 Release。

## 5. 第二轮边界项处理（2026-12-05 续）

### 5.1 S10 本章小结迁回源稿

- 用 Node 从 20 份模板安全求值 `summaries` 对象，按语言并入对应源稿章末：
  v1.9 补 11 章（104 → 115），v1.8 中文与 18 语各补 29 章（41 → 70）。
- 删除 20 份模板的 `addChapterSummary`、`const summaries` 与注入循环；构建产物不再下发约 80 行死数据。
- 验证：v1.9 单文件静态 `.chapter-summary`=115、`const summaries`=0；19 语 v1.8 构建数=源稿数；
  `bookkit extract --version v1.9` 反解出 115 个小结；MCP `get_chapter` 返回正文含「本章小结」。

### 5.2 S9.3 / S9.4 / S9.5

- 可选链 `?.` 全部改为显式判空；第二个 `IntersectionObserver` 增加能力守卫。
- 主题改为 `light | dark | auto`：默认 auto、不写存储；手动切换才落盘；auto 下监听系统主题变化。
- `<head>` 增加首帧主题引导，深色用户不再先看到白屏；实测 `color_scheme=dark` + 空存储时首帧即 dark。

### 5.3 OPT-1 按语言字体子集

- 新增 `scripts/build_font_subsets.py`，按各语言构建产物实际字符集裁剪并输出 woff2。
- 体积：en 56KB、ja 248KB、zh-CN 393KB（统一母本 611KB）；19 份合计 2.39MB。
- 模板、分章复制、站点同步、APK 打包均改为本语言字体，并保留统一母本作为第二兜底源。

### 5.4 S22 LaTeX / PDF

- 元数据：`pdfsubject` 由 book.json 统计生成；补 `pdfencoding=unicode`、`pdflang`、`XeTeXgenerateactualtext=1`。
- RTL：ar/he 使用 polyglossia + bidi，跳过 xeCJK，代码块包 `LTR`，补 `\UseMathForPositioningText` 与
  阿拉伯/希伯来字体族；th 增加泰文断行与字体。
- 插图：reportlab PDF 先经 `pdftocairo` 重写（保留矢量），解决 XeTeX `Unable to load picture`；
  无 pdftocairo 时退回 PNG。
- 清理：删除 `latex/` 根目录重复的 `main.tex`、`chapters/`、`q1-001.png`；`main.toc` 退跟踪，
  `*.toc/aux/log/out/xdv` 加入 `.gitignore`。
- 实编译：zh-CN 431 页、ar 437 页、he 454 页，`-halt-on-error` 均通过；ar 的 PDF `/Title` 读出正常阿拉伯文。

## 6. 复现方式

```powershell
cd C:\Users\18948\Documents\GitHub\Your-Missing-Phone-Class
$env:PATH = "C:\Users\18948\AppData\Local\Python\pythoncore-3.15-64;$env:PATH"
py -m pytest tests/ -q
py scripts/build_all_sites.py --strict-budget
py scripts/web_smoke.py
py scripts/html_audit.py v1.8 v1.9
py scripts/site_lint.py
```

APK（需自行准备 keystore 与口令）：

```powershell
$env:APK_KS_PASS = '<口令>'
$env:APK_KS_PATH = '<keystore 路径>'   # 可选
py dist/apk_build/build_apks.py
```
