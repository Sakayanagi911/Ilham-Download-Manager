/**
 * Ilham Download Manager - Background Service Worker (Manifest V3)
 * 1. Passively sniffs HLS (.m3u8), DASH (.mpd), and direct video streams across ALL websites
 *    so even blob: MSE players can be downloaded.
 * 2. Reads live decrypted cookies natively from the browser (bypassing Windows DPAPI)
 *    for YouTube membership and any authenticated video website.
 * 3. Forwards Download / Pause / Resume / Cancel commands to http://localhost:5000.
 */

const SERVER_URLS = ['http://127.0.0.1:5000', 'http://localhost:5000'];
let lastSyncTime = 0;
let autoInterceptDownloads = true;
const handledBrowserDownloadIds = new Set();

if (chrome.storage?.local) {
  chrome.storage.local.get({ autoInterceptDownloads: true }, (res) => {
    autoInterceptDownloads = res.autoInterceptDownloads !== false;
  });
  chrome.storage.onChanged?.addListener((changes, area) => {
    if (area === 'local' && changes.autoInterceptDownloads) {
      autoInterceptDownloads = changes.autoInterceptDownloads.newValue !== false;
    }
  });
}

async function serverFetch(path, options = {}, timeoutMs = 0) {
  let lastErr = null;
  for (const base of SERVER_URLS) {
    let timer = null;
    try {
      const opts = { ...options };
      if (timeoutMs > 0 && typeof AbortController !== 'undefined') {
        const ctrl = new AbortController();
        timer = setTimeout(() => ctrl.abort(), timeoutMs);
        opts.signal = ctrl.signal;
      }
      const res = await fetch(`${base}${path}`, opts);
      if (timer) clearTimeout(timer);
      return res;
    } catch (err) {
      if (timer) clearTimeout(timer);
      lastErr = err;
    }
  }
  throw lastErr || new Error('Server unreachable');
}

async function checkServerHealthFast(timeoutMs = 550) {
  try {
    const res = await serverFetch('/health', {}, timeoutMs);
    if (!res.ok) return false;
    const data = await res.json();
    return data && data.status === 'ok';
  } catch {
    return false;
  }
}

// tabId -> Array<{ url, kind, frameId, contentType, size, score, ts }>
const tabMediaMap = new Map();
const MAX_MEDIA_PER_TAB = 25;

// ─── Stream Sniffing Helpers ───

const AD_OR_STATIC_IGNORE = [
  'doubleclick.net',
  'googlesyndication.com',
  'google-analytics.com',
  'googletagmanager.com',
  'facebook.com/tr',
  'localhost:5000',
  '127.0.0.1:5000',
];

const IGNORE_EXT_RE = /\.(vtt|srt|ass|ssa|jpg|jpeg|png|webp|gif|svg|ico|bmp|avif|pdf|zip|rar|7z|exe|msi|apk|woff2?|ttf|otf|css|js|map|json|xml)(\?|$)/i;
const SEGMENT_EXT_RE = /\.(ts|m4s|m4f|aac)(\?|$)/i;
const PLAYLIST_EXT_RE = /\.(m3u8|mpd)(\?|$)/i;
const VIDEO_EXT_RE = /\.(mp4|webm|mkv|mov|m4v|flv|ogv|avi|3gp)(\?|$)/i;
const AUDIO_EXT_RE = /\.(mp3|m4a|wav|flac|ogg|aac|opus)(\?|$)/i;
const IMAGE_EXT_RE = /\.(png|jpe?g|webp|gif|bmp|avif|svg|tiff?)(\?|$)/i;

function extractExtFromUrl(url) {
  try {
    const u = new URL(url);
    const parts = u.pathname.replace(/\/+$/, '').split('/');
    const base = parts[parts.length - 1] || '';
    const dot = base.lastIndexOf('.');
    if (dot > 0 && base.length - dot <= 8) {
      return base.slice(dot + 1).toLowerCase();
    }
    for (const key of ['format', 'fm', 'ext']) {
      const val = (u.searchParams.get(key) || '').toLowerCase();
      if (val && /^[a-z0-9]{2,5}$/.test(val)) return val === 'jpeg' ? 'jpg' : val;
    }
  } catch {}
  return '';
}

