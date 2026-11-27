/**
 * Ilham Download Manager - Extension Popup Script
 */

const SERVER_URLS = ['http://127.0.0.1:5000', 'http://localhost:5000'];

async function serverFetch(path, options = {}) {
  let lastErr = null;
  for (const base of SERVER_URLS) {
    try {
      return await fetch(`${base}${path}`, options);
    } catch (err) {
      lastErr = err;
    }
  }
  throw lastErr || new Error('Server offline');
}

const statusDot = document.getElementById('statusDot');
const statusText = document.getElementById('statusText');
const urlInput = document.getElementById('urlInput');
const qualityGroup = document.getElementById('qualityGroup');
const qualitySelect = document.getElementById('qualitySelect');
const formatLabel = document.getElementById('formatLabel');
const formatSelect = document.getElementById('formatSelect');
const downloadBtn = document.getElementById('downloadBtn');
const currentTabBtn = document.getElementById('currentTabBtn');
const downloadsList = document.getElementById('downloadsList');
const detectedBox = document.getElementById('detectedBox');
const detectedList = document.getElementById('detectedList');
const interceptToggle = document.getElementById('interceptToggle');

let currentTabContext = { tabId: null, url: '', title: '' };
let currentCategory = 'video';
let currentDetectedExt = '';
let audioCtx = null;
const knownDownloadIds = new Set();
const previousDownloadStatuses = new Map();
let hasLoadedDownloadsOnce = false;

const VIDEO_FORMATS = [
  ['mp4_h264', 'MP4 (H.264)'],
  ['mp4_auto', 'MP4 (Auto)'],
  ['mkv_h264', 'MKV (H.264)'],
  ['mkv_auto', 'MKV (Auto)'],
  ['webm', 'WEBM'],
];
const IMAGE_FORMATS = [
  ['Original', 'Original'],
  ['PNG (.png)', 'PNG (.png)'],
  ['JPG (.jpg)', 'JPG (.jpg)'],
  ['WEBP (.webp)', 'WEBP (.webp)'],
  ['BMP (.bmp)', 'BMP (.bmp)'],
  ['ICO (.ico)', 'ICO (.ico)'],
  ['GIF (.gif)', 'GIF (.gif)'],
];
const AUDIO_FORMATS = [
  ['Original', 'Original'],
  ['MP3 (.mp3)', 'MP3 (.mp3)'],
  ['M4A (.m4a)', 'M4A (.m4a)'],
  ['WAV (.wav)', 'WAV (.wav)'],
  ['FLAC (.flac)', 'FLAC (.flac)'],
  ['OGG (.ogg)', 'OGG (.ogg)'],
];

function classifyUrlForPopup(rawUrl) {
  const u = (rawUrl || '').trim();
  if (!u) return { category: 'video', ext: '' };
  if (u.startsWith('data:image/')) return { category: 'image', ext: 'png' };
  if (u.startsWith('data:audio/')) return { category: 'audio', ext: 'mp3' };

  let ext = '';
  try {
    const parsed = new URL(u);
    const base = parsed.pathname.replace(/\/+$/, '').split('/').pop() || '';
    const dot = base.lastIndexOf('.');
    if (dot > 0 && base.length - dot <= 8) ext = base.slice(dot + 1).toLowerCase();
    if (!ext) {
      for (const k of ['format', 'fm', 'ext']) {
        const val = (parsed.searchParams.get(k) || '').toLowerCase();
        if (val && /^[a-z0-9]{2,5}$/.test(val)) {
          ext = val === 'jpeg' ? 'jpg' : val;
          break;
        }
      }
    }
  } catch {}
  if (ext === 'jpeg') ext = 'jpg';

  if (['jpg', 'png', 'webp', 'gif', 'bmp', 'ico', 'avif', 'svg', 'tiff', 'tif'].includes(ext)) {
    return { category: 'image', ext };
  }
  if (['mp3', 'm4a', 'wav', 'flac', 'ogg', 'aac', 'opus', 'wma'].includes(ext)) {
    return { category: 'audio', ext };
  }
  if (['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'csv', 'md', 'rtf', 'epub', 'json', 'xml'].includes(ext)) {
    return { category: 'document', ext };
  }
  if (['zip', 'rar', '7z', 'tar', 'gz', 'bz2', 'xz', 'iso', 'exe', 'msi', 'apk', 'dmg', 'deb'].includes(ext)) {
    return { category: 'archive', ext };
  }
  return { category: 'video', ext: '' };
}

function playPopupSound(kind = 'click') {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    if (!audioCtx) audioCtx = new Ctx();
    if (audioCtx.state === 'suspended') audioCtx.resume();
    const notes = kind === 'complete'
      ? [[523.25, 0], [659.25, 0.06], [783.99, 0.12], [1046.5, 0.18]]
      : (kind === 'success' || kind === 'start')
      ? [[523.25, 0], [659.25, 0.055], [987.77, 0.11]]
      : kind === 'error'
      ? [[329.63, 0], [261.63, 0.08]]
      : [[783.99, 0]];
    const now = audioCtx.currentTime;
    for (const [freq, delay] of notes) {
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, now + delay);
      gain.gain.setValueAtTime(0.001, now + delay);
      gain.gain.exponentialRampToValueAtTime(0.05, now + delay + 0.01);
      gain.gain.exponentialRampToValueAtTime(0.0008, now + delay + 0.14);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(now + delay);
      osc.stop(now + delay + 0.15);
    }
  } catch {}
}

