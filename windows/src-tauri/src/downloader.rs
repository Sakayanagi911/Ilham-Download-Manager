use std::fs::{self, OpenOptions};
use std::io::{BufWriter, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use base64::Engine as _;
use futures_util::StreamExt;
use reqwest::header::{
    HeaderMap, HeaderValue, ACCEPT_RANGES, CONTENT_DISPOSITION, CONTENT_LENGTH, CONTENT_RANGE,
    CONTENT_TYPE, COOKIE, RANGE, REFERER, USER_AGENT,
};
use serde::{Deserialize, Serialize};
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
use url::Url;

use crate::classify;
use crate::models::{DownloadRecord, HistoryEntry, ProbeResult};
use crate::paths;
use crate::state::{now_ms, AppState, ControlHandle};
use crate::tools;

const DEFAULT_UA: &str =
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

#[derive(Debug, Clone, Serialize, Deserialize)]
struct SegmentState {
    start: u64,
    end: u64,
    current: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct PartMeta {
    url: String,
    total_bytes: u64,
    segments: Vec<SegmentState>,
}

pub fn probe_cache_key(url: &str, media_url: &str, incognito: bool) -> String {
    format!(
        "{}|{}|{}",
        url.trim(),
        media_url.trim(),
        if incognito { "inc" } else { "std" }
    )
}

fn build_request_headers(
    data_dir: &Path,
    target_url: &str,
    referer: &str,
    user_agent: &str,
    incognito: bool,
    session_cookies: &str,
) -> HeaderMap {
    let mut headers = HeaderMap::new();
    let ua = if user_agent.trim().is_empty() {
        DEFAULT_UA
    } else {
        user_agent.trim()
    };
    if let Ok(v) = HeaderValue::from_str(ua) {
        headers.insert(USER_AGENT, v);
    }
    if !referer.trim().is_empty() {
        if let Ok(v) = HeaderValue::from_str(referer.trim()) {
            headers.insert(REFERER, v);
        }
    }
    let cookie_hdr = if incognito {
        if session_cookies.trim().is_empty() {
            None
        } else {
            build_cookie_header_from_raw(session_cookies, target_url)
        }
    } else if !session_cookies.trim().is_empty() {
        build_cookie_header_from_raw(session_cookies, target_url)
            .or_else(|| build_cookie_header_from_file(data_dir, target_url))
    } else {
        build_cookie_header_from_file(data_dir, target_url)
    };
    if let Some(hdr) = cookie_hdr {
        if let Ok(v) = HeaderValue::from_str(&hdr) {
            headers.insert(COOKIE, v);
        }
    }
    headers
}

fn build_cookie_header_from_file(data_dir: &Path, target_url: &str) -> Option<String> {
    let raw = fs::read_to_string(paths::cookies_path(data_dir)).ok()?;
    build_cookie_header_from_raw(&raw, target_url)
}

fn build_cookie_header_from_raw(raw: &str, target_url: &str) -> Option<String> {
    let parsed = Url::parse(target_url).ok()?;
    let host = parsed.host_str()?.to_lowercase();
    let req_path = parsed.path();
    let is_https = parsed.scheme() == "https";

    let mut pairs = Vec::new();
    for line in raw.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        let cols: Vec<&str> = trimmed.split('\t').collect();
        if cols.len() < 7 {
            continue;
        }
        let domain = cols[0].trim().trim_start_matches('.').to_lowercase();
        let path = cols[2].trim();
        let secure = cols[3].eq_ignore_ascii_case("true");
        let name = cols[5].trim();
        let value = cols[6].trim();
        if name.is_empty() {
            continue;
        }
        if secure && !is_https {
            continue;
        }
        let domain_match = host == domain || host.ends_with(&format!(".{domain}"));
        let path_match = path.is_empty() || path == "/" || req_path.starts_with(path);
        if domain_match && path_match {
            pairs.push(format!("{name}={value}"));
        }
    }
    if pairs.is_empty() {
        None
    } else {
        Some(pairs.join("; "))
    }
}

fn parse_content_disposition_filename(header_val: &str) -> Option<String> {
    let lower = header_val.to_lowercase();
    if let Some(idx) = lower.find("filename*=") {
        let rest = &header_val[idx + 10..];
        let val = rest.split(';').next().unwrap_or("").trim().trim_matches('"');
        let encoded = if let Some(pos) = val.find("''") {
            &val[pos + 2..]
        } else {
            val
        };
        let decoded = percent_decode(encoded);
        if !decoded.trim().is_empty() {
            return Some(decoded);
        }
    }
    if let Some(idx) = lower.find("filename=") {
        let rest = &header_val[idx + 9..];
        let val = rest.split(';').next().unwrap_or("").trim().trim_matches('"');
        if !val.trim().is_empty() {
            return Some(val.to_string());
        }
    }
    None
}

fn percent_decode(input: &str) -> String {
    let bytes = input.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'%' && i + 2 < bytes.len() {
            if let Ok(hex_str) = std::str::from_utf8(&bytes[i + 1..i + 3]) {
                if let Ok(b) = u8::from_str_radix(hex_str, 16) {
                    out.push(b);
                    i += 3;
                    continue;
                }
            }
        }
        out.push(bytes[i]);
        i += 1;
    }
    String::from_utf8_lossy(&out).to_string()
}

fn parse_content_range_total(header_val: &str) -> Option<u64> {
    let total_part = header_val.rsplit('/').next()?.trim();
    total_part.parse::<u64>().ok()
}

fn split_stem_ext(filename: &str) -> (String, String) {
    let cleaned = filename.trim();
    if let Some(dot) = cleaned.rfind('.') {
        if dot > 0 && dot + 1 < cleaned.len() {
            let ext = cleaned[dot + 1..].to_lowercase();
            if ext.len() <= 8 && ext.chars().all(|c| c.is_ascii_alphanumeric()) {
                return (
                    classify::sanitize_filename(&cleaned[..dot]),
                    if ext == "jpeg" { "jpg".to_string() } else { ext },
                );
            }
        }
    }
    (classify::sanitize_filename(cleaned), String::new())
}

fn strip_redundant_media_ext(name: &str) -> String {
    let trimmed = name.trim();
    let lower = trimmed.to_lowercase();
    for ext in [
        ".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".mp3", ".m4a", ".wav", ".flac", ".ogg",
    ] {
        if lower.ends_with(ext) && trimmed.len() > ext.len() {
            return trimmed[..trimmed.len() - ext.len()].trim().to_string();
        }
    }
    trimmed.to_string()
}

fn ensure_unique_path(folder: &Path, stem: &str, ext: &str) -> PathBuf {
    let safe_stem = classify::sanitize_filename(stem);
    let safe_ext = ext.trim().trim_start_matches('.').to_lowercase();
    let make_name = |idx: usize| -> PathBuf {
        let base = if idx == 0 {
            safe_stem.clone()
        } else {
            format!("{safe_stem} ({idx})")
        };
        if safe_ext.is_empty() {
            folder.join(base)
        } else {
            folder.join(format!("{base}.{safe_ext}"))
        }
    };
    let mut i = 0usize;
    loop {
        let candidate = make_name(i);
        if !candidate.exists() {
            return candidate;
        }
        i += 1;
        if i > 9999 {
            return make_name(0);
        }
    }
}

fn urls_share_host(a: &str, b: &str) -> bool {
    match (Url::parse(a.trim()), Url::parse(b.trim())) {
        (Ok(ua), Ok(ub)) => ua.host_str().map(|h| h.to_lowercase()) == ub.host_str().map(|h| h.to_lowercase()),
        _ => false,
    }
}

fn get_valid_cached_info(state: &Arc<AppState>, cache_key: &str) -> Option<PathBuf> {
    state
        .get_cached_probe(cache_key)
        .and_then(|p| p.info_json_path)
        .map(PathBuf::from)
        .filter(|p| p.is_file())
}

fn snapshot_cookie_file(state: &Arc<AppState>, prefix: &str) -> Option<PathBuf> {
    let (has_cookies, _) = paths::cookies_status(&state.data_dir);
    if !has_cookies {
        return None;
    }
    let src = paths::cookies_path(&state.data_dir);
    let dst = state
        .probe_cache_dir()
        .join(format!("{}_{}.txt", prefix, uuid::Uuid::new_v4()));
    if fs::copy(&src, &dst).is_ok() {
        Some(dst)
    } else {
        None
    }
}

/// Deduplicated, cached metadata pre-probe so metadata reading completes BEFORE
/// the user clicks Start Download — enabling instant download start.
#[allow(clippy::too_many_arguments)]
pub async fn probe_resource_cached(
    state: &Arc<AppState>,
    url: &str,
    media_url: &str,
    page_title: &str,
    referer: &str,
    user_agent: &str,
    incognito: bool,
    session_cookies: &str,
) -> ProbeResult {
    let key = probe_cache_key(url, media_url, incognito);
    if let Some(hit) = state.get_cached_probe(&key) {
        return hit;
    }

    let lock = state.get_probe_lock(&key);
    let _guard = lock.lock().await;

    // Re-check after acquiring per-URL lock in case background pre-probe just finished
    if let Some(hit) = state.get_cached_probe(&key) {
        return hit;
    }

    let res = probe_resource_uncached(
        state,
        url,
        media_url,
        page_title,
        referer,
        user_agent,
        incognito,
        session_cookies,
    )
    .await;

    if res.ok {
        state.set_cached_probe(key, res.clone());
    }
    res
}

