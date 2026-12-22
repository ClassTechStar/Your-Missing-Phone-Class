# Learnings —— 会话纠错沉淀

> 方案 §14.3：这文件记录**这个项目上反复踩的坑**与由此定下的口径。
> 每条都写「现象 → 根因 → 口径」，方便下一个人（或下一个会话）别再踩一遍。
> 新增条目请写清**日期**与**当时的证据**，别写空泛的感想。

---

## L1 分数一旦变成门禁就会被优化掉

**现象**：`ai_flavor_score` 的 AI 味分数本来只是用来**排序找最差的章**。
后来有人提议把它做成 CI 阈值。

**根因**：Goodhart 定律——指标一旦成为目标，就不再是好指标。
之后优化会朝着「压分数」而不是「写得更像人」走，最后得到的是「刻意口语化的书面语」。

**口径**（§5 原则 3）：检测器只用于**找最差章**（排序输入），永不做验收门禁。
真要验收，用**可观察的事实**：朗读是否顺畅、句子是否重复套路、断言是否可解析。

## L2 门禁只增不减

**现象**：某次为了修一个误报，把某条检查从 `manifest/languages.json` 的 `checks` 里降级了。

**根因**：`bookkit/manifest.py:44-50` 的 `check_level()` —— **checks 里缺键 = off = 规则静默不跑**。
降级容易，事后没人记得降过。

**口径**（§5 原则 8）：检查只增不减。确需临时豁免，写在 commit message 与
`docs/deai/DEAI_REPORT.md` 的诚实清单里，别静默关掉。

## L3 生成物不许手改

**现象**：为了让某页看起来对，直接编辑了 `v1.9/zh-CN.html` 里的 HTML。

**根因**：成品是派生物。改了它，下次 `bookkit build` 就把它冲掉；
而且 v1.9 有「源稿↔成品等价性」门禁（`build --book source/v1.9/book.json --verify`），
手改成品会被直接拦下。

**口径**：改内容回 `source/`，再重建，再跑门禁。
生成物清单见 `AGENTS.md` 第六节。

## L4 阅读器运行时是跨 19 语槽位对齐的

**现象**：想在分章页上加一个「全书搜索」框，第一反应是改 `source/shared/reader.js`。

**根因**：`scripts/build_reader.py` 用**位置对齐**把规范源的字符串槽位映射到 19 份语言模板。
加一个字符串 = 19 个模板各加一条 + 重跑生成器 + **重建 19 个单文件 + v1.9 + 124 个分章页**。
爆炸半径极大，且槽位错位会静默串语言。

**口径**：新 UI 优先用**独立页**（`quiz.html` / `errata.html` / `languages.html` 先例）承载；
确实要动阅读器时，把「重建全部产物」当成这次改动的一部分来计划和验收。

## L5 断言抓不到「静默失败」

**现象**：Service Worker 的 `scope` 比 `sw.js` 脚本浅，浏览器直接拒绝注册，
**PWA 离线阅读其实是失效的**——但页面看不出坏，控制台也没有 error。

**根因**：注册失败被 `.catch(function (err) { console.warn('SW 注册失败：', err); })` 吞掉；
而冒烟测试的「console 零 error」只查 error 级；`navigator.serviceWorker.ready` 是
**同源级**的——别的页面注册成功就会让它 resolve。

**口径**：关键能力不能只靠「页面能打开」判定，要**显式断言结果**：
- SW：读页面自己的 `register(script, {scope})` 参数 → 真注册一次 → 看浏览器认不认；
- 题库：fetch 失败时页面不报错、只是空着 → **单独数章节卡片**；
- 任何「静默失败」的路径，都要有一条**只看结果不看日志**的断言。

## L6 CDN 缓存会骗人

**现象**：验收线上时，`index.html` 拿到的是上一版内容——而本地文件是对的。

**根因**：GitHub Pages 边缘缓存。**新增文件立刻可见，已存在的文件可能还吃旧缓存**，
一次验收里「新文件是新的、旧文件是旧的」混在一起，极像部署坏了。

**口径**：验收线上必须**穿透缓存**（随机查询串 + `Cache-Control: no-cache`），
并且**等部署真正生效**再验；否则会把「还在滚」误判成「改坏了」。
本仓库的缓存期实测在分钟级。

## L7 门禁不止一个

**现象**：以为 `scripts/deai_gate.py` 68/68 全绿就等于站点没问题。

**根因**：`scripts/web_smoke.py`（浏览器冒烟）**不在** deai_gate 里，
必须单独跑。CI 的 `audit` job 会跑它，但本地跑门禁不会。

**口径**：发布前跑 `deai_gate.py` + `web_smoke.py` + 站点自检脚本。
`AGENTS.md` 第七节列全。

## L8 lint 规则要先在 manifest 登记

**现象**：在 `bookkit/lint.py` 里加了一条规则，跑起来没反应。