// Restore saved video preferences
const savedQuality = localStorage.getItem('idm_popup_quality');
if (savedQuality) qualitySelect.value = savedQuality;
const savedFormat = localStorage.getItem('idm_format');
if (savedFormat) formatSelect.value = savedFormat;

function setSelectOptions(selectEl, pairs, preferredValue) {
  selectEl.innerHTML = '';
  for (const [val, label] of pairs) {
    const opt = document.createElement('option');
    opt.value = val;
    opt.textContent = label;
    selectEl.appendChild(opt);
  }
  if (preferredValue && pairs.some(([v]) => v === preferredValue)) {
    selectEl.value = preferredValue;
  } else if (pairs.length) {
    selectEl.value = pairs[0][0];
  }
}

function syncFormatState() {
  if (currentCategory === 'video') {
    const isAudio = qualitySelect.value.startsWith('audio_');
    formatSelect.disabled = isAudio;
  } else if (currentCategory === 'image') {
    formatSelect.disabled = currentDetectedExt === 'svg';
  } else if (currentCategory === 'audio') {
    formatSelect.disabled = false;
  } else {
    formatSelect.disabled = true;
  }
}

function syncMediaModeFromUrl() {
  const { category, ext } = classifyUrlForPopup(urlInput.value);
  if (category === currentCategory && ext === currentDetectedExt) {
    syncFormatState();
    return;
  }
  currentCategory = category;
  currentDetectedExt = ext;

  if (category === 'video') {
    if (qualityGroup) qualityGroup.style.display = '';
    if (formatLabel) formatLabel.textContent = 'Format';
    const savedVidFmt = localStorage.getItem('idm_format') || 'mp4_h264';
    setSelectOptions(formatSelect, VIDEO_FORMATS, savedVidFmt);
  } else {
    if (qualityGroup) qualityGroup.style.display = 'none';
    if (category === 'image') {
      if (formatLabel) formatLabel.textContent = 'Format Gambar';
      const imgOpts = ext === 'svg' ? [['Original (SVG)', 'Original (SVG)']] : IMAGE_FORMATS;
      setSelectOptions(formatSelect, imgOpts, imgOpts[0][0]);
    } else if (category === 'audio') {
      if (formatLabel) formatLabel.textContent = 'Format Audio';
      setSelectOptions(formatSelect, AUDIO_FORMATS, 'Original');
    } else {
      if (formatLabel) formatLabel.textContent = 'Tipe File';
      const lbl = ext ? `Original (${ext.toUpperCase()})` : 'Original';
      setSelectOptions(formatSelect, [[lbl, lbl]], lbl);
    }
  }
  syncFormatState();
}

qualitySelect.addEventListener('change', () => {
  localStorage.setItem('idm_popup_quality', qualitySelect.value);
  syncFormatState();
});

formatSelect.addEventListener('change', () => {
  if (currentCategory === 'video') {
    localStorage.setItem('idm_format', formatSelect.value);
  }
});

urlInput.addEventListener('input', syncMediaModeFromUrl);
syncFormatState();

// ─── Check server health ───
async function checkServer() {
  try {
    const res = await serverFetch('/health');
    const data = await res.json();
    if (data.status === 'ok') {
      statusDot.className = 'status-dot online';
      statusText.textContent = data.cookies_synced
        ? `Server online ✓ | 🔑 ${data.cookies_count} cookies`
        : 'Server online ✓ | Syncing cookies...';
      downloadBtn.disabled = false;
      return true;
    }
  } catch {}
  statusDot.className = 'status-dot offline';
  statusText.textContent = 'Server offline — start server.py / app.py';
  downloadBtn.disabled = true;
  return false;
}

async function syncCookiesNow() {
  try {
    const res = await chrome.runtime.sendMessage({ type: 'SYNC_COOKIES' });
    if (res && res.ok) {
      checkServer();
    }
  } catch {}
}

