/**
 * Ilham Download Manager - Universal Content Script
 * - On YouTube (/watch, /shorts/): shows floating "Download with Ilham Download Manager" button + Quality/Format panel.
 * - On ALL other websites (including embedded iframes & Shadow DOM players):
 *   detects <video> players and floats a "Download with Ilham Download Manager" button
 *   at the top-right corner of the video player!
 */

(function () {
  'use strict';

  let downloadButton = null;
  let qualityPanel = null;
  let activeMonitorInterval = null;
  let activeDownloadId = null;
  let cachedServerOnline = true;
  let autoInterceptEnabled = true;
  let contentLang = 'en';
  let soundEnabled = true;
  let ytBtnPosition = null;

  // Universal video overlay tracking: Map<HTMLVideoElement, HTMLElement>
  const videoButtons = new Map();
  const playerDragOffsets = new WeakMap();
  const justDraggedEls = new WeakSet();
  const hoveredButtons = new WeakSet();
  const hoverGraceUntil = new WeakMap();
  const dismissedVideos = new WeakSet();
  let lastHoveredVideo = null;
  let overlayContainer = null;
  let microAudioCtx = null;

  const CONTENT_I18N = {
    en: {
      btnText: 'Download with Ilham Download Manager',
      btnDragTip: 'Drag to move • Click to download',
      reloaded: '🔄 Extension reloaded — please refresh this page (F5).',
      offline: '⚠️ Server offline! Start Ilham Download Manager first.',
      connFailed: '❌ Cannot connect to Ilham Download Manager server!',
      opening: '🪟 Opening Ilham Download Manager (#{id})',
      redirected: '🪟 Redirected to Ilham Download Manager (#{id})',
      openingBtn: 'Opening Ilham DM...',
      failStart: 'Failed to start download',
      syncing: '🔑 Syncing browser cookies...',
      ready: 'Ready',
      lowDesc: 'Data Saver',
      formatPrefix: 'Video + Audio',
      pausedClick: '⏸️ Paused — click Resume to continue',
      resuming: '🔄 Resuming...',
      cancelled: '❌ Cancelled',
      awaiting: '🪟 Choose save location in IDM window...',
      queued: '⏳ Queued...',
      fetching: '🔍 Fetching video info...',
      merging: '⚙️ Merging (FFmpeg)...',
      converting: '🔄 Converting to H.264 (FFmpeg)...',
      pausedPct: '⏸️ Paused ({pct}%)',
      doneMsg: '✅ Done! "{title}"',
      doneToast: '✅ Download complete: {title}',
      cancelPct: '❌ Cancelled ({pct}%)',
      errResume: '❌ ({pct}%) {err} — Click Resume',
      pauseBtn: '⏸️ Pause',
      resumeBtn: '▶️ Resume',
      dismissBtn: '✕ Dismiss',
    },
    id: {
      btnText: 'Download dengan Ilham Download Manager',
      btnDragTip: 'Seret untuk menggeser • Klik untuk mengunduh',
      reloaded: '🔄 Extension baru dimuat ulang — refresh halaman ini (F5) dulu.',
      offline: '⚠️ Server mati! Jalankan Ilham Download Manager terlebih dahulu.',
      connFailed: '❌ Gagal terhubung ke server Ilham Download Manager!',
      opening: '🪟 Membuka Ilham Download Manager (#{id})',
      redirected: '🪟 Dialihkan ke Ilham Download Manager (#{id})',
      openingBtn: 'Membuka Ilham DM...',
      failStart: 'Gagal memulai unduhan',
      syncing: '🔑 Menyinkronkan cookies browser...',
      ready: 'Siap',
      lowDesc: 'Hemat Kuota',
      formatPrefix: 'Video + Audio',
      pausedClick: '⏸️ Dijeda — klik Resume untuk lanjut',
      resuming: '🔄 Melanjutkan...',
      cancelled: '❌ Dibatalkan',
      awaiting: '🪟 Pilih lokasi simpan di jendela IDM...',
      queued: '⏳ Dalam antrean...',
      fetching: '🔍 Mengambil info video...',
      merging: '⚙️ Menggabungkan (FFmpeg)...',
      converting: '🔄 Mengonversi ke H.264 (FFmpeg)...',
      pausedPct: '⏸️ Dijeda ({pct}%)',
      doneMsg: '✅ Selesai! "{title}"',
      doneToast: '✅ Unduhan selesai: {title}',
      cancelPct: '❌ Dibatalkan ({pct}%)',
      errResume: '❌ ({pct}%) {err} — Klik Resume',
      pauseBtn: '⏸️ Jeda',
      resumeBtn: '▶️ Lanjut',
      dismissBtn: '✕ Tutup',
    },
    ja: {
      btnText: 'Ilham DM でダウンロード',
      btnDragTip: 'ドラッグして移動 • クリックしてダウンロード',
      reloaded: '🔄 拡張機能が再読み込みされました — ページを再読み込み(F5)してください。',
      offline: '⚠️ サーバー未接続！Ilham Download Manager を先に起動してください。',
      connFailed: '❌ サーバーに接続できません！',
      opening: '🪟 Ilham DM を起動中 (#{id})',
      redirected: '🪟 Ilham DM に転送しました (#{id})',
      openingBtn: '起動中...',
      failStart: 'ダウンロードを開始できませんでした',
      syncing: '🔑 Cookieを同期中...',
      ready: '準備完了',
      lowDesc: 'データ節約',
      formatPrefix: '映像 + 音声',
      pausedClick: '⏸️ 一時停止 — 再開をクリックして続行',
      resuming: '🔄 再開中...',
      cancelled: '❌ キャンセル済み',
      awaiting: '🪟 保存先ウィンドウを選択してください...',
      queued: '⏳ 待機中...',
      fetching: '🔍 動画情報を取得中...',
      merging: '⚙️ 結合処理中 (FFmpeg)...',
      converting: '🔄 H.264 に変換中 (FFmpeg)...',
      pausedPct: '⏸️ 一時停止 ({pct}%)',
      doneMsg: '✅ 完了！ "{title}"',
      doneToast: '✅ ダウンロード完了: {title}',
      cancelPct: '❌ キャンセル ({pct}%)',
      errResume: '❌ ({pct}%) {err} — 再開をクリック',
      pauseBtn: '⏸️ 一時停止',
      resumeBtn: '▶️ 再開',
      dismissBtn: '✕ 閉じる',
    },
    es: {
      btnText: 'Descargar con Ilham Download Manager',
      btnDragTip: 'Arrastra para mover • Clic para descargar',
      reloaded: '🔄 Extensión recargada — recarga esta página (F5).',
      offline: '⚠️ ¡Servidor desconectado! Inicia Ilham Download Manager primero.',
      connFailed: '❌ ¡No se pudo conectar al servidor de Ilham Download Manager!',
      opening: '🪟 Abriendo Ilham Download Manager (#{id})',
      redirected: '🪟 Redirigido a Ilham Download Manager (#{id})',
      openingBtn: 'Abriendo Ilham DM...',
      failStart: 'Error al iniciar la descarga',
      syncing: '🔑 Sincronizando cookies del navegador...',
      ready: 'Listo',
      lowDesc: 'Ahorro de datos',
      formatPrefix: 'Video + Audio',
      pausedClick: '⏸️ Pausado — haz clic en Reanudar para continuar',
      resuming: '🔄 Reanudando...',
      cancelled: '❌ Cancelado',
      awaiting: '🪟 Elige ubicación de guardado en IDM...',
      queued: '⏳ En cola...',
      fetching: '🔍 Obteniendo info del video...',
      merging: '⚙️ Uniendo (FFmpeg)...',
      converting: '🔄 Convirtiendo a H.264 (FFmpeg)...',
      pausedPct: '⏸️ Pausado ({pct}%)',
      doneMsg: '✅ ¡Listo! "{title}"',
      doneToast: '✅ Descarga completa: {title}',
      cancelPct: '❌ Cancelado ({pct}%)',
      errResume: '❌ ({pct}%) {err} — Clic en Reanudar',
      pauseBtn: '⏸️ Pausar',
      resumeBtn: '▶️ Reanudar',
      dismissBtn: '✕ Quitar',
    },
  };

  function normContentLang(lang) {
    const code = String(lang || 'en').trim().toLowerCase();
    return CONTENT_I18N[code] ? code : 'en';
  }

  function tContent(key, vars = {}) {
    const table = CONTENT_I18N[contentLang] || CONTENT_I18N.en;
    let tpl = table[key] ?? CONTENT_I18N.en[key] ?? key;
    for (const [k, v] of Object.entries(vars)) {
      tpl = tpl.replaceAll(`{${k}}`, String(v));
    }
    return tpl;
  }

  function clampPosition(el, left, top) {
    const vw = window.innerWidth || document.documentElement?.clientWidth || 1280;
    const vh = window.innerHeight || document.documentElement?.clientHeight || 720;
    const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : { width: 0, height: 0 };
    const w = rect.width || el.offsetWidth || 240;
    const h = rect.height || el.offsetHeight || 40;
    return {
      left: Math.round(Math.max(8, Math.min(Math.max(8, vw - w - 8), left))),
      top: Math.round(Math.max(8, Math.min(Math.max(8, vh - h - 8), top))),
    };
  }

  function applyClampedPosition(el, left, top) {
    const pos = clampPosition(el, left, top);
    el.style.right = 'auto';
    el.style.bottom = 'auto';
    el.style.left = `${pos.left}px`;
    el.style.top = `${pos.top}px`;
    return pos;
  }

  function consumeJustDragged(el) {
    if (!justDraggedEls.has(el)) return false;
    justDraggedEls.delete(el);
    return true;
  }

  function makeDraggableButton(moveTargetEl, opts = {}) {
    if (!moveTargetEl) return;
    let dragging = false;
    let moved = false;
    let startMouseX = 0;
    let startMouseY = 0;
    let baseLeft = 0;
    let baseTop = 0;
    let curLeft = 0;
    let curTop = 0;

    const cleanup = () => {
      window.removeEventListener('mousemove', onMouseMove, true);
      window.removeEventListener('mouseup', onMouseUp, true);
      moveTargetEl.classList.remove('idm-dragging');
    };

    const onMouseMove = (ev) => {
      if (!dragging) return;
      const dx = ev.clientX - startMouseX;
      const dy = ev.clientY - startMouseY;
      if (!moved && Math.hypot(dx, dy) < 5) return;

      if (!moved) {
        moved = true;
        moveTargetEl.classList.add('idm-dragging');
      }
      ev.preventDefault();
      const pos = applyClampedPosition(moveTargetEl, baseLeft + dx, baseTop + dy);
      curLeft = pos.left;
      curTop = pos.top;
      if (typeof opts.onDragMove === 'function') {
        opts.onDragMove(curLeft, curTop);
      }
    };

    const onMouseUp = () => {
      if (!dragging) return;
      dragging = false;
      cleanup();
      if (moved) {
        justDraggedEls.add(moveTargetEl);
        setTimeout(() => justDraggedEls.delete(moveTargetEl), 140);
        if (typeof opts.onDragEnd === 'function') {
          opts.onDragEnd(curLeft, curTop);
        }
      }
    };

    moveTargetEl.addEventListener('mousedown', (ev) => {
      if (ev.button !== 0) return;
      if (ev.target && ev.target.closest?.('.idm-player-dismiss')) return;
      const rect = moveTargetEl.getBoundingClientRect ? moveTargetEl.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
      const vw = window.innerWidth || document.documentElement?.clientWidth || 1280;
      baseLeft = (rect.width > 0 || rect.left !== 0)
        ? rect.left
        : (parseFloat(moveTargetEl.style.left) || Math.max(8, vw - 260));
      baseTop = (rect.height > 0 || rect.top !== 0)
        ? rect.top
        : (parseFloat(moveTargetEl.style.top) || 78);
      curLeft = baseLeft;
      curTop = baseTop;
      startMouseX = ev.clientX;
      startMouseY = ev.clientY;
      moved = false;
      dragging = true;
      window.addEventListener('mousemove', onMouseMove, true);
      window.addEventListener('mouseup', onMouseUp, true);
    });
  }

  function playMicroSound(kind = 'click') {
    if (!soundEnabled) return;
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      if (!microAudioCtx) microAudioCtx = new Ctx();
      if (microAudioCtx.state === 'suspended') microAudioCtx.resume();
      const seq = kind === 'complete'
        ? [[523.25, 0], [659.25, 0.06], [783.99, 0.12], [1046.5, 0.18]]
        : (kind === 'success' || kind === 'start')
        ? [[523.25, 0], [659.25, 0.055], [987.77, 0.11]]
        : kind === 'error'
        ? [[329.63, 0], [246.94, 0.09]]
        : [[783.99, 0]];
      const now = microAudioCtx.currentTime;
      for (const [freq, delay] of seq) {
        const osc = microAudioCtx.createOscillator();
        const gain = microAudioCtx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, now + delay);
        gain.gain.setValueAtTime(0.001, now + delay);
        gain.gain.exponentialRampToValueAtTime(0.055, now + delay + 0.01);
        gain.gain.exponentialRampToValueAtTime(0.0006, now + delay + 0.14);
        osc.connect(gain);
        gain.connect(microAudioCtx.destination);
        osc.start(now + delay);
        osc.stop(now + delay + 0.15);
      }
    } catch {}
  }

  const FORMAT_LABELS = {
    mp4_h264: 'MP4 (H.264)',
    mp4_auto: 'MP4 (Auto)',
    mkv_h264: 'MKV (H.264)',
    mkv_auto: 'MKV (Auto)',
    webm: 'WEBM',
  };

  function isYouTubeHost() {
    return /(^|\.)youtube\.com$/i.test(window.location.hostname);
  }

  function isYouTubeMainVideoPage() {
    return (
      isYouTubeHost() &&
      window === window.top &&
      (window.location.pathname === '/watch' || window.location.pathname.startsWith('/shorts/'))
    );
  }

  function isYouTubePreviewPlayer(video) {
    if (!isYouTubeHost()) return false;
    // On youtube.com feed/home/search/channel pages, videos are inline hover previews
    // or miniplayers. Never overlay them so Mute/CC controls are never obstructed.
    // Only /embed/ iframes on external pages use the universal overlay button.
    if (!window.location.pathname.startsWith('/embed/')) return true;
    if (!video || typeof video.closest !== 'function') return false;
    return Boolean(
      video.closest(
        'ytd-video-preview, #inline-preview-player, #video-preview, ytd-thumbnail-overlay-inline-preview-renderer, .ytd-video-preview, ytd-miniplayer'
      )
    );
  }

  function extractBaseName(pathStr) {
    if (!pathStr) return '';
    const cleaned = String(pathStr).replace(/[\\/]+$/, '');
    const idx = Math.max(cleaned.lastIndexOf('/'), cleaned.lastIndexOf('\\'));
    return idx >= 0 ? cleaned.slice(idx + 1) : cleaned;
  }

  function resolveEmbeddedYouTubeUrl() {
    if (!isYouTubeHost()) return '';
    const m = window.location.pathname.match(/^\/embed\/([A-Za-z0-9_-]{11})/);
    if (m) return `https://www.youtube.com/watch?v=${m[1]}`;
    if (window.location.pathname === '/watch' || window.location.pathname.startsWith('/shorts/')) {
      return window.location.href;
    }
    return '';
  }

  async function checkServer() {
    try {
      const data = await chrome.runtime.sendMessage({ type: 'CHECK_SERVER' });
      const online = !!(data && data.status === 'ok');
      cachedServerOnline = online;
      if (online) {
        if (data.language) contentLang = normContentLang(data.language);
        if (typeof data.sound_enabled === 'boolean') soundEnabled = data.sound_enabled;
      }
      return { online, invalidated: false };
    } catch (err) {
      cachedServerOnline = false;
      const invalidated = /invalidated/i.test(String(err && err.message));
      return { online: false, invalidated };
    }
  }

  async function refreshInterceptState() {
    try {
      const res = await chrome.runtime.sendMessage({ type: 'GET_INTERCEPT_STATE' });
      if (res && typeof res.enabled === 'boolean') {
        autoInterceptEnabled = res.enabled;
        cachedServerOnline = !!res.online;
      }
    } catch {}
  }

  function showNotification(message, type = 'info') {
    const parent = document.fullscreenElement || document.body || document.documentElement;
    if (!parent) return;
    const toast = document.createElement('div');
    toast.className = `idm-toast idm-toast-${type}`;
    toast.textContent = message;
    parent.appendChild(toast);

    requestAnimationFrame(() => {
      toast.classList.add('idm-toast-visible');
    });

    setTimeout(() => {
      toast.classList.remove('idm-toast-visible');
      setTimeout(() => toast.remove(), 300);
    }, 4000);
  }

  // ═══════════════════════════════════════════════════════════
  //  MODE 1: YouTube Main Page Floating Button + Panel
  // ═══════════════════════════════════════════════════════════

  function positionQualityPanel() {
    if (!downloadButton || !qualityPanel) return;
    const vw = window.innerWidth || document.documentElement?.clientWidth || 1280;
    const vh = window.innerHeight || document.documentElement?.clientHeight || 720;
    const bRect = downloadButton.getBoundingClientRect ? downloadButton.getBoundingClientRect() : { left: 0, right: 0, top: 78, bottom: 118, width: 0, height: 0 };
    const bLeft = (bRect.width > 0 || bRect.left !== 0)
      ? bRect.left
      : (parseFloat(downloadButton.style.left) || Math.max(8, vw - 280));
    const bTop = (bRect.height > 0 || bRect.top !== 0)
      ? bRect.top
      : (parseFloat(downloadButton.style.top) || 78);
    const bWidth = bRect.width || downloadButton.offsetWidth || 260;
    const bHeight = bRect.height || downloadButton.offsetHeight || 42;
    const bRight = bLeft + bWidth;
    const bBottom = bTop + bHeight;

    const pW = qualityPanel.offsetWidth || 310;
    const pH = qualityPanel.offsetHeight || 430;
    const rawLeft = bLeft < vw / 2 ? bLeft : (bRight - pW);
    const panelLeft = Math.round(Math.max(8, Math.min(Math.max(8, vw - pW - 8), rawLeft)));
    let panelTop = Math.round(bBottom + 8);
    if (panelTop + pH > vh - 8 && bTop - pH - 8 >= 8) {
      panelTop = Math.round(bTop - pH - 8);
    } else {
      panelTop = Math.round(Math.max(8, Math.min(Math.max(8, vh - pH - 8), panelTop)));
    }
    qualityPanel.style.right = 'auto';
    qualityPanel.style.left = `${panelLeft}px`;
    qualityPanel.style.top = `${panelTop}px`;
  }

  function createYouTubeDownloadButton() {
    if (downloadButton || !document.body) return;

    const savedFormat = localStorage.getItem('idm_format') || 'mp4_h264';

    downloadButton = document.createElement('div');
    downloadButton.id = 'idm-download-btn';
    downloadButton.innerHTML = `
      <div class="idm-btn-main" title="${tContent('btnDragTip')}">
        <span class="idm-drag-grip" aria-hidden="true">⋮⋮</span>
        <svg width="17" height="17" viewBox="0 0 24 24" fill="white">
          <path d="M19 9h-4V3H9v6H5l7 7 7-7zM5 18v2h14v-2H5z"/>
        </svg>
        <span class="idm-btn-text">${tContent('btnText')}</span>
      </div>
    `;

    qualityPanel = document.createElement('div');
    qualityPanel.id = 'idm-quality-panel';
    qualityPanel.innerHTML = `
      <div class="idm-panel-header">
        <span>⬇️ Ilham Download Manager <small style="opacity:0.88;color:#FDE68A;font-weight:700;margin-left:4px;">Version 1.0.5</small></span>
        <button class="idm-close-btn">&times;</button>
      </div>
      <div class="idm-format-bar">
        <label for="idm-format-select">Format:</label>
        <select id="idm-format-select">
          <option value="mp4_h264">MP4 (H.264 • Anti-AV1)</option>
          <option value="mp4_auto">MP4 (Auto Codec)</option>
          <option value="mkv_h264">MKV (H.264)</option>
          <option value="mkv_auto">MKV (Auto Codec)</option>
          <option value="webm">WEBM (VP9/Opus)</option>
        </select>
      </div>
      <div class="idm-panel-body">
        <div class="idm-quality-option" data-quality="2160">
          <span class="idm-q-icon">💎</span>
          <div>
            <div class="idm-q-title">4K Ultra HD (2160p)</div>
            <div class="idm-q-desc" data-video-desc>Video + Audio</div>
          </div>
        </div>
        <div class="idm-quality-option" data-quality="1440">
          <span class="idm-q-icon">🖥️</span>
          <div>
            <div class="idm-q-title">2K QHD (1440p)</div>
            <div class="idm-q-desc" data-video-desc>Video + Audio</div>
          </div>
        </div>
        <div class="idm-quality-option" data-quality="best">
          <span class="idm-q-icon">🎬</span>
          <div>
            <div class="idm-q-title">Full HD (1080p)</div>
            <div class="idm-q-desc" data-video-desc>Video + Audio</div>
          </div>
        </div>
        <div class="idm-quality-option" data-quality="720">
          <span class="idm-q-icon">📺</span>
          <div>
            <div class="idm-q-title">HD (720p)</div>
            <div class="idm-q-desc" data-video-desc>Video + Audio</div>
          </div>
        </div>
        <div class="idm-quality-option" data-quality="480">
          <span class="idm-q-icon">📱</span>
          <div>
            <div class="idm-q-title">SD (480p)</div>
            <div class="idm-q-desc" data-video-desc>Video + Audio</div>
          </div>
        </div>
        <div class="idm-quality-option" data-quality="360">
          <span class="idm-q-icon">📉</span>
          <div>
            <div class="idm-q-title">Low (360p)</div>
            <div class="idm-q-desc" data-low-desc>${tContent('lowDesc')}</div>
          </div>
        </div>
        <div class="idm-quality-option" data-quality="audio_mp3">
          <span class="idm-q-icon">🎵</span>
          <div>
            <div class="idm-q-title">Audio Only (MP3)</div>
            <div class="idm-q-desc">320kbps MP3</div>
          </div>
        </div>
        <div class="idm-quality-option" data-quality="audio_m4a">
          <span class="idm-q-icon">🎶</span>
          <div>
            <div class="idm-q-title">Audio Only (M4A)</div>
            <div class="idm-q-desc">AAC Audio</div>
          </div>
        </div>
        <div class="idm-quality-option" data-quality="audio_wav">
          <span class="idm-q-icon">🔊</span>
          <div>
            <div class="idm-q-title">Audio Only (WAV)</div>
            <div class="idm-q-desc">Uncompressed WAV</div>
          </div>
        </div>
      </div>
      <div class="idm-panel-status">
        <div id="idm-status"><span class="idm-status-dot"></span> ${tContent('ready')}</div>
        <div id="idm-status-actions"></div>
      </div>
    `;

    document.body.appendChild(downloadButton);
    document.body.appendChild(qualityPanel);

    if (ytBtnPosition) {
      applyClampedPosition(downloadButton, ytBtnPosition.left, ytBtnPosition.top);
      positionQualityPanel();
    } else {
      // On Shorts, keep the default button on top-left away from right-side Shorts audio/action icons.
      if (window.location.pathname.startsWith('/shorts/')) {
        applyClampedPosition(downloadButton, 20, 76);
        positionQualityPanel();
      }
      if (chrome.storage?.local) {
        chrome.storage.local.get({ idmYtBtnPos: null }, (res) => {
          if (res && res.idmYtBtnPos && downloadButton && downloadButton.isConnected) {
            ytBtnPosition = res.idmYtBtnPos;
            applyClampedPosition(downloadButton, ytBtnPosition.left, ytBtnPosition.top);
            positionQualityPanel();
          }
        });
      }
    }

    makeDraggableButton(downloadButton, {
      onDragMove: () => positionQualityPanel(),
      onDragEnd: (left, top) => {
        ytBtnPosition = { left, top };
        positionQualityPanel();
        try {
          chrome.storage?.local?.set({ idmYtBtnPos: ytBtnPosition });
        } catch {}
      },
    });

    const formatSelect = qualityPanel.querySelector('#idm-format-select');
    formatSelect.value = FORMAT_LABELS[savedFormat] ? savedFormat : 'mp4_h264';

    const syncFormatLabels = () => {
      const label = FORMAT_LABELS[formatSelect.value] || 'MP4';
      qualityPanel.querySelectorAll('[data-video-desc]').forEach((el) => {
        el.textContent = `${tContent('formatPrefix')}, ${label}`;
      });
    };
    syncFormatLabels();

    formatSelect.addEventListener('change', () => {
      localStorage.setItem('idm_format', formatSelect.value);
      syncFormatLabels();
    });

    downloadButton.querySelector('.idm-btn-main').addEventListener('click', async (e) => {
      if (consumeJustDragged(downloadButton)) {
        e.preventDefault();
        e.stopPropagation();
        return;
      }
      playMicroSound('click');
      const status = await checkServer();
      if (status.invalidated) {
        showNotification(tContent('reloaded'), 'error');
        return;
      }
      if (!status.online) {
        showNotification(tContent('offline'), 'error');
        return;
      }
      const btnTextEl = downloadButton.querySelector('.idm-btn-text');
      if (btnTextEl) btnTextEl.textContent = tContent('btnText');
      positionQualityPanel();
      qualityPanel.classList.toggle('idm-panel-visible');
    });

    qualityPanel.querySelector('.idm-close-btn').addEventListener('click', () => {
      qualityPanel.classList.remove('idm-panel-visible');
    });

    qualityPanel.querySelectorAll('.idm-quality-option').forEach((opt) => {
      opt.addEventListener('click', async () => {
        const quality = opt.dataset.quality;
        const format = formatSelect.value;
        const url = window.location.href;

        opt.style.background = 'rgba(76, 175, 80, 0.3)';
        updateStatus(tContent('syncing'));

        try {
          const data = await chrome.runtime.sendMessage({
            type: 'DOWNLOAD',
            url,
            pageUrl: url,
            pageTitle: document.title,
            mediaCategory: 'video',
            quality,
            format,
          });

          if (data && data.success) {
            playMicroSound('success');
            updateStatus(`✅ ${data.message}`);
            showNotification(tContent('opening', { id: data.download_id }), 'success');
            if (data.download_id) monitorDownload(data.download_id);
          } else {
            playMicroSound('error');
            const errMsg = (data && data.error) || 'Failed';
            updateStatus(`❌ ${errMsg}`);
            showNotification(`❌ Error: ${errMsg}`, 'error');
          }
        } catch {
          updateStatus('❌ Connection failed!');
          showNotification(tContent('connFailed'), 'error');
        }

        setTimeout(() => {
          opt.style.background = '';
        }, 1000);
      });
    });
  }

  function removeYouTubeDownloadButton() {
    if (downloadButton) {
      downloadButton.remove();
      downloadButton = null;
    }
    if (qualityPanel) {
      qualityPanel.remove();
      qualityPanel = null;
    }
  }

  function renderStatusActions(downloadId, status) {
    const actionsEl = document.getElementById('idm-status-actions');
    if (!actionsEl) return;

    if (status === 'awaiting_confirm') {
      actionsEl.innerHTML = `
        <button class="idm-ctl-btn idm-ctl-cancel" data-ctl="dismiss">${tContent('dismissBtn')}</button>
      `;
    } else if (status === 'queued' || status === 'fetching_info' || status === 'downloading') {
      actionsEl.innerHTML = `
        <button class="idm-ctl-btn idm-ctl-pause" data-ctl="pause">${tContent('pauseBtn')}</button>
        <button class="idm-ctl-btn idm-ctl-cancel" data-ctl="cancel">✕</button>
      `;
    } else if (status === 'paused' || status === 'error' || status === 'cancelled') {
      actionsEl.innerHTML = `
        <button class="idm-ctl-btn idm-ctl-resume" data-ctl="resume">${tContent('resumeBtn')}</button>
        <button class="idm-ctl-btn idm-ctl-cancel" data-ctl="cancel">✕</button>
      `;
    } else {
      actionsEl.innerHTML = '';
      return;
    }

    actionsEl.querySelectorAll('.idm-ctl-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const ctl = btn.dataset.ctl;
        if (ctl === 'dismiss') {
          await chrome.runtime.sendMessage({ type: 'REMOVE_DOWNLOAD', downloadId });
          if (activeMonitorInterval) {
            clearInterval(activeMonitorInterval);
            activeMonitorInterval = null;
          }
          updateStatus(tContent('ready'), false);
          renderStatusActions(downloadId, 'removed');
        } else if (ctl === 'pause') {
          await chrome.runtime.sendMessage({ type: 'PAUSE_DOWNLOAD', downloadId });
          updateStatus(tContent('pausedClick'));
          renderStatusActions(downloadId, 'paused');
        } else if (ctl === 'resume') {
          updateStatus(tContent('resuming'));
          await chrome.runtime.sendMessage({ type: 'RESUME_DOWNLOAD', downloadId });
          monitorDownload(downloadId);
        } else if (ctl === 'cancel') {
          await chrome.runtime.sendMessage({ type: 'CANCEL_DOWNLOAD', downloadId });
          if (activeMonitorInterval) {
            clearInterval(activeMonitorInterval);
            activeMonitorInterval = null;
          }
          updateStatus(tContent('cancelled'));
          renderStatusActions(downloadId, 'cancelled');
        }
      });
    });
  }

  async function monitorDownload(downloadId) {
    if (activeMonitorInterval) clearInterval(activeMonitorInterval);
    activeDownloadId = downloadId;
    let lastStatus = '';
    renderStatusActions(downloadId, 'queued');

    const poll = async () => {
      try {
        const data = await chrome.runtime.sendMessage({
          type: 'GET_DOWNLOAD_STATUS',
          downloadId,
        });
        if (!data || data.httpStatus === 404 || (data.error && !data.status)) {
          clearInterval(activeMonitorInterval);
          activeMonitorInterval = null;
          updateStatus(tContent('ready'), false);
          renderStatusActions(downloadId, 'removed');
          return;
        }
        renderStatusActions(downloadId, data.status);

        if (data.status === 'awaiting_confirm') {
          updateStatus(tContent('awaiting'), true);
        } else if (data.status === 'queued') {
          updateStatus(tContent('queued'), true);
        } else if (data.status === 'fetching_info') {
          updateStatus(tContent('fetching'), true);
        } else if (data.status === 'downloading') {
          updateStatus(`⬇️ ${data.percent}% | ${data.speed || ''}`, true);
        } else if (data.status === 'processing') {
          updateStatus(tContent('merging'), true);
        } else if (data.status === 'converting') {
          updateStatus(tContent('converting'), true);
        } else if (data.status === 'paused') {
          updateStatus(tContent('pausedPct', { pct: data.percent || 0 }), false);
          clearInterval(activeMonitorInterval);
          activeMonitorInterval = null;
        } else if (data.status === 'complete') {
          if (lastStatus !== 'complete') {
            playMicroSound('complete');
          }
          const finalName = extractBaseName(data.output_path) || data.title;
          updateStatus(tContent('doneMsg', { title: finalName }), false);
          showNotification(tContent('doneToast', { title: finalName }), 'success');
          clearInterval(activeMonitorInterval);
          activeMonitorInterval = null;
        } else if (data.status === 'cancelled') {
          updateStatus(tContent('cancelPct', { pct: data.percent || 0 }), false);
          clearInterval(activeMonitorInterval);
          activeMonitorInterval = null;
        } else if (data.status === 'error') {
          if (lastStatus !== 'error') {
            playMicroSound('error');
          }
          updateStatus(tContent('errResume', { pct: data.percent || 0, err: data.error }), false);
          clearInterval(activeMonitorInterval);
          activeMonitorInterval = null;
        }
        lastStatus = data.status;
      } catch {
        clearInterval(activeMonitorInterval);
        activeMonitorInterval = null;
      }
    };

    activeMonitorInterval = setInterval(poll, 1200);
    setTimeout(() => {
      if (activeMonitorInterval && activeDownloadId === downloadId) {
        clearInterval(activeMonitorInterval);
        activeMonitorInterval = null;
      }
    }, 30 * 60 * 1000);
  }

  function updateStatus(text, active = false) {
    const statusEl = document.getElementById('idm-status');
    if (statusEl) {
      statusEl.innerHTML = `<span class="idm-status-dot${active ? ' idm-dot-active' : ''}"></span> ${String(text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')}`;
    }
  }

  // ═══════════════════════════════════════════════════════════
  //  MODE 2: Universal Website <video> Player Detector (IDM Bar)
  // ═══════════════════════════════════════════════════════════

  function collectAllVideosDeep(root = document, out = []) {
    if (!root || typeof root.querySelectorAll !== 'function') return out;
    root.querySelectorAll('video').forEach((v) => out.push(v));
    root.querySelectorAll('*').forEach((el) => {
      if (el.shadowRoot) {
        collectAllVideosDeep(el.shadowRoot, out);
      }
    });
    return out;
  }

  function getVideoDirectSrc(video) {
    if (!video) return '';
    if (video.currentSrc && /^https?:\/\//i.test(video.currentSrc)) return video.currentSrc;
    if (video.src && /^https?:\/\//i.test(video.src)) return video.src;
    const sources = video.querySelectorAll('source[src]');
    for (const s of sources) {
      if (s.src && /^https?:\/\//i.test(s.src)) return s.src;
    }
    return video.currentSrc || video.src || '';
  }

  function isRenderablePlayer(video) {
    if (!video || !video.isConnected) return false;
    if (dismissedVideos.has(video)) return false;
    if (isYouTubePreviewPlayer(video)) return false;
    const style = window.getComputedStyle(video);
    if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity || '1') <= 0.05) {
      return false;
    }
    const rect = video.getBoundingClientRect();
    if (rect.width < 160 || rect.height < 90) return false;
    if (rect.bottom < 10 || rect.right < 10 || rect.top > window.innerHeight - 10 || rect.left > window.innerWidth - 10) {
      return false;
    }
    return true;
  }

  function ensureOverlayContainer() {
    const targetParent = document.fullscreenElement || document.body || document.documentElement;
    if (!targetParent) return null;
    if (!overlayContainer) {
      overlayContainer = document.createElement('div');
      overlayContainer.id = 'idm-universal-overlay-root';
    }
    if (overlayContainer.parentElement !== targetParent) {
      targetParent.appendChild(overlayContainer);
    }
    return overlayContainer;
  }

  function getVideoDefaultAnchor(video, btn) {
    const rect = video.getBoundingClientRect();
    const btnW = btn.offsetWidth || 268;
    const btnH = btn.offsetHeight || 36;
    const vh = window.innerHeight || document.documentElement?.clientHeight || 720;
    const vw = window.innerWidth || document.documentElement?.clientWidth || 1280;
    // Anchor at top-left (outside just above video when space allows) so we NEVER block
    // top-right Mute/CC/Close buttons or bottom playback controls.
    const preferredTop = rect.top >= btnH + 14 ? rect.top - btnH - 6 : rect.top + 10;
    const preferredLeft = rect.left + 10;
    return {
      top: Math.max(8, Math.min(vh - btnH - 8, preferredTop)),
      left: Math.max(8, Math.min(vw - btnW - 8, preferredLeft)),
    };
  }

  function createPlayerButton(video) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'idm-player-btn';
    btn.title = tContent('btnDragTip');
    btn.innerHTML = `
      <span class="idm-drag-grip" aria-hidden="true">⋮⋮</span>
      <svg class="idm-player-icon" width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
        <path d="M19 9h-4V3H9v6H5l7 7 7-7zM5 18v2h14v-2H5z"/>
      </svg>
      <span class="idm-player-label">${tContent('btnText')}</span>
      <span class="idm-player-dismiss" title="${tContent('dismissBtn')}" aria-label="${tContent('dismissBtn')}">&times;</span>
    `;

    btn.addEventListener('mouseenter', () => {
      hoveredButtons.add(btn);
      hoverGraceUntil.set(video, Date.now() + 2000);
    });
    btn.addEventListener('mouseleave', () => {
      hoveredButtons.delete(btn);
      hoverGraceUntil.set(video, Date.now() + 1800);
    });

    const dismissEl = btn.querySelector('.idm-player-dismiss');
    if (dismissEl) {
      dismissEl.addEventListener('click', (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        dismissedVideos.add(video);
        hoveredButtons.delete(btn);
        btn.remove();
        videoButtons.delete(video);
      });
    }

    makeDraggableButton(btn, {
      onDragMove: () => {
        hoverGraceUntil.set(video, Date.now() + 2500);
      },
      onDragEnd: (left, top) => {
        hoverGraceUntil.set(video, Date.now() + 2500);
        const base = getVideoDefaultAnchor(video, btn);
        playerDragOffsets.set(video, {
          dx: left - base.left,
          dy: top - base.top,
        });
      },
    });

    btn.addEventListener('click', async (e) => {
      if (e.target && e.target.closest?.('.idm-player-dismiss')) return;
      e.preventDefault();
      e.stopPropagation();
      if (consumeJustDragged(btn)) return;
      playMicroSound('click');

      const status = await checkServer();
      if (status.invalidated) {
        showNotification(tContent('reloaded'), 'error');
        return;
      }
      if (!status.online) {
        showNotification(tContent('offline'), 'error');
        return;
      }

      const labelEl = btn.querySelector('.idm-player-label');
      const prevLabel = labelEl ? labelEl.textContent : tContent('btnText');
      btn.classList.add('idm-player-btn-busy');
      if (labelEl) labelEl.textContent = tContent('openingBtn');

      try {
        const ytEmbed = resolveEmbeddedYouTubeUrl();
        const mediaUrl = ytEmbed ? '' : getVideoDirectSrc(video);
        const targetUrl = ytEmbed || window.location.href;

        const data = await chrome.runtime.sendMessage({
          type: 'DOWNLOAD',
          url: targetUrl,
          mediaUrl,
          frameUrl: window.location.href,
          pageTitle: document.title,
          mediaCategory: 'video',
          quality: localStorage.getItem('idm_popup_quality') || 'best',
          format: localStorage.getItem('idm_format') || 'mp4_h264',
        });

        if (data && data.success) {
          playMicroSound('success');
          showNotification(tContent('opening', { id: data.download_id }), 'success');
        } else {
          playMicroSound('error');
          showNotification(`❌ Error: ${(data && data.error) || tContent('failStart')}`, 'error');
        }
      } catch {
        showNotification(tContent('connFailed'), 'error');
      }

      setTimeout(() => {
        if (btn.isConnected) {
          btn.classList.remove('idm-player-btn-busy');
          const curLabel = btn.querySelector('.idm-player-label');
          if (curLabel) curLabel.textContent = prevLabel || tContent('btnText');
        }
      }, 1200);
    });

    video.addEventListener('mouseenter', () => {
      lastHoveredVideo = video;
      hoverGraceUntil.set(video, Date.now() + 1800);
      refreshUniversalButtons();
    });

    return btn;
  }

  function refreshUniversalButtons() {
    // On main YouTube watch/shorts pages, use the dedicated YouTube Quality+Format panel
    if (isYouTubeMainVideoPage()) {
      for (const btn of videoButtons.values()) btn.remove();
      videoButtons.clear();
      return;
    }

    const videos = collectAllVideosDeep().filter(isRenderablePlayer);

    // Prioritize hovered / playing / largest players (cap at 3 simultaneous overlays)
    videos.sort((a, b) => {
      if (a === lastHoveredVideo) return -1;
      if (b === lastHoveredVideo) return 1;
      const aPlaying = !a.paused && !a.ended ? 1 : 0;
      const bPlaying = !b.paused && !b.ended ? 1 : 0;
      if (aPlaying !== bPlaying) return bPlaying - aPlaying;
      const ra = a.getBoundingClientRect();
      const rb = b.getBoundingClientRect();
      return (rb.width * rb.height) - (ra.width * ra.height);
    });

    const visibleSet = new Set(videos.slice(0, 3));
    const now = Date.now();

    for (const [video, btn] of videoButtons.entries()) {
      if (!visibleSet.has(video)) {
        // Keep button alive while hovered, dragging, or inside hover grace window
        const isProtected =
          !dismissedVideos.has(video) &&
          (btn.classList.contains('idm-dragging') ||
            hoveredButtons.has(btn) ||
            (video.isConnected && (hoverGraceUntil.get(video) || 0) > now));
        if (isProtected) continue;
        btn.remove();
        videoButtons.delete(video);
      }
    }

    if (!visibleSet.size) return;
    const container = ensureOverlayContainer();
    if (!container) return;

    for (const video of visibleSet) {
      let btn = videoButtons.get(video);
      if (!btn) {
        btn = createPlayerButton(video);
        videoButtons.set(video, btn);
      }
      if (btn.parentElement !== container) {
        container.appendChild(btn);
      }

      if (btn.classList.contains('idm-dragging') || hoveredButtons.has(btn)) continue;

      const labelEl = btn.querySelector('.idm-player-label');
      if (labelEl && !btn.classList.contains('idm-player-btn-busy')) {
        labelEl.textContent = tContent('btnText');
      }

      const base = getVideoDefaultAnchor(video, btn);
      const off = playerDragOffsets.get(video) || { dx: 0, dy: 0 };
      const pos = clampPosition(btn, base.left + off.dx, base.top + off.dy);

      btn.style.top = `${pos.top}px`;
      btn.style.left = `${pos.left}px`;
    }
  }

  // Respond to popup DOM scans & intercept toggle broadcasts
  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (message.type === 'INTERCEPT_STATE_CHANGED') {
      autoInterceptEnabled = Boolean(message.enabled);
      return false;
    }
    if (message.type === 'SCAN_DOM_VIDEOS' || message.type === 'SCAN_DOM_MEDIA') {
      // Auto-detect only collects VIDEO elements (YouTube embeds & all page <video> players)
      const ytEmbed = resolveEmbeddedYouTubeUrl();
      const list = [];
      const seen = new Set();
      const pushUnique = (item) => {
        if (!item.url || seen.has(item.url)) return;
        seen.add(item.url);
        list.push(item);
      };

      if (ytEmbed) {
        pushUnique({ url: ytEmbed, kind: 'youtube', category: 'video', ext: 'mp4', title: document.title });
      } else {
        for (const v of collectAllVideosDeep()) {
          const src = getVideoDirectSrc(v);
          if (src && /^https?:\/\//i.test(src)) {
            pushUnique({ url: src, kind: 'video', category: 'video', ext: 'mp4', title: document.title });
          }
        }
      }

      sendResponse({ videos: list, media: list, frameUrl: window.location.href });
      return false;
    }
  });

  // ─── Global Download Button / Link Interceptor ───

  const HARD_ARCHIVE_EXT_RE = /\.(zip|rar|7z|tar|gz|bz2|xz|iso|exe|msi|apk|dmg|deb|rpm|appimage|torrent)(\?|$)/i;
  const DIRECT_MEDIA_DOC_RE = /\.(mp4|mkv|webm|mov|avi|flv|m4v|mp3|m4a|wav|flac|ogg|aac|opus|pdf|docx?|xlsx?|pptx?|epub|png|jpe?g|webp|gif|bmp|svg)(\?|$)/i;

  function classifyAnchorTarget(href, fallbackName = '') {
    let ext = '';
    try {
      const u = new URL(href, window.location.href);
      const base = (u.pathname.replace(/\/+$/, '').split('/').pop() || '');
      const dot = base.lastIndexOf('.');
      if (dot > 0 && base.length - dot <= 8) ext = base.slice(dot + 1).toLowerCase();
      if (!ext) {
        for (const k of ['format', 'fm', 'ext']) {
          const v = (u.searchParams.get(k) || '').toLowerCase();
          if (v && /^[a-z0-9]{2,5}$/.test(v)) { ext = v; break; }
        }
      }
    } catch {}
    if (!ext && fallbackName && fallbackName.includes('.')) {
      ext = fallbackName.split('.').pop().toLowerCase();
    }
    if (ext === 'jpeg') ext = 'jpg';

    if (['mp4', 'mkv', 'webm', 'mov', 'avi', 'flv', 'm4v'].includes(ext)) return { category: 'video', ext };
    if (['png', 'jpg', 'webp', 'gif', 'bmp', 'ico', 'svg', 'avif'].includes(ext)) return { category: 'image', ext };
    if (['mp3', 'm4a', 'wav', 'flac', 'ogg', 'aac', 'opus'].includes(ext)) return { category: 'audio', ext };
    if (['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'csv', 'epub'].includes(ext)) return { category: 'document', ext };
    if (['zip', 'rar', '7z', 'tar', 'gz', 'bz2', 'xz', 'iso', 'exe', 'msi', 'apk', 'dmg', 'deb', 'rpm'].includes(ext)) return { category: 'archive', ext };
    return { category: 'file', ext };
  }

  function hasDownloadCue(anchor, targetEl) {
    if (anchor.hasAttribute('download') || anchor.dataset.download !== undefined) return true;
    const attrs = [
      anchor.className,
      anchor.id,
      anchor.getAttribute('aria-label'),
      anchor.getAttribute('title'),
      targetEl?.className,
      targetEl?.getAttribute?.('aria-label'),
      targetEl?.getAttribute?.('title'),
    ].filter(Boolean).join(' ');
    if (/\b(download|unduh)\b/i.test(attrs)) return true;
    const txt = (anchor.textContent || '').trim();
    if (txt.length > 0 && txt.length <= 45 && /\b(download|unduh|save\s+file|simpan)\b/i.test(txt)) {
      return true;
    }
    return false;
  }

  function handleGlobalDownloadClick(e) {
    if (e.defaultPrevented || e.button !== 0) return;
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    if (!cachedServerOnline || !autoInterceptEnabled) return;
    if (e.target && e.target.closest?.('#idm-download-btn, #idm-quality-panel, .idm-player-btn, .idm-toast')) return;

    const anchor = e.target?.closest?.('a[href]');
    if (!anchor) return;
    const href = anchor.href || '';
    if (!/^https?:\/\//i.test(href)) return;
    const low = href.toLowerCase();
    if (low.includes('127.0.0.1:5000') || low.includes('localhost:5000') || low.includes('chromewebstore.google.com') || /\.crx(\?|$)/i.test(href)) {
      return;
    }

    const explicitAttr = anchor.hasAttribute('download');
    const isHardBinary = HARD_ARCHIVE_EXT_RE.test(href);
    const isCueMediaDoc = DIRECT_MEDIA_DOC_RE.test(href) && hasDownloadCue(anchor, e.target);
    if (!explicitAttr && !isHardBinary && !isCueMediaDoc) return;

    e.preventDefault();
    e.stopPropagation();
    playMicroSound('click');

    const dlAttrVal = (anchor.getAttribute('download') || '').trim();
    const { category, ext } = classifyAnchorTarget(href, dlAttrVal);
    const linkTitle = dlAttrVal && !/^(download|unduh)$/i.test(dlAttrVal)
      ? dlAttrVal.replace(/\.[^.]{1,8}$/, '')
      : '';

    chrome.runtime.sendMessage({
      type: 'DOWNLOAD',
      fromClickIntercept: true,
      url: href,
      pageUrl: window.location.href,
      frameUrl: window.location.href,
      pageTitle: linkTitle,
      mediaCategory: category,
      detectedExt: ext,
      quality: 'best',
      format: category === 'video' ? (localStorage.getItem('idm_format') || 'mp4_h264') : 'Original',
    }).then((data) => {
      if (data && data.success) {
        playMicroSound('start');
        showNotification(tContent('redirected', { id: data.download_id }), 'success');
      } else {
        cachedServerOnline = false;
        window.open(href, anchor.target || '_self');
      }
    }).catch(() => {
      cachedServerOnline = false;
      window.open(href, anchor.target || '_self');
    });
  }

  // ─── Navigation & DOM Observers ───

  function handlePageUpdate() {
    if (isYouTubeMainVideoPage()) {
      setTimeout(createYouTubeDownloadButton, 800);
    } else {
      removeYouTubeDownloadButton();
    }
    refreshUniversalButtons();
  }

  function init() {
    refreshInterceptState();
    handlePageUpdate();
    document.addEventListener('click', handleGlobalDownloadClick, true);
    window.addEventListener('focus', refreshInterceptState);

    let scheduled = false;
    const scheduleRefresh = () => {
      if (scheduled) return;
      scheduled = true;
      requestAnimationFrame(() => {
        scheduled = false;
        refreshUniversalButtons();
      });
    };

    const observer = new MutationObserver(() => {
      if (isYouTubeMainVideoPage() && !downloadButton) {
        setTimeout(createYouTubeDownloadButton, 800);
      } else if (!isYouTubeMainVideoPage() && downloadButton) {
        removeYouTubeDownloadButton();
      }
      scheduleRefresh();
    });

    if (document.body) {
      observer.observe(document.body, { childList: true, subtree: true });
    }

    window.addEventListener('scroll', scheduleRefresh, { passive: true, capture: true });
    window.addEventListener('resize', () => {
      scheduleRefresh();
      if (downloadButton && ytBtnPosition) {
        const pos = applyClampedPosition(downloadButton, ytBtnPosition.left, ytBtnPosition.top);
        ytBtnPosition = pos;
        positionQualityPanel();
      }
    }, { passive: true });
    window.addEventListener('yt-navigate-finish', handlePageUpdate);
    document.addEventListener('fullscreenchange', scheduleRefresh);
    document.addEventListener('play', scheduleRefresh, true);
    document.addEventListener('loadedmetadata', scheduleRefresh, true);

    setInterval(refreshUniversalButtons, 1500);
    setInterval(refreshInterceptState, 8000);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