#[allow(clippy::too_many_arguments)]
async fn probe_resource_uncached(
    state: &Arc<AppState>,
    url: &str,
    media_url: &str,
    page_title: &str,
    referer: &str,
    user_agent: &str,
    incognito: bool,
    session_cookies: &str,
) -> ProbeResult {
    let trimmed = url.trim();
    if trimmed.is_empty() {
        return ProbeResult::default();
    }

    if trimmed.starts_with("data:") {
        let (cat, ext) = classify::classify_media_url(trimmed, "");
        let approx_bytes = trimmed
            .split_once(',')
            .map(|(_, data)| (data.len() as u64 * 3) / 4)
            .unwrap_or(0);
        let stem = classify::pick_direct_filename("", page_title, "");
        return ProbeResult {
            ok: true,
            title: stem.clone(),
            category: cat,
            ext: ext.clone(),
            filename: if ext.is_empty() {
                stem
            } else {
                format!("{stem}.{ext}")
            },
            total_bytes: approx_bytes,
            duration: String::new(),
            stream_info: "Embedded Data URI".to_string(),
            resumable: false,
            ..Default::default()
        };
    }

    let (init_cat, init_ext) = classify::classify_media_url(trimmed, media_url);
    let is_direct_stream = matches!(init_ext.as_str(), "m3u8" | "mpd");
    let is_dedicated = classify::has_dedicated_extractor(trimmed);

    if is_dedicated || is_direct_stream {
        if let Some(ytdlp_path) = tools::find_ytdlp(&state.data_dir) {
            if let Some(res) = probe_with_ytdlp(
                state,
                &ytdlp_path,
                trimmed,
                referer,
                user_agent,
                incognito,
                session_cookies,
            )
            .await
            {
                return res;
            }
        }
        let stem = classify::pick_direct_filename("", page_title, trimmed);
        return ProbeResult {
            ok: true,
            title: if page_title.trim().is_empty() {
                stem.clone()
            } else {
                page_title.trim().to_string()
            },
            category: "video".to_string(),
            ext: init_ext,
            filename: stem,
            total_bytes: 0,
            duration: String::new(),
            stream_info: "Video extractor ready".to_string(),
            resumable: true,
            ..Default::default()
        };
    }

    let target = if !media_url.trim().is_empty() && init_cat == "video" {
        media_url.trim()
    } else {
        trimmed
    };

    let client = &state.http_client;
    let headers = build_request_headers(
        &state.data_dir,
        target,
        referer,
        user_agent,
        incognito,
        session_cookies,
    );

    // Try lightweight HEAD first (avoids consuming one-time GET URLs or downloading bodies on non-Range servers),
    // then fall back to a single Range: bytes=0-0 GET only if HEAD failed or omitted size/range headers.
    let mut resp = match client
        .head(target)
        .headers(headers.clone())
        .timeout(Duration::from_secs(7))
        .send()
        .await
    {
        Ok(r) if r.status().is_success() => Some(r),
        _ => None,
    };

    let need_range_probe = match &resp {
        None => true,
        Some(r) => {
            let hdrs = r.headers();
            let has_len = hdrs.get(CONTENT_LENGTH).is_some();
            let has_ar = hdrs.get(ACCEPT_RANGES).is_some();
            !has_len || !has_ar
        }
    };

    if need_range_probe {
        let mut range_headers = headers.clone();
        range_headers.insert(RANGE, HeaderValue::from_static("bytes=0-0"));
        if let Ok(r) = client
            .get(target)
            .headers(range_headers)
            .timeout(Duration::from_secs(10))
            .send()
            .await
        {
            if r.status().is_success() || r.status().as_u16() == 206 {
                resp = Some(r);
            }
        }
    }

    if let Some(r) = resp {
        let final_url = r.url().to_string();
        let status_code = r.status().as_u16();
        let hdrs = r.headers();
        let total_bytes = hdrs
            .get(CONTENT_RANGE)
            .and_then(|v| v.to_str().ok())
            .and_then(parse_content_range_total)
            .or_else(|| {
                if status_code == 200 {
                    hdrs.get(CONTENT_LENGTH)
                        .and_then(|v| v.to_str().ok())
                        .and_then(|s| s.parse::<u64>().ok())
                } else {
                    None
                }
            })
            .unwrap_or(0);

        let accept_ranges = status_code == 206
            || hdrs
                .get(ACCEPT_RANGES)
                .and_then(|v| v.to_str().ok())
                .map(|s| s.to_lowercase().contains("bytes"))
                .unwrap_or(false);

        let mime = hdrs
            .get(CONTENT_TYPE)
            .and_then(|v| v.to_str().ok())
            .unwrap_or("")
            .to_string();
        let (mime_cat, mime_ext) = classify::classify_mime(&mime);

        let disp_name = hdrs
            .get(CONTENT_DISPOSITION)
            .and_then(|v| v.to_str().ok())
            .and_then(parse_content_disposition_filename);

        let mut final_cat = if init_cat != "unknown" {
            init_cat
        } else if mime_cat != "unknown" {
            mime_cat.to_string()
        } else {
            "file".to_string()
        };

        let mut final_ext = if !init_ext.is_empty() {
            init_ext
        } else {
            let f_ext = classify::extract_ext_from_url(&final_url, true);
            if !f_ext.is_empty() { f_ext } else { mime_ext }
        };

        let stem = if let Some(dn) = &disp_name {
            let (s, e) = split_stem_ext(dn);
            if !e.is_empty() {
                final_ext = e.clone();
                if let Some(c) = classify::classify_ext(&e) {
                    final_cat = c.to_string();
                }
            }
            s
        } else {
            classify::pick_direct_filename("", page_title, &final_url)
        };

        if mime.to_lowercase().contains("text/html") && final_ext.is_empty() {
            if let Some(ytdlp_path) = tools::find_ytdlp(&state.data_dir) {
                if let Some(res) = probe_with_ytdlp(
                    state,
                    &ytdlp_path,
                    trimmed,
                    referer,
                    user_agent,
                    incognito,
                    session_cookies,
                )
                .await
                {
                    return res;
                }
            }
            final_cat = "video".to_string();
        }

        let filename = if final_ext.is_empty() {
            stem.clone()
        } else {
            format!("{stem}.{final_ext}")
        };
        let stream_info = if !mime.is_empty() {
            mime.split(';').next().unwrap_or("").trim().to_string()
        } else {
            "Direct HTTP".to_string()
        };

        return ProbeResult {
            ok: true,
            title: stem,
            category: final_cat,
            ext: final_ext,
            filename,
            total_bytes,
            duration: String::new(),
            stream_info,
            resumable: accept_ranges && total_bytes > 0,
            final_url,
            content_type: mime,
            disp_filename: disp_name.unwrap_or_default(),
            info_json_path: None,
        };
    }

    let stem = classify::pick_direct_filename("", page_title, trimmed);
    ProbeResult {
        ok: true,
        title: stem.clone(),
        category: if init_cat == "unknown" {
            "video".to_string()
        } else {
            init_cat
        },
        ext: init_ext,
        filename: stem,
        total_bytes: 0,
        duration: String::new(),
        stream_info: String::new(),
        resumable: false,
        ..Default::default()
    }
}

fn apply_ytdlp_js_runtime_args(cmd: &mut tokio::process::Command, data_dir: &Path) {
    let runtimes = tools::find_js_runtimes(data_dir);
    if runtimes.is_empty() {
        cmd.args(["--js-runtimes", "deno"]);
    } else {
        for rt in runtimes {
            cmd.args(["--js-runtimes", &rt]);
        }
    }
    cmd.args(["--remote-components", "ejs:github"]);
}

#[allow(clippy::too_many_arguments)]
async fn run_ytdlp_probe_cmd(
    state: &Arc<AppState>,
    ytdlp_path: &Path,
    url: &str,
    referer: &str,
    user_agent: &str,
    cookie_file: Option<&Path>,
) -> Option<Vec<u8>> {
    let mut cmd = tokio::process::Command::new(ytdlp_path);
    cmd.env("PYTHONUTF8", "1")
        .env("PYTHONIOENCODING", "utf-8")
        .env("PYTHONUNBUFFERED", "1");
    cmd.args([
        "--dump-single-json",
        "--no-playlist",
        "--no-warnings",
        "--skip-download",
        "--color",
        "no_color",
    ]);
    if classify::is_youtube_host(url) {
        cmd.args(["--extractor-args", "youtube:skip=translated_subs"]);
    }
    apply_ytdlp_js_runtime_args(&mut cmd, &state.data_dir);

    if let Some(ck) = cookie_file {
        cmd.arg("--cookies").arg(ck);
    }

    if !classify::is_youtube_host(url) {
        if !referer.trim().is_empty() {
            cmd.arg("--referer").arg(referer.trim());
        }
        if !user_agent.trim().is_empty() {
            cmd.arg("--user-agent").arg(user_agent.trim());
        }
    }
    cmd.arg(url);
    cmd.stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null());
    #[cfg(windows)]
    cmd.creation_flags(paths::CREATE_NO_WINDOW);

    let out = tokio::time::timeout(Duration::from_secs(20), cmd.output())
        .await
        .ok()?
        .ok()?;
    if !out.status.success() || out.stdout.is_empty() {
        return None;
    }
    Some(out.stdout)
}

#[allow(clippy::too_many_arguments)]
async fn probe_with_ytdlp(
    state: &Arc<AppState>,
    ytdlp_path: &Path,
    url: &str,
    referer: &str,
    user_agent: &str,
    incognito: bool,
    session_cookies: &str,
) -> Option<ProbeResult> {
    // Always use an ephemeral cookie snapshot so concurrent probes/downloads never lock or corrupt cookies.txt
    let mut temp_cookie_path: Option<PathBuf> = None;
    if incognito {
        if !session_cookies.trim().is_empty() {
            let tmp = state
                .probe_cache_dir()
                .join(format!("inc_probe_ck_{}.txt", uuid::Uuid::new_v4()));
            if fs::write(&tmp, session_cookies).is_ok() {
                temp_cookie_path = Some(tmp);
            }
        }
    } else {
        temp_cookie_path = snapshot_cookie_file(state, "probe_ck");
    }

    let mut raw_stdout = if let Some(ref ck) = temp_cookie_path {
        run_ytdlp_probe_cmd(state, ytdlp_path, url, referer, user_agent, Some(ck.as_path())).await
    } else {
        None
    };

    if let Some(tmp) = temp_cookie_path {
        let _ = fs::remove_file(tmp);
    }

    // Retry cleanly without cookies if rotated/stale browser cookies broke the probe
    if raw_stdout.is_none() {
        raw_stdout = run_ytdlp_probe_cmd(state, ytdlp_path, url, referer, user_agent, None).await;
    }

    let raw_stdout = raw_stdout?;
    let mut val: serde_json::Value = serde_json::from_slice(&raw_stdout).ok()?;

    let title = val
        .get("title")
        .and_then(|v| v.as_str())
        .unwrap_or("video")
        .to_string();
    let duration_secs = val.get("duration").and_then(|v| v.as_f64()).unwrap_or(0.0);
    let is_live = val.get("is_live").and_then(|v| v.as_bool()).unwrap_or(false);
    let total_bytes = estimate_ytdlp_filesize(&val);
    let ext = val
        .get("ext")
        .and_then(|v| v.as_str())
        .unwrap_or("mp4")
        .to_string();
    let uploader = val.get("uploader").and_then(|v| v.as_str()).unwrap_or("").to_string();
    let height = val.get("height").and_then(|v| v.as_u64()).unwrap_or(0);

    // Strip massive non-download fields (11MB+ automatic_captions!) before writing slim UTF-8 .info.json
    // so --load-info-json parses in milliseconds instead of seconds. Skip caching live HLS manifests.
    let info_json_path = if !is_live {
        if let Some(obj) = val.as_object_mut() {
            obj.remove("automatic_captions");
            obj.remove("subtitles");
            obj.remove("heatmap");
            obj.remove("thumbnails");
            obj.remove("comments");
        }
        let info_path = state
            .probe_cache_dir()
            .join(format!("info_{}.info.json", uuid::Uuid::new_v4()));
        match serde_json::to_vec(&val) {
            Ok(slim_bytes) if fs::write(&info_path, &slim_bytes).is_ok() => {
                Some(info_path.to_string_lossy().to_string())
            }
            _ => None,
        }
    } else {
        None
    };

    let mut parts = Vec::new();
    if is_live {
        parts.push("LIVE".to_string());
    }
    if height > 0 {
        parts.push(format!("{height}p"));
    }
    if !uploader.is_empty() {
        parts.push(uploader);
    }
    let safe_title = classify::sanitize_filename(&title);
    Some(ProbeResult {
        ok: true,
        title,
        category: "video".to_string(),
        ext: ext.clone(),
        filename: format!("{safe_title}.{ext}"),
        total_bytes,
        duration: if duration_secs > 0.0 {
            classify::format_duration(duration_secs)
        } else {
            String::new()
        },
        stream_info: parts.join(" • "),
        resumable: !is_live,
        final_url: url.to_string(),
        content_type: String::new(),
        disp_filename: String::new(),
        info_json_path,
    })
}

