use std::collections::HashMap;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use tauri::{AppHandle, Emitter, Manager};

use crate::models::{AppSettings, DownloadRecord, HistoryEntry, ProbeResult, ToolsStatus};
use crate::paths;

const PROBE_CACHE_TTL_SECS: u64 = 480;

pub fn now_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_millis() as u64)
        .unwrap_or(0)
}

#[derive(Debug, Clone)]
pub struct CachedProbe {
    pub result: ProbeResult,
    pub cached_at: Instant,
}

pub struct ControlHandle {
    pub pause: AtomicBool,
    pub cancel: AtomicBool,
    pub child_pid: AtomicU32,
}

impl ControlHandle {
    pub fn new() -> Arc<Self> {
        Arc::new(Self {
            pause: AtomicBool::new(false),
            cancel: AtomicBool::new(false),
            child_pid: AtomicU32::new(0),
        })
    }

    pub fn request_pause(&self) {
        self.pause.store(true, Ordering::SeqCst);
        let pid = self.child_pid.swap(0, Ordering::SeqCst);
        if pid != 0 {
            paths::kill_process_tree(pid);
        }
    }

    pub fn request_cancel(&self) {
        self.cancel.store(true, Ordering::SeqCst);
        let pid = self.child_pid.swap(0, Ordering::SeqCst);
        if pid != 0 {
            paths::kill_process_tree(pid);
        }
    }

    pub fn is_paused(&self) -> bool {
        self.pause.load(Ordering::SeqCst)
    }

    pub fn is_cancelled(&self) -> bool {
        self.cancel.load(Ordering::SeqCst)
    }

    pub fn set_child_pid(&self, pid: u32) {
        self.child_pid.store(pid, Ordering::SeqCst);
    }

    pub fn clear_child_pid(&self) {
        self.child_pid.store(0, Ordering::SeqCst);
    }
}

pub struct AppState {
    pub data_dir: PathBuf,
    pub settings: Mutex<AppSettings>,
    pub downloads: Mutex<HashMap<u64, DownloadRecord>>,
    pub download_order: Mutex<Vec<u64>>,
    pub next_id: Mutex<u64>,
    pub controls: Mutex<HashMap<u64, Arc<ControlHandle>>>,
    pub history: Mutex<Vec<HistoryEntry>>,
    pub tools: Mutex<ToolsStatus>,
    pub tools_lock: tokio::sync::Mutex<()>,
    pub app_handle: Mutex<Option<AppHandle>>,
    pub http_client: reqwest::Client,
    pub segment_client: reqwest::Client,
    pub probe_cache: Mutex<HashMap<String, CachedProbe>>,
    pub probe_locks: Mutex<HashMap<String, Arc<tokio::sync::Mutex<()>>>>,
}

impl AppState {
    pub fn new(data_dir: PathBuf) -> Arc<Self> {
        let _ = fs::create_dir_all(&data_dir);
        // Clean up any leftover probe cache temp files from previous session
        let probe_dir = data_dir.join("probe_cache");
        let _ = fs::remove_dir_all(&probe_dir);
        let _ = fs::create_dir_all(&probe_dir);

        let settings = load_settings_from_disk(&data_dir);
        let (downloads_map, order, max_id) = load_queue_from_disk(&data_dir);
        let history = load_history_from_disk(&data_dir);

        let http_client = reqwest::Client::builder()
            .connect_timeout(Duration::from_secs(15))
            .read_timeout(Duration::from_secs(30))
            .pool_max_idle_per_host(16)
            .pool_idle_timeout(Duration::from_secs(60))
            .tcp_nodelay(true)
            .redirect(reqwest::redirect::Policy::limited(10))
            .build()
            .unwrap_or_else(|_| reqwest::Client::new());

        // Dedicated HTTP/1.1 client for multi-segment parallel downloads so each segment
        // opens a real independent TCP stream (avoiding HTTP/2 single-socket head-of-line stalls).
        let segment_client = reqwest::Client::builder()
            .http1_only()
            .connect_timeout(Duration::from_secs(15))
            .read_timeout(Duration::from_secs(25))
            .pool_max_idle_per_host(16)
            .pool_idle_timeout(Duration::from_secs(60))
            .tcp_nodelay(true)
            .redirect(reqwest::redirect::Policy::limited(10))
            .build()
            .unwrap_or_else(|_| http_client.clone());

        Arc::new(Self {
            data_dir,
            settings: Mutex::new(settings),
            downloads: Mutex::new(downloads_map),
            download_order: Mutex::new(order),
            next_id: Mutex::new(max_id + 1),
            controls: Mutex::new(HashMap::new()),
            history: Mutex::new(history),
            tools: Mutex::new(ToolsStatus::default()),
            tools_lock: tokio::sync::Mutex::new(()),
            app_handle: Mutex::new(None),
            http_client,
            segment_client,
            probe_cache: Mutex::new(HashMap::new()),
            probe_locks: Mutex::new(HashMap::new()),
        })
    }

