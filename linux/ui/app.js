// Ilham Download Manager v1.0.5 — Tauri 2 Vanilla JS Controller
(function () {
  "use strict";

  const QUALITY_OPTIONS = [
    "4K (2160p)",
    "2K (1440p)",
    "Best (1080p)",
    "720p (HD)",
    "480p (SD)",
    "360p (Low)",
    "Audio Only (MP3)",
    "Audio Only (M4A)",
    "Audio Only (WAV)",
  ];

  const VIDEO_FORMATS = [
    "MP4 (H.264)",
    "MP4 (Auto)",
    "MKV (H.264)",
    "MKV (Auto)",
    "WEBM",
  ];

  const IMAGE_FORMATS = [
    "Original",
    "PNG (.png)",
    "JPG (.jpg)",
    "WEBP (.webp)",
    "BMP (.bmp)",
    "ICO (.ico)",
    "GIF (.gif)",
  ];

  const AUDIO_FORMATS = [
    "Original",
    "MP3 (.mp3)",
    "M4A (.m4a)",
    "WAV (.wav)",
    "FLAC (.flac)",
    "OGG (.ogg)",
  ];

  const appState = {
    version: "1.0.5",
    settings: {
      download_folder: "",
      browser: "Auto (recommended)",
      resolution: "Best (1080p)",
      format: "MP4 (H.264)",
      theme: "Light",
      language: "en",
      minimize_to_tray: true,
      sound_enabled: true,
      save_history: true,
      auto_open_idm: true,
      segments: 8,
    },
    launchOnStartup: false,
    browsers: [],
    cookiesSynced: false,
    cookiesCount: 0,
    downloads: [],
    history: [],
    tools: {
      ytdlp_ready: false,
      ffmpeg_ready: false,
      installing: false,
      stage: "missing",
      percent: 0,
      error: null,
    },
    activeTab: "active",
    historyQuery: "",
    historyCat: "all",
    currentPrompt: null,
    promptProbeSeq: 0,
    probeUnlockTimer: null,
    progressModalId: null,
    progressStartTimes: {},
    progressEndTimes: {},
    lastDownloadsEventAt: 0,
    selectedThemeDraft: "Light",
  };

  function extractBaseName(pathStr) {
    if (!pathStr) return "";
    const parts = String(pathStr).replace(/\\/g, "/").split("/");
    return parts[parts.length - 1] || "";
  }

  function displayRecordFilename(rec) {
    if (!rec) return "";
    if (rec.output_path) {
      const base = extractBaseName(rec.output_path);
      if (base) return base;
    }
    return rec.title || rec.url || "";
  }

  function isActiveStatus(st) {
    return ["downloading", "starting", "queued", "preparing", "merging"].includes(st);
  }

  function hasTauri() {
    return !!(window.__TAURI__ && window.__TAURI__.core && window.__TAURI__.core.invoke);
  }

  async function invoke(cmd, args) {
    if (!hasTauri()) {
      console.warn("Tauri bridge unavailable for:", cmd);
      return null;
    }
    return window.__TAURI__.core.invoke(cmd, args || {});
  }

  async function listen(event, handler) {
    if (window.__TAURI__ && window.__TAURI__.event && window.__TAURI__.event.listen) {
      return window.__TAURI__.event.listen(event, handler);
    }
    return null;
  }

  function t(key) {
    const lang = appState.settings.language || "en";
    const dict = (window.IDM_I18N && window.IDM_I18N[lang]) || window.IDM_I18N.en;
    return dict[key] || window.IDM_I18N.en[key] || key;
  }

  function $(id) {
    return document.getElementById(id);
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatBytes(bytes) {
    const b = Number(bytes) || 0;
    if (b <= 0) return "0 B";
    const units = ["B", "KB", "MB", "GB", "TB"];
    let val = b;
    let i = 0;
    while (val >= 1024 && i < units.length - 1) {
      val /= 1024;
      i++;
    }
    return i === 0 ? `${Math.round(val)} B` : `${val.toFixed(1)} ${units[i]}`;
  }

  function formatDuration(secs) {
    const total = Math.max(0, Math.floor(secs || 0));
    const h = Math.floor(total / 3600);
    const m = Math.floor((total % 3600) / 60);
    const s = total % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return h > 0 ? `${pad(h)}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
  }

  let toastTimer = null;
  function showToast(msg) {
    const el = $("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
  }

  function playCompletionChime() {
    if (!appState.settings.sound_enabled) return;
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      const ctx = new Ctx();
      const notes = [587.33, 880.0, 1174.66];
      notes.forEach((freq, idx) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.value = freq;
        const t0 = ctx.currentTime + idx * 0.09;
        gain.gain.setValueAtTime(0.001, t0);
        gain.gain.exponentialRampToValueAtTime(0.11, t0 + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.28);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t0);
        osc.stop(t0 + 0.3);
      });
    } catch (_) {}
  }

  function applyTheme(themeName) {
    let resolved = "light";
    if (themeName === "Dark") {
      resolved = "dark";
    } else if (themeName === "System") {
      resolved =
        window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
          ? "dark"
          : "light";
    }
    document.documentElement.setAttribute("data-theme", resolved);
  }

  function applyTranslations() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key) el.textContent = t(key);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (key) el.setAttribute("placeholder", t(key));
    });
    renderEngineUI();
    renderCookiesUI();
    renderDownloads();
    renderHistory();
    renderProgressModal();
  }

  function fillSelect(selectEl, options, selectedVal) {
    if (!selectEl) return;
    selectEl.innerHTML = "";
    options.forEach((opt) => {
      const o = document.createElement("option");
      o.value = opt;
      o.textContent = opt;
      selectEl.appendChild(o);
    });
    if (selectedVal && options.includes(selectedVal)) {
      selectEl.value = selectedVal;
    } else if (options.length > 0) {
      selectEl.value = options[0];
    }
  }

  function getBrowserOptions() {
    const opts = ["Auto (recommended)", "None"];
    (appState.browsers || []).forEach((b) => {
      if (!opts.includes(b)) opts.push(b);
    });
    ["brave", "chrome", "chromium", "edge", "firefox", "opera"].forEach((b) => {
      if (!opts.includes(b)) opts.push(b);
    });
    return opts;
  }

  function renderCookiesUI() {
    const badge = $("cookiesBadge");
    const statusText = appState.cookiesSynced
      ? `🔑 ${t("set_cookies_synced")} (${appState.cookiesCount})`
      : `🔓 ${t("set_cookies_none")}`;
    if (badge) badge.textContent = statusText;
    const setStatus = $("setCookieStatus");
    if (setStatus) setStatus.textContent = statusText;
  }

  function renderEngineUI() {
    const st = appState.tools || {};
    const bothReady = !!(st.ytdlp_ready && st.ffmpeg_ready);
    const dot = $("engineDot");
    const chipText = $("engineChipText");
    const banner = $("engineBanner");
    const bannerText = $("engineBannerText");
    const bannerFill = $("engineBannerFill");
    const btnAction = $("btnEngineAction");

    if (st.installing) {
      dot.className = "engine-dot warn";
      chipText.textContent = `${t("status_installing")} ${Math.round(st.percent || 0)}%`;
      banner.classList.remove("hidden");
      let stageText = t("eng_downloading_ytdlp");
      if (st.stage === "downloading_ffmpeg") stageText = t("eng_downloading_ffmpeg");
      else if (st.stage === "extracting_ffmpeg") stageText = t("eng_extracting_ffmpeg");
      bannerText.textContent = `${stageText} (${Math.round(st.percent || 0)}%)`;
      bannerFill.style.width = `${Math.max(4, Math.min(100, st.percent || 0))}%`;
      btnAction.classList.add("hidden");
    } else if (bothReady) {
      dot.className = "engine-dot";
      chipText.textContent = t("status_ready");
      banner.classList.add("hidden");
    } else if (st.stage === "error") {
      dot.className = "engine-dot err";
      chipText.textContent = t("st_error");
      banner.classList.remove("hidden");
      bannerText.textContent = st.error ? `${t("eng_error")} (${st.error})` : t("eng_error");
      bannerFill.style.width = "0%";
      btnAction.textContent = t("eng_retry");
      btnAction.classList.remove("hidden");
    } else {
      dot.className = "engine-dot warn";
      chipText.textContent = t("set_engine_missing");
      banner.classList.remove("hidden");
      bannerText.textContent = t("eng_missing");
      bannerFill.style.width = "0%";
      btnAction.textContent = t("eng_install_now");
      btnAction.classList.remove("hidden");
    }

    // Settings modal engine pills
    const yPill = $("setYtdlpPill");
    const fPill = $("setFfmpegPill");
    if (yPill) {
      yPill.className = `status-badge ${st.ytdlp_ready ? "completed" : "paused"}`;
      yPill.textContent = `yt-dlp: ${st.ytdlp_ready ? t("set_engine_ready") : t("set_engine_missing")}`;
    }
    if (fPill) {
      fPill.className = `status-badge ${st.ffmpeg_ready ? "completed" : "paused"}`;
      fPill.textContent = `FFmpeg: ${st.ffmpeg_ready ? t("set_engine_ready") : t("set_engine_missing")}`;
    }
  }

  function renderDownloads() {
    const list = $("downloadsList");
    const items = appState.downloads || [];
    $("activeCountBadge").textContent = String(items.length);

    if (items.length === 0) {
      list.innerHTML = `
        <div class="empty-state">
          <img class="empty-mascot" src="assets/app_mascot.png" alt="Mascot" />
          <div class="empty-title">${escapeHtml(t("empty_active_title"))}</div>
          <div class="empty-sub">${escapeHtml(t("empty_active_sub"))}</div>
        </div>
      `;
      return;
    }

    list.innerHTML = items
      .map((d) => {
        const cat = (d.category || "file").toLowerCase();
        const st = d.status || "queued";
        const stLabel = t(`st_${st}`) || st;
        const pct = Math.max(0, Math.min(100, Number(d.percent) || 0));
        const isActive = ["downloading", "starting", "queued", "preparing", "merging"].includes(st);
        const fillCls =
          st === "completed" ? "completed" : st === "error" ? "error" : isActive ? "active" : "";

        const statsParts = [];
        if (d.total_bytes > 0) {
          statsParts.push(`${formatBytes(d.downloaded_bytes)} / ${formatBytes(d.total_bytes)}`);
        } else if (d.downloaded_bytes > 0) {
          statsParts.push(formatBytes(d.downloaded_bytes));
        }
        if (pct > 0 || st === "completed") statsParts.push(`${pct.toFixed(1)}%`);
        if (d.speed) statsParts.push(`⚡ ${d.speed}`);
        if (d.eta) statsParts.push(`⏱ ${d.eta}`);
        if (d.stream_info) statsParts.push(d.stream_info);

        const actions = [];
        if (st === "awaiting_confirm") {
          actions.push(
            `<button class="btn btn-primary btn-sm" data-act="review" data-id="${d.id}">${escapeHtml(t("act_review"))}</button>`
          );
          actions.push(
            `<button class="btn btn-danger-soft btn-sm" data-act="remove" data-id="${d.id}">${escapeHtml(t("act_remove"))}</button>`
          );
        } else if (isActive) {
          actions.push(
            `<button class="btn btn-soft btn-sm" data-act="details" data-id="${d.id}">${escapeHtml(t("act_details"))}</button>`
          );
          actions.push(
            `<button class="btn btn-soft btn-sm" data-act="pause" data-id="${d.id}">${escapeHtml(t("act_pause"))}</button>`
          );
          actions.push(
            `<button class="btn btn-danger-soft btn-sm" data-act="cancel" data-id="${d.id}">${escapeHtml(t("act_cancel"))}</button>`
          );
        } else if (st === "paused") {
          actions.push(
            `<button class="btn btn-primary btn-sm" data-act="resume" data-id="${d.id}">${escapeHtml(t("act_resume"))}</button>`
          );
          actions.push(
            `<button class="btn btn-soft btn-sm" data-act="cancel" data-id="${d.id}">${escapeHtml(t("act_cancel"))}</button>`
          );
          actions.push(
            `<button class="btn btn-danger-soft btn-sm" data-act="remove" data-id="${d.id}">${escapeHtml(t("act_remove"))}</button>`
          );
        } else if (st === "completed") {
          if (d.output_path) {
            actions.push(
              `<button class="btn btn-primary btn-sm" data-act="open" data-id="${d.id}">${escapeHtml(t("act_open"))}</button>`
            );
          }
          actions.push(
            `<button class="btn btn-soft btn-sm" data-act="folder" data-id="${d.id}">${escapeHtml(t("act_folder"))}</button>`
          );
          actions.push(
            `<button class="btn btn-soft btn-sm" data-act="remove" data-id="${d.id}">${escapeHtml(t("act_remove"))}</button>`
          );
        } else {
          actions.push(
            `<button class="btn btn-primary btn-sm" data-act="resume" data-id="${d.id}">${escapeHtml(t("act_retry"))}</button>`
          );
          actions.push(
            `<button class="btn btn-soft btn-sm" data-act="remove" data-id="${d.id}">${escapeHtml(t("act_remove"))}</button>`
          );
        }

        const errHtml = d.error ? `<div class="dl-error-text">${escapeHtml(d.error)}</div>` : "";
        const subMeta = [
          d.category === "video" ? `${d.quality} • ${d.format}` : d.format && d.format !== "Original" ? d.format : "",
          d.save_folder || "",
        ]
          .filter(Boolean)
          .join("  •  ");

        const shownName = displayRecordFilename(d);
        const incognitoPill = d.incognito ? `<span class="cat-badge incognito">🕵️ INCOGNITO</span>` : "";

        return `
          <div class="dl-card">
            <div class="dl-top">
              <div class="dl-title-wrap">
                <div class="dl-title-line">
                  <span class="cat-badge ${escapeHtml(cat)}">${escapeHtml(cat)}</span>
                  ${incognitoPill}
                  <div class="dl-title" title="${escapeHtml(shownName)}">${escapeHtml(shownName)}</div>
                </div>
                <div class="dl-sub">${escapeHtml(subMeta || d.url)}</div>
              </div>
              <span class="status-badge ${escapeHtml(st)}">${escapeHtml(stLabel)}</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill ${fillCls}" style="width:${pct.toFixed(1)}%;"></div>
            </div>
            ${errHtml}
            <div class="dl-bottom">
              <div class="dl-stats">${escapeHtml(statsParts.join("  •  "))}</div>
              <div class="dl-actions">${actions.join("")}</div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  function renderHistory() {
    const list = $("historyList");
    const all = appState.history || [];
    $("historyCountBadge").textContent = String(all.length);

    const q = (appState.historyQuery || "").trim().toLowerCase();
    const cat = appState.historyCat || "all";

    const filtered = all.filter((item) => {
      const itemCat = (item.category || "file").toLowerCase();
      if (cat !== "all" && itemCat !== cat) return false;
      if (!q) return true;
      return (
        (item.title || "").toLowerCase().includes(q) ||
        (item.url || "").toLowerCase().includes(q) ||
        (item.format || "").toLowerCase().includes(q) ||
        (item.quality || "").toLowerCase().includes(q)
      );
    });

    if (filtered.length === 0) {
      list.innerHTML = `
        <div class="empty-state">
          <img class="empty-mascot" src="assets/app_mascot.png" alt="Mascot" />
          <div class="empty-title">${escapeHtml(t("empty_history_title"))}</div>
          <div class="empty-sub">${escapeHtml(t("empty_history_sub"))}</div>
        </div>
      `;
      return;
    }

    list.innerHTML = filtered
      .map((h) => {
        const hCat = (h.category || "file").toLowerCase();
        const hName = displayRecordFilename(h);
        const meta = [
          h.time || "",
          h.size_bytes > 0 ? formatBytes(h.size_bytes) : "",
          hCat === "video" ? [h.quality, h.format].filter(Boolean).join(" • ") : h.format || "",
        ]
          .filter(Boolean)
          .join("  •  ");

        return `
          <div class="dl-card">
            <div class="dl-top">
              <div class="dl-title-wrap">
                <div class="dl-title-line">
                  <span class="cat-badge ${escapeHtml(hCat)}">${escapeHtml(hCat)}</span>
                  <div class="dl-title" title="${escapeHtml(hName)}">${escapeHtml(hName)}</div>
                </div>
                <div class="dl-sub">${escapeHtml(meta)}</div>
              </div>
            </div>
            <div class="dl-bottom">
              <div class="dl-stats" style="max-width:45%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${escapeHtml(h.url)}">${escapeHtml(h.url)}</div>
              <div class="dl-actions">
                ${h.output_path ? `<button class="btn btn-primary btn-sm" data-hact="open" data-hid="${escapeHtml(h.id)}">${escapeHtml(t("act_open"))}</button>` : ""}
                <button class="btn btn-soft btn-sm" data-hact="folder" data-hid="${escapeHtml(h.id)}">${escapeHtml(t("act_folder"))}</button>
                <button class="btn btn-soft btn-sm" data-hact="redownload" data-hid="${escapeHtml(h.id)}">${escapeHtml(t("act_redownload"))}</button>
                <button class="btn btn-soft btn-sm" data-hact="copy" data-hid="${escapeHtml(h.id)}">${escapeHtml(t("act_copy_url"))}</button>
                <button class="btn btn-danger-soft btn-sm" data-hact="delete" data-hid="${escapeHtml(h.id)}">${escapeHtml(t("act_delete"))}</button>
              </div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  // ---- Confirm Modal ----
  function applyConfirmCategoryUI(category, preferredQuality, preferredFormat) {
    const cat = (category || "video").toLowerCase();
    const badge = $("confirmCatBadge");
    badge.className = `cat-badge ${cat}`;
    badge.textContent = cat.toUpperCase();

    const row = $("cfmMediaOptionsRow");
    const qWrap = $("cfmQualityWrap");
    const fWrap = $("cfmFormatWrap");

    if (cat === "video") {
      row.classList.remove("hidden");
      qWrap.classList.remove("hidden");
      fWrap.classList.remove("hidden");
      fillSelect($("cfmQuality"), QUALITY_OPTIONS, preferredQuality || appState.settings.resolution);
      fillSelect($("cfmFormat"), VIDEO_FORMATS, preferredFormat || appState.settings.format);
    } else if (cat === "image") {
      row.classList.remove("hidden");
      qWrap.classList.add("hidden");
      fWrap.classList.remove("hidden");
      fillSelect($("cfmFormat"), IMAGE_FORMATS, preferredFormat || "Original");
    } else if (cat === "audio") {
      row.classList.remove("hidden");
      qWrap.classList.add("hidden");
      fWrap.classList.remove("hidden");
      fillSelect($("cfmFormat"), AUDIO_FORMATS, preferredFormat || "Original");
    } else {
      row.classList.add("hidden");
    }
  }

  async function openConfirmModal(payload) {
    // Auto-close any leftover completed/ended progress popup so modals never pile up
    if (appState.progressModalId) {
      const prevRec = (appState.downloads || []).find((d) => d.id === appState.progressModalId);
      if (!prevRec || !isActiveStatus(prevRec.status)) {
        closeProgressModal();
      }
    }

    appState.currentPrompt = Object.assign({}, payload);
    const p = appState.currentPrompt;
    const seq = ++appState.promptProbeSeq;

    $("cfmUrl").value = p.url || "";
    $("cfmFilename").value = p.custom_filename || p.page_title || "";
    $("cfmFolder").value = p.save_folder || appState.settings.download_folder || "";
    fillSelect($("cfmBrowser"), getBrowserOptions(), p.browser || appState.settings.browser);
    applyConfirmCategoryUI(p.media_category || "video", p.quality, p.format);

    const isInc = !!p.incognito;
    $("cfmIncognito").checked = isInc;
    $("confirmIncognitoBadge").classList.toggle("hidden", !isInc);
    $("cfmBrowser").disabled = isInc;

    const strip = $("confirmProbeStrip");
    strip.classList.remove("ready");
    $("confirmProbeInfo").textContent = t("cfm_probing");

    // Keep Start Download ALWAYS immediately clickable while background pre-probe populates size/title live
    clearTimeout(appState.probeUnlockTimer);
    const startBtn = $("btnStartConfirm");
    startBtn.disabled = false;
    startBtn.textContent = t("cfm_start");

    $("confirmModalBackdrop").classList.remove("hidden");

    // Deduplicated pre-probe (joins background probe started in server.rs -> near-instant!)
    try {
      const probe = await invoke("cmd_probe_url", {
        url: p.url,
        mediaUrl: p.media_url || "",
        pageTitle: p.page_title || "",
        referer: p.referer || "",
        userAgent: p.user_agent || "",
        downloadId: p.download_id || null,
        incognito: isInc,
      });
      if (appState.promptProbeSeq !== seq || !appState.currentPrompt || appState.currentPrompt.url !== p.url) {
        return;
      }
      if (probe && probe.ok) {
        if (!p.category_locked && probe.category && probe.category !== "unknown") {
          appState.currentPrompt.media_category = probe.category;
          applyConfirmCategoryUI(probe.category, p.quality, p.format);
        }
        if (probe.ext && !appState.currentPrompt.detected_ext) {
          appState.currentPrompt.detected_ext = probe.ext;
        }
        const curName = $("cfmFilename").value.trim();
        if ((!curName || curName === p.page_title) && (probe.filename || probe.title)) {
          $("cfmFilename").value = p.media_category === "video" ? (probe.title || probe.filename) : (probe.filename || probe.title);
        }
        const infoParts = [t("cfm_ready")];
        if (probe.total_bytes > 0) infoParts.push(`${t("cfm_size")}: ${formatBytes(probe.total_bytes)}`);
        if (probe.duration) infoParts.push(`⏱ ${probe.duration}`);
        if (probe.stream_info) infoParts.push(probe.stream_info);
        infoParts.push(`${t("cfm_resumable")}: ${probe.resumable ? t("cfm_yes") : t("cfm_no")}`);
        $("confirmProbeInfo").textContent = infoParts.join("  •  ");
        strip.classList.add("ready");
      }
    } catch (_) {
    } finally {
      if (appState.promptProbeSeq === seq) {
        clearTimeout(appState.probeUnlockTimer);
        startBtn.disabled = false;
        startBtn.textContent = t("cfm_start");
      }
    }
  }

  async function closeConfirmModal(dismissPending) {
    clearTimeout(appState.probeUnlockTimer);
    appState.promptProbeSeq++;
    const prompt = appState.currentPrompt;
    appState.currentPrompt = null;
    $("confirmModalBackdrop").classList.add("hidden");
    $("btnStartConfirm").disabled = false;
    $("btnStartConfirm").textContent = t("cfm_start");
    if (dismissPending && prompt && prompt.download_id) {
      await invoke("cmd_dismiss_prompt", { downloadId: prompt.download_id });
    }
  }

  async function submitConfirmModal() {
    if (!appState.currentPrompt) return;
    const p = Object.assign({}, appState.currentPrompt);
    const cat = (p.media_category || "video").toLowerCase();
    p.custom_filename = $("cfmFilename").value.trim();
    p.save_folder = $("cfmFolder").value.trim() || appState.settings.download_folder;
    p.incognito = $("cfmIncognito").checked;
    p.browser = p.incognito ? "None" : ($("cfmBrowser").value || appState.settings.browser);
    if (cat === "video") {
      p.quality = $("cfmQuality").value;
      p.format = $("cfmFormat").value;
    } else if (cat === "image" || cat === "audio") {
      p.format = $("cfmFormat").value;
    } else {
      p.format = "Original";
    }

    await closeConfirmModal(false);
    const rec = await invoke("cmd_confirm_download", { payload: p });
    if (rec && rec.id) {
      const idx = (appState.downloads || []).findIndex((d) => d.id === rec.id);
      if (idx >= 0) {
        appState.downloads[idx] = rec;
      } else {
        appState.downloads = [rec, ...(appState.downloads || [])];
      }
      appState.progressStartTimes[rec.id] = rec.started_at_ms || Date.now();
      delete appState.progressEndTimes[rec.id];
      renderDownloads();
      openProgressModal(rec.id);
    }
  }

  // ---- Live Progress Modal ----
  function openProgressModal(downloadId) {
    appState.progressModalId = downloadId;
    const rec = (appState.downloads || []).find((d) => d.id === downloadId);
    if (!appState.progressStartTimes[downloadId]) {
      appState.progressStartTimes[downloadId] = (rec && rec.started_at_ms) || Date.now();
    }
    if (rec && !isActiveStatus(rec.status)) {
      appState.progressEndTimes[downloadId] = rec.finished_at_ms || appState.progressEndTimes[downloadId] || Date.now();
    } else {
      delete appState.progressEndTimes[downloadId];
    }
    $("progressModalBackdrop").classList.remove("hidden");
    renderProgressModal();
  }

  function closeProgressModal() {
    appState.progressModalId = null;
    $("progressModalBackdrop").classList.add("hidden");
  }

  function renderProgressModal() {
    if (!appState.progressModalId) return;
    const rec = (appState.downloads || []).find((d) => d.id === appState.progressModalId);
    if (!rec) {
      closeProgressModal();
      return;
    }
    const pct = Math.max(0, Math.min(100, Number(rec.percent) || 0));
    const st = rec.status || "downloading";
    const isActive = isActiveStatus(st);

    // Always display exact saved filename once completed (matches actual file on disk!)
    const exactName = displayRecordFilename(rec);
    $("prgFileTitle").textContent = rec.incognito ? `🕵️ ${exactName}` : exactName;
    $("prgFileTitle").title = exactName;
    $("prgPercent").textContent = `${pct.toFixed(1)}%`;
    const stBadge = $("prgStatusBadge");
    stBadge.className = `status-badge ${st}`;
    stBadge.textContent = t(`st_${st}`) || st;

    const bar = $("prgBar");
    bar.style.width = `${pct.toFixed(1)}%`;
    bar.className = `progress-fill ${st === "completed" ? "completed" : st === "error" ? "error" : isActive ? "active" : ""}`;

    $("prgTransferred").textContent =
      rec.total_bytes > 0
        ? `${formatBytes(rec.downloaded_bytes)} / ${formatBytes(rec.total_bytes)}`
        : formatBytes(rec.downloaded_bytes);
    $("prgSpeed").textContent = rec.speed || "—";
    $("prgEta").textContent = st === "completed" ? "00:00" : (rec.eta || "—");

    // Freeze elapsed clock the moment download finishes, pauses, cancels, or errors!
    const startedAt = rec.started_at_ms || appState.progressStartTimes[rec.id] || Date.now();
    let endTs;
    if (isActive) {
      delete appState.progressEndTimes[rec.id];
      endTs = Date.now();
    } else {
      endTs = rec.finished_at_ms || appState.progressEndTimes[rec.id] || Date.now();
      appState.progressEndTimes[rec.id] = endTs;
    }
    $("prgElapsed").textContent = formatDuration(Math.max(0, (endTs - startedAt) / 1000));
    $("prgStreamInfo").textContent =
      st === "completed" && rec.output_path
        ? rec.output_path
        : (rec.stream_info || rec.output_path || rec.save_folder || "—");

    const errBox = $("prgErrorBox");
    if (rec.error) {
      errBox.textContent = rec.error;
      errBox.classList.remove("hidden");
    } else {
      errBox.classList.add("hidden");
    }

    $("btnPrgPause").classList.toggle("hidden", !isActive);
    $("btnPrgResume").classList.toggle("hidden", !(st === "paused" || st === "error" || st === "cancelled"));
    $("btnPrgCancel").classList.toggle("hidden", !(isActive || st === "paused"));
    $("btnPrgOpen").classList.toggle("hidden", !(st === "completed" && rec.output_path));
    $("btnPrgFolder").classList.toggle("hidden", st !== "completed");
  }

  // ---- Settings Modal ----
  function syncThemeSegmented(val) {
    appState.selectedThemeDraft = val;
    document.querySelectorAll("#themeSegmented .seg-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-theme-val") === val);
    });
  }

  function openSettingsModal() {
    const s = appState.settings;
    $("setLang").value = s.language || "en";
    syncThemeSegmented(s.theme || "Light");
    $("setFolder").value = s.download_folder || "";
    fillSelect($("setQuality"), QUALITY_OPTIONS, s.resolution);
    fillSelect($("setFormat"), VIDEO_FORMATS, s.format);
    $("setSegments").value = String(s.segments || 4);
    fillSelect($("setBrowser"), getBrowserOptions(), s.browser);
    $("setStartup").checked = !!appState.launchOnStartup;
    $("setTray").checked = !!s.minimize_to_tray;
    $("setSound").checked = !!s.sound_enabled;
    $("setSaveHistory").checked = !!s.save_history;
    $("setAutoIdm").checked = !!s.auto_open_idm;
    renderCookiesUI();
    renderEngineUI();
    $("settingsModalBackdrop").classList.remove("hidden");
  }

  function closeSettingsModal() {
    applyTheme(appState.settings.theme);
    $("settingsModalBackdrop").classList.add("hidden");
  }

  async function saveSettingsModal() {
    const next = {
      download_folder: $("setFolder").value.trim() || appState.settings.download_folder,
      browser: $("setBrowser").value,
      resolution: $("setQuality").value,
      format: $("setFormat").value,
      theme: appState.selectedThemeDraft || "Light",
      language: $("setLang").value || "en",
      minimize_to_tray: $("setTray").checked,
      sound_enabled: $("setSound").checked,
      save_history: $("setSaveHistory").checked,
      auto_open_idm: $("setAutoIdm").checked,
      segments: Number($("setSegments").value) || 4,
    };
    const launchStartup = $("setStartup").checked;
    const saved = await invoke("cmd_save_settings", {
      settings: next,
      launchOnStartup: launchStartup,
    });
    if (saved) {
      appState.settings = saved;
      appState.launchOnStartup = launchStartup;
      applyTheme(saved.theme);
      fillSelect($("quickQuality"), QUALITY_OPTIONS, saved.resolution);
      fillSelect($("quickFormat"), VIDEO_FORMATS, saved.format);
      applyTranslations();
    }
    $("settingsModalBackdrop").classList.add("hidden");
    showToast(t("toast_saved"));
  }

  // ---- Event Wiring ----
  function wireUIEvents() {
    // Header buttons
    $("btnHeaderSettings").addEventListener("click", openSettingsModal);
    $("btnHeaderExt").addEventListener("click", () => invoke("cmd_open_extension_folder"));
    $("btnEngineAction").addEventListener("click", () => invoke("cmd_install_tools", { force: false }));

    // URL bar
    $("btnPaste").addEventListener("click", async () => {
      try {
        const txt = await navigator.clipboard.readText();
        if (txt) $("urlInput").value = txt.trim();
        $("urlInput").focus();
      } catch (_) {}
    });

    async function handleQuickDownload() {
      const url = $("urlInput").value.trim();
      if (!url) {
        $("urlInput").focus();
        return;
      }
      const prompt = await invoke("cmd_create_prompt_from_url", {
        url,
        quality: $("quickQuality").value,
        format: $("quickFormat").value,
      });
      if (prompt) {
        $("urlInput").value = "";
        openConfirmModal(prompt);
      }
    }

    $("btnQuickDownload").addEventListener("click", handleQuickDownload);
    $("urlInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") handleQuickDownload();
    });

    // Tabs
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tab = btn.getAttribute("data-tab");
        appState.activeTab = tab;
        document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
        $("paneActive").classList.toggle("hidden", tab !== "active");
        $("paneHistory").classList.toggle("hidden", tab !== "history");
        $("activeToolbarActions").classList.toggle("hidden", tab !== "active");
        $("historyToolbarActions").classList.toggle("hidden", tab !== "history");
      });
    });

    $("btnClearFinished").addEventListener("click", () => invoke("cmd_clear_completed"));
    $("btnClearHistory").addEventListener("click", async () => {
      if (window.confirm(t("confirm_clear_history"))) {
        await invoke("cmd_clear_history");
      }
    });

    // History search & filters
    $("historySearch").addEventListener("input", (e) => {
      appState.historyQuery = e.target.value;
      renderHistory();
    });
    $("historyFilters").addEventListener("click", (e) => {
      const pill = e.target.closest(".pill");
      if (!pill) return;
      appState.historyCat = pill.getAttribute("data-cat") || "all";
      document.querySelectorAll("#historyFilters .pill").forEach((p) => {
        p.classList.toggle("active", p === pill);
      });
      renderHistory();
    });

    // Active downloads delegated actions
    $("downloadsList").addEventListener("click", async (e) => {
      const btn = e.target.closest("button[data-act]");
      if (!btn) return;
      const act = btn.getAttribute("data-act");
      const id = Number(btn.getAttribute("data-id"));
      const rec = (appState.downloads || []).find((d) => d.id === id);
      if (!rec) return;

      if (act === "review") {
        openConfirmModal({
          download_id: rec.id,
          url: rec.url,
          media_url: rec.media_url,
          page_title: rec.page_title,
          referer: rec.referer,
          user_agent: rec.user_agent,
          quality: rec.quality,
          format: rec.format,
          browser: rec.browser,
          save_folder: rec.save_folder,
          custom_filename: rec.custom_filename,
          media_category: rec.category,
          detected_ext: rec.detected_ext,
          category_locked: rec.category_locked,
        });
      } else if (act === "details") {
        openProgressModal(id);
      } else if (act === "pause") {
        await invoke("cmd_pause_download", { id });
      } else if (act === "resume") {
        appState.progressStartTimes[id] = Date.now();
        await invoke("cmd_resume_download", { id });
      } else if (act === "cancel") {
        await invoke("cmd_cancel_download", { id });
      } else if (act === "remove") {
        await invoke("cmd_remove_download", { id });
      } else if (act === "open") {
        const opened = await invoke("cmd_open_file", { path: rec.output_path });
        if (opened === false) showToast(t("toast_file_missing"));
      } else if (act === "folder") {
        await invoke("cmd_reveal_file", {
          path: rec.output_path || "",
          fallbackFolder: rec.save_folder || appState.settings.download_folder,
        });
      }
    });

    // History delegated actions
    $("historyList").addEventListener("click", async (e) => {
      const btn = e.target.closest("button[data-hact]");
      if (!btn) return;
      const act = btn.getAttribute("data-hact");
      const hid = btn.getAttribute("data-hid");
      const item = (appState.history || []).find((h) => h.id === hid);
      if (!item) return;

      if (act === "open") {
        const opened = await invoke("cmd_open_file", { path: item.output_path });
        if (opened === false) showToast(t("toast_file_missing"));
      } else if (act === "folder") {
        await invoke("cmd_reveal_file", {
          path: item.output_path || "",
          fallbackFolder: appState.settings.download_folder,
        });
      } else if (act === "redownload") {
        const prompt = await invoke("cmd_create_prompt_from_url", {
          url: item.url,
          quality: item.quality || appState.settings.resolution,
          format: item.format || appState.settings.format,
        });
        if (prompt) openConfirmModal(prompt);
      } else if (act === "copy") {
        try {
          await navigator.clipboard.writeText(item.url);
          showToast(t("toast_copied"));
        } catch (_) {}
      } else if (act === "delete") {
        await invoke("cmd_delete_history", { id: hid });
      }
    });

    // Confirm modal actions
    $("btnCloseConfirm").addEventListener("click", () => closeConfirmModal(true));
    $("btnCancelConfirm").addEventListener("click", () => closeConfirmModal(true));
    $("btnStartConfirm").addEventListener("click", submitConfirmModal);
    $("cfmIncognito").addEventListener("change", () => {
      const inc = $("cfmIncognito").checked;
      $("confirmIncognitoBadge").classList.toggle("hidden", !inc);
      $("cfmBrowser").disabled = inc;
    });
    $("btnCfmBrowse").addEventListener("click", async () => {
      const dir = await invoke("cmd_pick_folder", { initialDir: $("cfmFolder").value || null });
      if (dir) $("cfmFolder").value = dir;
    });

    // Progress modal actions
    $("btnCloseProgress").addEventListener("click", closeProgressModal);
    $("btnPrgHide").addEventListener("click", closeProgressModal);
    $("btnPrgPause").addEventListener("click", () => {
      if (appState.progressModalId) invoke("cmd_pause_download", { id: appState.progressModalId });
    });
    $("btnPrgResume").addEventListener("click", () => {
      if (appState.progressModalId) {
        delete appState.progressEndTimes[appState.progressModalId];
        invoke("cmd_resume_download", { id: appState.progressModalId });
      }
    });
    $("btnPrgCancel").addEventListener("click", () => {
      if (appState.progressModalId) invoke("cmd_cancel_download", { id: appState.progressModalId });
    });
    $("btnPrgOpen").addEventListener("click", async () => {
      const rec = (appState.downloads || []).find((d) => d.id === appState.progressModalId);
      if (rec && rec.output_path) {
        const opened = await invoke("cmd_open_file", { path: rec.output_path });
        if (opened === false) {
          showToast(t("toast_file_missing"));
        } else {
          // Auto-close completed popup after clicking Open so modals never pile up
          closeProgressModal();
        }
      }
    });
    $("btnPrgFolder").addEventListener("click", () => {
      const rec = (appState.downloads || []).find((d) => d.id === appState.progressModalId);
      if (rec) {
        invoke("cmd_reveal_file", {
          path: rec.output_path || "",
          fallbackFolder: rec.save_folder || appState.settings.download_folder,
        });
      }
    });

    // Settings modal actions
    $("btnCloseSettings").addEventListener("click", closeSettingsModal);
    $("btnCancelSettings").addEventListener("click", closeSettingsModal);
    $("btnSaveSettings").addEventListener("click", saveSettingsModal);
    $("themeSegmented").addEventListener("click", (e) => {
      const btn = e.target.closest(".seg-btn");
      if (!btn) return;
      const val = btn.getAttribute("data-theme-val");
      syncThemeSegmented(val);
      applyTheme(val);
    });
    $("btnSetBrowse").addEventListener("click", async () => {
      const dir = await invoke("cmd_pick_folder", { initialDir: $("setFolder").value || null });
      if (dir) $("setFolder").value = dir;
    });
    $("btnUpdateEngine").addEventListener("click", async () => {
      await invoke("cmd_install_tools", { force: true });
      showToast(t("toast_engine_started"));
    });
    $("btnUtilData").addEventListener("click", () => invoke("cmd_open_data_folder"));
    $("btnUtilExt").addEventListener("click", () => invoke("cmd_open_extension_folder"));
    $("btnUtilCookies").addEventListener("click", async () => {
      await invoke("cmd_clear_cookies");
      showToast(t("toast_cookies_cleared"));
    });
    $("btnUtilReset").addEventListener("click", async () => {
      if (!window.confirm(t("confirm_reset"))) return;
      const def = await invoke("cmd_reset_settings");
      if (def) {
        appState.settings = def;
        appState.launchOnStartup = false;
        applyTheme(def.theme);
        fillSelect($("quickQuality"), QUALITY_OPTIONS, def.resolution);
        fillSelect($("quickFormat"), VIDEO_FORMATS, def.format);
        openSettingsModal();
        applyTranslations();
        showToast(t("toast_reset"));
      }
    });

    // Escape closes active modal safely
    window.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      if (!$("confirmModalBackdrop").classList.contains("hidden")) {
        closeConfirmModal(true);
      } else if (!$("settingsModalBackdrop").classList.contains("hidden")) {
        closeSettingsModal();
      } else if (!$("progressModalBackdrop").classList.contains("hidden")) {
        closeProgressModal();
      }
    });

    // Elapsed clock ticker + safety-net IPC sync while any download is active
    setInterval(async () => {
      const hasActive = (appState.downloads || []).some((d) => isActiveStatus(d.status));
      if (hasActive && Date.now() - appState.lastDownloadsEventAt > 1200) {
        try {
          const fresh = await invoke("cmd_list_downloads");
          if (Array.isArray(fresh)) {
            syncDownloadsSnapshot(fresh);
          }
        } catch (_) {}
      }
      if (!appState.progressModalId) return;
      const rec = (appState.downloads || []).find((d) => d.id === appState.progressModalId);
      if (rec && isActiveStatus(rec.status)) {
        renderProgressModal();
      }
    }, 1000);

    // Live OS dark/light switch when Color Theme is set to "System"
    if (window.matchMedia) {
      const mq = window.matchMedia("(prefers-color-scheme: dark)");
      mq.addEventListener?.("change", () => {
        if (appState.settings.theme === "System") applyTheme("System");
      });
    }
  }

  function syncDownloadsSnapshot(list) {
    appState.lastDownloadsEventAt = Date.now();
    appState.downloads = list;
    for (const d of appState.downloads) {
      if (d.started_at_ms && !appState.progressStartTimes[d.id]) {
        appState.progressStartTimes[d.id] = d.started_at_ms;
      }
      if (!isActiveStatus(d.status)) {
        if (d.finished_at_ms) {
          appState.progressEndTimes[d.id] = d.finished_at_ms;
        } else if (!appState.progressEndTimes[d.id] && appState.progressStartTimes[d.id]) {
          appState.progressEndTimes[d.id] = Date.now();
        }
      } else {
        delete appState.progressEndTimes[d.id];
      }
    }
    renderDownloads();
    renderProgressModal();
  }

  async function wireTauriEvents() {
    await listen("downloads:updated", (ev) => {
      if (Array.isArray(ev.payload)) {
        syncDownloadsSnapshot(ev.payload);
      }
    });

    await listen("history:updated", (ev) => {
      if (Array.isArray(ev.payload)) {
        appState.history = ev.payload;
        renderHistory();
      }
    });

    await listen("tools:status", (ev) => {
      if (ev.payload) {
        appState.tools = ev.payload;
        renderEngineUI();
      }
    });

    await listen("settings:updated", (ev) => {
      if (ev.payload) {
        appState.settings = ev.payload;
        applyTheme(appState.settings.theme);
        fillSelect($("quickQuality"), QUALITY_OPTIONS, appState.settings.resolution);
        fillSelect($("quickFormat"), VIDEO_FORMATS, appState.settings.format);
        applyTranslations();
      }
    });

    await listen("cookies:updated", (ev) => {
      if (ev.payload) {
        appState.cookiesSynced = !!ev.payload.synced;
        appState.cookiesCount = Number(ev.payload.count) || 0;
        renderCookiesUI();
      }
    });

    await listen("idm:open-prompt", (ev) => {
      if (ev.payload) openConfirmModal(ev.payload);
    });

    await listen("idm:dismiss-prompt", (ev) => {
      if (appState.currentPrompt && appState.currentPrompt.download_id === ev.payload) {
        closeConfirmModal(false);
      }
    });

    await listen("download:completed", () => {
      playCompletionChime();
    });

    await listen("ui:open-settings", () => {
      openSettingsModal();
    });
  }

  async function bootstrap() {
    wireUIEvents();
    fillSelect($("quickQuality"), QUALITY_OPTIONS, appState.settings.resolution);
    fillSelect($("quickFormat"), VIDEO_FORMATS, appState.settings.format);

    await wireTauriEvents();
    const data = await invoke("cmd_bootstrap");
    if (data) {
      appState.version = data.version || "1.0.5";
      appState.settings = Object.assign(appState.settings, data.settings || {});
      appState.launchOnStartup = !!data.launch_on_startup;
      appState.browsers = data.browsers || [];
      appState.cookiesSynced = !!data.cookies_synced;
      appState.cookiesCount = Number(data.cookies_count) || 0;
      appState.downloads = data.downloads || [];
      appState.history = data.history || [];
      appState.tools = data.tools || appState.tools;
    }

    $("appVersionPill").textContent = `v${appState.version}`;
    applyTheme(appState.settings.theme);
    fillSelect($("quickQuality"), QUALITY_OPTIONS, appState.settings.resolution);
    fillSelect($("quickFormat"), VIDEO_FORMATS, appState.settings.format);
    applyTranslations();
  }

  document.addEventListener("DOMContentLoaded", bootstrap);
})();