fn estimate_ytdlp_filesize(val: &serde_json::Value) -> u64 {
    if let Some(s) = val
        .get("filesize")
        .or_else(|| val.get("filesize_approx"))
        .and_then(|v| v.as_u64())
    {
        if s > 0 {
            return s;
        }
    }
    if let Some(arr) = val.get("requested_formats").and_then(|v| v.as_array()) {
        let sum: u64 = arr
            .iter()
            .filter_map(|f| {
                f.get("filesize")
                    .or_else(|| f.get("filesize_approx"))
                    .and_then(|v| v.as_u64())
            })
            .sum();
        if sum > 0 {
            return sum;
        }
    }
    0
}

pub fn spawn_download(state: Arc<AppState>, id: u64, is_resume: bool) {
    if let Some(prev) = state.clear_control(id) {
        prev.request_pause();
    }
    let ctrl = ControlHandle::new();
    state.set_control(id, ctrl.clone());

    let ts = now_ms();
    state.update_download_persist(id, |rec| {
        rec.status = "starting".to_string();
        rec.error.clear();
        rec.speed.clear();
        rec.eta.clear();
        if rec.started_at_ms == 0 || !is_resume {
            rec.started_at_ms = ts;
        }
        rec.finished_at_ms = 0;
    });

    let state_task = state.clone();
    let fut = async move {
        run_download_task(state_task.clone(), id, ctrl, is_resume).await;
        state_task.clear_control(id);
    };
    if let Ok(handle) = tokio::runtime::Handle::try_current() {
        handle.spawn(fut);
    } else {
        tauri::async_runtime::spawn(fut);
    }
}

fn should_use_ytdlp(rec: &DownloadRecord) -> bool {
    let url = rec.url.trim();
    if url.starts_with("data:") {
        return false;
    }
    if classify::has_dedicated_extractor(url) {
        let path_ext = classify::extract_ext_from_url(url, false);
        if let Some(cat) = classify::classify_ext(&path_ext) {
            if cat != "video" {
                return false;
            }
        }
        return true;
    }
    if matches!(rec.detected_ext.as_str(), "m3u8" | "mpd") {
        return true;
    }
    if rec.category == "video" {
        let direct_video_ext = matches!(
            rec.detected_ext.as_str(),
            "mp4" | "webm" | "mkv" | "mov" | "m4v" | "avi"
        );
        let media_ext = classify::extract_ext_from_url(&rec.media_url, true);
        let direct_media = matches!(
            media_ext.as_str(),
            "mp4" | "webm" | "mkv" | "mov" | "m4v" | "avi"
        );
        if !direct_video_ext && !direct_media {
            return true;
        }
    }
    false
}

async fn run_download_task(
    state: Arc<AppState>,
    id: u64,
    ctrl: Arc<ControlHandle>,
    is_resume: bool,
) {
    let Some(rec) = state.get_download(id) else {
        return;
    };

    let save_dir = if rec.save_folder.trim().is_empty() {
        PathBuf::from(state.get_settings().download_folder)
    } else {
        PathBuf::from(rec.save_folder.trim())
    };
    if let Err(e) = fs::create_dir_all(&save_dir) {
        mark_failed(&state, id, format!("Cannot create folder: {e}"));
        return;
    }

    if rec.url.trim().starts_with("data:") {
        handle_data_uri(&state, id, &rec, &save_dir).await;
        return;
    }

    if should_use_ytdlp(&rec) {
        run_ytdlp_download(&state, id, &rec, &save_dir, ctrl).await;
        return;
    }

    run_direct_http_download(&state, id, &rec, &save_dir, ctrl, is_resume).await;
}

async fn handle_data_uri(state: &Arc<AppState>, id: u64, rec: &DownloadRecord, save_dir: &Path) {
    let url = rec.url.trim();
    let Some((meta, payload)) = url.split_once(',') else {
        mark_failed(state, id, "Invalid data URI".to_string());
        return;
    };
    let bytes = if meta.to_lowercase().contains(";base64") {
        match base64::engine::general_purpose::STANDARD.decode(payload.trim()) {
            Ok(b) => b,
            Err(e) => {
                mark_failed(state, id, format!("Base64 decode failed: {e}"));
                return;
            }
        }
    } else {
        percent_decode(payload).into_bytes()
    };

    let (cat, src_ext) = classify::classify_media_url(url, "");
    let stem = classify::pick_direct_filename(&rec.custom_filename, &rec.page_title, "");
    let raw_path = ensure_unique_path(save_dir, &stem, &src_ext);

    if let Err(e) = fs::write(&raw_path, &bytes) {
        mark_failed(state, id, format!("Write failed: {e}"));
        return;
    }

    let final_path = maybe_convert_media(state, &raw_path, &cat, &src_ext, &rec.format).await;
    let size = fs::metadata(&final_path)
        .map(|m| m.len())
        .unwrap_or(bytes.len() as u64);
    mark_completed(state, id, final_path, size);
}