    pub fn probe_cache_dir(&self) -> PathBuf {
        let dir = self.data_dir.join("probe_cache");
        let _ = fs::create_dir_all(&dir);
        dir
    }

    pub fn get_probe_lock(&self, key: &str) -> Arc<tokio::sync::Mutex<()>> {
        let mut map = self.probe_locks.lock().unwrap_or_else(|e| e.into_inner());
        if map.len() > 128 {
            map.retain(|_, v| Arc::strong_count(v) > 1);
        }
        map.entry(key.to_string())
            .or_insert_with(|| Arc::new(tokio::sync::Mutex::new(())))
            .clone()
    }

    pub fn get_cached_probe(&self, key: &str) -> Option<ProbeResult> {
        let mut map = self.probe_cache.lock().ok()?;
        let entry = map.get(key)?;
        if entry.cached_at.elapsed() > Duration::from_secs(PROBE_CACHE_TTL_SECS) {
            if let Some(old) = map.remove(key) {
                if let Some(p) = old.result.info_json_path {
                    let _ = fs::remove_file(p);
                }
            }
            return None;
        }
        Some(entry.result.clone())
    }

    pub fn set_cached_probe(&self, key: String, result: ProbeResult) {
        let Ok(mut map) = self.probe_cache.lock() else {
            return;
        };
        if map.len() >= 64 {
            let expired: Vec<String> = map
                .iter()
                .filter(|(_, v)| v.cached_at.elapsed() > Duration::from_secs(PROBE_CACHE_TTL_SECS))
                .map(|(k, _)| k.clone())
                .collect();
            for k in expired {
                if let Some(old) = map.remove(&k) {
                    if let Some(p) = old.result.info_json_path {
                        let _ = fs::remove_file(p);
                    }
                }
            }
        }
        if let Some(prev) = map.insert(
            key,
            CachedProbe {
                result,
                cached_at: Instant::now(),
            },
        ) {
            if let Some(p) = prev.result.info_json_path {
                let _ = fs::remove_file(p);
            }
        }
    }

    pub fn invalidate_cached_probe(&self, key: &str) {
        if let Ok(mut map) = self.probe_cache.lock() {
            if let Some(old) = map.remove(key) {
                if let Some(p) = old.result.info_json_path {
                    let _ = fs::remove_file(p);
                }
            }
        }
    }

    pub fn set_app_handle(&self, handle: AppHandle) {
        if let Ok(mut guard) = self.app_handle.lock() {
            *guard = Some(handle);
        }
    }

    pub fn emit_ui<S: serde::Serialize + Clone>(&self, event: &str, payload: S) {
        if let Ok(guard) = self.app_handle.lock() {
            if let Some(handle) = guard.as_ref() {
                let _ = handle.emit(event, payload);
            }
        }
    }

    pub fn wake_main_window(&self) {
        if let Ok(guard) = self.app_handle.lock() {
            if let Some(handle) = guard.as_ref() {
                if let Some(win) = handle.get_webview_window("main") {
                    let _ = win.show();
                    let _ = win.unminimize();
                    let _ = win.set_focus();
                }
            }
        }
    }

    pub fn get_settings(&self) -> AppSettings {
        self.settings
            .lock()
            .map(|g| g.clone())
            .unwrap_or_default()
    }

    pub fn update_settings(&self, mut next: AppSettings) -> AppSettings {
        sanitize_settings(&mut next);
        if let Ok(mut guard) = self.settings.lock() {
            *guard = next.clone();
        }
        save_json_atomic(&paths::settings_path(&self.data_dir), &next);
        self.emit_ui("settings:updated", next.clone());
        next
    }

    pub fn reset_settings(&self) -> AppSettings {
        self.update_settings(AppSettings::default())
    }

    pub fn list_downloads(&self) -> Vec<DownloadRecord> {
        let order = self
            .download_order
            .lock()
            .map(|g| g.clone())
            .unwrap_or_default();
        let map = self.downloads.lock();
        let Ok(map) = map else {
            return Vec::new();
        };
        order
            .into_iter()
            .filter_map(|id| map.get(&id).cloned())
            .collect()
    }

    pub fn get_download(&self, id: u64) -> Option<DownloadRecord> {
        self.downloads.lock().ok()?.get(&id).cloned()
    }