**根因**：`mf.check_level(version, "规则名")` —— `manifest/languages.json` 的
`versions.<v>.checks` 里**没有这个键 → 等级 off → 规则静默不跑**。
（`CHECK_ORDER` 那个常量全仓无引用，别指望加进去就生效。）

**口径**：加规则必须同时在 `manifest/languages.json` 的**每个**版本下登记，
并确认「没有该数据的章节不会因此变红」（向后兼容）。

## L9 「存在」不等于「已审校」

**现象**：19 种语言版本齐全，读者以为 19 种语言同样完美。

**根因**：其中 15 种是机翻 + 术语统一，只有 3 种有实际审校投入。

**口径**（§5 原则 7 / §13.5）：`manifest/languages.json` 的 `quality.stars/label/note`
是对外承诺，改它等于改承诺；机翻产物必须标注；抽检比例公开。
「全语种存在」≠「全语种可读」。

## L10 声称「跑过了」之前先把输出贴出来

**现象**：报告里写「已验证」，但实际只有静态阅读。

**根因**：报告与执行的脱节。

**口径**（§14.1 证据标签）：用 `EXECUTED-FULL` / `EXECUTED-SMOKE` / `STATIC-ONLY` / `NOT RUN`
四个标签区分；贴命令与输出；没跑就写没跑，别用「已完成」这种空话。

## L11 诚实清单比成果清单重要

**现象**：每轮收尾都写「完成了什么」，但没人写「还差什么」。

**根因**：只报成果，缺口就被淡忘了。

**口径**：每轮收尾给**诚实的未完成清单**：事项 + 为什么没做 + 需要谁来做。
本项目的清单在 `docs/deai/DEAI_REPORT.md`（每轮一节）与 `docs/optimization/PLAN.md`（状态列）。

## L12 规范要写清楚「选哪个 URL」

**现象**：站点根 `index.html` 与 `/v1.9/zh-CN.html` 是**同一本书的逐字节副本**，
两个 URL 都在索引里 = 重复内容。

**根因**：分章化与单文件版并存时，规范 URL 没人定；
后来加 canonical 时，又漏了「分章页会继承书页 head 里的 canonical」，
结果 121 个章节页全部被判成站点根的副本。

**口径**：同一份内容出现在多个 URL 时，**只有一个**能自指 canonical，其余全部指向它；
并在 `sync_site.py` 里加自检（两份副本的 canonical 必须一致 + 每个分章页恰好一个且指向自己）。

---

## L13 门禁编排器自己也可能是假门禁

**现象**：`scripts/deai_gate.py` 的日志里明明打了 `[FAIL] 单元测试`（pytest 报
`1 failed, 220 passed`），汇总却写「68/68 项通过 / 全部通过」，退出码 0。

**根因**：`gate()` 返回两段 `(ok, tail)`，而 `main()` 里是
`results.append(gate(...))`，随后 `bad = [n for n, ok in results if not ok]`
把这两段当成 `(name, ok)` 解包——`ok` 取到的其实是 **tail 字符串**。
非空 tail 是真值，于是 `not ok` 为假：**失败命令只要有输出，这条失败就被算成通过**。
更阴的是：失败命令**没有**输出时反而会正确判红，所以这个 bug 只在
「失败且有输出」时发作——也就是最常见的失败形态。

**口径**：门禁编排器本身要有**回归测试**（喂一条「失败且有输出」的命令，
断言退出码非零）。本轮已补 `tests/test_deai_gate.py`（5 个用例）。
另外：`gate()` 返回值改成三段 `(name, ok, tail)`，让解包错位在类型上就不可能发生。

> 这条与 L2 是同一类问题的两面：**门禁只增不减的前提，是门禁真的会红。**

## L14 GitHub Pages 部署 502 会留下卡住的 deployment

**现象**：站点仓库推上去后，Pages 的 build 成功、deploy 失败，报
`Failed to create deployment (status: 502) … is githubstatus.com reporting a Pages outage?`
再推一次，这次报的是另一回事：
`due to in progress deployment. Please cancel <上一次那个 sha> first or wait for it to complete.`
——重推并不能解锁，它被上一个失败留下的 deployment 挡住了。

**根因**：502 之后，Pages 后端那次 deployment 停在「进行中」没被收尾，
于是同仓库的**后续**部署一律被拒。

**口径**：
- 先看 `gh run list --repo <站点仓>` 与 `gh run view <run> --log-failed`，
  分清是「本次内容有问题」还是「平台侧故障」；
- 用 `POST /repos/<owner>/<repo>/deployments/<id>/statuses`（`state=inactive`）
  把卡住的 deployment 标为 inactive，再 `gh run rerun <run>` 重跑；
- 站点仓库是**浅克隆**（`--depth 1`）时，`git clone` 容易在 pack 阶段卡住；
  改用 `git fetch --depth 1 origin main` + `git checkout -B main FETCH_HEAD` 能绕开。


## 维护说明

- 本文件由会话维护，**改内容不需要走门禁**（纯文档）。
- 但凡在这条里写下新条目，请同时把对应的**门禁**补上——否则下一个会话还会踩同一个坑。