async fn run_direct_http_download(
    state: &Arc<AppState>,
    id: u64,
    rec: &DownloadRecord,
    save_dir: &Path,
    ctrl: Arc<ControlHandle>,
    is_resume: bool,
) {
    let orig_url = if !rec.media_url.trim().is_empty()
        && !classify::has_dedicated_extractor(&rec.url)
        && rec.category == "video"
    {
        rec.media_url.trim().to_string()
    } else {
        rec.url.trim().to_string()
    };
    let mut target_url = orig_url.clone();

    let client = &state.http_client;
    let orig_headers = build_request_headers(
        &state.data_dir,
        &orig_url,
        &rec.referer,
        &rec.user_agent,
        rec.incognito,
        &rec.session_cookies_txt,
    );

    // Use cached pre-probe metadata immediately (ZERO waiting on Start Download!)
    // Only adopt cached final_url when it stays on the same host (avoid stale signed CDN tokens / cross-host cookies).
    let cache_key = probe_cache_key(&rec.url, &rec.media_url, rec.incognito);
    let cached = state.get_cached_probe(&cache_key);

    let mut total_bytes = rec.total_bytes;
    let mut accept_ranges = rec.resumable;
    let mut content_type = String::new();
    let mut disp_filename: Option<String> = None;

    if let Some(p) = cached.filter(|p| p.ok && (!p.content_type.is_empty() || p.total_bytes > 0)) {
        if !p.final_url.is_empty() && urls_share_host(&orig_url, &p.final_url) {
            target_url = p.final_url;
        }
        if p.total_bytes > 0 {
            total_bytes = p.total_bytes;
        }
        accept_ranges = p.resumable;
        content_type = p.content_type;
        if !p.disp_filename.is_empty() {
            disp_filename = Some(p.disp_filename);
        }
    } else {
        let mut range_headers = orig_headers.clone();
        range_headers.insert(RANGE, HeaderValue::from_static("bytes=0-0"));
        if let Ok(probe_resp) = client
            .get(&orig_url)
            .headers(range_headers)
            .timeout(Duration::from_secs(12))
            .send()
            .await
        {
            if probe_resp.status().is_success() || probe_resp.status().as_u16() == 206 {
                let resolved = probe_resp.url().to_string();
                if urls_share_host(&orig_url, &resolved) {
                    target_url = resolved;
                }
                let hdrs = probe_resp.headers();
                if let Some(cr) = hdrs.get(CONTENT_RANGE).and_then(|v| v.to_str().ok()) {
                    if let Some(t) = parse_content_range_total(cr) {
                        total_bytes = t;
                    }
                } else if probe_resp.status().as_u16() == 200 {
                    if let Some(cl) = hdrs
                        .get(CONTENT_LENGTH)
                        .and_then(|v| v.to_str().ok())
                        .and_then(|s| s.parse::<u64>().ok())
                    {
                        total_bytes = cl;
                    }
                }
                accept_ranges = probe_resp.status().as_u16() == 206
                    || hdrs
                        .get(ACCEPT_RANGES)
                        .and_then(|v| v.to_str().ok())
                        .map(|s| s.to_lowercase().contains("bytes"))
                        .unwrap_or(false);
                content_type = hdrs
                    .get(CONTENT_TYPE)
                    .and_then(|v| v.to_str().ok())
                    .unwrap_or("")
                    .to_string();
                disp_filename = hdrs
                    .get(CONTENT_DISPOSITION)
                    .and_then(|v| v.to_str().ok())
                    .and_then(parse_content_disposition_filename);
            }
        }
    }

    // Build headers strictly for the final target_url being requested (never leak cross-host cookies)
    let headers = if target_url == orig_url {
        orig_headers.clone()
    } else {
        build_request_headers(
            &state.data_dir,
            &target_url,
            &rec.referer,
            &rec.user_agent,
            rec.incognito,
            &rec.session_cookies_txt,
        )
    };

    if content_type.to_lowercase().contains("text/html") && rec.detected_ext.is_empty() {
        run_ytdlp_download(state, id, rec, save_dir, ctrl).await;
        return;
    }

    let (mime_cat, mime_ext) = classify::classify_mime(&content_type);
    let mut src_ext = if !rec.detected_ext.is_empty() {
        rec.detected_ext.clone()
    } else {
        classify::extract_ext_from_url(&target_url, true)
    };
    if src_ext.is_empty() {
        src_ext = mime_ext;
    }

    let category = if !rec.category.is_empty() && rec.category != "unknown" {
        rec.category.clone()
    } else if mime_cat != "unknown" {
        mime_cat.to_string()
    } else {
        "file".to_string()
    };

    let dest_path = if is_resume && !rec.output_path.is_empty() {
        PathBuf::from(&rec.output_path)
    } else {
        let stem = if !rec.custom_filename.trim().is_empty() {
            let (s, e) = split_stem_ext(&rec.custom_filename);
            if src_ext.is_empty() && !e.is_empty() {
                src_ext = e;
            }
            s
        } else if let Some(dn) = disp_filename {
            let (s, e) = split_stem_ext(&dn);
            if !e.is_empty() {
                src_ext = e;
            }
            s
        } else {
            classify::pick_direct_filename(&rec.custom_filename, &rec.page_title, &target_url)
        };
        ensure_unique_path(save_dir, &stem, &src_ext)
    };

    let part_path = PathBuf::from(format!("{}.part", dest_path.to_string_lossy()));
    let meta_path = PathBuf::from(format!("{}.part.meta.json", dest_path.to_string_lossy()));

    let display_title = dest_path
        .file_name()
        .map(|s| s.to_string_lossy().to_string())
        .unwrap_or_else(|| rec.title.clone());

    // Scale segment count smartly by file size so small files don't waste TLS handshakes or hit CDN rate limits
    let max_by_size: u8 = if total_bytes < 2 * 1024 * 1024 {
        1
    } else if total_bytes < 10 * 1024 * 1024 {
        4
    } else if total_bytes < 50 * 1024 * 1024 {
        8
    } else {
        16
    };
    let segments = rec.segments.clamp(1, 16).min(max_by_size);
    let use_multi = accept_ranges && total_bytes >= 2 * 1024 * 1024 && segments > 1;

    state.update_download_persist(id, |r| {
        r.status = "downloading".to_string();
        r.title = display_title.clone();
        r.output_path = dest_path.to_string_lossy().to_string();
        r.total_bytes = total_bytes;
        r.resumable = accept_ranges;
        r.category = category.clone();
        r.stream_info = if use_multi {
            format!("Rust Native • {}x Parallel", segments)
        } else {
            "Rust Native HTTP".to_string()
        };
    });

    let mut result = if use_multi {
        download_multi_segment(
            state,
            id,
            &state.segment_client,
            &target_url,
            &headers,
            &part_path,
            &meta_path,
            total_bytes,
            segments,
            is_resume,
            ctrl.clone(),
        )
        .await
    } else {
        download_single_stream(
            state,
            id,
            client,
            &target_url,
            &headers,
            &part_path,
            total_bytes,
            accept_ranges,
            is_resume,
            ctrl.clone(),
        )
        .await
    };

    // Automatic single-stream fallback on original URL if CDN rejects/stalls parallel Range connections
    if use_multi
        && matches!(result, Err(TransferStop::Error(_)))
        && !ctrl.is_paused()
        && !ctrl.is_cancelled()
    {
        let _ = fs::remove_file(&meta_path);
        state.update_download_progress(id, |r| {
            r.stream_info = "Rust Native HTTP (Fallback)".to_string();
        });
        result = download_single_stream(
            state,
            id,
            client,
            &orig_url,
            &orig_headers,
            &part_path,
            total_bytes,
            accept_ranges,
            false,
            ctrl.clone(),
        )
        .await;
    } else if !use_multi
        && target_url != orig_url
        && matches!(result, Err(TransferStop::Error(_)))
        && !ctrl.is_paused()
        && !ctrl.is_cancelled()
    {
        result = download_single_stream(
            state,
            id,
            client,
            &orig_url,
            &orig_headers,
            &part_path,
            total_bytes,
            accept_ranges,
            false,
            ctrl.clone(),
        )
        .await;
    }

    match result {
        Ok(()) => {
            let _ = fs::remove_file(&meta_path);
            if let Err(e) = paths::replace_file(&part_path, &dest_path) {
                mark_failed(state, id, format!("Finalize file failed: {e}"));
                return;
            }
            let final_path =
                maybe_convert_media(state, &dest_path, &category, &src_ext, &rec.format).await;
            let size = fs::metadata(&final_path)
                .map(|m| m.len())
                .unwrap_or(total_bytes);
            mark_completed(state, id, final_path, size);
        }
        Err(TransferStop::Paused) => {
            let fin = now_ms();
            state.update_download_persist(id, |r| {
                r.status = "paused".to_string();
                r.speed.clear();
                r.eta.clear();
                r.resumable = true;
                r.finished_at_ms = fin;
            });
        }
        Err(TransferStop::Cancelled) => {
            let _ = fs::remove_file(&part_path);
            let _ = fs::remove_file(&meta_path);
            let fin = now_ms();
            state.update_download_persist(id, |r| {
                r.status = "cancelled".to_string();
                r.speed.clear();
                r.eta.clear();
                r.finished_at_ms = fin;
            });
        }
        Err(TransferStop::Error(msg)) => {
            mark_failed(state, id, msg);
        }
    }
}

enum TransferStop {
    Paused,
    Cancelled,
    Error(String),
}

