use std::sync::Arc;

use axum::extract::{Path as AxumPath, State};
use axum::http::{HeaderValue, Request, StatusCode};
use axum::middleware::{self, Next};
use axum::response::Response;
use axum::routing::{delete, get, post};
use axum::{Json, Router};
use serde_json::{json, Value};
use tower_http::cors::CorsLayer;

use crate::classify;
use crate::downloader;
use crate::models::{APP_VERSION, DownloadRecord, DownloadRequest, PromptPayload};
use crate::paths;
use crate::state::{now_ms, AppState};
use crate::tools;

async fn private_network_headers(req: Request<axum::body::Body>, next: Next) -> Response {
    let mut resp = next.run(req).await;
    resp.headers_mut().insert(
        "access-control-allow-private-network",
        HeaderValue::from_static("true"),
    );
    resp
}

pub fn build_router(state: Arc<AppState>) -> Router {
    Router::new()
        .route("/", get(handle_root))
        .route("/health", get(handle_health))
        .route("/wakeup", post(handle_wakeup))
        .route("/sync-cookies", post(handle_sync_cookies))
        .route("/download", post(handle_download))
        .route("/pause/:id", post(handle_pause))
        .route("/resume/:id", post(handle_resume))
        .route("/cancel/:id", post(handle_cancel))
        .route("/remove/:id", delete(handle_remove).post(handle_remove))
        .route("/clear-completed", post(handle_clear_completed))
        .route("/status", get(handle_status))
        .route("/status/:id", get(handle_status_one))
        .route("/settings", get(handle_get_settings).post(handle_post_settings))
        .route("/history", get(handle_get_history).delete(handle_clear_history))
        .route("/history/:id", delete(handle_delete_history))
        .route("/tools/status", get(handle_tools_status))
        .route("/tools/setup", post(handle_tools_setup))
        .layer(middleware::from_fn(private_network_headers))
        .layer(CorsLayer::permissive())
        .with_state(state)
}

pub async fn start_server(state: Arc<AppState>, port: u16) {
    let app = build_router(state);
    let addr = format!("127.0.0.1:{port}");
    let Ok(listener) = tokio::net::TcpListener::bind(&addr).await else {
        return;
    };
    let _ = axum::serve(listener, app).await;
}

async fn handle_root() -> Json<Value> {
    Json(json!({
        "ok": true,
        "app": "Ilham Download Manager",
        "version": APP_VERSION,
        "engine": "rust-tauri"
    }))
}

fn to_extension_record(mut rec: DownloadRecord) -> DownloadRecord {
    rec.status = match rec.status.as_str() {
        "completed" => "complete".to_string(),
        "starting" | "preparing" => "fetching_info".to_string(),
        "merging" => "processing".to_string(),
        other => other.to_string(),
    };
    rec.percent = (rec.percent * 10.0).round() / 10.0;
    rec
}

async fn handle_health(State(state): State<Arc<AppState>>) -> Json<Value> {
    let t = state.get_tools_status();
    let s = state.get_settings();
    let (cookies_synced, cookies_count) = paths::cookies_status(&state.data_dir);
    Json(json!({
        "status": "ok",
        "ok": true,
        "app": "Ilham Download Manager",
        "version": APP_VERSION,
        "engine": "rust-tauri",
        "ytdlp_ready": t.ytdlp_ready,
        "ffmpeg_ready": t.ffmpeg_ready,
        "language": s.language,
        "sound_enabled": s.sound_enabled,
        "cookies_synced": cookies_synced,
        "cookies_count": cookies_count
    }))
}

async fn handle_wakeup(State(state): State<Arc<AppState>>) -> Json<Value> {
    state.wake_main_window();
    Json(json!({ "ok": true }))
}

