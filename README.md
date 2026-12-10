# 你缺失的那门手机课

![Version](https://img.shields.io/badge/version-v1.9-165DFF) ![Languages](https://img.shields.io/badge/语言-19%20种-165DFF) ![Chapters](https://img.shields.io/badge/章节-120%20章·372%20万字-165DFF) ![QA](https://img.shields.io/badge/bookkit%20质检-0%20error-10B981) ![PWA](https://img.shields.io/badge/PWA-离线可读-8B5CF6) ![MCP](https://img.shields.io/badge/MCP%20Server-AI%20可直查-8B5CF6) ![License](https://img.shields.io/badge/license-CC%20BY--NC--SA%204.0-F59E0B)

面向普通人的手机使用指南。最新中文版 v1.9 共 120 章 · 15 篇 · 372 万字（章节编号从第 0 章到第 105 章，另有专题附节、结语与附录 A–H）——从看懂手机硬件参数，讲到在安卓、iOS、鸿蒙上做出并上架自己的 App，再到 AI 短视频、可穿戴健康与车机互联。

- **在线阅读**：<https://classtechstar.github.io/Yihggh.github.io/>
- **多语言入口**：[index.html](index.html)（19 种语言卡片入口）
- **PDF 下载**：见 [PDF 下载](#pdf-下载)
- **Android 应用**：19 种语言各有独立 APK，见 [apk-v1.8-r6 Release](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/apk-v1.8-r6)（正式密钥重签，versionCode 6；r5 可直接升级，r4 及更早版本需卸载后重装）；每个包的 SHA-256 见 [checksums.sha256](checksums.sha256)

内容与代码采用 CC BY-NC-SA 4.0 许可。

## 系统架构

一条流水线，多端交付，全程可校验：

```text
Markdown 源稿（source/，逐章）
        │
        ▼  bookkit build（manifest/languages.json 单一数据源）
19 种语言单文件 HTML（v1.8/，每语言一个，离线自足）
        ├──▶ XeLaTeX 排版 ──▶ 5 个 Release 共 93 本 PDF（latex/）
        ├──▶ aapt2 / d8 / apksigner ──▶ 19 个 Android APK（Release：apk-v1.8-r6）
        ├──▶ PWA：sw.js 精准缓存，断网可读（manifest.webmanifest）
        ├──▶ 章节自测题库（quiz/，zh-CN + ja，gen_quiz.py 自动生成）
        └──▶ MCP Server（mcp/server.py）──▶ Claude 等 AI 客户端直查全书结构/全文

v1.9/（最新中文版，120 章）曾在这条流水线之外直接维护：
逐章扩写至约 3 万字（全书 43.5 万 → 372 万字）。2026-11-17 起源稿
回写完成（source/v1.9/），`build --verify` 等价性已成为 CI 必过门禁。
源稿之上再派生三条增量链路：
        ├──▶ bookkit split：121 个分章页 + 3 条策展路径页 + sitemap/JSON-LD（章节级 URL，页级预算 300KB）
        ├──▶ bookkit quick：《给爸妈的 20 分钟速读版》（速读层合集）
        └──▶ bookkit tm + manifest/glossary：段落级增量翻译（TM 记忆库 + 18 语术语表）
```

**质量门（全部自动化，0 error / 0 warn）**：

- `bookkit lint --all-versions`：结构、章节锚点、目录、版本串、lang/RTL、NUL、残留字、覆盖率、性能预算
- `bookkit check --claims`：README / index.html 的每一处「宣称数字与链接」 ↔ 真实内容逐条比对
- `bookkit build --verify`：构建产物与已发布成品逐章比对
- `bookkit split --strict-budget`：分章页 300KB / 5000 标签页级预算硬门禁
- `pytest tests/`：bookkit 核心模块边界用例（CI 必跑）
- `web_smoke.py`：25 个页面 console 零报错 + 锚点解析 + h3 计数
- 多语言逐节点对齐审计：译文与 zh-CN 源稿按位置 1:1 校验后发布

## 参赛材料

详见 [docs/competition/](docs/competition/)：[项目说明书](docs/competition/项目说明书.md)、
[答辩演示脚本](docs/competition/答辩演示脚本.md)、[数据与证据](docs/competition/数据与证据.md)。

---

## 这本书讲什么

全书十五篇，大致六块：

**基础（第 0–7 章）**：手机里到底有什么。SoC、运存与内存拓展、存储分别干什么，怎么管文件，Wi-Fi 和流量的区别，装 App 该注意什么（含手机病毒的原理分类与「伪装 System Service」恶意程序的识别），怎么把手机调顺手。

**软件与安全（第 8–26 章）**：账号怎么管、照片怎么备份、密码管理器与 Passkey、手机丢了第一时间做什么、诈骗短信怎么认、权限该不该给。

**生活场景（第 27–36 章）**：给长辈和孩子配手机、屏幕时间怎么控、车机互联、儿童与手机、智能家居、未来展望。这部分是实操向的，照着做就行。

**开发（第 37–80 章）**：从零学做 App。怎么跟 AI 描述需求、怎么让它写代码、怎么调试；再用 Kotlin / Compose、Swift / SwiftUI、ArkTS 分别在安卓、iOS、鸿蒙上各做一遍，直到上架。

**场景与创作（第 81–105 章）**：可穿戴健康、旅行（eSIM、离线地图、海外支付）、女性健康与心理、AI 短视频创作、竖屏短剧入门。

**展望与附录**：手机的下一程，加上 A–H 八个附录速查表。

每章开头有「本章导览」，结尾有「动手练习」。页面带阅读进度记忆、字号调节、深色模式和朗读；也做了 PWA，装到桌面后断网能看。iPhone 上有个前提要说清楚：约七天不打开，WebKit 会清理站点存储——低频使用请另存一份单文件版，站内第二次打开时也会横幅提醒一次。

写这本书的起因是我爸妈老问我「存储满了删什么」「这条中奖短信是真的吗」「照片怎么搬到新手机」。市面上要么是太浅的入门册子，要么是维修手册，把原理讲清楚的没几本。所以我写了一本，安卓和 iOS 都覆盖。

---

## 在线阅读

### v1.9 · 最新中文版 — 120 章 · 372 万字

- **在线阅读**：<https://classtechstar.github.io/Yihggh.github.io/>（站点首页即 v1.9）
- **仓库文件**：[v1.9/zh-CN.html](v1.9/zh-CN.html)（单文件 HTML，离线可开）
- 120 章全部扩写至每章约 3 万字；2026-11 起新增专题：手机病毒的原理与分类、伪装成 "System Service" 的恶意程序识别（第四章），开源协议详解（第二十三章附），eSIM 实操、离线地图、海外支付等旅行三章深编
- 源稿：[source/v1.9/](source/v1.9/)（已回写，`build --verify` 等价性为 CI 必过门禁）
- 多语言版、PDF 与 Android APK 目前基于 v1.8（见下方），v1.9 的翻译与多端制作进行中

### 最新版本 (v1.8) — 19 种语言可用（3 种审校）· 84 章

| 语言 | 在线阅读 | APK 安装包 |
|------|----------|------------|
| 简体中文 | [zh-CN.html](v1.8/zh-CN.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-zh-CN.apk) |
| 繁體中文 | [zh-TW.html](v1.8/zh-TW.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-zh-TW.apk) |
| 粵語 | [yue.html](v1.8/yue.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-yue.apk) |
| English | [en.html](v1.8/en.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-en.apk) |
| 한국어 | [ko.html](v1.8/ko.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-ko.apk) |
| 日本語 | [ja.html](v1.8/ja.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-ja.apk) |
| Русский | [ru.html](v1.8/ru.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-ru.apk) |
| Italiano | [it.html](v1.8/it.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-it.apk) |
| Português | [pt.html](v1.8/pt.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-pt.apk) |
| Español | [es.html](v1.8/es.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-es.apk) |
| Français | [fr.html](v1.8/fr.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-fr.apk) |
| Deutsch | [de.html](v1.8/de.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-de.apk) |
| العربية | [ar.html](v1.8/ar.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-ar.apk) |
| עברית | [he.html](v1.8/he.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-he.apk) |
| ภาษาไทย | [th.html](v1.8/th.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-th.apk) |
| Bahasa Indonesia | [id.html](v1.8/id.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-id.apk) |
| Bahasa Melayu | [ms.html](v1.8/ms.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-ms.apk) |
| Ελληνικά | [el.html](v1.8/el.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-el.apk) |
| 文言文 | [lzh.html](v1.8/lzh.html) | [APK](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/download/apk-v1.8-r6/MissingPhoneClass-1.8-lzh.apk) |

每种语言都是完整的 84 章单文件 HTML，可以离线打开。阿拉伯语和希伯来语做了从右到左排版。

---

## PDF 下载

XeLaTeX 排版，带目录和书签，五个 Release 共 93 本（17 + 19 × 4），全部免费（均基于 v1.8，v1.9 的 PDF 在制作计划中）。

| 版本 | Release | 内容 |
|------|---------|------|
| **v1.8**（推荐） | [latex-pdf-v1.8-20261028](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/latex-pdf-v1.8-20261028) | 19 种语言 × 84 章，书名统一版 |
| v1.8 旧版 | [latex-pdf-v1.8-final](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/latex-pdf-v1.8-final) | 19 种语言（旧书名） |
| v1.7 | [latex-pdf-v1.7](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/latex-pdf-v1.7) | 19 种语言 |
| v1.6 | [latex-pdf-v1.6](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/latex-pdf-v1.6) | 19 种语言 |
| v1.5 | [latex-pdf-v1.5](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/latex-pdf-v1.5) | 17 种语言 |

v1.5–v1.8 旧版 PDF 用的是各语言各自的旧书名（如英文 Master Your Phone!），
20261028 这一版起统一为《你缺失的那门手机课》及其译名。

[latex/](latex/) 里是 19 种语言的 LaTeX 源稿，想自己改排版可以直接编译。

---

## 历史版本

主分支保留 v1.9（最新中文版）与 v1.8（19 语言完整翻译版），更早版本打包放到了 Release：

- HTML 归档（v1.5–v1.7）：[html-archive](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/html-archive)
- HTML 归档（v1.3–v1.4）：[legacy-html-archive](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/legacy-html-archive)
- 源稿与翻译：[source/](source/)（中文）与 [source/translations/](source/translations/)（另外 18 种语言）

---

## Android 应用

19 种语言各一个独立应用（基于 v1.8），包名不同，可以同时装。正文内嵌在包里，离线能看；联网时才加载完整排版样式。需要 Android 5.0 以上。

下载见上面的语言表，或 [apk-v1.8-r6 Release](https://github.com/ClassTechStar/Your-Missing-Phone-Class/releases/tag/apk-v1.8-r6)。

**检查更新 · 自动更新**（r4 起内置）：

- 应用启动后自动检查更新（24 小时节流），也可点应用内左下角「更新」按钮手动检查
- 更新源默认是本仓库 GitHub Release 的 `apk-v*` 通道：发现新版本时弹窗展示发布说明，一键下载对应语言的 APK 并调起系统安装确认（Android 7.0+ 走 PackageInstaller 会话，更早版本走系统安装器）
- 「稍后再说」记住当前修订号，自动检查不再重复弹窗；仅向 api.github.com / github.com 发起查询与下载请求，不收集任何数据
- 渠道约定：tag `apk-v<书版号>-r<修订号>`（修订号 = versionCode），资产 `MissingPhoneClass-<书版号>-<lang>.apk`；网页端书版更新提示走 `v*` 通道，与应用通道互不影响

---

## 仓库结构

| 目录 | 说明 |
|------|------|
| `v1.9/` | 最新中文版：120 章，逐章约 3 万字（372 万字） |
| `v1.8/` | 19 种语言的单文件 HTML（完整翻译版，84 章） |
| `source/` | 中文源稿（单一事实源）：`chapters/` 84 章、`parts/` 11 篇导语、`book.json`；v1.9 源稿见 `source/v1.9/`（120 章，已回写） |
| `source/translations/` | 另外 18 种语言的翻译源稿，与成品逐章等价 |
| `manifest/` | `languages.json`：语言元数据、版本门禁、入口页卡片；`tm/` 翻译记忆库；`glossary/` 18 语术语表 |
| `bookkit/` | Python 工具链（零依赖）：extract / build / split / quick / tm / lint / check / index / i18n / latex / release |
| `tests/` | bookkit 单元测试（CI 必跑） |
| `docs/` | 参赛材料、i18n 管线指南、双许可评估 |
| `scripts/` | 质检与维护脚本，见 [scripts/README.md](scripts/README.md) |
| `latex/` | 19 种语言的 LaTeX 书稿源文件与编译产物 |
| `mcp/` | 本书结构的 MCP 查询服务器，AI 客户端可以直连查章节 |
| `quiz/` | 章节自测题库（zh-CN 120 章 600 题 · ja 77 章 258 题）与 [quiz.html](quiz.html) 答题页 |
| `index.html` | 多语言阅读入口页（卡片块由 `bookkit index` 生成） |
| `手机课-LaTeX-PDF/` | 排版管线脚本（typeset.py，PDF 可复现；大文件见 Releases） |

## 工具链

```bash
python -m bookkit lint                     # 结构/锚点/目录/版本串/lang 检查
python -m bookkit check --claims --index   # README / index.html 宣称值与死链校验
python -m bookkit build --verify           # 源稿重建 HTML，与成品逐章比对
python -m bookkit i18n --report coverage.md
python scripts/html_audit.py               # 全量审计（顺序/编号/排版产物）
```

几点说明：

- 源稿是唯一事实源。中文和另外 18 种语言都是 Markdown，改完一键重建 HTML。
  构建产物和线上成品逐章比对，19 种语言全部等价。
- 翻译从成品反解而来，`python scripts/extract_translations.py` 会逐章校验保真度。
- 质检有两道闸门：`html_audit.py` 管 HTML，`pdf_audit.py` 管 PDF 书签与编号。

### 去 AI 味管线（v1.9 内容治理）

```bash
python scripts/ai_flavor_score.py source/v1.9/chapters --out state/flavor_report.html
#   逐章 AI 味诊断器。只用于找最差的章，不用于验收（Goodhart：分数变门禁就会被优化掉）
python scripts/voice_lint.py --fix         # 第一层文本手术：句式/黑名单/列表收尾
python scripts/apply_titles.py --fix       # 章标题模板破除 + 同步标题互引
python scripts/inject_version_anchor.py --fix   # 给含操作路径的章加版本锚点
python scripts/build_path_db.py            # 从源稿生成 path_db.json（操作路径单一真源）
python scripts/path_check.py               # 路径库巡检：字段/覆盖率/过期/一致性
python scripts/deai_check.py --dir source/v1.9/chapters   # 单章结构体检
python scripts/update_claims.py --fix      # 内容改完刷新字数宣称
```

- 声音基准见 [VOICE.md](VOICE.md)，证据注入规范见 [docs/deai/evidence_spec.md](docs/deai/evidence_spec.md)，
  工程记录见 [docs/deai/DEAI_REPORT.md](docs/deai/DEAI_REPORT.md)。
- **路径库不等于实机复测**：`path_db.json` 记录的是**核对基准版本**，
  全书没做逐台设备的逐条复测，这条线不越。

## 浏览器支持

阅读器增强功能（目录、搜索、字号、书签、评分）的最低版本：

| 浏览器 | 最低版本 |
| --- | --- |
| Chrome / Edge / Android System WebView | 84（2020-07） |
| Safari（macOS / iOS） | 14 |
| Firefox | 78 |

低于上述版本时，正文仍可正常阅读与打印（静态 HTML），仅部分增强功能不可用。

## 已知问题

- v1.5–v1.7 已归档。其中 v1.7 有六种语言（it/ko/pt/ru/yue/zh-TW）缺第 37–41 章，
  v1.6 有零星缺章，详见归档说明。v1.8 无缺章，请优先读 v1.8。
- 文言文（lzh）v1.7 的旧文件曾有 NUL 字符损坏，已修复；推荐阅读 [v1.8/lzh.html](v1.8/lzh.html)。

## 交流与版权

- 项目 QQ 群：1074995524
- 哔哩哔哩：[@ClassTechStar](https://space.bilibili.com/702063384)
- **发现错误**：走 [勘误页 errata.html](errata.html)（含报错模板与已修条目清单），
  或直接到 QQ 群提。勘误提交后中位 7 天内给出回应，每季度一个修订版。
- **各语言版本的可靠程度不一样**：简体中文是人工审校版，其余为机翻 + 抽查，
  分级见 [languages.html](languages.html)——本书不假装 19 种语言同样可靠。
- 参与贡献（勘误 / 翻译 / 工具链）见 [CONTRIBUTING.md](CONTRIBUTING.md)；
  翻译走增量管线（[docs/i18n/weblate-guide.md](docs/i18n/weblate-guide.md)），只翻变更段
- 许可模式正在评估双许可（正文 CC BY-SA + 代码 Apache-2.0），
  见 [docs/legal/dual-licensing-evaluation.md](docs/legal/dual-licensing-evaluation.md)

本作品采用 [知识共享署名-非商业性使用-相同方式共享 4.0 国际许可协议](https://creativecommons.org/licenses/by-nc-sa/4.0/) 进行许可。
