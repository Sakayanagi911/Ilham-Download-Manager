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
const downloadsBar = document.getElementById('downloadsBar');
const clearDoneBtn = document.getElementById('clearDoneBtn');
const detectedBox = document.getElementById('detectedBox');
const detectedList = document.getElementById('detectedList');
const interceptToggle = document.getElementById('interceptToggle');
const interceptLabel = document.getElementById('interceptLabel');
const incognitoBar = document.getElementById('incognitoBar');
const enableIncognitoBar = document.getElementById('enableIncognitoBar');
const enableIncognitoBtn = document.getElementById('enableIncognitoBtn');

let currentTabContext = { tabId: null, url: '', title: '', incognito: false };
let currentCategory = 'video';
let currentDetectedExt = '';
let popupLang = 'en';
let popupSoundEnabled = true;
let audioCtx = null;
const knownDownloadIds = new Set();
const previousDownloadStatuses = new Map();
let hasLoadedDownloadsOnce = false;

const POPUP_I18N = {
  en: {
    subtitle: 'Video, Image, Audio & All Files',
    intercept: '⚡ Redirect all downloads to Ilham DM',
    interceptTitle: 'Redirect all browser & page download buttons to Ilham DM',
    urlLabel: 'Media / File URL',
    urlPlaceholder: 'Paste any URL (Video, PNG, MP3, PDF, ZIP...)',
    quality: 'Quality',
    formatLabel: 'Format',
    formatImage: 'Image Format',
    formatAudio: 'Audio Format',
    formatFile: 'File Type',
    downloadBtn: '⬇️ Download with Ilham DM',
    syncingBtn: '⏳ Syncing & Sending...',
    currentTabBtn: '📋 Use Active Tab URL',
    detectedTitle: '🎬 Videos Detected on This Page',
    downloadVideoBtn: 'Download this video',
    queueRecent: 'Queue & Recent',
    clearDone: '🧹 Clear',
    serverOnlineCookies: 'Server online ✓ | 🔑 {count} cookies',
    serverOnlineSyncing: 'Server online ✓ | Syncing cookies...',
    serverOnlineIncognito: 'Server online ✓ | 🕵️ Private Session',
    incognitoActive: '🕵️ Incognito Private Mode • No History Saved',
    enableIncognitoHint: '🕵️ Want downloads in Incognito windows?',
    enableIncognitoBtn: 'Enable',
    serverOffline: 'Server offline — start Ilham Download Manager',
    enterUrlFirst: '⚠️ Enter a URL first!',
    connFailed: '❌ Connection failed!',
    dismissTitle: 'Dismiss / Remove',
    pauseTitle: 'Pause',
    cancelTitle: 'Cancel',
    resumeTitle: 'Resume / Retry',
    removeTitle: 'Remove',
    st_awaiting_confirm: 'Waiting for save location',
    st_queued: 'Queued',
    st_fetching_info: 'Fetching info',
    st_downloading: 'Downloading',
    st_processing: 'Merging (FFmpeg)',
    st_converting: 'Converting',
    st_paused: 'Paused',
    st_complete: 'Complete',
    st_cancelled: 'Cancelled',
    st_error: 'Error',
  },
  id: {
    subtitle: 'Video, Gambar, Audio & Semua File',
    intercept: '⚡ Alihkan semua unduhan ke Ilham DM',
    interceptTitle: 'Alihkan semua tombol unduh website & browser ke Ilham DM',
    urlLabel: 'Tautan Media / File',
    urlPlaceholder: 'Tempel URL apa pun (Video, PNG, MP3, PDF, ZIP...)',
    quality: 'Kualitas',
    formatLabel: 'Format',
    formatImage: 'Format Gambar',
    formatAudio: 'Format Audio',
    formatFile: 'Tipe File',
    downloadBtn: '⬇️ Download dengan Ilham DM',
    syncingBtn: '⏳ Sinkron & Mengirim...',
    currentTabBtn: '📋 Gunakan URL Tab Aktif',
    detectedTitle: '🎬 Video Terdeteksi di Halaman Ini',
    downloadVideoBtn: 'Unduh video ini',
    queueRecent: 'Antrean & Terbaru',
    clearDone: '🧹 Bersihkan',
    serverOnlineCookies: 'Server aktif ✓ | 🔑 {count} cookies',
    serverOnlineSyncing: 'Server aktif ✓ | Menyinkronkan cookies...',
    serverOnlineIncognito: 'Server aktif ✓ | 🕵️ Sesi Privat',
    incognitoActive: '🕵️ Mode Incognito Privat • Riwayat Tidak Disimpan',
    enableIncognitoHint: '🕵️ Ingin unduhan di jendela Incognito?',
    enableIncognitoBtn: 'Aktifkan',
    serverOffline: 'Server mati — jalankan Ilham Download Manager',
    enterUrlFirst: '⚠️ Masukkan URL terlebih dahulu!',
    connFailed: '❌ Koneksi gagal!',
    dismissTitle: 'Hapus / Tutup',
    pauseTitle: 'Jeda',
    cancelTitle: 'Batalkan',
    resumeTitle: 'Lanjutkan / Coba lagi',
    removeTitle: 'Hapus',
    st_awaiting_confirm: 'Menunggu lokasi simpan',
    st_queued: 'Antrean',
    st_fetching_info: 'Mengambil info',
    st_downloading: 'Mengunduh',
    st_processing: 'Menggabungkan (FFmpeg)',
    st_converting: 'Mengonversi',
    st_paused: 'Dijeda',
    st_complete: 'Selesai',
    st_cancelled: 'Dibatalkan',
    st_error: 'Error',
  },
  ja: {
    subtitle: '動画・画像・音声・すべてのファイル',
    intercept: '⚡ すべてのダウンロードを Ilham DM へ転送',
    interceptTitle: 'ブラウザとページのダウンロードを Ilham DM に転送',
    urlLabel: 'メディア / ファイル URL',
    urlPlaceholder: 'URLを貼り付け (動画, PNG, MP3, PDF, ZIP...)',
    quality: '画質',
    formatLabel: '形式',
    formatImage: '画像形式',
    formatAudio: '音声形式',
    formatFile: 'ファイル種類',
    downloadBtn: '⬇️ Ilham DM でダウンロード',
    syncingBtn: '⏳ 同期して送信中...',
    currentTabBtn: '📋 現在のタブのURLを使用',
    detectedTitle: '🎬 このページで検出された動画',
    downloadVideoBtn: 'この動画をダウンロード',
    queueRecent: 'キューと履歴',
    clearDone: '🧹 クリア',
    serverOnlineCookies: 'サーバー接続済み ✓ | 🔑 {count} cookies',
    serverOnlineSyncing: 'サーバー接続済み ✓ | Cookie同期中...',
    serverOnlineIncognito: 'サーバー接続済み ✓ | 🕵️ シークレット',
    incognitoActive: '🕵️ シークレットモード • 履歴を保存しません',
    enableIncognitoHint: '🕵️ シークレットウィンドウでも有効にしますか？',
    enableIncognitoBtn: '有効化',
    serverOffline: 'サーバー未起動 — Ilham DM を起動してください',
    enterUrlFirst: '⚠️ 先にURLを入力してください！',
    connFailed: '❌ 接続に失敗しました！',
    dismissTitle: '閉じる / 削除',
    pauseTitle: '一時停止',
    cancelTitle: 'キャンセル',
    resumeTitle: '再開 / 再試行',
    removeTitle: '削除',
    st_awaiting_confirm: '保存先の選択待ち',
    st_queued: '待機中',
    st_fetching_info: '情報取得中',
    st_downloading: 'ダウンロード中',
    st_processing: '結合処理中 (FFmpeg)',
    st_converting: '変換中',
    st_paused: '一時停止',
    st_complete: '完了',
    st_cancelled: 'キャンセル済み',
    st_error: 'エラー',
  },
  es: {
    subtitle: 'Video, Imagen, Audio y Todo Tipo de Archivos',
    intercept: '⚡ Redirigir descargas a Ilham DM',
    interceptTitle: 'Redirigir todas las descargas del navegador a Ilham DM',
    urlLabel: 'URL del Medio / Archivo',
    urlPlaceholder: 'Pega cualquier URL (Video, PNG, MP3, PDF, ZIP...)',
    quality: 'Calidad',
    formatLabel: 'Formato',
    formatImage: 'Formato de Imagen',
    formatAudio: 'Formato de Audio',
    formatFile: 'Tipo de Archivo',
    downloadBtn: '⬇️ Descargar con Ilham DM',
    syncingBtn: '⏳ Sincronizando y enviando...',
    currentTabBtn: '📋 Usar URL de pestaña activa',
    detectedTitle: '🎬 Videos detectados en esta página',
    downloadVideoBtn: 'Descargar este video',
    queueRecent: 'Cola y Recientes',
    clearDone: '🧹 Limpiar',
    serverOnlineCookies: 'Servidor en línea ✓ | 🔑 {count} cookies',
    serverOnlineSyncing: 'Servidor en línea ✓ | Sincronizando cookies...',
    serverOnlineIncognito: 'Servidor en línea ✓ | 🕵️ Sesión Privada',
    incognitoActive: '🕵️ Modo Incógnito • Sin guardar historial',
    enableIncognitoHint: '🕵️ ¿Activar descargas en modo Incógnito?',
    enableIncognitoBtn: 'Activar',
    serverOffline: 'Servidor desconectado — inicia Ilham DM',
    enterUrlFirst: '⚠️ ¡Ingresa una URL primero!',
    connFailed: '❌ ¡Error de conexión!',
    dismissTitle: 'Descartar / Quitar',
    pauseTitle: 'Pausar',
    cancelTitle: 'Cancelar',
    resumeTitle: 'Reanudar / Reintentar',
    removeTitle: 'Quitar',
    st_awaiting_confirm: 'Esperando carpeta de destino',
    st_queued: 'En cola',
    st_fetching_info: 'Obteniendo info',
    st_downloading: 'Descargando',
    st_processing: 'Uniendo (FFmpeg)',
    st_converting: 'Convirtiendo',
    st_paused: 'Pausado',
    st_complete: 'Completado',
    st_cancelled: 'Cancelado',
    st_error: 'Error',
  },
};