// ─── Fill current tab URL & scan detected media ───
async function fillCurrentTabUrl() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && tab.url && /^https?:\/\//i.test(tab.url)) {
      currentTabContext = { tabId: tab.id, url: tab.url, title: tab.title || '' };
      urlInput.value = tab.url;
      syncMediaModeFromUrl();
      loadDetectedMedia(tab.id, tab.url, tab.title || '');
    }
  } catch (err) {
    console.error('Cannot get tab URL:', err);
  }
}

async function loadDetectedMedia(tabId, pageUrl, pageTitle) {
  const items = [];
  try {
    const bgRes = await chrome.runtime.sendMessage({ type: 'GET_TAB_MEDIA', tabId });
    if (bgRes && Array.isArray(bgRes.media)) {
      for (const m of bgRes.media) {
        items.push({ url: m.url, kind: m.kind, category: m.category || m.kind, ext: m.ext || '' });
      }
    }
  } catch {}

  try {
    const domRes = await chrome.tabs.sendMessage(tabId, { type: 'SCAN_DOM_VIDEOS' });
    const domList = (domRes && (domRes.videos || domRes.media)) || [];
    for (const v of domList) {
      if (!items.some((x) => x.url === v.url)) {
        items.push({
          url: v.url,
          kind: v.kind || 'video',
          category: 'video',
          ext: v.ext || 'mp4',
        });
      }
    }
  } catch {}

  const videoItems = items.filter((m) => ['video', 'hls', 'dash', 'youtube'].includes(m.category || m.kind));
  if (!videoItems.length) {
    detectedBox.style.display = 'none';
    return;
  }

  detectedBox.style.display = 'block';
  detectedList.innerHTML = '';

  videoItems.slice(0, 6).forEach((m) => {
    const row = document.createElement('div');
    row.className = 'detected-item';
    row.innerHTML = `
      <span class="detected-kind">${escapeHtml(m.kind)}</span>
      <span class="detected-url" title="${escapeHtml(m.url)}">${escapeHtml(m.url)}</span>
      <button class="dl-btn dl-btn-resume" title="Download video ini">⬇️</button>
    `;
    row.querySelector('button').addEventListener('click', async () => {
      playPopupSound('click');
      downloadBtn.disabled = true;
      const sendFormat = currentCategory === 'video'
        ? formatSelect.value
        : (localStorage.getItem('idm_format') || 'mp4_h264');
      try {
        const data = await chrome.runtime.sendMessage({
          type: 'DOWNLOAD',
          tabId,
          url: pageUrl,
          pageUrl,
          mediaUrl: m.url,
          pageTitle,
          mediaCategory: 'video',
          detectedExt: m.ext || '',
          quality: qualitySelect.value,
          format: sendFormat,
        });
        if (data && data.success) {
          playPopupSound('start');
          statusText.textContent = `✅ ${data.message}`;
          loadDownloads();
        } else {
          playPopupSound('error');
          statusText.textContent = `❌ ${(data && data.error) || 'Failed'}`;
        }
      } catch {
        playPopupSound('error');
        statusText.textContent = '❌ Connection failed!';
      }
      downloadBtn.disabled = false;
    });
    detectedList.appendChild(row);
  });
}

currentTabBtn.addEventListener('click', fillCurrentTabUrl);

// ─── Download button ───
downloadBtn.addEventListener('click', async () => {
  const url = urlInput.value.trim();
  if (!url) {
    statusText.textContent = '⚠️ Enter a URL first!';
    return;
  }

  downloadBtn.disabled = true;
  downloadBtn.textContent = '⏳ Syncing & Sending...';

  try {
    const data = await chrome.runtime.sendMessage({
      type: 'DOWNLOAD',
      tabId: currentTabContext.tabId,
      url,
      pageUrl: currentTabContext.url || url,
      pageTitle: currentTabContext.title,
      mediaCategory: currentCategory !== 'video' ? currentCategory : '',
      detectedExt: currentDetectedExt,
      quality: currentCategory === 'video' ? qualitySelect.value : 'best',
      format: formatSelect.value,
    });

    if (data && data.success) {
      playPopupSound('start');
      statusText.textContent = `✅ ${data.message}`;
      urlInput.value = '';
      syncMediaModeFromUrl();
      loadDownloads();
    } else {
      playPopupSound('error');
      statusText.textContent = `❌ ${(data && data.error) || 'Failed'}`;
    }
  } catch (err) {
    statusText.textContent = '❌ Connection failed!';
  }

  downloadBtn.disabled = false;
  downloadBtn.textContent = '⬇️ Download';
});