function classifyMediaCandidate(url, contentType = '', size = 0) {
  // Auto-detect sniffer is strictly VIDEO-ONLY (HLS/DASH/video streams)
  // so page thumbnails/images never hijack video downloads or appear as auto-detect popups.
  if (!url || !/^https?:\/\//i.test(url)) return null;
  const low = url.toLowerCase();
  if (AD_OR_STATIC_IGNORE.some((bad) => low.includes(bad))) return null;
  if (IGNORE_EXT_RE.test(url)) return null;

  const ct = (contentType || '').split(';')[0].trim().toLowerCase();
  if (ct && (ct.startsWith('image/') || ct.startsWith('text/') || ct.startsWith('font/'))) return null;

  const ext = extractExtFromUrl(url);

  // Playlists (HLS / DASH) — highest priority for blob:/MSE players
  if (
    PLAYLIST_EXT_RE.test(url) ||
    ct.includes('mpegurl') ||
    ct.includes('dash+xml')
  ) {
    const isDash = /\.mpd(\?|$)/i.test(url) || ct.includes('dash+xml');
    let score = 100;
    if (/master|playlist|index|manifest/i.test(url)) score += 30;
    if (!isDash) score += 10;
    return { kind: isDash ? 'dash' : 'hls', category: 'video', ext: isDash ? 'mpd' : 'm3u8', score };
  }

  // Ignore raw HLS/DASH media chunks
  if (SEGMENT_EXT_RE.test(url)) return null;
  if (/\/(seg|chunk|frag|fragment)[-_0-9]*\./i.test(url)) return null;

  // Direct video files only
  const isVideoExt = VIDEO_EXT_RE.test(url);
  const isVideoCt = ct.startsWith('video/');
  if (isVideoExt || isVideoCt) {
    if (size > 0 && size < 80 * 1024) return null;
    if (low.includes('googlevideo.com/videoplayback')) return null;

    let score = 60;
    if (size > 1024 * 1024) score += 20;
    if (isVideoExt) score += 10;
    return { kind: 'video', category: 'video', ext: ext || 'mp4', score };
  }

  return null;
}

function recordTabMedia(tabId, frameId, url, contentType = '', size = 0) {
  if (tabId == null || tabId < 0) return;
  const info = classifyMediaCandidate(url, contentType, size);
  if (!info) return;

  let list = tabMediaMap.get(tabId);
  if (!list) {
    list = [];
    tabMediaMap.set(tabId, list);
  }

  const existing = list.find((item) => item.url === url);
  if (existing) {
    existing.ts = Date.now();
    existing.score = Math.max(existing.score, info.score);
    if (size > existing.size) existing.size = size;
    if (contentType && !existing.contentType) existing.contentType = contentType;
    return;
  }

  list.push({
    url,
    kind: info.kind,
    category: info.category,
    ext: info.ext,
    frameId: frameId ?? -1,
    contentType,
    size: size || 0,
    score: info.score,
    ts: Date.now(),
  });

  if (list.length > MAX_MEDIA_PER_TAB) {
    list.sort((a, b) => b.score - a.score || b.ts - a.ts);
    list.length = MAX_MEDIA_PER_TAB;
  }
}

function getTabMediaList(tabId) {
  const list = tabMediaMap.get(tabId) || [];
  return list
    .filter((m) => m.category === 'video' || m.kind === 'hls' || m.kind === 'dash' || m.kind === 'video')
    .sort((a, b) => b.score - a.score || b.ts - a.ts);
}

function getBestStreamForTab(tabId, frameId = null) {
  const list = getTabMediaList(tabId);
  if (!list.length) return '';
  if (frameId != null && frameId >= 0) {
    const frameMatch = list.find((m) => m.frameId === frameId);
    if (frameMatch) return frameMatch.url;
  }
  return list[0].url;
}

if (chrome.webRequest) {
  chrome.webRequest.onBeforeRequest.addListener(
    (details) => {
      if (details.tabId >= 0) {
        recordTabMedia(details.tabId, details.frameId, details.url);
      }
    },
    { urls: ['<all_urls>'], types: ['xmlhttprequest', 'media', 'other'] }
  );

  chrome.webRequest.onHeadersReceived.addListener(
    (details) => {
      if (details.tabId < 0 || !details.responseHeaders) return;
      let contentType = '';
      let contentLength = 0;
      for (const h of details.responseHeaders) {
        const name = (h.name || '').toLowerCase();
        if (name === 'content-type') contentType = h.value || '';
        else if (name === 'content-length') contentLength = parseInt(h.value || '0', 10) || 0;
      }
      recordTabMedia(details.tabId, details.frameId, details.url, contentType, contentLength);
    },
    { urls: ['<all_urls>'], types: ['xmlhttprequest', 'media', 'other'] },
    ['responseHeaders']
  );
}

chrome.tabs.onRemoved.addListener((tabId) => {
  tabMediaMap.delete(tabId);
});

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.url) {
    // Clear sniffed streams from previous page URL when navigating to a new page
    tabMediaMap.delete(tabId);
  }
  if (changeInfo.status === 'complete' && tab && tab.url && tab.url.includes('youtube.com')) {
    syncCookiesToServer(false, [tab.url]);
  }
});

