use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::{Duration, Instant};

use futures_util::StreamExt;
use tokio::io::AsyncWriteExt;

use crate::models::{APP_VERSION, ToolsStatus};
use crate::paths;
use crate::state::AppState;

const YTDLP_URL: &str = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe";
const DENO_URL: &str = "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip";
const FFMPEG_URLS: &[&str] = &[
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl-shared.zip",
    "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl-shared.zip",
];

pub fn find_ytdlp(data_dir: &Path) -> Option<PathBuf> {
    let managed = paths::managed_bin_dir(data_dir).join("yt-dlp.exe");
    if managed.is_file() {
        return Some(managed);
    }
    let exe_dir = paths::exe_dir();
    let bundled_bin = exe_dir.join("bin").join("yt-dlp.exe");
    if bundled_bin.is_file() {
        return Some(bundled_bin);
    }
    let bundled_root = exe_dir.join("yt-dlp.exe");
    if bundled_root.is_file() {
        return Some(bundled_root);
    }
    which::which("yt-dlp").ok()
}

pub fn find_ffmpeg_dir(data_dir: &Path) -> Option<PathBuf> {
    let managed = paths::managed_bin_dir(data_dir);
    if managed.join("ffmpeg.exe").is_file() {
        return Some(managed);
    }
    let exe_dir = paths::exe_dir();
    let bundled_bin = exe_dir.join("bin");
    if bundled_bin.join("ffmpeg.exe").is_file() {
        return Some(bundled_bin);
    }
    if exe_dir.join("ffmpeg.exe").is_file() {
        return Some(exe_dir);
    }
    which::which("ffmpeg")
        .ok()
        .and_then(|p| p.parent().map(|d| d.to_path_buf()))
}

pub fn find_ffmpeg_exe(data_dir: &Path) -> Option<PathBuf> {
    find_ffmpeg_dir(data_dir).map(|d| d.join("ffmpeg.exe"))
}

/// Detect installed JS runtimes (`deno`, `node`, `bun`, `quickjs`) for yt-dlp's YouTube EJS solver.
/// Returns arguments formatted for `--js-runtimes` (e.g., `deno:C:\...\deno.exe`, `node`).
pub fn find_js_runtimes(data_dir: &Path) -> Vec<String> {
    let mut out = Vec::new();
    let managed_deno = paths::managed_bin_dir(data_dir).join("deno.exe");
    if managed_deno.is_file() {
        out.push(format!("deno:{}", managed_deno.to_string_lossy()));
    } else if which::which("deno").is_ok() {
        out.push("deno".to_string());
    }
    for rt in ["node", "bun", "quickjs"] {
        if which::which(rt).is_ok() {
            out.push(rt.to_string());
        }
    }
    out
}

pub fn refresh_tools_status(state: &Arc<AppState>) -> ToolsStatus {
    let cur = state.get_tools_status();
    let ytdlp = find_ytdlp(&state.data_dir);
    let ffmpeg = find_ffmpeg_dir(&state.data_dir);
    let mut next = ToolsStatus {
        ytdlp_ready: ytdlp.is_some(),
        ytdlp_path: ytdlp.map(|p| p.to_string_lossy().to_string()),
        ffmpeg_ready: ffmpeg.is_some(),
        ffmpeg_path: ffmpeg.map(|p| p.to_string_lossy().to_string()),
        installing: cur.installing,
        stage: cur.stage,
        percent: cur.percent,
        error: cur.error,
    };
    if !next.installing {
        if next.ytdlp_ready && next.ffmpeg_ready {
            next.stage = "ready".to_string();
            next.percent = 100.0;
            next.error = None;
        } else if next.stage != "error" {
            next.stage = "missing".to_string();
            next.percent = 0.0;
        }
    }
    state.set_tools_status(next.clone());
    next
}