// ─── Load active downloads ───
function escapeHtml(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

async function loadDownloads() {
  try {
    const res = await serverFetch('/status');
    const list = await res.json();

    downloadsList.innerHTML = '';

    list.slice(-8).reverse().forEach((dl) => {
      const prevStatus = previousDownloadStatuses.get(dl.id);
      if (hasLoadedDownloadsOnce && prevStatus && prevStatus !== 'complete' && dl.status === 'complete') {
        playPopupSound('complete');
      }
      previousDownloadStatuses.set(dl.id, dl.status);

      const item = document.createElement('div');
      const isNewCard = !knownDownloadIds.has(dl.id);
      knownDownloadIds.add(dl.id);
      item.className = isNewCard ? 'dl-item dl-enter' : 'dl-item';

      let statusIcon = '⏳';
      if (dl.status === 'downloading') statusIcon = '⬇️';
      else if (dl.status === 'paused') statusIcon = '⏸️';
      else if (dl.status === 'complete') statusIcon = '✅';
      else if (dl.status === 'error') statusIcon = '❌';
      else if (dl.status === 'cancelled') statusIcon = '🚫';
      else if (dl.status === 'processing' || dl.status === 'converting') statusIcon = '⚙️';

      let actionsHtml = '';
      if (dl.status === 'queued' || dl.status === 'fetching_info' || dl.status === 'downloading') {
        actionsHtml = `
          <button class="dl-btn dl-btn-pause" title="Pause" data-action="pause" data-id="${dl.id}">⏸️</button>
          <button class="dl-btn dl-btn-cancel" title="Cancel" data-action="cancel" data-id="${dl.id}">✕</button>
        `;
      } else if (dl.status === 'paused' || dl.status === 'error' || dl.status === 'cancelled') {
        actionsHtml = `
          <button class="dl-btn dl-btn-resume" title="Resume / Retry" data-action="resume" data-id="${dl.id}">▶️</button>
          <button class="dl-btn dl-btn-remove" title="Remove" data-action="remove" data-id="${dl.id}">🗑️</button>
        `;
      } else if (dl.status === 'complete') {
        actionsHtml = `
          <button class="dl-btn dl-btn-remove" title="Remove" data-action="remove" data-id="${dl.id}">🗑️</button>
        `;
      }

      const pct = dl.percent !== undefined ? `(${dl.percent}%)` : '';
      const errHtml = dl.status === 'error' && dl.error
        ? `<div class="dl-error">${escapeHtml(dl.error)}</div>`
        : '';
      const shimmerCls = dl.status === 'downloading' ? ' dl-shimmer' : '';

      item.innerHTML = `
        <div class="dl-row">
          <div class="dl-title">${statusIcon} ${escapeHtml(dl.title || 'Loading...')}</div>
          <div class="dl-actions">${actionsHtml}</div>
        </div>
        <div class="dl-info">${escapeHtml(dl.status)} ${pct} ${escapeHtml(dl.speed || '')}</div>
        ${errHtml}
        ${(dl.status === 'downloading' || dl.status === 'paused' || dl.status === 'error') ? `
          <div class="dl-progress">
            <div class="dl-progress-bar${shimmerCls}" style="width: ${dl.percent || 0}%"></div>
          </div>
        ` : ''}
      `;
      downloadsList.appendChild(item);
    });
    hasLoadedDownloadsOnce = true;
  } catch {}
}

downloadsList.addEventListener('click', async (e) => {
  const btn = e.target.closest('button[data-action]');
  if (!btn) return;
  playPopupSound('click');
  const action = btn.dataset.action;
  const downloadId = Number(btn.dataset.id);
  btn.disabled = true;

  try {
    if (action === 'pause') {
      await chrome.runtime.sendMessage({ type: 'PAUSE_DOWNLOAD', downloadId });
    } else if (action === 'resume') {
      await chrome.runtime.sendMessage({ type: 'RESUME_DOWNLOAD', downloadId });
    } else if (action === 'cancel') {
      await chrome.runtime.sendMessage({ type: 'CANCEL_DOWNLOAD', downloadId });
    } else if (action === 'remove') {
      await serverFetch(`/remove/${downloadId}`, { method: 'POST' });
    }
  } catch {}

  loadDownloads();
});

// ─── Auto-Intercept Toggle ───
if (interceptToggle) {
  chrome.runtime.sendMessage({ type: 'GET_INTERCEPT_STATE' }).then((res) => {
    if (res && typeof res.enabled === 'boolean') {
      interceptToggle.checked = res.enabled;
    }
  }).catch(() => {});

  interceptToggle.addEventListener('change', () => {
    playPopupSound('click');
    chrome.runtime.sendMessage({
      type: 'SET_INTERCEPT_STATE',
      enabled: interceptToggle.checked,
    }).catch(() => {});
  });
}

// ─── Init ───
checkServer().then((online) => {
  if (online) syncCookiesNow();
});
loadDownloads();
fillCurrentTabUrl();
setInterval(checkServer, 10000);
setInterval(loadDownloads, 1500);