async fn handle_sync_cookies(
    State(state): State<Arc<AppState>>,
    Json(body): Json<Value>,
) -> Json<Value> {
    let raw = body
        .get("cookies_txt")
        .and_then(|v| v.as_str())
        .unwrap_or("");
    let count = paths::write_cookies_txt(&state.data_dir, raw);
    if count > 0 {
        state.emit_ui("cookies:updated", json!({ "synced": true, "count": count }));
    }
    Json(json!({ "success": count > 0, "ok": true, "count": count }))
}

async fn handle_download(
    State(state): State<Arc<AppState>>,
    Json(req): Json<DownloadRequest>,
) -> (StatusCode, Json<Value>) {
    let url = req.url.trim().to_string();
    if url.is_empty() {
        return (
            StatusCode::BAD_REQUEST,
            Json(json!({ "error": "Missing url" })),
        );
    }

    let is_incognito = req.incognito;
    let session_cookies_txt = if is_incognito {
        req.cookies_txt.clone().unwrap_or_default()
    } else {
        if let Some(cookies) = &req.cookies_txt {
            if !cookies.trim().is_empty() {
                let count = paths::write_cookies_txt(&state.data_dir, cookies);
                if count > 0 {
                    state.emit_ui("cookies:updated", json!({ "synced": true, "count": count }));
                }
            }
        }
        String::new()
    };

    let settings = state.get_settings();
    let (detected_cat, detected_ext_auto) = classify::classify_media_url(&url, &req.media_url);

    let is_dedicated = classify::has_dedicated_extractor(&url);
    let mut category = if is_dedicated && detected_cat == "video" {
        "video".to_string()
    } else if !req.media_category.trim().is_empty() && req.media_category != "unknown" {
        req.media_category.trim().to_lowercase()
    } else if detected_cat != "unknown" {
        detected_cat
    } else {
        "video".to_string()
    };

    let detected_ext = if !req.detected_ext.trim().is_empty() {
        req.detected_ext.trim().trim_start_matches('.').to_lowercase()
    } else {
        detected_ext_auto
    };
    if category == "unknown" {
        category = "video".to_string();
    }

    let quality = if req.quality.trim().is_empty() {
        settings.resolution.clone()
    } else {
        classify::quality_to_label(&req.quality)
    };
    let format = if req.format.trim().is_empty() {
        if category == "video" {
            settings.format.clone()
        } else {
            "Original".to_string()
        }
    } else if category == "video" {
        classify::format_to_label(&req.format)
    } else {
        req.format.trim().to_string()
    };
    let browser = if is_incognito {
        "None".to_string()
    } else {
        req.browser
            .clone()
            .filter(|s| !s.trim().is_empty())
            .unwrap_or_else(|| settings.browser.clone())
    };
    let save_folder = req
        .save_folder
        .clone()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| settings.download_folder.clone());

    let title = if !req.custom_filename.trim().is_empty() {
        req.custom_filename.trim().to_string()
    } else if !req.page_title.trim().is_empty() {
        req.page_title.trim().to_string()
    } else {
        classify::pick_direct_filename("", "", &url)
    };

    let category_locked = !req.media_category.trim().is_empty()
        && req.media_category != "unknown"
        && (!is_dedicated || category == "video");

    let initial_status = if settings.auto_open_idm {
        "awaiting_confirm"
    } else {
        "queued"
    };

    let rec = state.insert_download(DownloadRecord {
        id: 0,
        url: url.clone(),
        media_url: req.media_url.clone(),
        title,
        page_title: req.page_title.clone(),
        referer: req.referer.clone(),
        user_agent: req.user_agent.clone(),
        quality: quality.clone(),
        format: format.clone(),
        browser: browser.clone(),
        save_folder: save_folder.clone(),
        custom_filename: req.custom_filename.clone(),
        category: category.clone(),
        detected_ext: detected_ext.clone(),
        category_locked,
        status: initial_status.to_string(),
        percent: 0.0,
        speed: String::new(),
        eta: String::new(),
        downloaded_bytes: 0,
        total_bytes: 0,
        stream_info: String::new(),
        error: String::new(),
        output_path: String::new(),
        resumable: false,
        segments: settings.segments,
        created_at: String::new(),
        incognito: is_incognito,
        started_at_ms: 0,
        finished_at_ms: 0,
        session_cookies_txt: session_cookies_txt.clone(),
    });

    if settings.auto_open_idm {
        // Kick off background pre-probe IMMEDIATELY so metadata finishes before user clicks Start Download!
        let st_probe = state.clone();
        let url_p = url.clone();
        let media_p = req.media_url.clone();
        let title_p = req.page_title.clone();
        let ref_p = req.referer.clone();
        let ua_p = req.user_agent.clone();
        let sc_p = session_cookies_txt;
        tokio::spawn(async move {
            let _ = downloader::probe_resource_cached(
                &st_probe,
                &url_p,
                &media_p,
                &title_p,
                &ref_p,
                &ua_p,
                is_incognito,
                &sc_p,
            )
            .await;
        });

        state.wake_main_window();
        state.emit_ui(
            "idm:open-prompt",
            PromptPayload {
                download_id: Some(rec.id),
                url,
                media_url: req.media_url,
                page_title: req.page_title,
                referer: req.referer,
                user_agent: req.user_agent,
                quality,
                format,
                browser,
                save_folder,
                custom_filename: req.custom_filename,
                media_category: category,
                detected_ext,
                category_locked,
                incognito: is_incognito,
            },
        );
    } else {
        downloader::spawn_download(state.clone(), rec.id, false);
    }

    (
        StatusCode::OK,
        Json(json!({
            "success": true,
            "ok": true,
            "status": initial_status,
            "id": rec.id,
            "download_id": rec.id,
            "message": if settings.auto_open_idm {
                "Waiting for confirmation in Ilham Download Manager"
            } else {
                "Download started in Ilham Download Manager"
            },
            "download": to_extension_record(rec)
        })),
    )
}