    pub fn insert_download(&self, mut rec: DownloadRecord) -> DownloadRecord {
        let id = {
            let mut nid = self.next_id.lock().unwrap_or_else(|e| e.into_inner());
            let current = *nid;
            *nid += 1;
            current
        };
        rec.id = id;
        if rec.created_at.is_empty() {
            rec.created_at = chrono::Local::now().format("%Y-%m-%d %H:%M:%S").to_string();
        }
        if let Ok(mut map) = self.downloads.lock() {
            map.insert(id, rec.clone());
        }
        if let Ok(mut order) = self.download_order.lock() {
            order.insert(0, id);
        }
        if rec.status != "awaiting_confirm" && !rec.incognito {
            self.save_queue();
        }
        self.emit_downloads_changed();
        rec
    }

    pub fn update_download_progress<F: FnOnce(&mut DownloadRecord)>(
        &self,
        id: u64,
        f: F,
    ) -> Option<DownloadRecord> {
        let updated = {
            let mut map = self.downloads.lock().ok()?;
            let rec = map.get_mut(&id)?;
            f(rec);
            rec.clone()
        };
        self.emit_downloads_changed();
        Some(updated)
    }

    pub fn update_download_persist<F: FnOnce(&mut DownloadRecord)>(
        &self,
        id: u64,
        f: F,
    ) -> Option<DownloadRecord> {
        let updated = {
            let mut map = self.downloads.lock().ok()?;
            let rec = map.get_mut(&id)?;
            f(rec);
            rec.clone()
        };
        if !updated.incognito {
            self.save_queue();
        }
        self.emit_downloads_changed();
        Some(updated)
    }

    pub fn remove_download(&self, id: u64) -> bool {
        if let Some(ctrl) = self.clear_control(id) {
            ctrl.request_cancel();
        }
        let removed = self
            .downloads
            .lock()
            .map(|mut map| map.remove(&id).is_some())
            .unwrap_or(false);
        if let Ok(mut order) = self.download_order.lock() {
            order.retain(|x| *x != id);
        }
        if removed {
            self.save_queue();
            self.emit_downloads_changed();
            self.emit_ui("idm:dismiss-prompt", id);
        }
        removed
    }

    pub fn clear_completed(&self) -> usize {
        let to_remove: Vec<u64> = {
            let Ok(map) = self.downloads.lock() else {
                return 0;
            };
            map.values()
                .filter(|r| {
                    matches!(
                        r.status.as_str(),
                        "completed" | "error" | "cancelled" | "awaiting_confirm"
                    )
                })
                .map(|r| r.id)
                .collect()
        };
        let count = to_remove.len();
        if count == 0 {
            return 0;
        }
        if let Ok(mut map) = self.downloads.lock() {
            for id in &to_remove {
                map.remove(id);
            }
        }
        if let Ok(mut order) = self.download_order.lock() {
            order.retain(|id| !to_remove.contains(id));
        }
        self.save_queue();
        self.emit_downloads_changed();
        count
    }

    pub fn save_queue(&self) {
        // Never persist awaiting_confirm or incognito records to queue.json
        let items: Vec<DownloadRecord> = self
            .list_downloads()
            .into_iter()
            .filter(|r| r.status != "awaiting_confirm" && !r.incognito)
            .collect();
        save_json_atomic(&paths::queue_path(&self.data_dir), &items);
    }

    pub fn emit_downloads_changed(&self) {
        self.emit_ui("downloads:updated", self.list_downloads());
    }

    pub fn list_history(&self) -> Vec<HistoryEntry> {
        self.history
            .lock()
            .map(|g| g.clone())
            .unwrap_or_default()
    }

    pub fn add_history_entry(&self, mut entry: HistoryEntry) {
        if !self.get_settings().save_history {
            return;
        }
        if entry.id.is_empty() {
            entry.id = uuid::Uuid::new_v4().to_string();
        }
        if entry.time.is_empty() {
            entry.time = chrono::Local::now().format("%Y-%m-%d %H:%M").to_string();
        }
        let snapshot = {
            let Ok(mut guard) = self.history.lock() else {
                return;
            };
            guard.insert(0, entry);
            if guard.len() > 500 {
                guard.truncate(500);
            }
            guard.clone()
        };
        save_json_atomic(&paths::history_path(&self.data_dir), &snapshot);
        self.emit_ui("history:updated", snapshot);
    }

