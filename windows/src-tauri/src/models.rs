use serde::{Deserialize, Serialize};

pub const APP_VERSION: &str = "1.0.4";
pub const DEFAULT_LANGUAGE: &str = "en";

fn default_download_folder() -> String {
    crate::paths::default_download_folder()
}
fn default_browser() -> String {
    "Auto (recommended)".to_string()
}
fn default_resolution() -> String {
    "Best (1080p)".to_string()
}
fn default_format() -> String {
    "MP4 (H.264)".to_string()
}
fn default_theme() -> String {
    "Light".to_string()
}
fn default_language() -> String {
    DEFAULT_LANGUAGE.to_string()
}
fn default_true() -> bool {
    true
}
fn default_segments() -> u8 {
    8
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AppSettings {
    #[serde(default = "default_download_folder")]
    pub download_folder: String,
    #[serde(default = "default_browser")]
    pub browser: String,
    #[serde(default = "default_resolution")]
    pub resolution: String,
    #[serde(default = "default_format")]
    pub format: String,
    #[serde(default = "default_theme")]
    pub theme: String,
    #[serde(default = "default_language")]
    pub language: String,
    #[serde(default = "default_true")]
    pub minimize_to_tray: bool,
    #[serde(default = "default_true")]
    pub sound_enabled: bool,
    #[serde(default = "default_true")]
    pub save_history: bool,
    #[serde(default = "default_true")]
    pub auto_open_idm: bool,
    #[serde(default = "default_segments")]
    pub segments: u8,
}

impl Default for AppSettings {
    fn default() -> Self {
        Self {
            download_folder: default_download_folder(),
            browser: default_browser(),
            resolution: default_resolution(),
            format: default_format(),
            theme: default_theme(),
            language: default_language(),
            minimize_to_tray: true,
            sound_enabled: true,
            save_history: true,
            auto_open_idm: true,
            segments: 8,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DownloadRecord {
    pub id: u64,
    pub url: String,
    #[serde(default)]
    pub media_url: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub page_title: String,
    #[serde(default)]
    pub referer: String,
    #[serde(default)]
    pub user_agent: String,
    #[serde(default = "default_resolution")]
    pub quality: String,
    #[serde(default = "default_format")]
    pub format: String,
    #[serde(default = "default_browser")]
    pub browser: String,
    #[serde(default)]
    pub save_folder: String,
    #[serde(default)]
    pub custom_filename: String,
    #[serde(default)]
    pub category: String,
    #[serde(default)]
    pub detected_ext: String,
    #[serde(default)]
    pub category_locked: bool,
    #[serde(default)]
    pub status: String,
    #[serde(default)]
    pub percent: f64,
    #[serde(default)]
    pub speed: String,
    #[serde(default)]
    pub eta: String,
    #[serde(default)]
    pub downloaded_bytes: u64,
    #[serde(default)]
    pub total_bytes: u64,
    #[serde(default)]
    pub stream_info: String,
    #[serde(default)]
    pub error: String,
    #[serde(default)]
    pub output_path: String,
    #[serde(default)]
    pub resumable: bool,
    #[serde(default = "default_segments")]
    pub segments: u8,
    #[serde(default)]
    pub created_at: String,
    #[serde(default)]
    pub incognito: bool,
    #[serde(default)]
    pub started_at_ms: u64,
    #[serde(default)]
    pub finished_at_ms: u64,
    /// Ephemeral cookies strictly for Incognito sessions (never persisted to disk or emitted to UI).
    #[serde(skip)]
    pub session_cookies_txt: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HistoryEntry {
    #[serde(default)]
    pub id: String,
    #[serde(default)]
    pub url: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub time: String,
    #[serde(default)]
    pub quality: String,
    #[serde(default)]
    pub format: String,
    #[serde(default)]
    pub category: String,
    #[serde(default)]
    pub output_path: String,
    #[serde(default)]
    pub size_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ToolsStatus {
    pub ytdlp_ready: bool,
    pub ytdlp_path: Option<String>,
    pub ffmpeg_ready: bool,
    pub ffmpeg_path: Option<String>,
    pub installing: bool,
    pub stage: String,
    pub percent: f64,
    pub error: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ProbeResult {
    pub ok: bool,
    pub title: String,
    pub category: String,
    pub ext: String,
    pub filename: String,
    pub total_bytes: u64,
    pub duration: String,
    pub stream_info: String,
    pub resumable: bool,
    #[serde(default)]
    pub final_url: String,
    #[serde(default)]
    pub content_type: String,
    #[serde(default)]
    pub disp_filename: String,
    #[serde(default)]
    pub info_json_path: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct DownloadRequest {
    #[serde(default)]
    pub url: String,
    #[serde(default)]
    pub media_url: String,
    #[serde(default)]
    pub page_title: String,
    #[serde(default)]
    pub referer: String,
    #[serde(default)]
    pub user_agent: String,
    #[serde(default)]
    pub quality: String,
    #[serde(default)]
    pub format: String,
    #[serde(default)]
    pub browser: Option<String>,
    #[serde(default)]
    pub save_folder: Option<String>,
    #[serde(default)]
    pub custom_filename: String,
    #[serde(default)]
    pub media_category: String,
    #[serde(default)]
    pub detected_ext: String,
    #[serde(default)]
    pub cookies_txt: Option<String>,
    #[serde(default)]
    pub incognito: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PromptPayload {
    pub download_id: Option<u64>,
    pub url: String,
    pub media_url: String,
    pub page_title: String,
    pub referer: String,
    pub user_agent: String,
    pub quality: String,
    pub format: String,
    pub browser: String,
    pub save_folder: String,
    pub custom_filename: String,
    pub media_category: String,
    pub detected_ext: String,
    pub category_locked: bool,
    #[serde(default)]
    pub incognito: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BootstrapPayload {
    pub version: String,
    pub settings: AppSettings,
    pub launch_on_startup: bool,
    pub browsers: Vec<String>,
    pub cookies_synced: bool,
    pub cookies_count: usize,
    pub downloads: Vec<DownloadRecord>,
    pub history: Vec<HistoryEntry>,
    pub tools: ToolsStatus,
}