function normPopupLang(lang) {
  const code = String(lang || 'en').trim().toLowerCase();
  return POPUP_I18N[code] ? code : 'en';
}

function tPopup(key, vars = {}) {
  const table = POPUP_I18N[popupLang] || POPUP_I18N.en;
  let tpl = table[key] ?? POPUP_I18N.en[key] ?? key;
  for (const [k, v] of Object.entries(vars)) {
    tpl = tpl.replaceAll(`{${k}}`, String(v));
  }
  return tpl;
}

function applyPopupLanguage(lang) {
  const next = normPopupLang(lang);
  popupLang = next;
  localStorage.setItem('idm_popup_lang', next);
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const k = el.getAttribute('data-i18n');
    if (k) el.textContent = tPopup(k);
  });
  if (urlInput) urlInput.placeholder = tPopup('urlPlaceholder');
  if (interceptLabel) interceptLabel.title = tPopup('interceptTitle');
  if (formatLabel) {
    if (currentCategory === 'image') formatLabel.textContent = tPopup('formatImage');
    else if (currentCategory === 'audio') formatLabel.textContent = tPopup('formatAudio');
    else if (currentCategory !== 'video') formatLabel.textContent = tPopup('formatFile');
    else formatLabel.textContent = tPopup('formatLabel');
  }
}