// ─── Cookie Collection Helpers ───

function formatNetscapeCookies(cookies) {
  const lines = [
    '# Netscape HTTP Cookie File',
    '# Synced automatically by Ilham Download Manager Extension',
  ];

  for (const c of cookies) {
    const domain = (!c.hostOnly && !c.domain.startsWith('.')) ? `.${c.domain}` : c.domain;
    const includeSubdomains = domain.startsWith('.') ? 'TRUE' : 'FALSE';
    const path = c.path || '/';
    const secure = c.secure ? 'TRUE' : 'FALSE';
    const expires = c.expirationDate ? Math.floor(c.expirationDate) : 0;
    const name = (c.name || '').replace(/[\r\n\t]/g, '');
    const value = (c.value || '').replace(/[\r\n\t]/g, '');
    if (!name) continue;
    lines.push(`${domain}\t${includeSubdomains}\t${path}\t${secure}\t${expires}\t${name}\t${value}`);
  }

  return lines.join('\n') + '\n';
}

function extractDomainsFromUrl(rawUrl) {
  const domains = [];
  if (!rawUrl || !/^https?:\/\//i.test(rawUrl)) return domains;
  try {
    const host = new URL(rawUrl).hostname;
    if (!host) return domains;
    domains.push(host);
    const parts = host.split('.');
    if (parts.length >= 2) {
      domains.push(parts.slice(-2).join('.'));
    }
  } catch {}
  return domains;
}

async function getCookiesByFilter(filter) {
  const results = [];
  try {
    const unpartitioned = await chrome.cookies.getAll(filter);
    results.push(...unpartitioned);
  } catch {}
  try {
    const partitioned = await chrome.cookies.getAll({ ...filter, partitionKey: {} });
    results.push(...partitioned);
  } catch {}
  return results;
}

async function collectCookiesForUrls(urls = []) {
  const domains = new Set(['youtube.com', 'google.com']);
  const validUrls = [];

  for (const u of urls) {
    if (u && /^https?:\/\//i.test(u)) {
      validUrls.push(u);
      for (const d of extractDomainsFromUrl(u)) {
        domains.add(d);
      }
    }
  }

  const queries = [
    ...Array.from(domains).map((domain) => getCookiesByFilter({ domain })),
    ...validUrls.map((url) => getCookiesByFilter({ url })),
  ];

  const chunks = await Promise.all(queries);
  const dedup = new Map();
  for (const list of chunks) {
    for (const c of list) {
      const key = `${c.domain}|${c.path}|${c.name}`;
      if (!dedup.has(key)) {
        dedup.set(key, c);
      }
    }
  }

  const all = Array.from(dedup.values());
  return {
    count: all.length,
    cookiesTxt: formatNetscapeCookies(all),
  };
}

async function syncCookiesToServer(force = false, extraUrls = []) {
  const now = Date.now();
  if (!force && now - lastSyncTime < 10000) {
    return { ok: true, skipped: true };
  }

  try {
    const { count, cookiesTxt } = await collectCookiesForUrls(extraUrls);
    if (!count) {
      return { ok: false, error: 'No cookies found in browser' };
    }

    const res = await serverFetch('/sync-cookies', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ cookies_txt: cookiesTxt }),
    });
    const data = await res.json();
    if (data.success) {
      lastSyncTime = now;
      return { ok: true, count: data.count, cookiesTxt };
    }
    return { ok: false, error: data.error || 'Sync failed' };
  } catch (err) {
    return { ok: false, error: err.message };
  }
}