async fn handle_pause(
    State(state): State<Arc<AppState>>,
    AxumPath(id): AxumPath<u64>,
) -> Json<Value> {
    if let Some(ctrl) = state.get_control(id) {
        ctrl.request_pause();
    }
    let fin = now_ms();
    state.update_download_persist(id, |r| {
        if matches!(
            r.status.as_str(),
            "downloading" | "starting" | "queued" | "preparing" | "merging"
        ) {
            r.status = "paused".to_string();
            r.speed.clear();
            r.eta.clear();
            r.finished_at_ms = fin;
        }
    });
    Json(json!({ "success": true, "ok": true, "id": id }))
}

async fn handle_resume(
    State(state): State<Arc<AppState>>,
    AxumPath(id): AxumPath<u64>,
    body: Option<Json<Value>>,
) -> Json<Value> {
    let is_incognito = state.get_download(id).map(|r| r.incognito).unwrap_or(false);
    if let Some(Json(v)) = body {
        if let Some(raw) = v.get("cookies_txt").and_then(|c| c.as_str()) {
            if !raw.trim().is_empty() {
                if is_incognito {
                    state.update_download_progress(id, |r| {
                        r.session_cookies_txt = raw.to_string();
                    });
                } else {
                    let count = paths::write_cookies_txt(&state.data_dir, raw);
                    if count > 0 {
                        state.emit_ui("cookies:updated", json!({ "synced": true, "count": count }));
                    }
                }
            }
        }
    }
    if state.get_download(id).is_some() {
        downloader::spawn_download(state.clone(), id, true);
        Json(json!({ "success": true, "ok": true, "id": id }))
    } else {
        Json(json!({ "success": false, "ok": false, "error": "Not found" }))
    }
}