pub async fn ensure_tools_installed(
    state: Arc<AppState>,
    force_update: bool,
) -> Result<ToolsStatus, String> {
    let _guard = state.tools_lock.lock().await;

    let need_ytdlp = force_update || find_ytdlp(&state.data_dir).is_none();
    let need_ffmpeg = force_update || find_ffmpeg_dir(&state.data_dir).is_none();
    let need_deno = find_js_runtimes(&state.data_dir).is_empty();

    if !need_ytdlp && !need_ffmpeg && !need_deno {
        return Ok(refresh_tools_status(&state));
    }

    let bin_dir = paths::managed_bin_dir(&state.data_dir);
    let _ = fs::create_dir_all(&bin_dir);

    let client = reqwest::Client::builder()
        .user_agent(format!("IlhamDownloadManager/{APP_VERSION}"))
        .connect_timeout(Duration::from_secs(20))
        .timeout(Duration::from_secs(600))
        .build()
        .map_err(|e| format!("HTTP client error: {e}"))?;

    let update_progress = |stage: &str, pct: f64| {
        let mut st = state.get_tools_status();
        st.installing = true;
        st.stage = stage.to_string();
        st.percent = pct.clamp(0.0, 100.0);
        st.error = None;
        state.set_tools_status(st);
    };

    if need_ytdlp {
        let base_start = 0.0;
        let span = if need_ffmpeg { 35.0 } else { 95.0 };
        update_progress("downloading_ytdlp", base_start);
        let part = bin_dir.join("yt-dlp.exe.part");
        let dest = bin_dir.join("yt-dlp.exe");

        if let Err(err) =
            stream_to_file(&client, YTDLP_URL, &part, |ratio| {
                update_progress("downloading_ytdlp", base_start + ratio * span);
            })
            .await
        {
            let _ = fs::remove_file(&part);
            mark_tools_error(&state, &err);
            return Err(err);
        }

        let size = fs::metadata(&part).map(|m| m.len()).unwrap_or(0);
        if size < 1_000_000 {
            let _ = fs::remove_file(&part);
            let err = "Downloaded yt-dlp.exe appears incomplete".to_string();
            mark_tools_error(&state, &err);
            return Err(err);
        }

        if let Err(e) = paths::replace_file(&part, &dest) {
            let _ = fs::remove_file(&part);
            let err = format!("Failed to save yt-dlp.exe: {e}");
            mark_tools_error(&state, &err);
            return Err(err);
        }
    }

    if need_ffmpeg {
        let base_start = if need_ytdlp { 35.0 } else { 0.0 };
        let span = if need_ytdlp { 55.0 } else { 88.0 };
        update_progress("downloading_ffmpeg", base_start);
        let zip_part = bin_dir.join("ffmpeg.zip.part");

        let mut downloaded = false;
        let mut last_err = String::new();
        for url in FFMPEG_URLS {
            match stream_to_file(&client, url, &zip_part, |ratio| {
                update_progress("downloading_ffmpeg", base_start + ratio * span);
            })
            .await
            {
                Ok(()) => {
                    downloaded = true;
                    break;
                }
                Err(e) => {
                    last_err = e;
                    let _ = fs::remove_file(&zip_part);
                }
            }
        }

        if !downloaded {
            let err = format!("Failed to download FFmpeg: {last_err}");
            mark_tools_error(&state, &err);
            return Err(err);
        }

        update_progress("extracting_ffmpeg", 92.0);
        let zip_clone = zip_part.clone();
        let bin_clone = bin_dir.clone();
        let extract_res =
            tokio::task::spawn_blocking(move || extract_ffmpeg_zip(&zip_clone, &bin_clone))
                .await
                .map_err(|e| format!("Extraction join error: {e}"))
                .and_then(|r| r);

        let _ = fs::remove_file(&zip_part);
        if let Err(err) = extract_res {
            mark_tools_error(&state, &err);
            return Err(err);
        }
    }

    // Only download Deno JS runtime if the user doesn't already have node/deno/bun/quickjs installed
    if need_deno {
        update_progress("downloading_ytdlp", 95.0);
        let deno_zip = bin_dir.join("deno.zip.part");
        if stream_to_file(&client, DENO_URL, &deno_zip, |_| {}).await.is_ok() {
            let zc = deno_zip.clone();
            let bc = bin_dir.clone();
            let _ = tokio::task::spawn_blocking(move || extract_deno_zip(&zc, &bc)).await;
        }
        let _ = fs::remove_file(&deno_zip);
    }

    let ytdlp = find_ytdlp(&state.data_dir);
    let ffmpeg = find_ffmpeg_dir(&state.data_dir);
    let ready_status = ToolsStatus {
        ytdlp_ready: ytdlp.is_some(),
        ytdlp_path: ytdlp.map(|p| p.to_string_lossy().to_string()),
        ffmpeg_ready: ffmpeg.is_some(),
        ffmpeg_path: ffmpeg.map(|p| p.to_string_lossy().to_string()),
        installing: false,
        stage: "ready".to_string(),
        percent: 100.0,
        error: None,
    };
    state.set_tools_status(ready_status.clone());
    Ok(ready_status)
}

fn mark_tools_error(state: &Arc<AppState>, err: &str) {
    let ytdlp = find_ytdlp(&state.data_dir);
    let ffmpeg = find_ffmpeg_dir(&state.data_dir);
    state.set_tools_status(ToolsStatus {
        ytdlp_ready: ytdlp.is_some(),
        ytdlp_path: ytdlp.map(|p| p.to_string_lossy().to_string()),
        ffmpeg_ready: ffmpeg.is_some(),
        ffmpeg_path: ffmpeg.map(|p| p.to_string_lossy().to_string()),
        installing: false,
        stage: "error".to_string(),
        percent: 0.0,
        error: Some(err.to_string()),
    });
}