popupLang = normPopupLang(localStorage.getItem('idm_popup_lang') || 'en');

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
  if (!popupSoundEnabled) return;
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
    if (formatLabel) formatLabel.textContent = tPopup('formatLabel');
    const savedVidFmt = localStorage.getItem('idm_format') || 'mp4_h264';
    setSelectOptions(formatSelect, VIDEO_FORMATS, savedVidFmt);
  } else {
    if (qualityGroup) qualityGroup.style.display = 'none';
    if (category === 'image') {
      if (formatLabel) formatLabel.textContent = tPopup('formatImage');
      const imgOpts = ext === 'svg' ? [['Original (SVG)', 'Original (SVG)']] : IMAGE_FORMATS;
      setSelectOptions(formatSelect, imgOpts, imgOpts[0][0]);
    } else if (category === 'audio') {
      if (formatLabel) formatLabel.textContent = tPopup('formatAudio');
      setSelectOptions(formatSelect, AUDIO_FORMATS, 'Original');
    } else {
      if (formatLabel) formatLabel.textContent = tPopup('formatFile');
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
      if (data.language) applyPopupLanguage(data.language);
      if (typeof data.sound_enabled === 'boolean') popupSoundEnabled = data.sound_enabled;
      statusDot.className = 'status-dot online';
      statusText.textContent = currentTabContext.incognito
        ? tPopup('serverOnlineIncognito')
        : (data.cookies_synced
            ? tPopup('serverOnlineCookies', { count: data.cookies_count })
            : tPopup('serverOnlineSyncing'));
      downloadBtn.disabled = false;
      return true;
    }
  } catch {}
  statusDot.className = 'status-dot offline';
  statusText.textContent = tPopup('serverOffline');
  downloadBtn.disabled = true;
  return false;
}

