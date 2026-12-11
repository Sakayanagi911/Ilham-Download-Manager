pub mod classify;
pub mod downloader;
pub mod models;
pub mod paths;
pub mod server;
pub mod state;
pub mod tools;

use std::sync::Arc;

use tauri::menu::{Menu, MenuItem, PredefinedMenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{Emitter, Manager, State};

use crate::models::{
    APP_VERSION, AppSettings, BootstrapPayload, DownloadRecord, ProbeResult, PromptPayload,
    ToolsStatus,
};
use crate::state::{now_ms, AppState};

const SERVER_PORT: u16 = 5000;

#[tauri::command]
fn cmd_bootstrap(state: State<'_, Arc<AppState>>) -> BootstrapPayload {
    let (cookies_synced, cookies_count) = paths::cookies_status(&state.data_dir);
    BootstrapPayload {
        version: APP_VERSION.to_string(),
        settings: state.get_settings(),
        launch_on_startup: paths::get_windows_startup_enabled(),
        browsers: paths::detect_browsers(),
        cookies_synced,
        cookies_count,
        downloads: state.list_downloads(),
        history: state.list_history(),
        tools: tools::refresh_tools_status(state.inner()),
    }
}

#[tauri::command]
#[allow(clippy::too_many_arguments)]
async fn cmd_probe_url(
    state: State<'_, Arc<AppState>>,
    url: String,
    media_url: Option<String>,
    page_title: Option<String>,
    referer: Option<String>,
    user_agent: Option<String>,
    download_id: Option<u64>,
    incognito: Option<bool>,
) -> Result<ProbeResult, String> {
    let is_incognito = incognito.unwrap_or(false);
    let session_cookies = download_id
        .and_then(|id| state.get_download(id))
        .map(|r| r.session_cookies_txt)
        .unwrap_or_default();

    Ok(downloader::probe_resource_cached(
        state.inner(),
        &url,
        media_url.as_deref().unwrap_or(""),
        page_title.as_deref().unwrap_or(""),
        referer.as_deref().unwrap_or(""),
        user_agent.as_deref().unwrap_or(""),
        is_incognito,
        &session_cookies,
    )
    .await)
}

#[tauri::command]
fn cmd_create_prompt_from_url(
    state: State<'_, Arc<AppState>>,
    url: String,
    quality: Option<String>,
    format: Option<String>,
    incognito: Option<bool>,
) -> Result<PromptPayload, String> {
    let clean_url = url.trim().to_string();
    if clean_url.is_empty() {
        return Err("URL is empty".to_string());
    }
    let is_incognito = incognito.unwrap_or(false);
    let settings = state.get_settings();
    let (cat, ext) = classify::classify_media_url(&clean_url, "");
    let category = if cat == "unknown" {
        "video".to_string()
    } else {
        cat
    };
    let chosen_quality = quality
        .filter(|s| !s.trim().is_empty())
        .map(|s| classify::quality_to_label(&s))
        .unwrap_or_else(|| settings.resolution.clone());
    let chosen_format = if category == "video" {
        format
            .filter(|s| !s.trim().is_empty())
            .map(|s| classify::format_to_label(&s))
            .unwrap_or_else(|| settings.format.clone())
    } else {
        "Original".to_string()
    };

    // Start pre-probe immediately in background
    let st_bg = state.inner().clone();
    let url_bg = clean_url.clone();
    tauri::async_runtime::spawn(async move {
        let _ = downloader::probe_resource_cached(
            &st_bg,
            &url_bg,
            "",
            "",
            "",
            "",
            is_incognito,
            "",
        )
        .await;
    });

    Ok(PromptPayload {
        download_id: None,
        url: clean_url,
        media_url: String::new(),
        page_title: String::new(),
        referer: String::new(),
        user_agent: String::new(),
        quality: chosen_quality,
        format: chosen_format,
        browser: if is_incognito {
            "None".to_string()
        } else {
            settings.browser
        },
        save_folder: settings.download_folder,
        custom_filename: String::new(),
        media_category: category,
        detected_ext: ext,
        category_locked: false,
        incognito: is_incognito,
    })
}

#[tauri::command]
async fn cmd_confirm_download(
    state: State<'_, Arc<AppState>>,
    payload: PromptPayload,
) -> Result<DownloadRecord, String> {
    let url = payload.url.trim().to_string();
    if url.is_empty() {
        return Err("URL is empty".to_string());
    }
    let settings = state.get_settings();
    let is_incognito = payload.incognito;
    let save_folder = if payload.save_folder.trim().is_empty() {
        settings.download_folder.clone()
    } else {
        payload.save_folder.trim().to_string()
    };
    let browser = if is_incognito {
        "None".to_string()
    } else if payload.browser.trim().is_empty() {
        settings.browser.clone()
    } else {
        payload.browser.trim().to_string()
    };
    let category = if payload.media_category.trim().is_empty() || payload.media_category == "unknown"
    {
        "video".to_string()
    } else {
        payload.media_category.trim().to_lowercase()
    };
    let quality = if payload.quality.trim().is_empty() {
        settings.resolution.clone()
    } else {
        classify::quality_to_label(&payload.quality)
    };
    let format = if payload.format.trim().is_empty() {
        if category == "video" {
            settings.format.clone()
        } else {
            "Original".to_string()
        }
    } else if category == "video" {
        classify::format_to_label(&payload.format)
    } else {
        payload.format.trim().to_string()
    };
    let title = if !payload.custom_filename.trim().is_empty() {
        payload.custom_filename.trim().to_string()
    } else if !payload.page_title.trim().is_empty() {
        payload.page_title.trim().to_string()
    } else {
        classify::pick_direct_filename("", "", &url)
    };

    let rec = if let Some(existing_id) = payload.download_id {
        if let Some(updated) = state.update_download_persist(existing_id, |r| {
            r.url = url.clone();
            r.media_url = payload.media_url.clone();
            r.title = title.clone();
            r.page_title = payload.page_title.clone();
            r.referer = payload.referer.clone();
            r.user_agent = payload.user_agent.clone();
            r.quality = quality.clone();
            r.format = format.clone();
            r.browser = browser.clone();
            r.save_folder = save_folder.clone();
            r.custom_filename = payload.custom_filename.clone();
            r.category = category.clone();
            r.detected_ext = payload.detected_ext.clone();
            r.incognito = is_incognito;
            r.status = "queued".to_string();
            r.segments = settings.segments;
        }) {
            updated
        } else {
            state.insert_download(build_new_record(
                url,
                payload,
                title,
                quality,
                format,
                browser,
                save_folder,
                category,
                settings.segments,
            ))
        }
    } else {
        state.insert_download(build_new_record(
            url,
            payload,
            title,
            quality,
            format,
            browser,
            save_folder,
            category,
            settings.segments,
        ))
    };

    downloader::spawn_download(state.inner().clone(), rec.id, false);
    Ok(rec)
}

#[allow(clippy::too_many_arguments)]
fn build_new_record(
    url: String,
    payload: PromptPayload,
    title: String,
    quality: String,
    format: String,
    browser: String,
    save_folder: String,
    category: String,
    segments: u8,
) -> DownloadRecord {
    DownloadRecord {
        id: 0,
        url,
        media_url: payload.media_url,
        title,
        page_title: payload.page_title,
        referer: payload.referer,
        user_agent: payload.user_agent,
        quality,
        format,
        browser,
        save_folder,
        custom_filename: payload.custom_filename,
        category,
        detected_ext: payload.detected_ext,
        category_locked: payload.category_locked,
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
        segments,
        created_at: String::new(),
        incognito: payload.incognito,
        started_at_ms: 0,
        finished_at_ms: 0,
        session_cookies_txt: String::new(),
    }
}

#[tauri::command]
fn cmd_dismiss_prompt(state: State<'_, Arc<AppState>>, download_id: Option<u64>) -> bool {
    if let Some(id) = download_id {
        if let Some(rec) = state.get_download(id) {
            if rec.incognito {
                let key = downloader::probe_cache_key(&rec.url, &rec.media_url, true);
                state.invalidate_cached_probe(&key);
            }
            if rec.status == "awaiting_confirm" {
                return state.remove_download(id);
            }
        }
    }
    false
}

#[tauri::command]
fn cmd_pause_download(state: State<'_, Arc<AppState>>, id: u64) {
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
}

#[tauri::command]
async fn cmd_resume_download(state: State<'_, Arc<AppState>>, id: u64) -> Result<(), String> {
    if state.get_download(id).is_some() {
        downloader::spawn_download(state.inner().clone(), id, true);
    }
    Ok(())
}

#[tauri::command]
fn cmd_cancel_download(state: State<'_, Arc<AppState>>, id: u64) {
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
}

#[tauri::command]
fn cmd_list_downloads(state: State<'_, Arc<AppState>>) -> Vec<DownloadRecord> {
    state.list_downloads()
}

#[tauri::command]
fn cmd_remove_download(state: State<'_, Arc<AppState>>, id: u64) -> bool {
    state.remove_download(id)
}

#[tauri::command]
fn cmd_clear_completed(state: State<'_, Arc<AppState>>) -> usize {
    state.clear_completed()
}

#[tauri::command]
fn cmd_save_settings(
    state: State<'_, Arc<AppState>>,
    settings: AppSettings,
    launch_on_startup: Option<bool>,
) -> AppSettings {
    if let Some(enabled) = launch_on_startup {
        paths::set_windows_startup(enabled);
    }
    state.update_settings(settings)
}

#[tauri::command]
fn cmd_reset_settings(state: State<'_, Arc<AppState>>) -> AppSettings {
    paths::set_windows_startup(false);
    state.reset_settings()
}

#[tauri::command]
async fn cmd_pick_folder(initial_dir: Option<String>) -> Option<String> {
    let mut dialog = rfd::AsyncFileDialog::new();
    if let Some(dir) = initial_dir {
        let p = std::path::PathBuf::from(dir);
        if p.is_dir() {
            dialog = dialog.set_directory(p);
        }
    }
    dialog
        .pick_folder()
        .await
        .map(|h| h.path().to_string_lossy().to_string())
}

#[tauri::command]
fn cmd_open_file(path: String) -> bool {
    paths::open_target_path(&path)
}

#[tauri::command]
fn cmd_reveal_file(path: String, fallback_folder: String) {
    paths::reveal_in_explorer(&path, &fallback_folder);
}

#[tauri::command]
fn cmd_open_data_folder(state: State<'_, Arc<AppState>>) {
    paths::reveal_in_explorer("", &state.data_dir.to_string_lossy());
}

#[tauri::command]
fn cmd_open_extension_folder() {
    let dir = paths::extension_dir();
    paths::reveal_in_explorer("", &dir.to_string_lossy());
}

#[tauri::command]
fn cmd_clear_cookies(state: State<'_, Arc<AppState>>) {
    paths::clear_cookies_file(&state.data_dir);
    state.emit_ui(
        "cookies:updated",
        serde_json::json!({ "synced": false, "count": 0 }),
    );
}

#[tauri::command]
fn cmd_delete_history(state: State<'_, Arc<AppState>>, id: String) -> bool {
    state.delete_history_entry(&id)
}

#[tauri::command]
fn cmd_clear_history(state: State<'_, Arc<AppState>>) {
    state.clear_history();
}

#[tauri::command]
fn cmd_install_tools(state: State<'_, Arc<AppState>>, force: Option<bool>) {
    let st = state.inner().clone();
    let force_flag = force.unwrap_or(false);
    tauri::async_runtime::spawn(async move {
        let _ = tools::ensure_tools_installed(st, force_flag).await;
    });
}

#[tauri::command]
fn cmd_get_tools_status(state: State<'_, Arc<AppState>>) -> ToolsStatus {
    tools::refresh_tools_status(state.inner())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let data_dir = paths::data_dir();
    let log_path = data_dir.join("crash.log");
    std::panic::set_hook(Box::new(move |info| {
        let ts = chrono::Local::now().format("%Y-%m-%d %H:%M:%S");
        let entry = format!("[{ts}] PANIC: {info}\n");
        let _ = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(&log_path)
            .and_then(|mut f| std::io::Write::write_all(&mut f, entry.as_bytes()));
    }));

    let start_minimized = std::env::args().any(|a| a == "--minimized" || a == "-m");
    let app_state = AppState::new(data_dir);
    tools::refresh_tools_status(&app_state);

    let state_setup = app_state.clone();
    let state_close = app_state.clone();

    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _argv, _cwd| {
            if let Some(w) = app.get_webview_window("main") {
                let _ = w.show();
                let _ = w.unminimize();
                let _ = w.set_focus();
            }
        }))
        .manage(app_state)
        .setup(move |app| {
            state_setup.set_app_handle(app.handle().clone());

            if !start_minimized {
                if let Some(win) = app.get_webview_window("main") {
                    let _ = win.show();
                }
            } else if let Some(win) = app.get_webview_window("main") {
                let _ = win.hide();
            }

            let item_show = MenuItem::with_id(app, "tray_show", "Show Window", true, None::<&str>)?;
            let item_settings = MenuItem::with_id(app, "tray_settings", "Settings", true, None::<&str>)?;
            let item_ext = MenuItem::with_id(app, "tray_ext", "Open Extension Folder", true, None::<&str>)?;
            let sep = PredefinedMenuItem::separator(app)?;
            let item_quit = MenuItem::with_id(app, "tray_quit", "Quit Ilham Download Manager", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&item_show, &item_settings, &item_ext, &sep, &item_quit])?;

            let mut tray_builder = TrayIconBuilder::with_id("main-tray")
                .tooltip("Ilham Download Manager")
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app_handle, event| match event.id().as_ref() {
                    "tray_show" => {
                        if let Some(w) = app_handle.get_webview_window("main") {
                            let _ = w.show();
                            let _ = w.unminimize();
                            let _ = w.set_focus();
                        }
                    }
                    "tray_settings" => {
                        if let Some(w) = app_handle.get_webview_window("main") {
                            let _ = w.show();
                            let _ = w.unminimize();
                            let _ = w.set_focus();
                        }
                        let _ = app_handle.emit("ui:open-settings", true);
                    }
                    "tray_ext" => {
                        let dir = paths::extension_dir();
                        paths::reveal_in_explorer("", &dir.to_string_lossy());
                    }
                    "tray_quit" => {
                        app_handle.exit(0);
                    }
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        let app_handle = tray.app_handle();
                        if let Some(w) = app_handle.get_webview_window("main") {
                            let _ = w.show();
                            let _ = w.unminimize();
                            let _ = w.set_focus();
                        }
                    }
                });

            if let Some(icon) = app.default_window_icon() {
                tray_builder = tray_builder.icon(icon.clone());
            }
            let _ = tray_builder.build(app)?;

            let srv_state = state_setup.clone();
            tauri::async_runtime::spawn(async move {
                server::start_server(srv_state, SERVER_PORT).await;
            });

            let tools_state = state_setup.clone();
            let current_tools = tools_state.get_tools_status();
            if !current_tools.ytdlp_ready || !current_tools.ffmpeg_ready {
                tauri::async_runtime::spawn(async move {
                    let _ = tools::ensure_tools_installed(tools_state, false).await;
                });
            }

            Ok(())
        })
        .on_window_event(move |window, event| {
            if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                if state_close.get_settings().minimize_to_tray {
                    api.prevent_close();
                    let _ = window.hide();
                }
            }
        })
        .invoke_handler(tauri::generate_handler![
            cmd_bootstrap,
            cmd_probe_url,
            cmd_create_prompt_from_url,
            cmd_confirm_download,
            cmd_dismiss_prompt,
            cmd_pause_download,
            cmd_resume_download,
            cmd_cancel_download,
            cmd_list_downloads,
            cmd_remove_download,
            cmd_clear_completed,
            cmd_save_settings,
            cmd_reset_settings,
            cmd_pick_folder,
            cmd_open_file,
            cmd_reveal_file,
            cmd_open_data_folder,
            cmd_open_extension_folder,
            cmd_clear_cookies,
            cmd_delete_history,
            cmd_clear_history,
            cmd_install_tools,
            cmd_get_tools_status,
        ])
        .run(tauri::generate_context!())
        .expect("error while running Ilham Download Manager");
}
