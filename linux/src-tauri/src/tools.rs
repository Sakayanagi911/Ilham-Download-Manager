use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::Arc;
use std::time::{Duration, Instant};

use futures_util::StreamExt;
use tokio::io::AsyncWriteExt;

use crate::models::{APP_VERSION, ToolsStatus};
use crate::paths;
use crate::state::AppState;

const YTDLP_URL: &str = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux";
const DENO_URL: &str = "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip";
const FFMPEG_URLS: &[&str] = &[
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz",
    "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz",
];

pub fn find_ytdlp(data_dir: &Path) -> Option<PathBuf> {
    let managed = paths::managed_bin_dir(data_dir).join("yt-dlp");
    if managed.is_file() {
        return Some(managed);
    }
    let exe_dir = paths::exe_dir();
    let bundled_bin = exe_dir.join("bin").join("yt-dlp");
    if bundled_bin.is_file() {
        return Some(bundled_bin);
    }
    let bundled_root = exe_dir.join("yt-dlp");
    if bundled_root.is_file() {
        return Some(bundled_root);
    }
    which::which("yt-dlp").ok()
}

pub fn find_ffmpeg_dir(data_dir: &Path) -> Option<PathBuf> {
    let managed = paths::managed_bin_dir(data_dir);
    if managed.join("ffmpeg").is_file() {
        return Some(managed);
    }
    let exe_dir = paths::exe_dir();
    let bundled_bin = exe_dir.join("bin");
    if bundled_bin.join("ffmpeg").is_file() {
        return Some(bundled_bin);
    }
    if exe_dir.join("ffmpeg").is_file() {
        return Some(exe_dir);
    }
    which::which("ffmpeg")
        .ok()
        .and_then(|p| p.parent().map(|d| d.to_path_buf()))
}

pub fn find_ffmpeg_exe(data_dir: &Path) -> Option<PathBuf> {
    find_ffmpeg_dir(data_dir).map(|d| d.join("ffmpeg"))
}

/// Detect installed JS runtimes (`deno`, `node`, `bun`, `quickjs`) for yt-dlp's YouTube EJS solver.
pub fn find_js_runtimes(data_dir: &Path) -> Vec<String> {
    let mut out = Vec::new();
    let managed_deno = paths::managed_bin_dir(data_dir).join("deno");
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
        let part = bin_dir.join("yt-dlp.part");
        let dest = bin_dir.join("yt-dlp");

        if let Err(err) = stream_to_file(&client, YTDLP_URL, &part, |ratio| {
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
            let err = "Downloaded yt-dlp binary appears incomplete".to_string();
            mark_tools_error(&state, &err);
            return Err(err);
        }

        paths::set_executable(&part);
        if let Err(e) = paths::replace_file(&part, &dest) {
            let _ = fs::remove_file(&part);
            let err = format!("Failed to save yt-dlp: {e}");
            mark_tools_error(&state, &err);
            return Err(err);
        }
        paths::set_executable(&dest);
    }

    if need_ffmpeg {
        let base_start = if need_ytdlp { 35.0 } else { 0.0 };
        let span = if need_ytdlp { 55.0 } else { 88.0 };
        update_progress("downloading_ffmpeg", base_start);
        let tar_part = bin_dir.join("ffmpeg.tar.xz.part");

        let mut downloaded = false;
        let mut last_err = String::new();
        for url in FFMPEG_URLS {
            match stream_to_file(&client, url, &tar_part, |ratio| {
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
                    let _ = fs::remove_file(&tar_part);
                }
            }
        }

        if !downloaded {
            let err = format!("Failed to download FFmpeg: {last_err}");
            mark_tools_error(&state, &err);
            return Err(err);
        }

        update_progress("extracting_ffmpeg", 92.0);
        let tar_clone = tar_part.clone();
        let bin_clone = bin_dir.clone();
        let extract_res =
            tokio::task::spawn_blocking(move || extract_ffmpeg_tar_xz(&tar_clone, &bin_clone))
                .await
                .map_err(|e| format!("Extraction join error: {e}"))
                .and_then(|r| r);

        let _ = fs::remove_file(&tar_part);
        if let Err(err) = extract_res {
            mark_tools_error(&state, &err);
            return Err(err);
        }
    }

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

fn extract_ffmpeg_tar_xz(tar_path: &Path, bin_dir: &Path) -> Result<(), String> {
    let tmp_dir = bin_dir.join(".fftmp");
    let _ = fs::remove_dir_all(&tmp_dir);
    fs::create_dir_all(&tmp_dir).map_err(|e| format!("Create temp dir failed: {e}"))?;

    let status = Command::new("tar")
        .arg("-xf")
        .arg(tar_path)
        .arg("-C")
        .arg(&tmp_dir)
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .status()
        .map_err(|e| format!("tar execution failed: {e}"))?;

    if !status.success() {
        let _ = fs::remove_dir_all(&tmp_dir);
        return Err(format!("tar extraction exited with status {status}"));
    }

    let mut found_ffmpeg = false;
    let mut stack = vec![tmp_dir.clone()];
    while let Some(dir) = stack.pop() {
        let Ok(entries) = fs::read_dir(&dir) else {
            continue;
        };
        for entry in entries.flatten() {
            let p = entry.path();
            if p.is_dir() {
                stack.push(p);
                continue;
            }
            let Some(fname) = p.file_name().and_then(|n| n.to_str()) else {
                continue;
            };
            if matches!(fname, "ffmpeg" | "ffprobe") {
                if fname == "ffmpeg" {
                    found_ffmpeg = true;
                }
                let dst = bin_dir.join(fname);
                paths::replace_file(&p, &dst)
                    .map_err(|e| format!("Install {fname} failed: {e}"))?;
                paths::set_executable(&dst);
            }
        }
    }

    let _ = fs::remove_dir_all(&tmp_dir);
    if !found_ffmpeg {
        return Err("ffmpeg binary not found inside archive".to_string());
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
        if name.rsplit('/').next().map(|n| n == "deno").unwrap_or(false) {
            let part_out = bin_dir.join("deno.part");
            let final_out = bin_dir.join("deno");
            let mut out_file =
                fs::File::create(&part_out).map_err(|e| format!("Create deno failed: {e}"))?;
            io::copy(&mut entry, &mut out_file)
                .map_err(|e| format!("Extract deno failed: {e}"))?;
            drop(out_file);
            paths::set_executable(&part_out);
            paths::replace_file(&part_out, &final_out)
                .map_err(|e| format!("Install deno failed: {e}"))?;
            paths::set_executable(&final_out);
            return Ok(());
        }
    }
    Err("deno binary not found inside archive".to_string())
}
