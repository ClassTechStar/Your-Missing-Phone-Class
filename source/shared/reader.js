/* 共享阅读器运行时（由 scripts/build_reader.py 生成，勿手改）。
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

 (function() {
 'use strict';

 const $ = (sel, ctx) => (ctx || document).querySelector(sel);
 const $$ = (sel, ctx) => [...(ctx || document).querySelectorAll(sel)];

 const html = document.documentElement;
 const body = document.body;
 const navbar = $(__R[1]);
 const sidebar = $(__R[2]);
 const overlay = $(__R[3]);
 const menuToggle = $(__R[4]);
 const backToTop = $(__R[5]);
 const progressBar = $(__R[6]);
 const searchOverlay = $(__R[7]);
 const searchInput = $(__R[8]);
 const searchResults = $(__R[9]);
 const tocProgressBar = $(__R[10]);
 const readingProgressText = $(__R[11]);
 const readingPercent = $(__R[12]);
 const contentEl = $(__R[13]);
 const tocList = $(__R[14]);
 const tocFilter = $(__R[15]);
 const printBtn = $(__R[16]);
 const quickSearch = $(__R[17]);
 const quickTheme = $(__R[18]);
 const quickPrint = $(__R[19]);
 const quickToc = $(__R[20]);
 let themeToggle = null;
 const restoreToast = $(__R[21]);
 const restoreToastText = $(__R[22]);
 const restoreBtn = $(__R[23]);
 const dismissBtn = $(__R[24]);

 // ===== 主题 =====
 function syncThemeControls() {
 const isDark = html.classList.contains(__R[25]);
 const nextLabel = isDark ? __R[26] : __R[27];
 [themeToggle, quickTheme].filter(Boolean).forEach(btn => {
 btn.setAttribute(__R[28], nextLabel);
 btn.setAttribute(__R[29], nextLabel);
 btn.setAttribute(__R[30], String(isDark));
 });
 }
 function systemPrefersDark() {
 try { return !!(window.matchMedia && window.matchMedia(__R[31]).matches); }
 catch (e) { return false; }
 }
 function applyTheme(theme, persist) {
 const resolvedTheme = theme === __R[32] ? __R[33] : theme === __R[34] ? __R[35]
 : (systemPrefersDark() ? __R[36] : __R[37]);
 html.classList.toggle(__R[38], resolvedTheme === __R[39]);
 body.classList.toggle(__R[40], resolvedTheme === __R[41]);
 html.setAttribute(__R[42], resolvedTheme);
 body.setAttribute(__R[43], resolvedTheme);
 if (persist) { try { localStorage.setItem(__R[44], theme); } catch (e) {} }
 syncThemeControls();
 }
 let savedTheme = __R[45];
 try { savedTheme = localStorage.getItem(__R[46]) || __R[47]; } catch (e) {}
 applyTheme(savedTheme, false);
 function toggleTheme() {
 applyTheme(html.classList.contains(__R[48]) ? __R[49] : __R[50], true);
 }
 themeToggle = $(__R[51]);
 if (themeToggle) themeToggle.addEventListener(__R[52], (e) => {
 e.preventDefault();
 toggleTheme();
 });
 if (quickTheme) quickTheme.addEventListener(__R[53], (e) => {
 e.preventDefault();
 toggleTheme();
 });

 // ===== 滚动：进度 + 阴影 + 返回顶部 + 目录进度 + 进度环 =====
 const sections = $$(__R[54]);
 const totalChapters = sections.length;
 if (readingProgressText) readingProgressText.textContent = __T(0)([totalChapters]);

 // 进度环参数
 const progressRingFg = backToTop ? backToTop.querySelector(__R[55]) : null;
 const RING_CIRCUMFERENCE = 2 * Math.PI * 18; // r=18
 if (progressRingFg) progressRingFg.setAttribute(__R[56], RING_CIRCUMFERENCE.toFixed(1));

 let ticking = false;
 function onScroll() {
 if (!ticking) {
 requestAnimationFrame(() => {
 const scrollY = window.scrollY;
 const docHeight = document.documentElement.scrollHeight - window.innerHeight;
 const progress = docHeight > 0 ? (scrollY / docHeight) * 100 : 0;
 if (progressBar) progressBar.style.width = progress + __R[57];

 // 进度环更新
 if (progressRingFg) {
 const offset = RING_CIRCUMFERENCE - (progress / 100) * RING_CIRCUMFERENCE;
 progressRingFg.setAttribute(__R[58], offset.toFixed(1));
 }

 if (navbar) {
 if (scrollY > 50) {
 navbar.classList.add(__R[59], __R[60], __R[61], __R[62]);
 } else {
 navbar.classList.remove(__R[63], __R[64], __R[65], __R[66]);
 }
 }

 if (backToTop) {
 if (scrollY > 300) {
 backToTop.classList.remove(__R[67], __R[68]);
 backToTop.classList.add(__R[69], __R[70]);
 } else {
 backToTop.classList.add(__R[71], __R[72]);
 backToTop.classList.remove(__R[73], __R[74]);
 }
 }

 // 阅读到第几章
 let passedChapters = 0;
 const viewportTop = scrollY + 100;
 sections.forEach(sec => {
 if (sec.offsetTop <= viewportTop) passedChapters++;
 });
 if (readingProgressText) {
 const passed = Math.max(0, Math.min(totalChapters, passedChapters));
 readingProgressText.textContent = __T(1)([passed, totalChapters]);
 }
 if (readingPercent) {
 const pct = Math.round(progress);
 readingPercent.textContent = pct + __R[75];
 }
 if (tocProgressBar) {
 tocProgressBar.style.transform = __T(2)([Math.min(1, progress/100)]);
 }

 ticking = false;
 });
 ticking = true;
 }
 }
 window.addEventListener(__R[76], onScroll, { passive: true });

 if (backToTop) {
 backToTop.addEventListener(__R[77], () => {
 window.scrollTo({ top: 0, behavior: __R[78] });
 });
 }

 // ===== 阅读位置记忆 =====
 const POSITION_KEY = __R[79];
 const POSITION_CHAPTER_KEY = __R[80];
 const POSITION_SECTION_KEY = __R[81];
 const POSITION_OFFSET_KEY = __R[82];
 let savePosTimer = null;
 function saveReadingPosition() {
 const scrollY = window.scrollY;
 if (scrollY < 200) return; // 太靠前不保存
 localStorage.setItem(POSITION_KEY, scrollY.toString());
 // 找到当前章节名、章 id 与章内偏移（恢复时按 id 定位，避免占位高度漂移）
 let currentChapter = __R[83];
 let currentSectionId = __R[84];
 let currentOffset = 0;
 const viewportTop = scrollY + 100;
 for (let i = sections.length - 1; i >= 0; i--) {
 if (sections[i].offsetTop <= viewportTop) {
 const h3 = sections[i].querySelector(__R[85]);
 if (h3) currentChapter = h3.textContent;
 currentSectionId = sections[i].getAttribute(__R[86]) || __R[87];
 currentOffset = Math.max(0, scrollY - sections[i].offsetTop);
 break;
 }
 }
 if (currentChapter) localStorage.setItem(POSITION_CHAPTER_KEY, currentChapter);
 if (currentSectionId) {
 localStorage.setItem(POSITION_SECTION_KEY, currentSectionId);
 localStorage.setItem(POSITION_OFFSET_KEY, String(currentOffset));
 // 分章页专用：按章 id 保存章内偏移（全局键只记“全书最后位置”）
 try { localStorage.setItem(__R[88] + currentSectionId, String(currentOffset)); } catch (e) {}
 }
 }
 window.addEventListener(__R[89], () => {
 clearTimeout(savePosTimer);
 savePosTimer = setTimeout(saveReadingPosition, 1000);
 }, { passive: true });

 // 页面加载时恢复位置
 // 分章页由 split 在 <html> 上写入 data-reader-mode/chapter-id；单文件没有这两个属性
 const READER_MODE = document.documentElement.getAttribute(__R[90]) || __R[91];
 const CHAPTER_ID = document.documentElement.getAttribute(__R[92]) || __R[93];

 function tryRestorePosition() {
 let savedPos = parseInt(localStorage.getItem(POSITION_KEY) || __R[94], 10);
 const savedChapter = localStorage.getItem(POSITION_CHAPTER_KEY) || __R[95];
 let savedSectionId = localStorage.getItem(POSITION_SECTION_KEY) || __R[96];
 const savedOffset = parseInt(localStorage.getItem(POSITION_OFFSET_KEY) || __R[97], 10);
 if (READER_MODE === __R[98]) {
 // 只有“上次读的就是本章”才恢复；翻到新章一律从顶部开始，且不弹提示
 // （旧实现直接跳 savedPos，而 savedPos 是另一页的像素 → 每次翻章落在章尾）
 if (!CHAPTER_ID || savedSectionId !== CHAPTER_ID) return;
 let offset = 0;
 try { offset = parseInt(localStorage.getItem(__R[99] + CHAPTER_ID) || __R[100], 10); } catch (e) {}
 if (!(offset > 500)) return;
 window.scrollTo({ top: offset, behavior: __R[101] });
 savedSectionId = __R[102];
 savedPos = offset;          // 复用下方统一的本地化 toast 逻辑
 } else if (savedSectionId && !document.getElementById(savedSectionId)) {
 // 单文件：保存的章节不在本文档里就留在顶部
 savedSectionId = __R[103];
 }
 if (savedPos > 500 && savedChapter && restoreToast && restoreToastText) {
 // 方案 W5：默认直达上次位置。优先按章节 id 定位：content-visibility 下
 // 直接跳 scrollY 会因未渲染章节的占位高度而漂移；先强制渲染该章再补章内偏移。
 const sectionEl = savedSectionId ? document.getElementById(savedSectionId) : null;
 if (sectionEl) {
 sectionEl.scrollIntoView({ behavior: __R[104], block: __R[105] });
 requestAnimationFrame(() => {
 window.scrollTo({ top: sectionEl.offsetTop + savedOffset, behavior: __R[106] });
 });
 } else {
 window.scrollTo({ top: savedPos, behavior: __R[107] });
 }
 restoreToastText.textContent = __T(3)([savedChapter]);
 setTimeout(() => restoreToast.classList.add(__R[108]), 800);
 // 10秒后自动隐藏
 setTimeout(() => restoreToast.classList.remove(__R[109]), 15000);
 }
 }
 if (restoreBtn) {
 // 位置已自动恢复：按钮改为「撤销」，把读者送回本次打开时的位置（顶部）
 restoreBtn.addEventListener(__R[110], () => {
 window.scrollTo({ top: 0, behavior: __R[111] });
 if (restoreToast) restoreToast.classList.remove(__R[112]);
 });
 }
 if (dismissBtn) {
 dismissBtn.addEventListener(__R[113], () => {
 if (restoreToast) restoreToast.classList.remove(__R[114]);
 });
 }

 // ===== 滚动入场动画 =====
 // 渐进增强：只有观察器可用时才启用隐藏态，否则正文保持默认可见
 const supportsIO = __R[115] in window;
 if (supportsIO) html.classList.add(__R[116]);
 const visibleObserver = supportsIO ? new IntersectionObserver((entries) => {
 entries.forEach(entry => {
 if (entry.isIntersecting || entry.intersectionRatio > 0) {
 entry.target.classList.add(__R[117]);
 visibleObserver.unobserve(entry.target);
 }
 });
 }, { rootMargin: __R[118], threshold: 0 }) : null;
 // 阈值必须为 0：超长章节用 0.05 永远达不到，会整章白屏
 // 兜底：观察器若因任何原因未触发，2 秒后强制全部显示
 setTimeout(() => {
 sections.forEach(sec => sec.classList.add(__R[119]));
 }, 2000);
 // 第一屏的内容直接可见
 sections.forEach((sec, i) => {
 const rect = sec.getBoundingClientRect();
 if (!visibleObserver || rect.top < window.innerHeight) {
 sec.classList.add(__R[120]);
 } else {
 visibleObserver.observe(sec);
 }
 });

 // ===== 侧边栏打开/关闭 =====
 function openSidebar() {
 sidebar.classList.remove(__R[121]);
 overlay.classList.remove(__R[122]);
 body.classList.add(__R[123]);
 if (menuToggle) menuToggle.setAttribute(__R[124], __R[125]);
 }
 function closeSidebar() {
 sidebar.classList.add(__R[126]);
 overlay.classList.add(__R[127]);
 body.classList.remove(__R[128]);
 if (menuToggle) menuToggle.setAttribute(__R[129], __R[130]);
 }
 if (menuToggle) menuToggle.addEventListener(__R[131], () => {
 if (sidebar.classList.contains(__R[132])) openSidebar();
 else closeSidebar();
 });
 if (overlay) overlay.addEventListener(__R[133], closeSidebar);

 // 快捷工具：打开目录
 if (quickToc) quickToc.addEventListener(__R[134], () => {
 if (window.innerWidth < 1024) openSidebar();
 else window.scrollTo({ top: 0, behavior: __R[135] });
 });

 // ===== 全局锚点导航：补偿固定导航栏偏移 =====
 // 必须用 scrollIntoView 而非手动算坐标：.content-section 设了
 // content-visibility:auto + contain-intrinsic-size(auto 500px)，屏幕外章节
 // 按估算高度占位，getBoundingClientRect 拿到的是占位坐标，直接 scrollTo
 // 会落到错误位置（越靠后的章节累计偏差越大）。scrollIntoView 由浏览器
 // 负责按需渲染目标并定位，配合 html{scroll-padding-top:5rem} 抵消固定
 // 导航栏高度。
 function scrollToAnchor(id) {
 const el = document.getElementById(id);
 if (!el) return;
 // content-visibility:auto 下未渲染区块按估算高度占位，滚动落点会随
 // 就地渲染（占位 → 实高）漂移。对策：instant 归位后跨帧校准——
 // 渲染扩张发生在帧边界，同帧内量两次只会得到「没动」的假收敛，
 // 必须等下一帧回读落点，不在导航栏下沿就再滚，几帧内收敛后再平滑。
 const pad = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
 let tries = 0;
 const calibrate = () => {
 tries += 1;
 el.scrollIntoView({ behavior: __R[136], block: __R[137] });
 requestAnimationFrame(() => {
 const top = el.getBoundingClientRect().top;
 if (tries < 8 && Math.abs(top - pad) > 2) {
 calibrate();
 return;
 }
 requestAnimationFrame(() => {
 el.scrollIntoView({ behavior: __R[138], block: __R[139] });
 el.classList.add(__R[140]);
 setTimeout(() => el.classList.remove(__R[141]), 1200);
 });
 });
 };
 calibrate();
 // 渲染扩张（占位 → 实高）可能在校准收敛之后才落地，落点会被再推偏：
 // 随后几拍复查，漂了就重新校准。每章只渲染一次，几拍内彻底稳定。
 [300, 800, 1600].forEach(ms => setTimeout(() => {
 if (Math.abs(el.getBoundingClientRect().top - pad) > 2) calibrate();
 }, ms));
 }
 document.addEventListener(__R[142], (e) => {
 const link = e.target.closest(__R[143]);
 if (!link) return;
 const href = link.getAttribute(__R[144]);
 if (!href || href === __R[145] || href === __R[146]) return;
 e.preventDefault();
 const targetId = href.slice(1);
 if (window.innerWidth < 1024) closeSidebar();
 requestAnimationFrame(() => scrollToAnchor(targetId));
 }, { passive: false });

 // 初始 #hash 载入走同一套校准：现代浏览器对 content-visibility:auto 的目标
 // 会先渲染再定位，这里补一次 instant 落点，兜住占位未渲染时的定位偏差。
 window.addEventListener(__R[147], () => {
 if (location.hash.length > 1) scrollToAnchor(location.hash.slice(1));
 });

 // ===== 目录折叠 =====
 $$(__R[148]).forEach(btn => {
 btn.addEventListener(__R[149], (e) => {
 e.preventDefault();
 e.stopPropagation();
 const targetId = btn.dataset.target;
 if (!targetId) return;
 const childList = document.getElementById(targetId);
 if (!childList) return;
 const icon = btn.querySelector(__R[150]);
 const isOpen = childList.classList.contains(__R[151]);
 childList.classList.toggle(__R[152], !isOpen);
 if (icon) {
 icon.classList.toggle(__R[153], !isOpen);
 icon.classList.toggle(__R[154], isOpen);
 }
 });
 });

 // ===== 目录筛选 =====
 if (tocFilter && tocList) {
 tocFilter.addEventListener(__R[155], () => {
 const q = tocFilter.value.trim().toLowerCase();
 $$(__R[156], tocList).forEach(parent => {
 let hasMatch = false;
 $$(__R[157], parent).forEach(a => {
 const txt = a.textContent.toLowerCase();
 const show = !q || txt.includes(q);
 a.closest(__R[158]).style.display = show ? __R[159] : __R[160];
 if (show) hasMatch = true;
 });
 parent.style.display = hasMatch ? __R[161] : __R[162];
 });
 });
 }

 // ===== 目录高亮 =====
 const tocLinkMap = new Map();
 $$(__R[163]).forEach(item => {
 const href = item.getAttribute(__R[164]);
 if (href && href.startsWith(__R[165])) {
 tocLinkMap.set(href.slice(1), item);
 }
 });

 let currentActive = null;
 function ensureParentExpanded(link) {
 if (!link) return;
 const parentLi = link.closest(__R[166]);
 if (!parentLi) return;
 const childList = parentLi.querySelector(__R[167]);
 if (childList && !childList.classList.contains(__R[168])) {
 childList.classList.add(__R[169]);
 const btn = parentLi.querySelector(__R[170]);
 if (btn) {
 btn.classList.remove(__R[171]);
 btn.classList.add(__R[172]);
 }
 }
 }
 let observer = null;
 if (__R[173] in window) {
 observer = new IntersectionObserver((entries) => {
 entries.forEach(entry => {
 if (entry.isIntersecting) {
 const id = entry.target.getAttribute(__R[174]);
 if (currentActive) currentActive.classList.remove(__R[175]);
 const link = tocLinkMap.get(id);
 if (link) {
 link.classList.add(__R[176]);
 currentActive = link;
 ensureParentExpanded(link);
 try { link.scrollIntoView({ block: __R[177], behavior: __R[178] }); } catch (e) { link.scrollIntoView(); }
 }
 }
 });
 }, { root: null, rootMargin: __R[179], threshold: 0 });

 }
 sections.forEach(section => { if (observer) observer.observe(section); });

 // ===== 书签系统 =====
 const BOOKMARKS_KEY = __R[180];
 function getBookmarks() {
 try {
 const v = JSON.parse(localStorage.getItem(BOOKMARKS_KEY) || __R[181]);
 return Array.isArray(v) ? v.filter(x => typeof x === __R[182]) : [];
 } catch (e) { return []; }
 }
 function saveBookmarks(bm) { localStorage.setItem(BOOKMARKS_KEY, JSON.stringify(bm)); }
 function toggleBookmark(id) {
 let bm = getBookmarks();
 const idx = bm.indexOf(id);
 if (idx >= 0) bm.splice(idx, 1);
 else bm.push(id);
 saveBookmarks(bm);
 return idx < 0; // true = added
 }
 function isBookmarked(id) { return getBookmarks().includes(id); }

 // 给每个章节添加书签按钮
 sections.forEach(sec => {
 const id = sec.id;
 if (!id) return;
 const h3 = sec.querySelector(__R[183]);
 if (!h3) return;
 const btn = document.createElement(__R[184]);
 btn.className = __R[185] + (isBookmarked(id) ? __R[186] : __R[187]);
 btn.innerHTML = __R[188] + (isBookmarked(id) ? __R[189] : __R[190]) + __R[191];
 btn.setAttribute(__R[192], isBookmarked(id) ? __R[193] : __R[194]);
 btn.addEventListener(__R[195], () => {
 const added = toggleBookmark(id);
 btn.classList.toggle(__R[196], added);
 btn.querySelector(__R[197]).textContent = added ? __R[198] : __R[199];
 btn.setAttribute(__R[200], added ? __R[201] : __R[202]);
 // 更新侧边栏标记
 updateTocBookmark(id, added);
 });
 // 插入到h3后面
 h3.parentNode.insertBefore(btn, h3.nextSibling);
 });

 function updateTocBookmark(id, isBookmarked) {
 const tocLink = tocLinkMap.get(id);
 if (tocLink) {
 tocLink.classList.toggle(__R[203], isBookmarked);
 }
 }
 // 初始化侧边栏书签标记
 getBookmarks().forEach(id => updateTocBookmark(id, true));

 // ===== 章节完成勾选 =====
 const COMPLETED_KEY = __R[204];
 function getCompleted() {
 try {
 const v = JSON.parse(localStorage.getItem(COMPLETED_KEY) || __R[205]);
 return Array.isArray(v) ? v.filter(x => typeof x === __R[206]) : [];
 } catch (e) { return []; }
 }
 function saveCompleted(arr) { localStorage.setItem(COMPLETED_KEY, JSON.stringify(arr)); }
 function toggleCompleted(id) {
 let arr = getCompleted();
 const idx = arr.indexOf(id);
 if (idx >= 0) arr.splice(idx, 1);
 else arr.push(id);
 saveCompleted(arr);
 return idx < 0;
 }
 function isCompleted(id) { return getCompleted().includes(id); }

 sections.forEach(sec => {
 const id = sec.id;
 if (!id) return;
 const h3 = sec.querySelector(__R[207]);
 if (!h3) return;
 // 找到meta条或h3前面的元素
 const metaDiv = h3.previousElementSibling;
 const check = document.createElement(__R[208]);
 check.className = __R[209] + (isCompleted(id) ? __R[210] : __R[211]);
 check.innerHTML = __R[212] + (isCompleted(id) ? __R[213] : __R[214]) + __R[215];
 check.setAttribute(__R[216], isCompleted(id) ? __R[217] : __R[218]);
 check.addEventListener(__R[219], () => {
 const done = toggleCompleted(id);
 check.classList.toggle(__R[220], done);
 check.querySelector(__R[221]).textContent = done ? __R[222] : __R[223];
 check.setAttribute(__R[224], done ? __R[225] : __R[226]);
 // 更新侧边栏
 updateTocCompleted(id, done);
 // 更新完成进度
 updateCompletedProgress();
 });
 if (metaDiv && metaDiv.classList.contains(__R[227])) {
 metaDiv.appendChild(check);
 } else {
 h3.parentNode.insertBefore(check, h3.nextSibling.nextSibling);
 }
 });

 function updateTocCompleted(id, done) {
 const tocLink = tocLinkMap.get(id);
 if (tocLink) {
 tocLink.classList.toggle(__R[228], done);
 }
 }
 getCompleted().forEach(id => updateTocCompleted(id, true));

 function updateCompletedProgress() {
 const completed = getCompleted().length;
 if (readingProgressText) {
 // 也更新完成数显示
 const passed = parseInt(readingProgressText.textContent) || 0;
 readingProgressText.textContent = __T(4)([passed, totalChapters]);
 }
 }

 // ===== 搜索（增强：键盘导航 + 结果计数） =====
 let searchSelectedIdx = -1;
 let searchResultItems = [];

 // 方案 W5：不再预建全书索引。120 章 × textContent 全量拷进 JS 数组会让
 // 低端安卓首次搜索内存峰值翻倍；改为 runSearch 逐章扫描、只保留命中章。
 function appendHighlighted(container, text, re) {
 re.lastIndex = 0;
 let last = 0, m;
 while ((m = re.exec(text)) !== null) {
 if (m.index > last) container.appendChild(document.createTextNode(text.slice(last, m.index)));
 const mark = document.createElement(__R[229]);
 mark.textContent = m[0];
 container.appendChild(mark);
 last = m.index + m[0].length;
 if (m.index === re.lastIndex) re.lastIndex++;
 }
 if (last < text.length) container.appendChild(document.createTextNode(text.slice(last)));
 }

 function searchableSection(sec) {
 if (!sec.__search) {
 const clone = sec.cloneNode(true);
 clone.querySelectorAll(__R[230]).forEach(n => n.remove());
 const raw = clone.textContent || __R[231];
 const h3 = clone.querySelector(__R[232]);
 sec.__search = { text: raw, lower: raw.toLowerCase(),
 title: h3 ? h3.textContent : __R[233] };
 }
 return sec.__search;
 }

 function renderSearchPlaceholder(message) {
 if (searchResults) {
 searchResults.innerHTML = __T(5)([message]);
 }
 }
 function runSearch(query) {
 const normalizedQuery = (query || __R[234]).trim().toLowerCase();
 if (!normalizedQuery) {
 renderSearchPlaceholder(__R[235]);
 searchSelectedIdx = -1;
 searchResultItems = [];
 return;
 }
 const results = [];
 // 逐章读取 textContent：只保留命中的前 20 章，扫完一章即释放上一章
 for (const section of sections) {
 const id = section.getAttribute(__R[236]);
 const info = searchableSection(section);
 if (!info.title.toLowerCase().includes(normalizedQuery) &&
 !info.lower.includes(normalizedQuery)) continue;
 results.push({ id, title: info.title, text: info.text });
 if (results.length >= 20) break;
 }

 if (results.length === 0) {
 renderSearchPlaceholder(__R[237]);
 searchSelectedIdx = -1;
 searchResultItems = [];
 return;
 }

 const countHtml = __T(6)([results.length]);
 searchResults.textContent = __R[238];
 const countNode = document.createElement(__R[239]);
 countNode.className = __R[240];
 countNode.textContent = countHtml.replace(/<[^>]+>/g, __R[241]).trim();
 searchResults.appendChild(countNode);

 const re = new RegExp(normalizedQuery.replace(/[.*+?^${}()|[\]\\]/g, __R[242]), __R[243]);
 results.forEach(item => {
 const idx = item.text.toLowerCase().indexOf(normalizedQuery);
 const start = Math.max(0, idx - 40);
 const end = Math.min(item.text.length, idx + normalizedQuery.length + 80);
 const excerpt = (start > 0 ? __R[244] : __R[245]) + item.text.slice(start, end) + (end < item.text.length ? __R[246] : __R[247]);
 const el = document.createElement(__R[248]);
 el.className = __R[249];
 el.dataset.target = item.id;
 const title = document.createElement(__R[250]);
 title.className = __R[251];
 appendHighlighted(title, item.title, re);
 const ex = document.createElement(__R[252]);
 ex.className = __R[253];
 appendHighlighted(ex, excerpt, re);
 el.appendChild(title);
 el.appendChild(ex);
 el.addEventListener(__R[254], () => { closeSearch(); scrollToAnchor(item.id); });
 searchResults.appendChild(el);
 });

 searchResultItems = $$(__R[255], searchResults);
 searchSelectedIdx = -1;

 searchResultItems.forEach(el => {
 el.addEventListener(__R[256], () => {
 const targetId = el.dataset.target;
 if (targetId) {
 closeSearch();
 scrollToAnchor(targetId);
 }
 });
 });
 }
 function openSearch() {
 if (!searchOverlay) return;
 searchOverlay.classList.add(__R[257]);
 searchOverlay.setAttribute(__R[258], __R[259]);
 if (searchInput) {
 setTimeout(() => {
 searchInput.focus();
 if (searchInput.value) {
 runSearch(searchInput.value);
 }
 }, 100);
 }
 }
 function closeSearch() {
 if (searchOverlay) {
 searchOverlay.classList.remove(__R[260]);
 searchOverlay.setAttribute(__R[261], __R[262]);
 }
 if (searchInput) searchInput.value = __R[263];
 renderSearchPlaceholder(__R[264]);
 searchSelectedIdx = -1;
 searchResultItems = [];
 }

 function updateSearchSelection() {
 searchResultItems.forEach((el, i) => {
 el.classList.toggle(__R[265], i === searchSelectedIdx);
 });
 if (searchSelectedIdx >= 0 && searchResultItems[searchSelectedIdx]) {
 searchResultItems[searchSelectedIdx].scrollIntoView({ block: __R[266] });
 }
 }

 const searchToggle = $(__R[267]);
 if (searchToggle) searchToggle.addEventListener(__R[268], openSearch);
 if (quickSearch) quickSearch.addEventListener(__R[269], openSearch);
 const searchClose = $(__R[270]);
 if (searchClose) searchClose.addEventListener(__R[271], closeSearch);
 if (searchOverlay) searchOverlay.addEventListener(__R[272], (e) => {
 if (e.target === searchOverlay) closeSearch();
 });

 let searchTimer = null;
 if (searchInput) searchInput.addEventListener(__R[273], () => {
 clearTimeout(searchTimer);
 searchTimer = setTimeout(() => runSearch(searchInput.value), 200);
 });

 // 搜索键盘导航
 if (searchInput) searchInput.addEventListener(__R[274], (e) => {
 if (!searchResultItems.length) return;
 if (e.key === __R[275]) {
 e.preventDefault();
 searchSelectedIdx = Math.min(searchSelectedIdx + 1, searchResultItems.length - 1);
 updateSearchSelection();
 } else if (e.key === __R[276]) {
 e.preventDefault();
 searchSelectedIdx = Math.max(searchSelectedIdx - 1, 0);
 updateSearchSelection();
 } else if (e.key === __R[277] && searchSelectedIdx >= 0) {
 e.preventDefault();
 const el = searchResultItems[searchSelectedIdx];
 if (el) {
 const targetId = el.dataset.target;
 if (targetId) {
 closeSearch();
 scrollToAnchor(targetId);
 }
 }
 }
 });

 // ===== 字号 =====
 const DEFAULT_FONT_SIZE = 16;
 function setFontSize(size) {
 contentEl.style.fontSize = size + __R[278];
 localStorage.setItem(__R[279], size + __R[280]);
 }
 const savedFontSize = parseInt(localStorage.getItem(__R[281]) || __R[282], 10);
 setFontSize(Number.isFinite(savedFontSize) ? savedFontSize : DEFAULT_FONT_SIZE);

 $$(__R[283]).forEach(btn => {
 btn.addEventListener(__R[284], () => {
 const action = btn.dataset.action;
 const current = parseFloat(getComputedStyle(contentEl).fontSize);
 let newSize;
 if (action === __R[285]) newSize = DEFAULT_FONT_SIZE;
 else if (action === __R[286]) newSize = Math.min(current + 2, 24);
 else newSize = Math.max(current - 2, 12);
 setFontSize(newSize);
 });
 });

 // ===== 触摸滑动关闭侧边栏 =====
 let touchStartX = 0;
 let touchStartY = 0;
 sidebar.addEventListener(__R[287], (e) => {
 touchStartX = e.touches[0].clientX;
 touchStartY = e.touches[0].clientY;
 }, { passive: true });
 sidebar.addEventListener(__R[288], (e) => {
 const dx = e.changedTouches[0].clientX - touchStartX;
 const dy = Math.abs(e.changedTouches[0].clientY - touchStartY);
 if (dx < -60 && dy < 50 && window.innerWidth < 1024) closeSidebar();
 }, { passive: true });

 // ===== 章节导航 =====
 const sectionIds = sections.map(s => s.id);
 sections.forEach((section, i) => {
 const nav = document.createElement(__R[289]);
 nav.className = __R[290];
 let navHtml = __R[291];
 if (i > 0) {
 navHtml += __T(7)([sectionIds[i-1], (sections[i-1].querySelector('h3') || {}).textContent || '上一章']);
 } else {
 navHtml += __R[292];
 }
 if (i < sections.length - 1) {
 navHtml += __T(8)([sectionIds[i+1], (sections[i+1].querySelector('h3') || {}).textContent || '下一章']);
 }
 nav.innerHTML = navHtml;
 section.appendChild(nav);
 });

 // ===== 打印 =====
 function doPrint() { window.print(); }
 if (printBtn) printBtn.addEventListener(__R[293], doPrint);
 if (quickPrint) quickPrint.addEventListener(__R[294], doPrint);

 // ===== 全局键盘快捷键 =====
 const shortcutsOverlay = $(__R[295]);
 const backupOverlay = $(__R[296]);
 function openShortcuts() { if (shortcutsOverlay) shortcutsOverlay.classList.add(__R[297]); }
 function closeShortcuts() { if (shortcutsOverlay) shortcutsOverlay.classList.remove(__R[298]); }
 function openBackup() { if (backupOverlay) backupOverlay.classList.add(__R[299]); }
 function closeBackup() { if (backupOverlay) backupOverlay.classList.remove(__R[300]); }

 const quickShortcuts = $(__R[301]);
 const quickBackup = $(__R[302]);
 if (quickShortcuts) quickShortcuts.addEventListener(__R[303], openShortcuts);
 if (quickBackup) quickBackup.addEventListener(__R[304], openBackup);
 const shortcutsClose = $(__R[305]);
 const backupClose = $(__R[306]);
 if (shortcutsClose) shortcutsClose.addEventListener(__R[307], closeShortcuts);
 if (backupClose) backupClose.addEventListener(__R[308], closeBackup);

 // 点击遮罩关闭弹窗
 if (shortcutsOverlay) shortcutsOverlay.addEventListener(__R[309], (e) => {
 if (e.target === shortcutsOverlay) closeShortcuts();
 });
 if (backupOverlay) backupOverlay.addEventListener(__R[310], (e) => {
 if (e.target === backupOverlay) closeBackup();
 });

 document.addEventListener(__R[311], (e) => {
 if ([__R[312], __R[313]].includes(e.target.tagName)) return;
 if ((e.ctrlKey || e.metaKey) && e.key === __R[314]) {
 e.preventDefault();
 if (searchOverlay && searchOverlay.classList.contains(__R[315])) closeSearch();
 else openSearch();
 } else if ((e.ctrlKey || e.metaKey) && e.key === __R[316]) {
 // 浏览器已经处理打印
 } else if (e.key === __R[317]) {
 if (searchOverlay && searchOverlay.classList.contains(__R[318])) closeSearch();
 if (shortcutsOverlay && shortcutsOverlay.classList.contains(__R[319])) closeShortcuts();
 if (backupOverlay && backupOverlay.classList.contains(__R[320])) closeBackup();
 } else if (e.key === __R[321] || e.key === __R[322]) {
 if (!e.ctrlKey && !e.metaKey) toggleTheme();
 } else if (e.key === __R[323]) {
 if (!e.ctrlKey && !e.metaKey && shortcutsOverlay) {
 shortcutsOverlay.classList.contains(__R[324]) ? closeShortcuts() : openShortcuts();
 }
 }
 });

 // ===== 阅读连续天数追踪 =====
 const STREAK_KEY = __R[325];
 const STREAK_DATE_KEY = __R[326];
 const streakToast = $(__R[327]);
 const streakToastText = $(__R[328]);

 function updateStreak() {
 try {
 const today = new Date().toDateString();
 const lastDate = localStorage.getItem(STREAK_DATE_KEY);
 let streak = parseInt(localStorage.getItem(STREAK_KEY) || __R[329], 10);

 if (lastDate !== today) {
 const yesterday = new Date(Date.now() - 86400000).toDateString();
 if (lastDate === yesterday) {
 streak += 1;
 } else if (lastDate !== today) {
 streak = 1;
 }
 localStorage.setItem(STREAK_KEY, streak.toString());
 localStorage.setItem(STREAK_DATE_KEY, today);

 // 显示连续天数提示
 if (streak >= 2 && streakToast && streakToastText) {
 streakToastText.textContent = __R[330] + streak + __R[331];
 streakToast.classList.add(__R[332]);
 setTimeout(() => streakToast.classList.remove(__R[333]), 5000);
 }
 }
 } catch(e) { /* localStorage 可能不可用 */ }
 }
 updateStreak();

 // ===== 备份/恢复功能 =====
 function exportBackup() {
 try {
 const data = {
 version: __R[334],
 exportDate: new Date().toISOString(),
 theme: localStorage.getItem(__R[335]),
 fontSize: localStorage.getItem(__R[336]),
 readingPosition: localStorage.getItem(POSITION_KEY),
 readingChapter: localStorage.getItem(POSITION_CHAPTER_KEY),
 streak: localStorage.getItem(STREAK_KEY),
 streakDate: localStorage.getItem(STREAK_DATE_KEY),
 healthChecks: {},
 chapterChecks: {},
 bookmarks: [],
 ratings: {}
 };
 // 收集健康自检状态
 for (let i = 0; i < 8; i++) {
 data.healthChecks[i] = localStorage.getItem(__R[337] + i);
 }
 // 收集章节完成状态
 $$(__R[338]).forEach(c => {
 const sec = c.closest(__R[339]);
 if (sec) data.chapterChecks[sec.id] = true;
 });
 // 收藏书签
 $$(__R[340]).forEach(b => {
 data.bookmarks.push(b.getAttribute(__R[341]).replace(__R[342], __R[343]));
 });
 // 收集评分
 $$(__R[344]).forEach(r => {
 const sec = r.closest(__R[345]);
 if (sec) data.ratings[sec.id] = r.dataset.rating || __R[346];
 });

 const blob = new Blob([JSON.stringify(data, null, 2)], { type: __R[347] });
 const url = URL.createObjectURL(blob);
 const a = document.createElement(__R[348]);
 a.href = url;
 a.download = __R[349] + new Date().toISOString().slice(0,10) + __R[350];
 a.click();
 URL.revokeObjectURL(url);
 } catch(e) {
 alert(__R[351] + e.message);
 }
 }

 function importBackup(file) {
 const reader = new FileReader();
 reader.onload = (e) => {
 try {
 const data = JSON.parse(e.target.result);
 if (data.theme) localStorage.setItem(__R[352], data.theme);
 if (data.fontSize) {
 const fs = parseInt(data.fontSize, 10);
 if (fs >= 12 && fs <= 32) localStorage.setItem(__R[353], fs + __R[354]);
 }
 if (data.readingPosition) localStorage.setItem(POSITION_KEY, data.readingPosition);
 if (data.readingChapter) localStorage.setItem(POSITION_CHAPTER_KEY, data.readingChapter);
 if (data.streak) localStorage.setItem(STREAK_KEY, data.streak);
 if (data.streakDate) localStorage.setItem(STREAK_DATE_KEY, data.streakDate);
 // 恢复健康自检
 if (data.healthChecks) {
 Object.keys(data.healthChecks).forEach(i => {
 localStorage.setItem(__R[355] + i, data.healthChecks[i]);
 });
 }
 // 恢复章节完成状态
 if (data.chapterChecks) {
 Object.keys(data.chapterChecks).forEach(id => {
 const sec = document.getElementById(id);
 if (sec) {
 const check = sec.querySelector(__R[356]);
 if (check) check.classList.add(__R[357]);
 const tocItem = document.querySelector(__R[358] + id + __R[359]);
 if (tocItem) tocItem.classList.add(__R[360]);
 }
 });
 }
 // 恢复书签
 if (data.bookmarks) {
 data.bookmarks.forEach(id => {
 const tocItem = document.querySelector(__R[361] + id + __R[362]);
 if (tocItem) tocItem.classList.add(__R[363]);
 });
 }
 alert(__R[364]);
 // 落盘：书签 / 已读 / 评分写回 localStorage（旧实现只改 DOM，刷新即丢）
 try {
 const ids = v => Array.isArray(v) ? v.filter(x => typeof x === __R[365] && /^[A-Za-z][\w-]*$/.test(x)) : [];
 if (Array.isArray(data.chapterChecks)) saveCompleted(ids(data.chapterChecks));
 else if (data.chapterChecks && typeof data.chapterChecks === __R[366]) saveCompleted(ids(Object.keys(data.chapterChecks)));
 if (Array.isArray(data.bookmarks)) saveBookmarks(ids(data.bookmarks));
 else if (data.bookmarks && typeof data.bookmarks === __R[367]) saveBookmarks(ids(Object.keys(data.bookmarks)));
 if (data.ratings && typeof data.ratings === __R[368]) {
 Object.keys(data.ratings).forEach(id => { if (/^[A-Za-z][\w-]*$/.test(id)) localStorage.setItem(__R[369] + id, String(parseInt(data.ratings[id], 10) || 0)); });
 }
 } catch (e) {}
 location.reload();
 } catch(err) {
 alert(__R[370] + err.message);
 }
 };
 reader.readAsText(file);
 }

 function resetAllData() {
 if (!confirm(__R[371])) return;
 if (!confirm(__R[372])) return;
 const OWNED = [__R[373], __R[374], __R[375], __R[376], __R[377], __R[378],
 __R[379], __R[380], __R[381], __R[382], __R[383]];
 Object.keys(localStorage).forEach(k => {
 if (OWNED.some(p => k === p || k.indexOf(p) === 0)) { try { localStorage.removeItem(k); } catch (e) {} }
 });
 alert(__R[384]);
 location.reload();
 }

 const backupExport = $(__R[385]);
 const backupImportBtn = $(__R[386]);
 const backupImportInput = $(__R[387]);
 const backupReset = $(__R[388]);
 if (backupExport) backupExport.addEventListener(__R[389], exportBackup);
 if (backupImportBtn && backupImportInput) {
 backupImportBtn.addEventListener(__R[390], () => backupImportInput.click());
 }
 if (backupImportInput) backupImportInput.addEventListener(__R[391], (e) => {
 if (e.target.files[0]) importBackup(e.target.files[0]);
 });
 if (backupReset) backupReset.addEventListener(__R[392], resetAllData);

 // ===== 章节评分系统 =====
 sections.forEach(sec => {
 const h3 = sec.querySelector(__R[393]);
 if (!h3) return;
 const ratingDiv = document.createElement(__R[394]);
 ratingDiv.className = __R[395];
 ratingDiv.setAttribute(__R[396], __R[397]);
 ratingDiv.setAttribute(__R[398], __R[399]);
 ratingDiv.dataset.rating = localStorage.getItem(__R[400] + sec.id) || __R[401];
 for (let i = 1; i <= 5; i++) {
 const star = document.createElement(__R[402]);
 star.className = __R[403];
 star.textContent = __R[404];
 star.dataset.value = i;
 star.setAttribute(__R[405], __R[406]);
 star.setAttribute(__R[407], __R[408]);
 star.setAttribute(__R[409], __T(9)([i]));
 const chooseRating = () => {
 const current = parseInt(ratingDiv.dataset.rating, 10);
 const newRating = current === i ? 0 : i;
 ratingDiv.dataset.rating = newRating;
 localStorage.setItem(__R[410] + sec.id, newRating);
 updateStars(ratingDiv);
 };
 star.addEventListener(__R[411], chooseRating);
 star.addEventListener(__R[412], (ev) => {
 if (ev.key === __R[413] || ev.key === __R[414]) { ev.preventDefault(); chooseRating(); }
 });
 ratingDiv.appendChild(star);
 }
 // 插入到h3后面
 h3.parentNode.insertBefore(ratingDiv, h3.nextSibling);
 updateStars(ratingDiv);
 });

 function updateStars(container) {
 const rating = parseInt(container.dataset.rating, 10);
 container.querySelectorAll(__R[415]).forEach(s => {
 const on = parseInt(s.dataset.value, 10) <= rating;
 s.classList.toggle(__R[416], on);
 s.setAttribute(__R[417], on ? __R[418] : __R[419]);
 });
 }

 // ===== scroll 防抖优化 =====
 let scrollTicking = false;
 const originalOnScroll = onScroll;
 function debouncedScroll() {
 if (!scrollTicking) {
 requestAnimationFrame(() => {
 originalOnScroll();
 scrollTicking = false;
 });
 scrollTicking = true;
 }
 }
 window.removeEventListener(__R[420], onScroll);
 window.addEventListener(__R[421], debouncedScroll, { passive: true });

 // ===== 系统深色模式跟随 =====
 if (window.matchMedia) {
 const mq = window.matchMedia(__R[422]);
 const onSchemeChange = (e) => {
 let cur = __R[423];
 try { cur = localStorage.getItem(__R[424]) || __R[425]; } catch (err) {}
 if (cur === __R[426]) applyTheme(__R[427], false);
 };
 if (mq.addEventListener) mq.addEventListener(__R[428], onSchemeChange);
 else if (mq.addListener) mq.addListener(onSchemeChange);
 }

 // ===== 自动给每个章节标题添加面包屑与难度标签 =====
 sections.forEach(sec => {
 const id = sec.id || __R[429];
 const h3 = sec.querySelector(__R[430]);
 if (!h3) return;

 let level = __R[431];
 if (id.startsWith(__R[432]) || id.startsWith(__R[433]) || id.startsWith(__R[434]) || id.startsWith(__R[435]) || id.startsWith(__R[436]) || id.startsWith(__R[437]) || id.startsWith(__R[438]) || id.startsWith(__R[439]) || id.startsWith(__R[440])) {
 level = __R[441];
 } else if (id.startsWith(__R[442]) || id.startsWith(__R[443]) || id.startsWith(__R[444]) || id.startsWith(__R[445]) || id.startsWith(__R[446]) || id.startsWith(__R[447])) {
 level = __R[448];
 } else {
 level = __R[449];
 }

 const text = sec.textContent || __R[450];
 const cnChars = (text.match(/[\u4e00-\u9fa5]/g) || []).length;
 const minutes = Math.max(2, Math.round(cnChars / 400));

 const meta = document.createElement(__R[451]);
 meta.className = __R[452];
 meta.innerHTML = __T(10)([level, level === 'beginner' ? '入门' : level === 'intermediate' ? '进阶' : '高阶', minutes]);
 h3.parentNode.insertBefore(meta, h3);
 });


 // ===== 复制按钮（给 kbd 元素添加） =====
 $$(__R[453]).forEach(kbd => {
 const btn = document.createElement(__R[454]);
 btn.className = __R[455];
 btn.innerHTML = __R[456];
 btn.setAttribute(__R[457], __R[458]);
 btn.addEventListener(__R[459], () => {
 const text = kbd.textContent.trim();
 const onCopied = () => {
 btn.classList.add(__R[460]);
 btn.innerHTML = __R[461];
 setTimeout(() => {
 btn.classList.remove(__R[462]);
 btn.innerHTML = __R[463];
 }, 1500);
 };
 const onCopyFailed = () => { btn.title = __R[464]; };
 const legacyCopy = () => {
 const ta = document.createElement(__R[465]);
 ta.value = text;
 ta.setAttribute(__R[466], __R[467]);
 ta.style.position = __R[468];
 ta.style.opacity = __R[469];
 document.body.appendChild(ta);
 ta.select();
 let ok = false;
 try { ok = document.execCommand(__R[470]); } catch (e) {}
 document.body.removeChild(ta);
 return ok;
 };
 // 非安全上下文 / 旧浏览器可能没有 navigator.clipboard，需判空并降级
 if (navigator.clipboard && navigator.clipboard.writeText) {
 navigator.clipboard.writeText(text).then(onCopied).catch(() => {
 if (legacyCopy()) onCopied(); else onCopyFailed();
 });
 } else {
 if (legacyCopy()) onCopied(); else onCopyFailed();
 }
 });
 kbd.parentNode.insertBefore(btn, kbd.nextSibling);
 });

 // ===== 可折叠长内容（h4 级别） =====
 sections.forEach(sec => {
 const h4s = $$(__R[471], sec);
 h4s.forEach((h4, hi) => {
 // 只对内容较长的h4段落添加折叠
 let sibling = h4.nextElementSibling;
 let contentLength = 0;
 let elements = [];
 while (sibling && !sibling.matches(__R[472])) {
 contentLength += (sibling.textContent || __R[473]).length;
 elements.push(sibling);
 sibling = sibling.nextElementSibling;
 }
 if (contentLength > 800) {
 // 添加折叠头
 const header = document.createElement(__R[474]);
 header.className = __R[475];
 header.innerHTML = __R[476] + h4.innerHTML;
 header.setAttribute(__R[477], __R[478]);
 header.setAttribute(__R[479], __R[480]);
 header.setAttribute(__R[481], __R[482]);
 if (h4.id) header.id = h4.id;
 h4.replaceWith(header);

 const body = document.createElement(__R[483]);
 body.className = __R[484];
 body.id = sec.id + __R[485] + hi + __R[486];
 header.setAttribute(__R[487], body.id);
 elements.forEach(el => body.appendChild(el));

 header.after(body);

 const toggleCollapse = () => {
 const isCollapsed = body.classList.contains(__R[488]);
 body.classList.toggle(__R[489], !isCollapsed);
 header.classList.toggle(__R[490], !isCollapsed);
 header.setAttribute(__R[491], isCollapsed ? __R[492] : __R[493]);
 };
 header.addEventListener(__R[494], toggleCollapse);
 header.addEventListener(__R[495], (ev) => {
 if (ev.key === __R[496] || ev.key === __R[497]) { ev.preventDefault(); toggleCollapse(); }
 });
 }
 });
 });

 // ===== 学习仪表盘：阅读进度 + 手机健康自检 =====
 const dashProgressRing = $(__R[498]);
 const progressPercent = $(__R[499]);
 const readCountEl = $(__R[500]);
 const bookmarkCountEl = $(__R[501]);
 const lastChapterEl = $(__R[502]);
 const healthScoreEl = $(__R[503]);
 const healthBarEl = $(__R[504]);
 const healthMsgEl = $(__R[505]);
 const checkInputs = $$(__R[506]);
 const DASH_RING_CIRCUMFERENCE = 213.6;

 function updateDashboard() {
 // 阅读进度
 const completed = $$(__R[507]).length;
 const total = sections.length;
 const pct = total > 0 ? Math.round((completed / total) * 100) : 0;
 if (dashProgressRing) {
 dashProgressRing.style.strokeDashoffset = DASH_RING_CIRCUMFERENCE * (1 - pct / 100);
 }
 if (progressPercent) progressPercent.textContent = pct + __R[508];
 if (readCountEl) readCountEl.textContent = completed + __R[509] + total;

 // 书签数
 const bookmarks = $$(__R[510]).length;
 if (bookmarkCountEl) bookmarkCountEl.textContent = bookmarks;

 // 上次章节
 const lastCh = localStorage.getItem(POSITION_CHAPTER_KEY) || __R[511];
 if (lastChapterEl) lastChapterEl.textContent = lastCh || __R[512];

 // 健康自检
 const checked = checkInputs.filter(c => c.checked).length;
 const totalChecks = checkInputs.length;
 const healthPct = totalChecks > 0 ? Math.round((checked / totalChecks) * 100) : 0;
 if (healthScoreEl) healthScoreEl.textContent = checked + __R[513] + totalChecks;
 if (healthBarEl) healthBarEl.style.width = healthPct + __R[514];
 if (healthMsgEl) {
 if (checked === totalChecks) healthMsgEl.innerHTML = __R[515];
 else if (checked >= totalChecks * 0.7) healthMsgEl.textContent = __R[516] + (totalChecks - checked) + __R[517];
 else if (checked >= totalChecks * 0.4) healthMsgEl.textContent = __R[518];
 else healthMsgEl.innerHTML = __R[519];
 }
 }

 // 恢复自检状态
 checkInputs.forEach((input, i) => {
 const saved = localStorage.getItem(__R[520] + i);
 if (saved === __R[521]) input.checked = true;
 input.addEventListener(__R[522], () => {
 localStorage.setItem(__R[523] + i, input.checked);
 updateDashboard();
 });
 });

 updateDashboard();
 // 每隔3秒刷新一次（捕获章节完成勾选的变化）
 setInterval(updateDashboard, 3000);

 // ===== 语音朗读（TTS）=====
 const ttsControls = $(__R[524]);
 const ttsPlayBtn = $(__R[525]);
 const ttsPrevBtn = $(__R[526]);
 const ttsNextBtn = $(__R[527]);
 const ttsStopBtn = $(__R[528]);
 const ttsSpeedUp = $(__R[529]);
 const ttsSpeedDown = $(__R[530]);
 const ttsSpeedDisplay = $(__R[531]);
 const ttsLabel = $(__R[532]);
 const quickTtsBtn = $(__R[533]);
 let ttsUtterance = null;
 let ttsSpeed = 1.0;
 let ttsActive = false;
 let ttsSectionIndex = -1;
 let ttsPendingPlay = false;
 const ttsSectionIds = sections.map(s => s.id);

 function updateTtsSpeedDisplay() {
 ttsSpeedDisplay.textContent = ttsSpeed.toFixed(1) + __R[534];
 }

 function getSectionText(sec) {
 if (!sec) return __R[535];
 // 克隆并移除不需要朗读的元素
 const clone = sec.cloneNode(true);
 const removes = clone.querySelectorAll(__R[536]);
 removes.forEach(el => el.remove());
 // 移除折叠体但保留其文字内容
 const text = clone.textContent.replace(/\s+/g, __R[537]).trim();
 return text;
 }

 function speakSection(index) {
 if (!(__R[538] in window)) {
 alert(__R[539]);
 return;
 }
 if (index < 0 || index >= sections.length) return;

 window.speechSynthesis.cancel();
 ttsSectionIndex = index;
 const sec = sections[index];
 const text = getSectionText(sec);
 if (!text) return;

 const h3 = sec.querySelector(__R[540]);
 ttsLabel.textContent = h3 ? h3.textContent : __R[541];

 ttsUtterance = new SpeechSynthesisUtterance(text);
 ttsUtterance.lang = __R[542];
 ttsUtterance.rate = ttsSpeed;
 ttsUtterance.pitch = 1.0;
 ttsUtterance.volume = 1.0;

 // 尝试使用更自然的中文语音
 const voices = window.speechSynthesis.getVoices();
 const zhVoice = voices.find(v => v.lang.startsWith(__R[543]) || v.lang.startsWith(__R[544]) || v.lang.startsWith(__R[545]));
 if (zhVoice) ttsUtterance.voice = zhVoice;

 ttsUtterance.onstart = () => {
 ttsActive = true;
 ttsPlayBtn.classList.add(__R[546]);
 ttsPlayBtn.querySelector(__R[547]).textContent = __R[548];
 ttsControls.classList.add(__R[549]);
 if (quickTtsBtn) quickTtsBtn.classList.add(__R[550]);
 };

 ttsUtterance.onend = () => {
 // 自动播放下一章节
 if (ttsSectionIndex < sections.length - 1 && ttsActive) {
 ttsSectionIndex++;
 speakSection(ttsSectionIndex);
 } else {
 stopTts();
 }
 };

 ttsUtterance.onerror = (e) => {
 if (e.error !== __R[551] && e.error !== __R[552]) {
 console.warn(__R[553], e.error);
 }
 stopTts();
 };

 window.speechSynthesis.speak(ttsUtterance);
 ttsPendingPlay = false;
 }

 function toggleTtsPlay() {
 if (!ttsActive) {
 // 找到当前可见章节
 if (ttsSectionIndex < 0) {
 // 从头开始或从当前滚动位置最近的章节开始
 const scrollCenter = window.scrollY + window.innerHeight / 2;
 let closestIdx = 0;
 let closestDist = Infinity;
 sections.forEach((sec, i) => {
 const rect = sec.getBoundingClientRect();
 const secCenter = rect.top + window.scrollY + rect.height / 2;
 const dist = Math.abs(scrollCenter - secCenter);
 if (dist < closestDist) {
 closestDist = dist;
 closestIdx = i;
 }
 });
 ttsSectionIndex = closestIdx;
 }
 speakSection(ttsSectionIndex);
 } else if (window.speechSynthesis.speaking) {
 if (window.speechSynthesis.paused) {
 window.speechSynthesis.resume();
 ttsPlayBtn.classList.add(__R[554]);
 ttsPlayBtn.querySelector(__R[555]).textContent = __R[556];
 } else {
 window.speechSynthesis.pause();
 ttsPlayBtn.classList.remove(__R[557]);
 ttsPlayBtn.querySelector(__R[558]).textContent = __R[559];
 }
 }
 }

 function stopTts() {
 window.speechSynthesis.cancel();
 ttsActive = false;
 ttsSectionIndex = -1;
 ttsUtterance = null;
 ttsPlayBtn.classList.remove(__R[560]);
 ttsPlayBtn.querySelector(__R[561]).textContent = __R[562];
 ttsControls.classList.remove(__R[563]);
 ttsLabel.textContent = __R[564];
 if (quickTtsBtn) quickTtsBtn.classList.remove(__R[565]);
 }

 // 事件绑定
 if (ttsPlayBtn) ttsPlayBtn.addEventListener(__R[566], toggleTtsPlay);
 if (ttsStopBtn) ttsStopBtn.addEventListener(__R[567], stopTts);
 if (ttsPrevBtn) ttsPrevBtn.addEventListener(__R[568], () => {
 if (ttsSectionIndex > 0) {
 ttsSectionIndex -= 2;
 if (ttsSectionIndex < 0) ttsSectionIndex = 0;
 speakSection(ttsSectionIndex);
 }
 });
 if (ttsNextBtn) ttsNextBtn.addEventListener(__R[569], () => {
 if (ttsSectionIndex < sections.length - 1) {
 speakSection(ttsSectionIndex + 1);
 }
 });
 if (ttsSpeedUp) ttsSpeedUp.addEventListener(__R[570], () => {
 ttsSpeed = Math.min(2.5, ttsSpeed + 0.25);
 updateTtsSpeedDisplay();
 if (ttsActive && ttsUtterance) {
 ttsUtterance.rate = ttsSpeed;
 // 重新创建并播放当前段落
 const idx = ttsSectionIndex;
 window.speechSynthesis.cancel();
 setTimeout(() => { if (ttsActive) speakSection(idx); }, 100);
 }
 });
 if (ttsSpeedDown) ttsSpeedDown.addEventListener(__R[571], () => {
 ttsSpeed = Math.max(0.5, ttsSpeed - 0.25);
 updateTtsSpeedDisplay();
 if (ttsActive && ttsUtterance) {
 ttsUtterance.rate = ttsSpeed;
 const idx = ttsSectionIndex;
 window.speechSynthesis.cancel();
 setTimeout(() => { if (ttsActive) speakSection(idx); }, 100);
 }
 });
 if (quickTtsBtn) quickTtsBtn.addEventListener(__R[572], toggleTtsPlay);

 // 键盘快捷键：按 R 键切换朗读
 document.addEventListener(__R[573], (e) => {
 if ([__R[574], __R[575]].includes(e.target.tagName)) return;
 if (e.key === __R[576] || e.key === __R[577]) {
 if (!e.ctrlKey && !e.metaKey && !e.altKey) {
 toggleTtsPlay();
 }
 } else if (e.key === __R[578] && ttsActive) {
 stopTts();
 }
 });

 // ===== 初始化 =====
 onScroll();
 tryRestorePosition();
 })();
 