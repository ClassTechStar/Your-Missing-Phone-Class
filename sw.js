/* 你缺失的那门手机课 · Service Worker
 * ------------------------------------------------------------------
 * 目标：阅读门户 + 19 个语言单文件 + 分章页全部可离线。
 *
 * 设计：
 * - 安装时只预热「应用外壳」（门户、manifest、自测页与字体子集），体积小；
 * - 语言正文与分章页按需缓存：导航响应写入**请求自己的 URL**，
 *   离线时先取本页、再取门户兜底（旧实现全部写进 ./index.html，
 *   离线打开任何一章都会回到“最后访问的那一页”）；
 * - 导航网络请求 4 秒超时，弱网不会一直挂在白屏；
 * - 导航缓存只保留最近 60 页，避免 19 语 × 120 章撑爆配额；
 * - 其余同源 GET：stale-while-revalidate。
 *
 * 改版本号 VERSION 即可让所有客户端重新预热并清掉旧缓存。
 */
'use strict';

const VERSION = 'v6';
const CACHE = 'phoneclass-' + VERSION;
const NAV_TIMEOUT = 4000;
const NAV_MAX_ENTRIES = 60;
const SHELL_URL = new URL('./index.html', self.registration.scope).href;
const SHELL = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './quiz.html',
  './search.html',
  './fonts/MiSans-subset.woff2',
];
// 只有这些跨域域名允许进缓存（其余一概不碰，避免缓存污染）
const CORS_OK = [];   // 已无跨域依赖（Tailwind 预编译、图标本地子集化）

async function fetchWithTimeout(request, ms) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  try {
    return await fetch(request, { signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

/** 导航缓存只保留最近 NAV_MAX_ENTRIES 个 HTML，按插入顺序淘汰最旧的。 */
async function trimNavigationCache(cache) {
  const keys = await cache.keys();
  const htmlKeys = keys.filter((r) => (r.headers.get('accept') || '').includes('text/html')
    || /\.html?($|\?)/.test(r.url));
  const overflow = htmlKeys.length - NAV_MAX_ENTRIES;
  for (let i = 0; i < overflow; i++) await cache.delete(htmlKeys[i]);
}

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    // 逐个 addAll：某一项失败不要拖垮整个安装
    await Promise.allSettled(SHELL.map((url) => cache.add(new Request(url, { cache: 'reload' }))));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k.startsWith('phoneclass-') && k !== CACHE)
      .map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  const sameOrigin = url.origin === self.location.origin;
  if (!sameOrigin && !CORS_OK.some((o) => url.href.startsWith(o))) return;

  // 页面导航：网络优先（带超时），离线回退顺序 = 本页 → 门户
  if (req.mode === 'navigate') {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE);
      try {
        const fresh = await fetchWithTimeout(req, NAV_TIMEOUT);
        if (fresh && fresh.ok) {
          await cache.put(req, fresh.clone());   // 关键：用 req 自己的 URL，而不是固定键
          event.waitUntil(trimNavigationCache(cache));
        }
        return fresh;
      } catch (_) {
        return (await cache.match(req))
          || (await cache.match(SHELL_URL))
          || (await cache.match('./index.html'))
          || new Response('离线且缓存为空，请联网后重试。', {
            status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' },
          });
      }
    })());
    return;
  }

  // 其余 GET：stale-while-revalidate
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const cached = await cache.match(req);
    const network = fetch(req).then((res) => {
      if (res && (res.ok || res.type === 'opaque')) cache.put(req, res.clone());
      return res;
    }).catch(() => null);
    if (cached) {
      event.waitUntil(network);
      return cached;
    }
    const fresh = await network;
    if (fresh) return fresh;
    return new Response('', { status: 504, statusText: 'offline' });
  })());
});