async function syncCookiesNow() {
  if (currentTabContext.incognito) return;
  try {
    const res = await chrome.runtime.sendMessage({ type: 'SYNC_COOKIES' });
    if (res && res.ok) {
      checkServer();
    }
  } catch {}
}

function updateIncognitoBanners(isIncognito) {
  if (incognitoBar) {
    incognitoBar.style.display = isIncognito ? 'flex' : 'none';
  }
  if (isIncognito) {
    if (enableIncognitoBar) enableIncognitoBar.style.display = 'none';
    return;
  }
  if (enableIncognitoBar && chrome.extension?.isAllowedIncognitoAccess) {
    chrome.extension.isAllowedIncognitoAccess((allowed) => {
      enableIncognitoBar.style.display = allowed ? 'none' : 'flex';
    });
  }
}

if (enableIncognitoBtn) {
  enableIncognitoBtn.addEventListener('click', () => {
    playPopupSound('click');
    const extId = chrome.runtime?.id || '';
    const target = extId ? `chrome://extensions/?id=${extId}` : 'chrome://extensions/';
    chrome.tabs.create({ url: target });
  });
}

// ─── Fill current tab URL & scan detected media ───
async function fillCurrentTabUrl() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab) {
      currentTabContext = {
        tabId: tab.id,
        url: /^https?:\/\//i.test(tab.url || '') ? tab.url : '',
        title: tab.title || '',
        incognito: Boolean(tab.incognito),
      };
      updateIncognitoBanners(currentTabContext.incognito);
      if (currentTabContext.url) {
        urlInput.value = currentTabContext.url;
        syncMediaModeFromUrl();
        loadDetectedMedia(tab.id, currentTabContext.url, currentTabContext.title);
      }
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
      <button class="dl-btn dl-btn-resume" title="${escapeHtml(tPopup('downloadVideoBtn'))}">⬇️</button>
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
          incognito: Boolean(currentTabContext.incognito),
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
        statusText.textContent = tPopup('connFailed');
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
    statusText.textContent = tPopup('enterUrlFirst');
    return;
  }

  downloadBtn.disabled = true;
  downloadBtn.textContent = tPopup('syncingBtn');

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
      incognito: Boolean(currentTabContext.incognito),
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
    statusText.textContent = tPopup('connFailed');
  }

  downloadBtn.disabled = false;
  downloadBtn.textContent = tPopup('downloadBtn');
});