#[allow(clippy::too_many_arguments)]
async fn download_multi_segment(
    state: &Arc<AppState>,
    id: u64,
    client: &reqwest::Client,
    url: &str,
    headers: &HeaderMap,
    part_path: &Path,
    meta_path: &Path,
    total_bytes: u64,
    segments_count: u8,
    is_resume: bool,
    ctrl: Arc<ControlHandle>,
) -> Result<(), TransferStop> {
    let mut segs: Vec<SegmentState> = Vec::new();
    let mut resumed_meta = false;

    if is_resume && part_path.is_file() && meta_path.is_file() {
        if let Ok(raw) = fs::read_to_string(meta_path) {
            if let Ok(meta) = serde_json::from_str::<PartMeta>(&raw) {
                if meta.total_bytes == total_bytes && !meta.segments.is_empty() {
                    segs = meta.segments;
                    resumed_meta = true;
                }
            }
        }
    }

    if !resumed_meta {
        let f = OpenOptions::new()
            .create(true)
            .write(true)
            .truncate(true)
            .open(part_path)
            .map_err(|e| TransferStop::Error(format!("Create part file failed: {e}")))?;
        f.set_len(total_bytes)
            .map_err(|e| TransferStop::Error(format!("Pre-allocate failed: {e}")))?;
        drop(f);

        let n = segments_count as u64;
        let chunk_size = total_bytes / n;
        for i in 0..n {
            let start = i * chunk_size;
            let end = if i == n - 1 {
                total_bytes - 1
            } else {
                (i + 1) * chunk_size - 1
            };
            segs.push(SegmentState {
                start,
                end,
                current: start,
            });
        }
    }

    let initial_done: u64 = segs.iter().map(|s| s.current.saturating_sub(s.start)).sum();
    let total_downloaded = Arc::new(AtomicU64::new(initial_done));
    let seg_progress: Arc<Vec<AtomicU64>> = Arc::new(
        segs.iter()
            .map(|s| AtomicU64::new(s.current))
            .collect(),
    );
    let seg_bounds: Vec<(u64, u64)> = segs.iter().map(|s| (s.start, s.end)).collect();

    let abort_flag = Arc::new(AtomicBool::new(false));
    let mut handles = Vec::new();
    for (idx, seg) in segs.into_iter().enumerate() {
        if seg.current > seg.end {
            continue;
        }
        let client_c = client.clone();
        let url_c = url.to_string();
        let headers_c = headers.clone();
        let part_c = part_path.to_path_buf();
        let ctrl_c = ctrl.clone();
        let abort_c = abort_flag.clone();
        let total_dl_c = total_downloaded.clone();
        let seg_prog_c = seg_progress.clone();

        handles.push(tokio::spawn(async move {
            let mut cur = seg.current;
            let end = seg.end;
            let mut raw_file = OpenOptions::new()
                .write(true)
                .open(&part_c)
                .map_err(|e| {
                    abort_c.store(true, Ordering::Relaxed);
                    TransferStop::Error(format!("Open part handle failed: {e}"))
                })?;
            raw_file
                .seek(SeekFrom::Start(cur))
                .map_err(|e| {
                    abort_c.store(true, Ordering::Relaxed);
                    TransferStop::Error(format!("Seek failed: {e}"))
                })?;
            let mut writer = BufWriter::with_capacity(256 * 1024, raw_file);

            let mut last_seg_err = String::new();
            for attempt in 0..3u8 {
                if cur > end {
                    break;
                }
                if ctrl_c.is_cancelled() {
                    return Err(TransferStop::Cancelled);
                }
                if ctrl_c.is_paused() {
                    let _ = writer.flush();
                    return Err(TransferStop::Paused);
                }
                if abort_c.load(Ordering::Relaxed) {
                    let _ = writer.flush();
                    return Err(TransferStop::Error("Aborted by sibling segment".to_string()));
                }
                if attempt > 0 {
                    tokio::time::sleep(Duration::from_millis(300 * attempt as u64)).await;
                    let _ = writer.flush();
                    let _ = writer.get_mut().seek(SeekFrom::Start(cur));
                }

                let mut req_headers = headers_c.clone();
                let range_val = format!("bytes={cur}-{end}");
                if let Ok(hv) = HeaderValue::from_str(&range_val) {
                    req_headers.insert(RANGE, hv);
                }

                let resp = match tokio::time::timeout(
                    Duration::from_secs(20),
                    client_c.get(&url_c).headers(req_headers).send(),
                )
                .await
                {
                    Ok(Ok(r)) => r,
                    Ok(Err(e)) => {
                        last_seg_err = format!("Segment request failed: {e}");
                        continue;
                    }
                    Err(_) => {
                        last_seg_err = "Segment connection timed out".to_string();
                        continue;
                    }
                };

                let code = resp.status().as_u16();
                if code != 206 {
                    // Server rejected partial range (e.g. 200, 403, 429, 503) -> abort all segments immediately for fast single-stream fallback!
                    abort_c.store(true, Ordering::Relaxed);
                    return Err(TransferStop::Error(format!(
                        "Server refused partial range (HTTP {})",
                        resp.status()
                    )));
                }

                let mut stream = resp.bytes_stream();
                let mut stream_err = false;
                loop {
                    if ctrl_c.is_cancelled() {
                        return Err(TransferStop::Cancelled);
                    }
                    if ctrl_c.is_paused() {
                        let _ = writer.flush();
                        return Err(TransferStop::Paused);
                    }
                    if abort_c.load(Ordering::Relaxed) {
                        let _ = writer.flush();
                        return Err(TransferStop::Error("Aborted by sibling segment".to_string()));
                    }
                    let next_item =
                        match tokio::time::timeout(Duration::from_secs(25), stream.next()).await {
                            Ok(item) => item,
                            Err(_) => {
                                last_seg_err = "Segment stalled (read timeout)".to_string();
                                stream_err = true;
                                break;
                            }
                        };
                    let Some(chunk_res) = next_item else {
                        break;
                    };
                    let chunk = match chunk_res {
                        Ok(c) => c,
                        Err(e) => {
                            last_seg_err = format!("Segment stream error: {e}");
                            stream_err = true;
                            break;
                        }
                    };
                    let remaining = (end + 1).saturating_sub(cur) as usize;
                    let write_len = chunk.len().min(remaining);
                    if write_len > 0 {
                        writer.write_all(&chunk[..write_len]).map_err(|e| {
                            abort_c.store(true, Ordering::Relaxed);
                            TransferStop::Error(format!("Disk write error: {e}"))
                        })?;
                        cur += write_len as u64;
                        seg_prog_c[idx].store(cur, Ordering::Relaxed);
                        total_dl_c.fetch_add(write_len as u64, Ordering::Relaxed);
                    }
                    if cur > end {
                        break;
                    }
                }

                if cur > end {
                    break;
                }
                if !stream_err {
                    last_seg_err = "Segment closed early before range end".to_string();
                }
            }

            writer.flush().map_err(|e| {
                abort_c.store(true, Ordering::Relaxed);
                TransferStop::Error(format!("Flush error: {e}"))
            })?;

            if cur <= end {
                abort_c.store(true, Ordering::Relaxed);
                return Err(TransferStop::Error(if last_seg_err.is_empty() {
                    "Incomplete segment".to_string()
                } else {
                    last_seg_err
                }));
            }
            Ok::<(), TransferStop>(())
        }));
    }

    let state_m = state.clone();
    let ctrl_m = ctrl.clone();
    let abort_m = abort_flag.clone();
    let total_dl_m = total_downloaded.clone();
    let seg_prog_m = seg_progress.clone();
    let seg_bounds_m = seg_bounds.clone();
    let meta_path_m = meta_path.to_path_buf();
    let url_m = url.to_string();
    let monitor_stop = Arc::new(AtomicBool::new(false));
    let monitor_stop_c = monitor_stop.clone();

    let monitor = tokio::spawn(async move {
        let mut last_bytes = total_dl_m.load(Ordering::Relaxed);
        let mut last_tick = Instant::now();
        let mut last_meta_save = Instant::now();

        while !monitor_stop_c.load(Ordering::Relaxed) {
            tokio::time::sleep(Duration::from_millis(120)).await;
            if monitor_stop_c.load(Ordering::Relaxed) || abort_m.load(Ordering::Relaxed) {
                break;
            }
            let cur_bytes = total_dl_m.load(Ordering::Relaxed);
            let elapsed = last_tick.elapsed().as_secs_f64().max(0.05);
            let bps = cur_bytes.saturating_sub(last_bytes) as f64 / elapsed;
            last_bytes = cur_bytes;
            last_tick = Instant::now();

            let pct = if total_bytes > 0 {
                (cur_bytes as f64 / total_bytes as f64 * 100.0).clamp(0.0, 99.9)
            } else {
                0.0
            };
            let speed_str = if bps > 1.0 {
                format!("{}/s", classify::format_bytes(bps as u64))
            } else {
                String::new()
            };
            let eta_str = if bps > 1.0 && total_bytes > cur_bytes {
                classify::format_duration((total_bytes - cur_bytes) as f64 / bps)
            } else {
                String::new()
            };

            state_m.update_download_progress(id, |r| {
                r.downloaded_bytes = cur_bytes;
                r.total_bytes = total_bytes;
                r.percent = pct;
                r.speed = speed_str;
                r.eta = eta_str;
            });

            if last_meta_save.elapsed() >= Duration::from_millis(600) {
                save_part_meta(&meta_path_m, &url_m, total_bytes, &seg_bounds_m, &seg_prog_m);
                last_meta_save = Instant::now();
            }

            if ctrl_m.is_paused() || ctrl_m.is_cancelled() {
                break;
            }
        }
    });

    let mut first_err: Option<TransferStop> = None;
    for h in handles {
        match h.await {
            Ok(Ok(())) => {}
            Ok(Err(e)) => {
                if first_err.is_none() {
                    first_err = Some(e);
                }
            }
            Err(e) => {
                if first_err.is_none() {
                    first_err = Some(TransferStop::Error(format!("Worker join error: {e}")));
                }
            }
        }
    }

    monitor_stop.store(true, Ordering::Relaxed);
    let _ = monitor.await;
    save_part_meta(meta_path, url, total_bytes, &seg_bounds, &seg_progress);

    if ctrl.is_cancelled() {
        return Err(TransferStop::Cancelled);
    }
    if ctrl.is_paused() {
        return Err(TransferStop::Paused);
    }
    if let Some(err) = first_err {
        return Err(err);
    }
    Ok(())
}

fn save_part_meta(
    meta_path: &Path,
    url: &str,
    total_bytes: u64,
    bounds: &[(u64, u64)],
    progress: &[AtomicU64],
) {
    let segments = bounds
        .iter()
        .enumerate()
        .map(|(i, &(start, end))| SegmentState {
            start,
            end,
            current: progress[i].load(Ordering::Relaxed),
        })
        .collect();
    let meta = PartMeta {
        url: url.to_string(),
        total_bytes,
        segments,
    };
    if let Ok(json) = serde_json::to_string(&meta) {
        let _ = fs::write(meta_path, json);
    }
}

#[allow(clippy::too_many_arguments)]
async fn download_single_stream(
    state: &Arc<AppState>,
    id: u64,
    client: &reqwest::Client,
    url: &str,
    headers: &HeaderMap,
    part_path: &Path,
    known_total: u64,
    accept_ranges: bool,
    is_resume: bool,
    ctrl: Arc<ControlHandle>,
) -> Result<(), TransferStop> {
    let existing_len = if is_resume && accept_ranges && part_path.is_file() {
        fs::metadata(part_path).map(|m| m.len()).unwrap_or(0)
    } else {
        0
    };

    let mut req_headers = headers.clone();
    if existing_len > 0 {
        if let Ok(hv) = HeaderValue::from_str(&format!("bytes={existing_len}-")) {
            req_headers.insert(RANGE, hv);
        }
    }

    let resp = tokio::time::timeout(
        Duration::from_secs(25),
        client.get(url).headers(req_headers).send(),
    )
    .await
    .map_err(|_| TransferStop::Error("Connection timed out".to_string()))?
    .map_err(|e| TransferStop::Error(format!("HTTP error: {e}")))?;

    if !(resp.status().is_success() || resp.status().as_u16() == 206) {
        return Err(TransferStop::Error(format!("HTTP status {}", resp.status())));
    }

    let appending = existing_len > 0 && resp.status().as_u16() == 206;
    let total_bytes = if appending {
        resp.headers()
            .get(CONTENT_RANGE)
            .and_then(|v| v.to_str().ok())
            .and_then(parse_content_range_total)
            .or_else(|| resp.content_length().map(|cl| cl + existing_len))
            .unwrap_or(known_total)
    } else {
        resp.content_length().unwrap_or(known_total)
    };

    let mut file = if appending {
        tokio::fs::OpenOptions::new()
            .append(true)
            .open(part_path)
            .await
            .map_err(|e| TransferStop::Error(format!("Open part failed: {e}")))?
    } else {
        tokio::fs::File::create(part_path)
            .await
            .map_err(|e| TransferStop::Error(format!("Create part failed: {e}")))?
    };

    let mut downloaded = if appending { existing_len } else { 0 };
    let mut last_bytes = downloaded;
    let mut last_emit = Instant::now();
    let mut emitted_first = false;
    let mut stream = resp.bytes_stream();

    loop {
        if ctrl.is_cancelled() {
            return Err(TransferStop::Cancelled);
        }
        if ctrl.is_paused() {
            let _ = file.flush().await;
            return Err(TransferStop::Paused);
        }
        let next_item = tokio::time::timeout(Duration::from_secs(30), stream.next())
            .await
            .map_err(|_| TransferStop::Error("Download stalled (read timeout)".to_string()))?;
        let Some(chunk_res) = next_item else {
            break;
        };
        let chunk = chunk_res.map_err(|e| TransferStop::Error(format!("Stream error: {e}")))?;
        file.write_all(&chunk)
            .await
            .map_err(|e| TransferStop::Error(format!("Disk write error: {e}")))?;
        downloaded += chunk.len() as u64;

        if !emitted_first || last_emit.elapsed() >= Duration::from_millis(120) {
            emitted_first = true;
            let elapsed = last_emit.elapsed().as_secs_f64().max(0.05);
            let bps = downloaded.saturating_sub(last_bytes) as f64 / elapsed;
            last_bytes = downloaded;
            last_emit = Instant::now();

            let pct = if total_bytes > 0 {
                (downloaded as f64 / total_bytes as f64 * 100.0).clamp(0.0, 99.9)
            } else {
                0.0
            };
            let speed = if bps > 1.0 {
                format!("{}/s", classify::format_bytes(bps as u64))
            } else {
                String::new()
            };
            let eta = if bps > 1.0 && total_bytes > downloaded {
                classify::format_duration((total_bytes - downloaded) as f64 / bps)
            } else {
                String::new()
            };
            state.update_download_progress(id, |r| {
                r.status = "downloading".to_string();
                r.downloaded_bytes = downloaded;
                r.total_bytes = total_bytes;
                r.percent = pct;
                r.speed = speed;
                r.eta = eta;
            });
        }
    }

    file.flush()
        .await
        .map_err(|e| TransferStop::Error(format!("Flush error: {e}")))?;
    Ok(())
}