    pub fn delete_history_entry(&self, id: &str) -> bool {
        let (removed, snapshot) = {
            let Ok(mut guard) = self.history.lock() else {
                return false;
            };
            let before = guard.len();
            guard.retain(|h| h.id != id);
            (guard.len() < before, guard.clone())
        };
        if removed {
            save_json_atomic(&paths::history_path(&self.data_dir), &snapshot);
            self.emit_ui("history:updated", snapshot);
        }
        removed
    }

    pub fn clear_history(&self) {
        if let Ok(mut guard) = self.history.lock() {
            guard.clear();
        }
        let empty: Vec<HistoryEntry> = Vec::new();
        save_json_atomic(&paths::history_path(&self.data_dir), &empty);
        self.emit_ui("history:updated", empty);
    }

    pub fn set_control(&self, id: u64, ctrl: Arc<ControlHandle>) {
        if let Ok(mut map) = self.controls.lock() {
            map.insert(id, ctrl);
        }
    }

    pub fn get_control(&self, id: u64) -> Option<Arc<ControlHandle>> {
        self.controls.lock().ok()?.get(&id).cloned()
    }

    pub fn clear_control(&self, id: u64) -> Option<Arc<ControlHandle>> {
        self.controls.lock().ok()?.remove(&id)
    }

    pub fn get_tools_status(&self) -> ToolsStatus {
        self.tools.lock().map(|g| g.clone()).unwrap_or_default()
    }

    pub fn set_tools_status(&self, status: ToolsStatus) {
        if let Ok(mut guard) = self.tools.lock() {
            *guard = status.clone();
        }
        self.emit_ui("tools:status", status);
    }
}

fn sanitize_settings(s: &mut AppSettings) {
    if s.download_folder.trim().is_empty() {
        s.download_folder = paths::default_download_folder();
    }
    if !matches!(s.language.as_str(), "en" | "id" | "ja" | "es") {
        s.language = "en".to_string();
    }
    if !matches!(s.theme.as_str(), "Light" | "Dark" | "System") {
        s.theme = "Light".to_string();
    }
    s.segments = s.segments.clamp(1, 16);
}

fn load_settings_from_disk(data_dir: &PathBuf) -> AppSettings {
    let p = paths::settings_path(data_dir);
    let mut s = fs::read_to_string(&p)
        .ok()
        .and_then(|raw| serde_json::from_str::<AppSettings>(&raw).ok())
        .unwrap_or_default();
    sanitize_settings(&mut s);
    s
}

fn load_queue_from_disk(data_dir: &PathBuf) -> (HashMap<u64, DownloadRecord>, Vec<u64>, u64) {
    let p = paths::queue_path(data_dir);
    let mut map = HashMap::new();
    let mut order = Vec::new();
    let mut max_id = 0u64;

    let Ok(raw) = fs::read_to_string(&p) else {
        return (map, order, max_id);
    };
    let Ok(arr) = serde_json::from_str::<Vec<serde_json::Value>>(&raw) else {
        return (map, order, max_id);
    };
    for val in arr {
        if let Ok(mut rec) = serde_json::from_value::<DownloadRecord>(val) {
            if rec.status == "awaiting_confirm" || rec.incognito || rec.url.trim().is_empty() {
                continue;
            }
            if matches!(
                rec.status.as_str(),
                "downloading" | "starting" | "merging" | "preparing" | "queued"
            ) {
                rec.status = "paused".to_string();
                rec.speed.clear();
                rec.eta.clear();
            }
            if rec.id > max_id {
                max_id = rec.id;
            }
            if !map.contains_key(&rec.id) {
                order.push(rec.id);
                map.insert(rec.id, rec);
            }
        }
    }
    (map, order, max_id)
}

fn load_history_from_disk(data_dir: &PathBuf) -> Vec<HistoryEntry> {
    let p = paths::history_path(data_dir);
    let Ok(raw) = fs::read_to_string(&p) else {
        return Vec::new();
    };
    let Ok(arr) = serde_json::from_str::<Vec<serde_json::Value>>(&raw) else {
        return Vec::new();
    };
    let mut out = Vec::new();
    for val in arr {
        if let Ok(mut h) = serde_json::from_value::<HistoryEntry>(val) {
            if h.id.is_empty() {
                h.id = uuid::Uuid::new_v4().to_string();
            }
            out.push(h);
            if out.len() >= 500 {
                break;
            }
        }
    }
    out
}

fn save_json_atomic<T: serde::Serialize>(path: &PathBuf, data: &T) {
    let Ok(json) = serde_json::to_string_pretty(data) else {
        return;
    };
    let tmp = path.with_extension("json.tmp");
    if fs::write(&tmp, json).is_ok() {
        let _ = paths::replace_file(&tmp, path);
    }
}