function setInterceptState(enabled) {
  autoInterceptDownloads = Boolean(enabled);
  try {
    chrome.storage?.local?.set({ autoInterceptDownloads });
  } catch {}
  try {
    chrome.tabs.query({}, (tabs) => {
      for (const tab of tabs || []) {
        if (tab.id != null) {
          chrome.tabs.sendMessage(tab.id, {
            type: 'INTERCEPT_STATE_CHANGED',
            enabled: autoInterceptDownloads,
          }).catch(() => {});
        }
      }
    });
  } catch {}
}

function classifyFromDownloadItem(item) {
  const url = item.finalUrl || item.url || '';
  const mime = (item.mime || '').split(';')[0].trim().toLowerCase();
  const rawBase = (item.filename || '').split(/[\\/]/).pop() || '';
  let ext = '';
  if (rawBase && rawBase.includes('.')) {
    ext = rawBase.split('.').pop().toLowerCase();
  }
  if (!ext) ext = extractExtFromUrl(url);
  if (ext === 'jpeg') ext = 'jpg';

  const mimeExtMap = {
    'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp',
    'image/gif': 'gif', 'image/svg+xml': 'svg', 'image/bmp': 'bmp',
    'audio/mpeg': 'mp3', 'audio/mp4': 'm4a', 'audio/wav': 'wav',
    'audio/flac': 'flac', 'audio/ogg': 'ogg', 'video/mp4': 'mp4',
    'video/webm': 'webm', 'video/x-matroska': 'mkv', 'application/pdf': 'pdf',
    'application/zip': 'zip', 'application/x-msdownload': 'exe',
    'application/vnd.android.package-archive': 'apk',
  };
  if (!ext && mimeExtMap[mime]) ext = mimeExtMap[mime];

  let category = (mime || ext) ? 'file' : '';
  if (mime.startsWith('video/') || VIDEO_EXT_RE.test(url) || ['mp4', 'mkv', 'webm', 'mov', 'avi'].includes(ext)) {
    category = 'video';
  } else if (mime.startsWith('image/') || IMAGE_EXT_RE.test(url) || ['png', 'jpg', 'webp', 'gif', 'bmp', 'ico', 'svg', 'avif'].includes(ext)) {
    category = 'image';
  } else if (mime.startsWith('audio/') || AUDIO_EXT_RE.test(url) || ['mp3', 'm4a', 'wav', 'flac', 'ogg', 'aac', 'opus'].includes(ext)) {
    category = 'audio';
  } else if (mime === 'application/pdf' || ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'csv', 'epub'].includes(ext)) {
    category = 'document';
  } else if (['zip', 'rar', '7z', 'tar', 'gz', 'iso', 'exe', 'msi', 'apk', 'dmg', 'deb'].includes(ext)) {
    category = 'archive';
  }

  let titleHint = '';
  if (rawBase) {
    const dot = rawBase.lastIndexOf('.');
    titleHint = dot > 0 ? rawBase.slice(0, dot) : rawBase;
  }
  return { category, ext, titleHint };
}

function shouldIgnoreBrowserDownload(item) {
  if (!item || item.byExtensionId === chrome.runtime.id) return true;
  const url = item.finalUrl || item.url || '';
  if (!url) return true;
  const low = url.toLowerCase();
  if (low.startsWith('blob:') || low.startsWith('chrome:') || low.startsWith('chrome-extension:')
    || low.startsWith('about:') || low.startsWith('file:') || low.startsWith('javascript:')) {
    return true;
  }
  if (low.startsWith('data:') && url.length > 18 * 1024 * 1024) return true;
  if (low.includes('127.0.0.1:5000') || low.includes('localhost:5000')) return true;
  if (low.includes('clients2.google.com') || low.includes('chromewebstore.google.com') || /\.crx(\?|$)/i.test(url)) {
    return true;
  }
  return false;
}

function pauseChromeDownload(id) {
  return new Promise((resolve) => {
    try {
      chrome.downloads.pause(id, () => {
        void chrome.runtime.lastError;
        resolve();
      });
    } catch {
      resolve();
    }
  });
}

function resumeChromeDownload(id) {
  return new Promise((resolve) => {
    try {
      chrome.downloads.resume(id, () => {
        void chrome.runtime.lastError;
        resolve();
      });
    } catch {
      resolve();
    }
  });
}