async fn run_ytdlp_download(
    state: &Arc<AppState>,
    id: u64,
    rec: &DownloadRecord,
    save_dir: &Path,
    ctrl: Arc<ControlHandle>,
) {
    let mut ytdlp = tools::find_ytdlp(&state.data_dir);
    let mut ffmpeg_dir = tools::find_ffmpeg_dir(&state.data_dir);

    if ytdlp.is_none() || ffmpeg_dir.is_none() {
        state.update_download_persist(id, |r| {
            r.status = "preparing".to_string();
            r.stream_info = "Installing yt-dlp & FFmpeg engine...".to_string();
        });
        if let Err(err) = tools::ensure_tools_installed(state.clone(), false).await {
            mark_failed(state, id, format!("Engine setup failed: {err}"));
            return;
        }
        ytdlp = tools::find_ytdlp(&state.data_dir);
        ffmpeg_dir = tools::find_ffmpeg_dir(&state.data_dir);
    }

    let Some(ytdlp_path) = ytdlp else {
        mark_failed(state, id, "yt-dlp binary is unavailable".to_string());
        return;
    };

    let spec = classify::build_ytdlp_format_spec(&rec.quality, &rec.format);
    let out_tmpl = if !rec.custom_filename.trim().is_empty() {
        let stripped = strip_redundant_media_ext(&rec.custom_filename);
        let safe = classify::sanitize_filename(&stripped);
        save_dir.join(format!("{safe}.%(ext)s"))
    } else {
        save_dir.join("%(title).150B.%(ext)s")
    };

    state.update_download_persist(id, |r| {
        r.status = "preparing".to_string();
        r.resumable = true;
        r.stream_info = format!("Connecting • {} • {}", rec.quality, rec.format);
    });

    // Check if pre-probe already produced a slim .info.json -> skips webpage/JS challenge!
    // If background pre-probe is currently running, wait up to 10s (interruptible immediately)
    // instead of spawning a duplicate yt-dlp process that competes on cookies & CPU!
    let cache_key = probe_cache_key(&rec.url, &rec.media_url, rec.incognito);
    let mut cached_info_json = get_valid_cached_info(state, &cache_key);
    if cached_info_json.is_none() {
        let lock = state.get_probe_lock(&cache_key);
        if lock.try_lock().is_err() {
            state.update_download_progress(id, |r| {
                r.stream_info = format!("Reading video info... • {}", rec.quality);
            });
            let wait_start = Instant::now();
            while wait_start.elapsed() < Duration::from_secs(10) {
                if ctrl.is_cancelled() || ctrl.is_paused() {
                    break;
                }
                if let Some(p) = get_valid_cached_info(state, &cache_key) {
                    cached_info_json = Some(p);
                    break;
                }
                if lock.try_lock().is_ok() {
                    cached_info_json = get_valid_cached_info(state, &cache_key);
                    break;
                }
                tokio::time::sleep(Duration::from_millis(120)).await;
            }
        }
    }

    // Build cookie strategies using an ephemeral snapshot file so concurrent yt-dlp processes
    // NEVER lock or corrupt the live cookies.txt (and strict isolation for Incognito!).
    let mut cookie_modes: Vec<CookieMode> = Vec::new();
    let mut ephemeral_cookie_file: Option<PathBuf> = None;

    if rec.incognito {
        if !rec.session_cookies_txt.trim().is_empty() {
            let tmp_ck = state
                .probe_cache_dir()
                .join(format!("inc_dl_ck_{}_{}.txt", id, uuid::Uuid::new_v4()));
            if fs::write(&tmp_ck, &rec.session_cookies_txt).is_ok() {
                cookie_modes.push(CookieMode::File(tmp_ck.clone()));
                ephemeral_cookie_file = Some(tmp_ck);
            }
        }
        cookie_modes.push(CookieMode::None);
    } else {
        let browser_pref = rec.browser.trim().to_lowercase();
        if let Some(snap) = snapshot_cookie_file(state, &format!("dl_ck_{id}")) {
            cookie_modes.push(CookieMode::File(snap.clone()));
            ephemeral_cookie_file = Some(snap);
        }
        if browser_pref != "none" {
            if browser_pref.starts_with("auto") || browser_pref.is_empty() {
                if let Some(first_b) = paths::detect_browsers().into_iter().next() {
                    cookie_modes.push(CookieMode::Browser(first_b));
                }
            } else {
                cookie_modes.push(CookieMode::Browser(browser_pref));
            }
        }
        cookie_modes.push(CookieMode::None);
    }
    let ephemeral_incognito_cookie_file = ephemeral_cookie_file;

    let mut last_err = String::from("Download failed");
    let mut format_relaxed = false;
    let mut attempt_idx = 0usize;

    while attempt_idx < cookie_modes.len() {
        if ctrl.is_cancelled() || ctrl.is_paused() {
            break;
        }
        let mode = &cookie_modes[attempt_idx];
        let active_spec = if format_relaxed {
            classify::YtDlpFormatSpec {
                format_selector: "bestvideo+bestaudio/best".to_string(),
                merge_output: spec.merge_output.clone(),
                extract_audio: spec.extract_audio.clone(),
                format_sort: None,
            }
        } else {
            classify::YtDlpFormatSpec {
                format_selector: spec.format_selector.clone(),
                merge_output: spec.merge_output.clone(),
                extract_audio: spec.extract_audio.clone(),
                format_sort: spec.format_sort.clone(),
            }
        };

        let tried_cached_info = attempt_idx == 0 && cached_info_json.is_some();
        let use_info_json = if tried_cached_info {
            cached_info_json.as_deref()
        } else {
            None
        };

        match execute_ytdlp_once(
            state,
            id,
            rec,
            &ytdlp_path,
            ffmpeg_dir.as_deref(),
            &active_spec,
            &out_tmpl,
            mode,
            use_info_json,
            ctrl.clone(),
        )
        .await
        {
            Ok(final_path) => {
                cleanup_incognito_artifacts(
                    state,
                    &cache_key,
                    rec.incognito,
                    &ephemeral_incognito_cookie_file,
                );
                let size = fs::metadata(&final_path).map(|m| m.len()).unwrap_or(0);
                mark_completed(state, id, final_path, size);
                return;
            }
            Err(YtDlpStop::Paused) => {
                cleanup_incognito_artifacts(
                    state,
                    &cache_key,
                    rec.incognito,
                    &ephemeral_incognito_cookie_file,
                );
                let fin = now_ms();
                state.update_download_persist(id, |r| {
                    r.status = "paused".to_string();
                    r.speed.clear();
                    r.eta.clear();
                    r.finished_at_ms = fin;
                });
                return;
            }
            Err(YtDlpStop::Cancelled) => {
                cleanup_incognito_artifacts(
                    state,
                    &cache_key,
                    rec.incognito,
                    &ephemeral_incognito_cookie_file,
                );
                let fin = now_ms();
                state.update_download_persist(id, |r| {
                    r.status = "cancelled".to_string();
                    r.speed.clear();
                    r.eta.clear();
                    r.finished_at_ms = fin;
                });
                return;
            }
            Err(YtDlpStop::Error(err)) => {
                // If cached --load-info-json failed (e.g. expired stream URL), drop cache & retry same mode live!
                if tried_cached_info {
                    cached_info_json = None;
                    state.invalidate_cached_probe(&cache_key);
                    continue;
                }
                last_err = err.clone();
                let low = err.to_lowercase();
                if low.contains("requested format is not available") {
                    format_relaxed = true;
                }
                let retryable = low.contains("cookie")
                    || low.contains("sign in")
                    || low.contains("bot")
                    || low.contains("dpapi")
                    || low.contains("decrypt")
                    || low.contains("permission")
                    || low.contains("403")
                    || low.contains("requested format is not available");
                attempt_idx += 1;
                if !retryable || attempt_idx >= cookie_modes.len() {
                    break;
                }
            }
        }
    }

    if !ctrl.is_cancelled()
        && !ctrl.is_paused()
        && last_err
            .to_lowercase()
            .contains("requested format is not available")
    {
        let fallback_spec = classify::YtDlpFormatSpec {
            format_selector: "bestvideo+bestaudio/best".to_string(),
            merge_output: spec.merge_output.clone(),
            extract_audio: spec.extract_audio.clone(),
            format_sort: None,
        };
        if let Ok(final_path) = execute_ytdlp_once(
            state,
            id,
            rec,
            &ytdlp_path,
            ffmpeg_dir.as_deref(),
            &fallback_spec,
            &out_tmpl,
            &CookieMode::None,
            None,
            ctrl.clone(),
        )
        .await
        {
            cleanup_incognito_artifacts(
                state,
                &cache_key,
                rec.incognito,
                &ephemeral_incognito_cookie_file,
            );
            let size = fs::metadata(&final_path).map(|m| m.len()).unwrap_or(0);
            mark_completed(state, id, final_path, size);
            return;
        }
    }

    cleanup_incognito_artifacts(
        state,
        &cache_key,
        rec.incognito,
        &ephemeral_incognito_cookie_file,
    );

    let fin = now_ms();
    if ctrl.is_cancelled() {
        state.update_download_persist(id, |r| {
            r.status = "cancelled".to_string();
            r.speed.clear();
            r.eta.clear();
            r.finished_at_ms = fin;
        });
    } else if ctrl.is_paused() {
        state.update_download_persist(id, |r| {
            r.status = "paused".to_string();
            r.speed.clear();
            r.eta.clear();
            r.finished_at_ms = fin;
        });
    } else {
        mark_failed(state, id, last_err);
    }
}

fn cleanup_incognito_artifacts(
    state: &Arc<AppState>,
    cache_key: &str,
    incognito: bool,
    ephemeral_cookie: &Option<PathBuf>,
) {
    if let Some(p) = ephemeral_cookie {
        let _ = fs::remove_file(p);
    }
    if incognito {
        state.invalidate_cached_probe(cache_key);
    }
}