async fn handle_cancel(
    State(state): State<Arc<AppState>>,
    AxumPath(id): AxumPath<u64>,
) -> Json<Value> {
    if let Some(ctrl) = state.get_control(id) {
        ctrl.request_cancel();
    }
    let fin = now_ms();
    state.update_download_persist(id, |r| {
        r.status = "cancelled".to_string();
        r.speed.clear();
        r.eta.clear();
        r.finished_at_ms = fin;
    });
    Json(json!({ "success": true, "ok": true, "id": id }))
}

async fn handle_remove(
    State(state): State<Arc<AppState>>,
    AxumPath(id): AxumPath<u64>,
) -> Json<Value> {
    let removed = state.remove_download(id);
    Json(json!({ "success": removed, "ok": removed, "id": id }))
}

async fn handle_clear_completed(State(state): State<Arc<AppState>>) -> Json<Value> {
    let removed = state.clear_completed();
    Json(json!({ "success": true, "ok": true, "removed": removed }))
}

async fn handle_status(State(state): State<Arc<AppState>>) -> Json<Value> {
    let mut downloads: Vec<DownloadRecord> = state
        .list_downloads()
        .into_iter()
        .map(to_extension_record)
        .collect();
    downloads.reverse();
    Json(json!(downloads))
}

async fn handle_status_one(
    State(state): State<Arc<AppState>>,
    AxumPath(id): AxumPath<u64>,
) -> (StatusCode, Json<Value>) {
    if let Some(rec) = state.get_download(id) {
        (StatusCode::OK, Json(json!(to_extension_record(rec))))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({ "error": "Not found" })))
    }
}

async fn handle_get_settings(State(state): State<Arc<AppState>>) -> Json<Value> {
    let (cookies_synced, cookies_count) = paths::cookies_status(&state.data_dir);
    Json(json!({
        "settings": state.get_settings(),
        "launch_on_startup": paths::get_windows_startup_enabled(),
        "browsers": paths::detect_browsers(),
        "cookies_synced": cookies_synced,
        "cookies_count": cookies_count,
        "version": APP_VERSION
    }))
}

async fn handle_post_settings(
    State(state): State<Arc<AppState>>,
    Json(body): Json<Value>,
) -> Json<Value> {
    let mut cur = state.get_settings();
    let src = body.get("settings").unwrap_or(&body);

    if let Some(v) = src.get("download_folder").and_then(|v| v.as_str()) {
        cur.download_folder = v.to_string();
    }
    if let Some(v) = src.get("browser").and_then(|v| v.as_str()) {
        cur.browser = v.to_string();
    }
    if let Some(v) = src.get("resolution").and_then(|v| v.as_str()) {
        cur.resolution = v.to_string();
    }
    if let Some(v) = src.get("format").and_then(|v| v.as_str()) {
        cur.format = v.to_string();
    }
    if let Some(v) = src.get("theme").and_then(|v| v.as_str()) {
        cur.theme = v.to_string();
    }
    if let Some(v) = src.get("language").and_then(|v| v.as_str()) {
        cur.language = v.to_string();
    }
    if let Some(v) = src.get("minimize_to_tray").and_then(|v| v.as_bool()) {
        cur.minimize_to_tray = v;
    }
    if let Some(v) = src.get("sound_enabled").and_then(|v| v.as_bool()) {
        cur.sound_enabled = v;
    }
    if let Some(v) = src.get("save_history").and_then(|v| v.as_bool()) {
        cur.save_history = v;
    }
    if let Some(v) = src.get("auto_open_idm").and_then(|v| v.as_bool()) {
        cur.auto_open_idm = v;
    }
    if let Some(v) = src.get("segments").and_then(|v| v.as_u64()) {
        cur.segments = (v as u8).clamp(1, 16);
    }
    if let Some(startup) = body
        .get("launch_on_startup")
        .or_else(|| src.get("launch_on_startup"))
        .and_then(|v| v.as_bool())
    {
        paths::set_windows_startup(startup);
    }

    let saved = state.update_settings(cur);
    Json(json!({ "ok": true, "settings": saved }))
}