function cancelAndEraseChromeDownload(id) {
  try {
    chrome.downloads.cancel(id, () => {
      void chrome.runtime.lastError;
      chrome.downloads.erase({ id }, () => void chrome.runtime.lastError);
    });
  } catch {}
}

if (chrome.downloads?.onCreated) {
  chrome.downloads.onCreated.addListener(async (item) => {
    if (!autoInterceptDownloads || shouldIgnoreBrowserDownload(item)) return;
    if (handledBrowserDownloadIds.has(item.id)) return;
    handledBrowserDownloadIds.add(item.id);
    if (handledBrowserDownloadIds.size > 200) {
      const oldest = handledBrowserDownloadIds.values().next().value;
      handledBrowserDownloadIds.delete(oldest);
    }

    await pauseChromeDownload(item.id);
    let handedOff = false;
    try {
      const online = await checkServerHealthFast(650);
      if (!online) return;

      const targetUrl = item.finalUrl || item.url;
      const referer = item.referrer || '';
      const { category, ext, titleHint } = classifyFromDownloadItem(item);
      const { cookiesTxt } = await collectCookiesForUrls([referer, targetUrl]);

      const res = await serverFetch('/download', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          url: targetUrl,
          media_url: '',
          page_title: titleHint,
          referer,
          user_agent: navigator.userAgent,
          quality: 'best',
          format: category === 'video' ? 'mp4_h264' : 'Original',
          media_category: category,
          detected_ext: ext,
          cookies_txt: cookiesTxt,
        }),
      }, 2500);

      const data = await res.json();
      if (data && data.success) {
        handedOff = true;
        cancelAndEraseChromeDownload(item.id);
      }
    } catch {
      // Fall through cleanly to finally -> resume Chrome download
    } finally {
      if (!handedOff) {
        await resumeChromeDownload(item.id);
      }
    }
  });
}

function registerContextMenus() {
  if (!chrome.contextMenus) return;
  try {
    chrome.contextMenus.removeAll(() => {
      chrome.contextMenus.create({
        id: 'idm-download-anything',
        title: 'Download with Ilham Download Manager',
        contexts: ['link', 'image', 'audio', 'video', 'page'],
      });
    });
  } catch {}
}

// Sync on install / browser startup
chrome.runtime.onInstalled.addListener(() => {
  console.log('Ilham Download Manager v1.0.2 installed!');
  registerContextMenus();
  syncCookiesToServer(true);
});

chrome.runtime.onStartup.addListener(() => {
  registerContextMenus();
  syncCookiesToServer(true);
});

if (chrome.contextMenus) {
  chrome.contextMenus.onClicked.addListener(async (info, tab) => {
    if (info.menuItemId !== 'idm-download-anything') return;
    const targetUrl = info.srcUrl || info.linkUrl || info.pageUrl || tab?.url || '';
    if (!targetUrl) return;

    const referer = info.frameUrl || info.pageUrl || tab?.url || '';
    const ext = extractExtFromUrl(targetUrl);
    let category = '';
    if (info.mediaType === 'image') category = 'image';
    else if (info.mediaType === 'audio') category = 'audio';
    else if (info.mediaType === 'video') category = 'video';
    else {
      const guessed = classifyMediaCandidate(targetUrl);
      if (guessed && guessed.category) category = guessed.category;
    }

    try {
      const { cookiesTxt } = await collectCookiesForUrls([referer, targetUrl]);
      await serverFetch('/download', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          url: targetUrl,
          media_url: (info.srcUrl && info.srcUrl.startsWith('http')) ? info.srcUrl : '',
          page_title: tab?.title || '',
          referer,
          user_agent: navigator.userAgent,
          quality: 'best',
          format: category && category !== 'video' ? 'Original' : 'mp4_h264',
          media_category: category,
          detected_ext: ext,
          cookies_txt: cookiesTxt,
        }),
      });
    } catch (err) {
      console.warn('Context menu download failed:', err);
    }
  });
}