async fn stream_to_file<F>(
    client: &reqwest::Client,
    url: &str,
    dest: &Path,
    mut on_progress: F,
) -> Result<(), String>
where
    F: FnMut(f64),
{
    let resp = client
        .get(url)
        .send()
        .await
        .map_err(|e| format!("Request failed: {e}"))?;

    if !resp.status().is_success() {
        return Err(format!("HTTP status {}", resp.status()));
    }

    let total = resp.content_length().unwrap_or(0);
    let mut file = tokio::fs::File::create(dest)
        .await
        .map_err(|e| format!("Cannot create file: {e}"))?;

    let mut stream = resp.bytes_stream();
    let mut downloaded = 0u64;
    let mut last_emit = Instant::now();

    while let Some(chunk_res) = stream.next().await {
        let chunk = chunk_res.map_err(|e| format!("Download stream error: {e}"))?;
        file.write_all(&chunk)
            .await
            .map_err(|e| format!("Write error: {e}"))?;
        downloaded += chunk.len() as u64;
        if total > 0 && last_emit.elapsed() >= Duration::from_millis(180) {
            on_progress((downloaded as f64 / total as f64).clamp(0.0, 1.0));
            last_emit = Instant::now();
        }
    }
    file.flush()
        .await
        .map_err(|e| format!("Flush error: {e}"))?;
    on_progress(1.0);
    Ok(())
}

fn extract_ffmpeg_zip(zip_path: &Path, bin_dir: &Path) -> Result<(), String> {
    let f = fs::File::open(zip_path).map_err(|e| format!("Open FFmpeg zip failed: {e}"))?;
    let mut archive =
        zip::ZipArchive::new(f).map_err(|e| format!("Invalid FFmpeg zip archive: {e}"))?;

    let mut found_ffmpeg = false;
    for i in 0..archive.len() {
        let mut entry = archive
            .by_index(i)
            .map_err(|e| format!("Zip entry read error: {e}"))?;
        if entry.is_dir() {
            continue;
        }
        let name = entry.name().replace('\\', "/");
        if !name.to_lowercase().contains("/bin/") {
            continue;
        }
        let Some(fname) = name.rsplit('/').next() else {
            continue;
        };
        let low = fname.to_lowercase();
        let wanted = low == "ffmpeg.exe" || low == "ffprobe.exe" || low.ends_with(".dll");
        if !wanted {
            continue;
        }
        if low == "ffmpeg.exe" {
            found_ffmpeg = true;
        }
        let part_out = bin_dir.join(format!("{fname}.part"));
        let final_out = bin_dir.join(fname);
        let mut out_file = fs::File::create(&part_out)
            .map_err(|e| format!("Create extracted file {fname} failed: {e}"))?;
        io::copy(&mut entry, &mut out_file)
            .map_err(|e| format!("Extract {fname} failed: {e}"))?;
        drop(out_file);
        paths::replace_file(&part_out, &final_out)
            .map_err(|e| format!("Install {fname} failed: {e}"))?;
    }

    if !found_ffmpeg {
        return Err("ffmpeg.exe not found inside archive".to_string());
    }
    Ok(())
}

fn extract_deno_zip(zip_path: &Path, bin_dir: &Path) -> Result<(), String> {
    let f = fs::File::open(zip_path).map_err(|e| format!("Open Deno zip failed: {e}"))?;
    let mut archive =
        zip::ZipArchive::new(f).map_err(|e| format!("Invalid Deno zip archive: {e}"))?;

    for i in 0..archive.len() {
        let mut entry = archive
            .by_index(i)
            .map_err(|e| format!("Deno zip entry error: {e}"))?;
        if entry.is_dir() {
            continue;
        }
        let name = entry.name().replace('\\', "/");
        if name.rsplit('/').next().map(|n| n.eq_ignore_ascii_case("deno.exe")).unwrap_or(false) {
            let part_out = bin_dir.join("deno.exe.part");
            let final_out = bin_dir.join("deno.exe");
            let mut out_file = fs::File::create(&part_out)
                .map_err(|e| format!("Create deno.exe failed: {e}"))?;
            io::copy(&mut entry, &mut out_file)
                .map_err(|e| format!("Extract deno.exe failed: {e}"))?;
            drop(out_file);
            paths::replace_file(&part_out, &final_out)
                .map_err(|e| format!("Install deno.exe failed: {e}"))?;
            return Ok(());
        }
    }
    Err("deno.exe not found inside archive".to_string())
}