// ─── Load active downloads ───
function escapeHtml(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function extractBaseName(pathStr) {
  if (!pathStr) return '';
  const cleaned = String(pathStr).replace(/[\\/]+$/, '');
  const idx = Math.max(cleaned.lastIndexOf('/'), cleaned.lastIndexOf('\\'));
  return idx >= 0 ? cleaned.slice(idx + 1) : cleaned;
}

async function loadDownloads() {
  try {
    const res = await serverFetch('/status');
    const list = await res.json();

    downloadsList.innerHTML = '';
    if (downloadsBar) {
      downloadsBar.style.display = Array.isArray(list) && list.length > 0 ? 'flex' : 'none';
    }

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
      if (dl.status === 'awaiting_confirm') statusIcon = '🪟';
      else if (dl.status === 'downloading') statusIcon = '⬇️';
      else if (dl.status === 'paused') statusIcon = '⏸️';
      else if (dl.status === 'complete') statusIcon = '✅';
      else if (dl.status === 'error') statusIcon = '❌';
      else if (dl.status === 'cancelled') statusIcon = '🚫';
      else if (dl.status === 'processing' || dl.status === 'converting') statusIcon = '⚙️';

      let actionsHtml = '';
      if (dl.status === 'awaiting_confirm') {
        actionsHtml = `
          <button class="dl-btn dl-btn-remove" title="${escapeHtml(tPopup('dismissTitle'))}" data-action="remove" data-id="${dl.id}">✕</button>
        `;
      } else if (dl.status === 'queued' || dl.status === 'fetching_info' || dl.status === 'downloading') {
        actionsHtml = `
          <button class="dl-btn dl-btn-pause" title="${escapeHtml(tPopup('pauseTitle'))}" data-action="pause" data-id="${dl.id}">⏸️</button>
          <button class="dl-btn dl-btn-cancel" title="${escapeHtml(tPopup('cancelTitle'))}" data-action="cancel" data-id="${dl.id}">✕</button>
        `;
      } else if (dl.status === 'paused' || dl.status === 'error' || dl.status === 'cancelled') {
        actionsHtml = `
          <button class="dl-btn dl-btn-resume" title="${escapeHtml(tPopup('resumeTitle'))}" data-action="resume" data-id="${dl.id}">▶️</button>
          <button class="dl-btn dl-btn-remove" title="${escapeHtml(tPopup('removeTitle'))}" data-action="remove" data-id="${dl.id}">🗑️</button>
        `;
      } else if (dl.status === 'complete') {
        actionsHtml = `
          <button class="dl-btn dl-btn-remove" title="${escapeHtml(tPopup('removeTitle'))}" data-action="remove" data-id="${dl.id}">🗑️</button>
        `;
      }

      const statusTextLabel = tPopup(`st_${dl.status}`) !== `st_${dl.status}`
        ? tPopup(`st_${dl.status}`)
        : String(dl.status || '');
      const pct = dl.status !== 'awaiting_confirm' && dl.percent !== undefined ? `(${dl.percent}%)` : '';
      const errHtml = dl.status === 'error' && dl.error
        ? `<div class="dl-error">${escapeHtml(dl.error)}</div>`
        : '';
      const shimmerCls = dl.status === 'downloading' ? ' dl-shimmer' : '';
      const displayName = (dl.status === 'complete' && dl.output_path ? extractBaseName(dl.output_path) : '')
        || dl.title
        || 'Loading...';
      const incTag = dl.incognito ? '🕵️ ' : '';

      item.innerHTML = `
        <div class="dl-row">
          <div class="dl-title" title="${escapeHtml(displayName)}">${statusIcon} ${incTag}${escapeHtml(displayName)}</div>
          <div class="dl-actions">${actionsHtml}</div>
        </div>
        <div class="dl-info">${escapeHtml(statusTextLabel)} ${pct} ${escapeHtml(dl.speed || '')}</div>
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

if (clearDoneBtn) {
  clearDoneBtn.addEventListener('click', async () => {
    playPopupSound('click');
    try {
      await serverFetch('/clear-completed', { method: 'POST' });
    } catch {}
    loadDownloads();
  });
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
      await chrome.runtime.sendMessage({
        type: 'RESUME_DOWNLOAD',
        downloadId,
        incognito: Boolean(currentTabContext.incognito),
      });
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
applyPopupLanguage(popupLang);
fillCurrentTabUrl().then(() => {
  checkServer().then((online) => {
    if (online && !currentTabContext.incognito) syncCookiesNow();
  });
});
loadDownloads();
setInterval(checkServer, 10000);
setInterval(loadDownloads, 1500);