enum CookieMode {
    File(PathBuf),
    Browser(String),
    None,
}

enum YtDlpStop {
    Paused,
    Cancelled,
    Error(String),
}

#[allow(clippy::too_many_arguments)]
async fn execute_ytdlp_once(
    state: &Arc<AppState>,
    id: u64,
    rec: &DownloadRecord,
    ytdlp_path: &Path,
    ffmpeg_dir: Option<&Path>,
    spec: &classify::YtDlpFormatSpec,
    out_tmpl: &Path,
    cookie_mode: &CookieMode,
    cached_info_json: Option<&Path>,
    ctrl: Arc<ControlHandle>,
) -> Result<PathBuf, YtDlpStop> {
    let started_at = std::time::SystemTime::now();
    let final_marker_file = state
        .data_dir
        .join(format!("ytdlp_final_{}_{}.txt", id, uuid::Uuid::new_v4()));
    let _ = fs::remove_file(&final_marker_file);

    let conc_frags = rec.segments.clamp(4, 8).to_string();

    let mut cmd = tokio::process::Command::new(ytdlp_path);
    cmd.env("PYTHONUTF8", "1")
        .env("PYTHONIOENCODING", "utf-8")
        .env("PYTHONUNBUFFERED", "1");
    cmd.args([
        "--no-simulate",
        "--newline",
        "--progress",
        "--continue",
        "--no-playlist",
        "--color",
        "no_color",
        "--concurrent-fragments",
        &conc_frags,
        "--buffer-size",
        "64K",
        "--retries",
        "10",
        "--fragment-retries",
        "10",
        "--extractor-retries",
        "5",
        "--socket-timeout",
        "20",
        "-f",
        &spec.format_selector,
        "--progress-template",
        "download:IDM_PROG|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s",
        "--print",
        "after_move:IDM_FINAL|%(filepath)s",
    ]);
    cmd.args(["--print-to-file", "after_move:%(filepath)s"])
        .arg(&final_marker_file);

    apply_ytdlp_js_runtime_args(&mut cmd, &state.data_dir);

    if let Some(sort) = &spec.format_sort {
        cmd.args(["-S", sort]);
    }
    if let Some(ff) = ffmpeg_dir {
        cmd.arg("--ffmpeg-location").arg(ff);
    }
    if let Some(merge) = &spec.merge_output {
        cmd.args(["--merge-output-format", merge]);
    }
    if let Some(audio_fmt) = &spec.extract_audio {
        cmd.args(["-x", "--audio-format", audio_fmt, "--audio-quality", "0"]);
    }
    cmd.arg("-o").arg(out_tmpl);

    match cookie_mode {
        CookieMode::File(p) => {
            cmd.arg("--cookies").arg(p);
        }
        CookieMode::Browser(b) => {
            cmd.args(["--cookies-from-browser", b]);
        }
        CookieMode::None => {}
    }

    if !classify::is_youtube_host(rec.url.trim()) {
        if !rec.referer.trim().is_empty() {
            cmd.args(["--referer", rec.referer.trim()]);
        }
        if !rec.user_agent.trim().is_empty() {
            cmd.args(["--user-agent", rec.user_agent.trim()]);
        }
    }

    if let Some(info_path) = cached_info_json {
        cmd.arg("--load-info-json").arg(info_path);
    } else {
        cmd.arg(rec.url.trim());
    }

    cmd.stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    #[cfg(windows)]
    cmd.creation_flags(paths::CREATE_NO_WINDOW);

    let mut child = cmd
        .spawn()
        .map_err(|e| YtDlpStop::Error(format!("Failed to launch yt-dlp: {e}")))?;

    if let Some(pid) = child.id() {
        ctrl.set_child_pid(pid);
    }

    let stdout = child.stdout.take();
    let stderr = child.stderr.take();

    let final_path = Arc::new(std::sync::Mutex::new(String::new()));
    let error_lines = Arc::new(std::sync::Mutex::new(Vec::<String>::new()));
    let stream_label = format!("{} • {}", rec.quality, rec.format);

    let fp_out = final_path.clone();
    let state_out = state.clone();
    let label_out = stream_label.clone();
    let stdout_task = tokio::spawn(async move {
        let Some(out) = stdout else { return };
        let mut reader = BufReader::new(out);
        let mut buf = Vec::with_capacity(512);
        let mut last_emit = Instant::now();
        let mut emitted_first = false;
        loop {
            buf.clear();
            match reader.read_until(b'\n', &mut buf).await {
                Ok(0) | Err(_) => break,
                Ok(_) => {}
            }
            let line = String::from_utf8_lossy(&buf);
            let t = line.trim();
            if t.is_empty() {
                continue;
            }
            handle_ytdlp_output_line(
                t,
                id,
                &state_out,
                &fp_out,
                &label_out,
                &mut last_emit,
                &mut emitted_first,
            );
        }
    });

    let err_vec = error_lines.clone();
    let fp_err = final_path.clone();
    let state_err = state.clone();
    let label_err = stream_label;
    let stderr_task = tokio::spawn(async move {
        let Some(err) = stderr else { return };
        let mut reader = BufReader::new(err);
        let mut buf = Vec::with_capacity(512);
        let mut last_emit = Instant::now();
        let mut emitted_first = false;
        loop {
            buf.clear();
            match reader.read_until(b'\n', &mut buf).await {
                Ok(0) | Err(_) => break,
                Ok(_) => {}
            }
            let line = String::from_utf8_lossy(&buf);
            let t = line.trim();
            if t.is_empty() {
                continue;
            }
            handle_ytdlp_output_line(
                t,
                id,
                &state_err,
                &fp_err,
                &label_err,
                &mut last_emit,
                &mut emitted_first,
            );
            if let Ok(mut g) = err_vec.lock() {
                g.push(t.to_string());
                if g.len() > 25 {
                    g.remove(0);
                }
            }
        }
    });

    let status = child
        .wait()
        .await
        .map_err(|e| YtDlpStop::Error(format!("Wait error: {e}")))?;
    ctrl.clear_child_pid();
    let _ = stdout_task.await;
    let _ = stderr_task.await;

    let marker_path_str = read_last_existing_path_from_marker(&final_marker_file);
    let _ = fs::remove_file(&final_marker_file);

    if ctrl.is_cancelled() {
        return Err(YtDlpStop::Cancelled);
    }
    if ctrl.is_paused() {
        return Err(YtDlpStop::Paused);
    }

    if status.success() {
        if let Some(p) = marker_path_str {
            return Ok(p);
        }
        let captured = final_path.lock().map(|g| g.clone()).unwrap_or_default();
        if !captured.is_empty() && Path::new(&captured).is_file() {
            return Ok(PathBuf::from(captured));
        }
        if let Some(save_dir) = out_tmpl.parent() {
            if let Some(found) = find_newest_downloaded_file(save_dir, started_at) {
                return Ok(found);
            }
        }
        return Ok(PathBuf::from(captured));
    }

    let err_msg = error_lines
        .lock()
        .ok()
        .and_then(|lines| {
            lines
                .iter()
                .rev()
                .find(|l| l.contains("ERROR:"))
                .or_else(|| lines.last())
                .cloned()
        })
        .unwrap_or_else(|| format!("yt-dlp exited with status {}", status));

    Err(YtDlpStop::Error(err_msg))
}

fn handle_ytdlp_output_line(
    t: &str,
    id: u64,
    state: &Arc<AppState>,
    final_path: &Arc<std::sync::Mutex<String>>,
    stream_label: &str,
    last_emit: &mut Instant,
    emitted_first: &mut bool,
) {
    if let Some(rest) = t.strip_prefix("IDM_FINAL|") {
        let p = rest.trim().to_string();
        if !p.is_empty() {
            if let Ok(mut guard) = final_path.lock() {
                *guard = p.clone();
            }
            let fname = Path::new(&p)
                .file_name()
                .map(|n| n.to_string_lossy().to_string())
                .unwrap_or_default();
            if !fname.is_empty() {
                state.update_download_progress(id, |r| {
                    r.title = fname;
                    r.output_path = p;
                });
            }
        }
        return;
    }

    if let Some(rest) = t.strip_prefix("IDM_PROG|") {
        if *emitted_first && last_emit.elapsed() < Duration::from_millis(120) {
            return;
        }
        *emitted_first = true;
        *last_emit = Instant::now();
        let cols: Vec<&str> = rest.split('|').collect();
        if cols.len() >= 5 {
            let dl = parse_f64_or_zero(cols[0]) as u64;
            let tot_raw = parse_f64_or_zero(cols[1]) as u64;
            let est_raw = parse_f64_or_zero(cols[2]) as u64;
            let tot = if tot_raw > 0 { tot_raw } else { est_raw };
            let spd = parse_f64_or_zero(cols[3]);
            let eta = parse_f64_or_zero(cols[4]);
            let pct = if tot > 0 {
                (dl as f64 / tot as f64 * 100.0).clamp(0.0, 99.9)
            } else {
                0.0
            };
            let speed_str = if spd > 1.0 {
                format!("{}/s", classify::format_bytes(spd as u64))
            } else {
                String::new()
            };
            let eta_str = if eta > 0.0 {
                classify::format_duration(eta)
            } else {
                String::new()
            };
            state.update_download_progress(id, |r| {
                r.status = "downloading".to_string();
                r.stream_info = stream_label.to_string();
                r.downloaded_bytes = dl;
                if tot > 0 {
                    r.total_bytes = tot;
                }
                r.percent = pct;
                r.speed = speed_str;
                r.eta = eta_str;
            });
        }
        return;
    }

    if t.starts_with("[Merger]") || t.starts_with("[ExtractAudio]") {
        state.update_download_progress(id, |r| {
            r.status = "merging".to_string();
            r.percent = r.percent.max(99.0);
            r.speed.clear();
            r.eta.clear();
        });
        if let Some(dest) = extract_quoted_path(t).or_else(|| {
            t.strip_prefix("[ExtractAudio] Destination:")
                .map(|s| s.trim().to_string())
        }) {
            if !dest.is_empty() {
                if let Ok(mut guard) = final_path.lock() {
                    *guard = dest;
                }
            }
        }
        return;
    }

    if let Some(dest) = t.strip_prefix("[download] Destination:") {
        let p = dest.trim().to_string();
        if let Ok(mut guard) = final_path.lock() {
            if guard.is_empty() {
                *guard = p.clone();
            }
        }
        if let Some(fname) = Path::new(&p).file_name() {
            let title = fname.to_string_lossy().to_string();
            state.update_download_progress(id, |r| {
                r.status = "downloading".to_string();
                r.stream_info = stream_label.to_string();
                r.title = title;
            });
        }
        return;
    }

    if let Some(rest) = t.strip_prefix("[download] ") {
        if let Some(p) = rest.strip_suffix(" has already been downloaded") {
            if let Ok(mut guard) = final_path.lock() {
                *guard = p.trim().to_string();
            }
            return;
        }
        // Fallback parser for standard yt-dlp percent / HLS fragment lines
        if *emitted_first && last_emit.elapsed() < Duration::from_millis(120) {
            return;
        }
        if let Some(pct_idx) = rest.find('%') {
            let num_part = rest[..pct_idx].trim();
            if let Ok(pct) = num_part.parse::<f64>() {
                *emitted_first = true;
                *last_emit = Instant::now();
                let spd = rest
                    .split(" at ")
                    .nth(1)
                    .and_then(|s| s.split_whitespace().next())
                    .filter(|s| *s != "Unknown")
                    .unwrap_or("")
                    .to_string();
                let eta = rest
                    .split(" ETA ")
                    .nth(1)
                    .and_then(|s| s.split_whitespace().next())
                    .filter(|s| *s != "Unknown")
                    .unwrap_or("")
                    .to_string();
                state.update_download_progress(id, |r| {
                    r.status = "downloading".to_string();
                    r.stream_info = stream_label.to_string();
                    r.percent = pct.clamp(0.0, 99.9);
                    if !spd.is_empty() {
                        r.speed = spd;
                    }
                    if !eta.is_empty() {
                        r.eta = eta;
                    }
                });
                return;
            }
        }
        if let Some(frag_idx) = rest.find("(frag ") {
            let frag_part = &rest[frag_idx + 6..];
            if let Some(end_paren) = frag_part.find(')') {
                if let Some((cur_s, tot_s)) = frag_part[..end_paren].split_once('/') {
                    if let (Ok(c), Ok(tot)) = (cur_s.trim().parse::<f64>(), tot_s.trim().parse::<f64>()) {
                        if tot > 0.0 {
                            *emitted_first = true;
                            *last_emit = Instant::now();
                            let pct = (c / tot * 100.0).clamp(0.0, 99.9);
                            state.update_download_progress(id, |r| {
                                r.status = "downloading".to_string();
                                r.stream_info = format!("{} • Frag {}/{}", stream_label, c as u64, tot as u64);
                                r.percent = pct;
                            });
                        }
                    }
                }
            }
        }
    }
}