async fn handle_get_history(State(state): State<Arc<AppState>>) -> Json<Value> {
    Json(json!({ "history": state.list_history() }))
}

async fn handle_clear_history(State(state): State<Arc<AppState>>) -> Json<Value> {
    state.clear_history();
    Json(json!({ "ok": true }))
}

async fn handle_delete_history(
    State(state): State<Arc<AppState>>,
    AxumPath(id): AxumPath<String>,
) -> Json<Value> {
    let removed = state.delete_history_entry(&id);
    Json(json!({ "ok": true, "removed": removed }))
}

async fn handle_tools_status(State(state): State<Arc<AppState>>) -> Json<Value> {
    Json(json!(tools::refresh_tools_status(&state)))
}

async fn handle_tools_setup(
    State(state): State<Arc<AppState>>,
    body: Option<Json<Value>>,
) -> Json<Value> {
    let force = body
        .and_then(|Json(v)| v.get("force").and_then(|b| b.as_bool()))
        .unwrap_or(false);
    let st = state.clone();
    tokio::spawn(async move {
        let _ = tools::ensure_tools_installed(st, force).await;
    });
    Json(json!({ "ok": true, "started": true }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn test_api_health_settings_prompt_and_remove() {
        let tmp_dir = std::env::temp_dir().join(format!("idm_test_{}", uuid::Uuid::new_v4()));
        let state = AppState::new(tmp_dir.clone());
        let app = build_router(state.clone());

        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let addr = listener.local_addr().unwrap();
        let srv = tokio::spawn(async move {
            let _ = axum::serve(listener, app).await;
        });

        let base = format!("http://{addr}");
        let client = reqwest::Client::new();

        let health: Value = client
            .get(format!("{base}/health"))
            .send()
            .await
            .unwrap()
            .json()
            .await
            .unwrap();
        assert_eq!(health["status"], "ok");
        assert_eq!(health["version"], APP_VERSION);
        assert_eq!(health["engine"], "rust-tauri");
        assert_eq!(health["language"], "en");

        let updated: Value = client
            .post(format!("{base}/settings"))
            .json(&json!({ "language": "id", "segments": 12 }))
            .send()
            .await
            .unwrap()
            .json()
            .await
            .unwrap();
        assert_eq!(updated["settings"]["language"], "id");
        assert_eq!(updated["settings"]["segments"], 12);

        let dl: Value = client
            .post(format!("{base}/download"))
            .json(&json!({
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "page_title": "Test Video"
            }))
            .send()
            .await
            .unwrap()
            .json()
            .await
            .unwrap();
        assert_eq!(dl["success"], true);
        assert_eq!(dl["status"], "awaiting_confirm");
        let dl_id = dl["download_id"].as_u64().unwrap();

        let status_list: Value = client
            .get(format!("{base}/status"))
            .send()
            .await
            .unwrap()
            .json()
            .await
            .unwrap();
        assert!(status_list.is_array());
        assert_eq!(status_list.as_array().unwrap().len(), 1);

        let rem: Value = client
            .delete(format!("{base}/remove/{dl_id}"))
            .send()
            .await
            .unwrap()
            .json()
            .await
            .unwrap();
        assert_eq!(rem["ok"], true);
        assert!(state.list_downloads().is_empty());

        srv.abort();
        let _ = std::fs::remove_dir_all(&tmp_dir);
    }

    #[tokio::test]
    async fn test_spawn_download_incognito_timer_and_preprobe() {
        let tmp_dir = std::env::temp_dir().join(format!("idm_dl_test_{}", uuid::Uuid::new_v4()));
        let save_dir = tmp_dir.join("downloads");
        std::fs::create_dir_all(&save_dir).unwrap();

        let payload = vec![0x5Au8; 16 * 1024];
        let payload_c = payload.clone();
        let file_app = Router::new().route(
            "/sample.bin",
            get(move || {
                let bytes = payload_c.clone();
                async move { bytes }
            }),
        );
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let addr = listener.local_addr().unwrap();
        let srv = tokio::spawn(async move {
            let _ = axum::serve(listener, file_app).await;
        });

        let state = AppState::new(tmp_dir.clone());
        let target_url = format!("http://{addr}/sample.bin");

        // Pre-probe caches metadata before download starts
        let probed = downloader::probe_resource_cached(
            &state,
            &target_url,
            "",
            "",
            "",
            "",
            true,
            "",
        )
        .await;
        assert!(probed.ok);
        assert_eq!(probed.total_bytes, (16 * 1024) as u64);

        let rec = state.insert_download(DownloadRecord {
            id: 0,
            url: target_url,
            media_url: String::new(),
            title: "placeholder".to_string(),
            page_title: String::new(),
            referer: String::new(),
            user_agent: String::new(),
            quality: "Best (1080p)".to_string(),
            format: "Original".to_string(),
            browser: "None".to_string(),
            save_folder: save_dir.to_string_lossy().to_string(),
            custom_filename: "secret_file".to_string(),
            category: "file".to_string(),
            detected_ext: "bin".to_string(),
            category_locked: true,
            status: "queued".to_string(),
            percent: 0.0,
            speed: String::new(),
            eta: String::new(),
            downloaded_bytes: 0,
            total_bytes: 0,
            stream_info: String::new(),
            error: String::new(),
            output_path: String::new(),
            resumable: false,
            segments: 8,
            created_at: String::new(),
            incognito: true,
            started_at_ms: 0,
            finished_at_ms: 0,
            session_cookies_txt: String::new(),
        });

        // Call spawn_download from a plain OS thread (outside Tokio runtime!)
        let state_bg = state.clone();
        let dl_id = rec.id;
        std::thread::spawn(move || {
            downloader::spawn_download(state_bg, dl_id, false);
        })
        .join()
        .expect("spawn_download panicked on non-Tokio thread!");

        let mut completed = false;
        for _ in 0..60 {
            tokio::time::sleep(std::time::Duration::from_millis(100)).await;
            if let Some(cur) = state.get_download(dl_id) {
                if cur.status == "completed" {
                    let disk = std::fs::read(&cur.output_path).unwrap();
                    assert_eq!(disk, payload);
                    assert_eq!(cur.title, "secret_file.bin");
                    assert!(cur.started_at_ms > 0);
                    assert!(cur.finished_at_ms >= cur.started_at_ms);
                    // Incognito download must NOT appear in history or queue.json
                    assert!(state.list_history().is_empty());
                    completed = true;
                    break;
                }
                if cur.status == "error" {
                    panic!("Download failed unexpectedly: {}", cur.error);
                }
            }
        }
        assert!(completed, "Download did not complete in time");

        srv.abort();
        let _ = std::fs::remove_dir_all(&tmp_dir);
    }

    #[tokio::test]
    async fn test_multi_segment_parallel_http_download() {
        use axum::http::{header, HeaderMap, StatusCode};

        let tmp_dir = std::env::temp_dir().join(format!("idm_multi_test_{}", uuid::Uuid::new_v4()));
        let save_dir = tmp_dir.join("downloads");
        std::fs::create_dir_all(&save_dir).unwrap();

        // 2.5 MB deterministic pattern (exceeds 2 MB multi-segment threshold)
        let total = 2_621_440usize;
        let payload: Vec<u8> = (0..total).map(|i| (i % 251) as u8).collect();
        let payload_arc = Arc::new(payload);
        let p_handler = payload_arc.clone();

        let file_app = Router::new().route(
            "/big.bin",
            get(move |req_headers: HeaderMap| {
                let data = p_handler.clone();
                async move {
                    let len = data.len();
                    if let Some(rv) = req_headers.get(header::RANGE).and_then(|v| v.to_str().ok()) {
                        if let Some(rest) = rv.strip_prefix("bytes=") {
                            let parts: Vec<&str> = rest.split('-').collect();
                            if parts.len() == 2 {
                                let start: usize = parts[0].parse().unwrap_or(0);
                                let end: usize = if parts[1].is_empty() {
                                    len - 1
                                } else {
                                    parts[1].parse().unwrap_or(len - 1).min(len - 1)
                                };
                                if start <= end && end < len {
                                    let slice = data[start..=end].to_vec();
                                    let mut hdrs = HeaderMap::new();
                                    hdrs.insert(header::ACCEPT_RANGES, HeaderValue::from_static("bytes"));
                                    hdrs.insert(
                                        header::CONTENT_RANGE,
                                        HeaderValue::from_str(&format!("bytes {start}-{end}/{len}")).unwrap(),
                                    );
                                    hdrs.insert(
                                        header::CONTENT_LENGTH,
                                        HeaderValue::from_str(&slice.len().to_string()).unwrap(),
                                    );
                                    return (StatusCode::PARTIAL_CONTENT, hdrs, slice);
                                }
                            }
                        }
                    }
                    let mut hdrs = HeaderMap::new();
                    hdrs.insert(header::ACCEPT_RANGES, HeaderValue::from_static("bytes"));
                    hdrs.insert(
                        header::CONTENT_LENGTH,
                        HeaderValue::from_str(&len.to_string()).unwrap(),
                    );
                    (StatusCode::OK, hdrs, (*data).clone())
                }
            }),
        );

        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let addr = listener.local_addr().unwrap();
        let srv = tokio::spawn(async move {
            let _ = axum::serve(listener, file_app).await;
        });

        let state = AppState::new(tmp_dir.clone());
        let target_url = format!("http://{addr}/big.bin");

        let probed = downloader::probe_resource_cached(&state, &target_url, "", "", "", "", false, "").await;
        assert!(probed.ok);
        assert!(probed.resumable);
        assert_eq!(probed.total_bytes, total as u64);

        let rec = state.insert_download(DownloadRecord {
            id: 0,
            url: target_url,
            media_url: String::new(),
            title: "big.bin".to_string(),
            page_title: String::new(),
            referer: String::new(),
            user_agent: String::new(),
            quality: "Best (1080p)".to_string(),
            format: "Original".to_string(),
            browser: "None".to_string(),
            save_folder: save_dir.to_string_lossy().to_string(),
            custom_filename: "big_out".to_string(),
            category: "file".to_string(),
            detected_ext: "bin".to_string(),
            category_locked: true,
            status: "queued".to_string(),
            percent: 0.0,
            speed: String::new(),
            eta: String::new(),
            downloaded_bytes: 0,
            total_bytes: 0,
            stream_info: String::new(),
            error: String::new(),
            output_path: String::new(),
            resumable: false,
            segments: 8,
            created_at: String::new(),
            incognito: false,
            started_at_ms: 0,
            finished_at_ms: 0,
            session_cookies_txt: String::new(),
        });

        downloader::spawn_download(state.clone(), rec.id, false);

        let mut completed = false;
        for _ in 0..100 {
            tokio::time::sleep(std::time::Duration::from_millis(100)).await;
            if let Some(cur) = state.get_download(rec.id) {
                if cur.status == "completed" {
                    let disk = std::fs::read(&cur.output_path).unwrap();
                    assert_eq!(disk.len(), payload_arc.len());
                    assert_eq!(disk, *payload_arc);
                    assert!(cur.stream_info.contains("Parallel"));
                    completed = true;
                    break;
                }
                if cur.status == "error" {
                    panic!("Multi-segment download failed: {}", cur.error);
                }
            }
        }
        assert!(completed, "Multi-segment download did not complete in time");

        srv.abort();
        let _ = std::fs::remove_dir_all(&tmp_dir);
    }
}