// ─── Message Handlers ───

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'SYNC_COOKIES') {
    const urls = [sender?.tab?.url, ...(message.urls || [])].filter(Boolean);
    syncCookiesToServer(true, urls)
      .then((res) => sendResponse(res))
      .catch((err) => sendResponse({ ok: false, error: err.message }));
    return true;
  }

  if (message.type === 'GET_TAB_MEDIA') {
    const tabId = message.tabId ?? sender?.tab?.id;
    sendResponse({ media: tabId != null ? getTabMediaList(tabId) : [] });
    return false;
  }

  if (message.type === 'DOWNLOAD') {
    (async () => {
      try {
        const tabId = message.tabId ?? sender?.tab?.id;
        const frameId = sender?.frameId;
        const topUrl = message.pageUrl || sender?.tab?.url || message.url;
        const frameUrl = message.frameUrl || sender?.url || message.url;

        let mediaUrl = (message.mediaUrl || '').trim();
        const isVideoHint = !message.mediaCategory || message.mediaCategory === 'video';
        if (isVideoHint && (!mediaUrl || mediaUrl.startsWith('blob:') || mediaUrl.startsWith('data:'))) {
          const fallbackStream = tabId != null ? getBestStreamForTab(tabId, frameId) : '';
          if (fallbackStream) mediaUrl = fallbackStream;
        }

        const pageTitle = (message.pageTitle || sender?.tab?.title || '').trim();
        const referer = frameUrl || topUrl;
        const { cookiesTxt } = await collectCookiesForUrls([topUrl, frameUrl, mediaUrl]);

        const res = await serverFetch('/download', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            url: message.url || topUrl,
            media_url: mediaUrl,
            page_title: pageTitle,
            referer,
            user_agent: navigator.userAgent,
            quality: message.quality || 'best',
            format: message.format || 'mp4_h264',
            media_category: message.mediaCategory || '',
            detected_ext: message.detectedExt || '',
            cookies_txt: cookiesTxt,
          }),
        });
        const data = await res.json();
        sendResponse(data);
      } catch (err) {
        sendResponse({ error: err.message });
      }
    })();
    return true;
  }

  if (message.type === 'RESUME_DOWNLOAD') {
    (async () => {
      try {
        const { cookiesTxt } = await collectCookiesForUrls([sender?.tab?.url]);
        const res = await serverFetch(`/resume/${message.downloadId}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ cookies_txt: cookiesTxt }),
        });
        const data = await res.json();
        sendResponse(data);
      } catch (err) {
        sendResponse({ error: err.message });
      }
    })();
    return true;
  }

  if (message.type === 'PAUSE_DOWNLOAD') {
    serverFetch(`/pause/${message.downloadId}`, { method: 'POST' })
      .then((res) => res.json())
      .then((data) => sendResponse(data))
      .catch((err) => sendResponse({ error: err.message }));
    return true;
  }

  if (message.type === 'CANCEL_DOWNLOAD') {
    serverFetch(`/cancel/${message.downloadId}`, { method: 'POST' })
      .then((res) => res.json())
      .then((data) => sendResponse(data))
      .catch((err) => sendResponse({ error: err.message }));
    return true;
  }

  if (message.type === 'REMOVE_DOWNLOAD') {
    serverFetch(`/remove/${message.downloadId}`, { method: 'POST' })
      .then((res) => res.json())
      .then((data) => sendResponse(data))
      .catch((err) => sendResponse({ error: err.message }));
    return true;
  }

  if (message.type === 'CLEAR_COMPLETED') {
    serverFetch('/clear-completed', { method: 'POST' })
      .then((res) => res.json())
      .then((data) => sendResponse(data))
      .catch((err) => sendResponse({ error: err.message }));
    return true;
  }

  if (message.type === 'GET_DOWNLOAD_STATUS') {
    serverFetch(`/status/${message.downloadId}`)
      .then(async (res) => {
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          sendResponse({ ...data, httpStatus: res.status, error: data.error || `HTTP ${res.status}` });
          return;
        }
        sendResponse(data);
      })
      .catch((err) => sendResponse({ error: err.message }));
    return true;
  }

  if (message.type === 'CHECK_SERVER') {
    serverFetch('/health', {}, 1500)
      .then((res) => res.json())
      .then((data) => sendResponse(data))
      .catch(() => sendResponse({ status: 'offline' }));
    return true;
  }

  if (message.type === 'GET_INTERCEPT_STATE') {
    checkServerHealthFast(650).then((online) => {
      sendResponse({ enabled: autoInterceptDownloads, online });
    });
    return true;
  }

  if (message.type === 'SET_INTERCEPT_STATE') {
    setInterceptState(message.enabled);
    sendResponse({ ok: true, enabled: autoInterceptDownloads });
    return false;
  }
});