fn parse_f64_or_zero(s: &str) -> f64 {
    let t = s.trim();
    if t.is_empty() || t == "NA" || t == "None" {
        0.0
    } else {
        t.parse::<f64>().unwrap_or(0.0)
    }
}

fn extract_quoted_path(line: &str) -> Option<String> {
    let first = line.find('"')?;
    let rest = &line[first + 1..];
    let second = rest.rfind('"')?;
    let val = rest[..second].trim();
    if val.is_empty() {
        None
    } else {
        Some(val.to_string())
    }
}

async fn maybe_convert_media(
    state: &Arc<AppState>,
    src_path: &Path,
    category: &str,
    src_ext: &str,
    requested_format: &str,
) -> PathBuf {
    let f = requested_format.trim();
    if f.is_empty() || f.eq_ignore_ascii_case("Original") {
        return src_path.to_path_buf();
    }

    let target_ext = classify::normalize_output_ext(category, f, src_ext);
    let current_ext = src_path
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or(src_ext)
        .to_lowercase();

    if target_ext.is_empty() || target_ext == current_ext {
        return src_path.to_path_buf();
    }

    if category == "image" && current_ext != "svg" {
        let src = src_path.to_path_buf();
        let target_ext_c = target_ext.clone();
        let converted = tokio::task::spawn_blocking(move || convert_image_file(&src, &target_ext_c))
            .await
            .ok()
            .and_then(|r| r.ok());
        if let Some(new_path) = converted {
            let _ = fs::remove_file(src_path);
            return new_path;
        }
    } else if category == "audio" {
        if let Some(ffmpeg) = tools::find_ffmpeg_exe(&state.data_dir) {
            let stem = src_path
                .file_stem()
                .map(|s| s.to_string_lossy().to_string())
                .unwrap_or_else(|| "audio".to_string());
            let parent = src_path.parent().unwrap_or_else(|| Path::new("."));
            let dst = ensure_unique_path(parent, &stem, &target_ext);
            let mut cmd = tokio::process::Command::new(ffmpeg);
            cmd.arg("-y").arg("-i").arg(src_path).arg(&dst);
            cmd.stdout(Stdio::null()).stderr(Stdio::null());
            #[cfg(windows)]
            cmd.creation_flags(paths::CREATE_NO_WINDOW);
            if let Ok(st) = cmd.status().await {
                if st.success() && dst.is_file() {
                    let _ = fs::remove_file(src_path);
                    return dst;
                }
            }
        }
    }

    src_path.to_path_buf()
}

fn convert_image_file(src_path: &Path, target_ext: &str) -> Result<PathBuf, String> {
    let fmt = match target_ext {
        "png" => image::ImageFormat::Png,
        "jpg" | "jpeg" => image::ImageFormat::Jpeg,
        "webp" => image::ImageFormat::WebP,
        "bmp" => image::ImageFormat::Bmp,
        "ico" => image::ImageFormat::Ico,
        "gif" => image::ImageFormat::Gif,
        _ => return Err("Unsupported target format".to_string()),
    };

    let img = image::open(src_path).map_err(|e| format!("Decode image failed: {e}"))?;
    let parent = src_path.parent().unwrap_or_else(|| Path::new("."));
    let stem = src_path
        .file_stem()
        .map(|s| s.to_string_lossy().to_string())
        .unwrap_or_else(|| "image".to_string());
    let dst = ensure_unique_path(parent, &stem, target_ext);

    match fmt {
        image::ImageFormat::Jpeg => {
            img.to_rgb8()
                .save_with_format(&dst, fmt)
                .map_err(|e| format!("Save JPG failed: {e}"))?;
        }
        image::ImageFormat::Ico => {
            let resized = if img.width() > 256 || img.height() > 256 {
                img.resize(256, 256, image::imageops::FilterType::Lanczos3)
            } else {
                img
            };
            resized
                .save_with_format(&dst, fmt)
                .map_err(|e| format!("Save ICO failed: {e}"))?;
        }
        _ => {
            img.save_with_format(&dst, fmt)
                .map_err(|e| format!("Save image failed: {e}"))?;
        }
    }
    Ok(dst)
}

fn read_last_existing_path_from_marker(marker_file: &Path) -> Option<PathBuf> {
    let raw = fs::read_to_string(marker_file).ok()?;
    let mut fallback_non_empty: Option<PathBuf> = None;
    for line in raw.lines().rev() {
        let cleaned = line.trim().trim_start_matches('\u{feff}');
        if cleaned.is_empty() {
            continue;
        }
        let p = PathBuf::from(cleaned);
        if p.is_file() {
            return Some(p);
        }
        if fallback_non_empty.is_none() {
            fallback_non_empty = Some(p);
        }
    }
    fallback_non_empty.filter(|p| p.exists())
}

fn find_newest_downloaded_file(
    save_dir: &Path,
    started_at: std::time::SystemTime,
) -> Option<PathBuf> {
    let cutoff = started_at
        .checked_sub(Duration::from_secs(3))
        .unwrap_or(std::time::UNIX_EPOCH);
    let entries = fs::read_dir(save_dir).ok()?;
    let mut best: Option<(std::time::SystemTime, PathBuf)> = None;
    for entry in entries.flatten() {
        let path = entry.path();
        if !path.is_file() {
            continue;
        }
        let name = path
            .file_name()
            .map(|n| n.to_string_lossy().to_lowercase())
            .unwrap_or_default();
        if name.ends_with(".part")
            || name.ends_with(".ytdl")
            || name.ends_with(".tmp")
            || name.ends_with(".meta.json")
        {
            continue;
        }
        let Ok(meta) = entry.metadata() else { continue };
        let Ok(modified) = meta.modified() else { continue };
        if modified < cutoff {
            continue;
        }
        if best.as_ref().map(|(t, _)| modified > *t).unwrap_or(true) {
            best = Some((modified, path));
        }
    }
    best.map(|(_, p)| p)
}

fn mark_completed(state: &Arc<AppState>, id: u64, final_path: PathBuf, size_bytes: u64) {
    let out_str = if final_path.exists() {
        paths::normalize_path_string(&final_path)
    } else {
        final_path.to_string_lossy().to_string()
    };
    let final_title = Path::new(&out_str)
        .file_name()
        .map(|n| n.to_string_lossy().to_string())
        .filter(|s| !s.is_empty());
    let fin = now_ms();

    let updated = state.update_download_persist(id, |r| {
        r.status = "completed".to_string();
        r.percent = 100.0;
        r.speed.clear();
        r.eta.clear();
        r.finished_at_ms = fin;
        if !out_str.is_empty() {
            r.output_path = out_str.clone();
        }
        if let Some(t) = &final_title {
            r.title = t.clone();
        }
        if size_bytes > 0 {
            r.total_bytes = size_bytes;
            r.downloaded_bytes = size_bytes;
        }
    });

    if let Some(rec) = updated {
        // Respect Incognito privacy: never record incognito downloads into persistent history.json
        if !rec.incognito {
            state.add_history_entry(HistoryEntry {
                id: uuid::Uuid::new_v4().to_string(),
                url: rec.url.clone(),
                title: rec.title.clone(),
                time: chrono::Local::now().format("%Y-%m-%d %H:%M").to_string(),
                quality: rec.quality.clone(),
                format: rec.format.clone(),
                category: rec.category.clone(),
                output_path: rec.output_path.clone(),
                size_bytes: if size_bytes > 0 {
                    size_bytes
                } else {
                    rec.total_bytes
                },
            });
        }
        state.emit_ui("download:completed", rec);
    }
}

fn mark_failed(state: &Arc<AppState>, id: u64, err: String) {
    let fin = now_ms();
    state.update_download_persist(id, |r| {
        r.status = "error".to_string();
        r.error = err;
        r.speed.clear();
        r.eta.clear();
        r.finished_at_ms = fin;
    });
}
