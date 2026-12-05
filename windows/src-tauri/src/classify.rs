use url::Url;

pub const QUALITY_OPTIONS: &[&str] = &[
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

pub const FORMAT_OPTIONS: &[&str] = &[
    "MP4 (H.264)",
    "MP4 (Auto)",
    "MKV (H.264)",
    "MKV (Auto)",
    "WEBM",
];

pub const IMAGE_FORMAT_OPTIONS: &[&str] = &[
    "Original",
    "PNG (.png)",
    "JPG (.jpg)",
    "WEBP (.webp)",
    "BMP (.bmp)",
    "ICO (.ico)",
    "GIF (.gif)",
];

pub const AUDIO_FORMAT_OPTIONS: &[&str] = &[
    "Original",
    "MP3 (.mp3)",
    "M4A (.m4a)",
    "WAV (.wav)",
    "FLAC (.flac)",
    "OGG (.ogg)",
];

const VIDEO_HOSTS: &[&str] = &[
    "youtube.com",
    "youtu.be",
    "music.youtube.com",
    "tiktok.com",
    "instagram.com",
    "facebook.com",
    "fb.watch",
    "twitter.com",
    "x.com",
    "twitch.tv",
    "vimeo.com",
    "dailymotion.com",
    "bilibili.com",
    "soundcloud.com",
    "reddit.com",
    "redd.it",
    "kick.com",
    "rumble.com",
];

const VIDEO_EXTS: &[&str] = &["mp4", "mkv", "webm", "mov", "m4v", "avi", "flv", "ogv", "3gp", "m3u8", "mpd"];
const IMAGE_EXTS: &[&str] = &["jpg", "jpeg", "png", "webp", "gif", "bmp", "ico", "avif", "svg", "tiff", "tif"];
const AUDIO_EXTS: &[&str] = &["mp3", "m4a", "wav", "flac", "ogg", "aac", "opus", "wma"];
const DOC_EXTS: &[&str] = &["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "csv", "md", "rtf", "epub", "json", "xml"];
const ARCHIVE_EXTS: &[&str] = &["zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso", "exe", "msi", "apk", "dmg", "deb", "appimage"];

pub fn is_youtube_host(raw_url: &str) -> bool {
    let Ok(parsed) = Url::parse(raw_url.trim()) else {
        return false;
    };
    let Some(host) = parsed.host_str() else {
        return false;
    };
    let low = host.to_lowercase();
    low == "youtube.com"
        || low.ends_with(".youtube.com")
        || low == "youtu.be"
        || low.ends_with(".youtu.be")
        || low == "googlevideo.com"
        || low.ends_with(".googlevideo.com")
}

pub fn has_dedicated_extractor(raw_url: &str) -> bool {
    let Ok(parsed) = Url::parse(raw_url.trim()) else {
        return false;
    };
    let Some(host) = parsed.host_str() else {
        return false;
    };
    let low = host.to_lowercase();
    VIDEO_HOSTS.iter().any(|h| low == *h || low.ends_with(&format!(".{h}")))
}

pub fn extract_ext_from_url(raw_url: &str, allow_query_ext: bool) -> String {
    let Ok(parsed) = Url::parse(raw_url.trim()) else {
        return String::new();
    };
    if let Some(seg) = parsed.path_segments().and_then(|mut s| s.next_back()) {
        if let Some(dot) = seg.rfind('.') {
            let ext = seg[dot + 1..].to_lowercase();
            if !ext.is_empty() && ext.len() <= 8 && ext.chars().all(|c| c.is_ascii_alphanumeric()) {
                return if ext == "jpeg" { "jpg".to_string() } else { ext };
            }
        }
    }
    if allow_query_ext {
        for (k, v) in parsed.query_pairs() {
            if matches!(k.as_ref(), "format" | "fm" | "ext") {
                let val = v.to_lowercase();
                if val.len() >= 2 && val.len() <= 5 && val.chars().all(|c| c.is_ascii_alphanumeric()) {
                    return if val == "jpeg" { "jpg".to_string() } else { val };
                }
            }
        }
    }
    String::new()
}

pub fn classify_ext(ext: &str) -> Option<&'static str> {
    let e = ext.trim().trim_start_matches('.').to_lowercase();
    if VIDEO_EXTS.contains(&e.as_str()) {
        Some("video")
    } else if IMAGE_EXTS.contains(&e.as_str()) {
        Some("image")
    } else if AUDIO_EXTS.contains(&e.as_str()) {
        Some("audio")
    } else if DOC_EXTS.contains(&e.as_str()) {
        Some("document")
    } else if ARCHIVE_EXTS.contains(&e.as_str()) {
        Some("archive")
    } else {
        None
    }
}

pub fn classify_mime(mime: &str) -> (&'static str, String) {
    let ct = mime.split(';').next().unwrap_or("").trim().to_lowercase();
    let ext = match ct.as_str() {
        "image/jpeg" => "jpg",
        "image/png" => "png",
        "image/webp" => "webp",
        "image/gif" => "gif",
        "image/svg+xml" => "svg",
        "image/bmp" => "bmp",
        "image/x-icon" | "image/vnd.microsoft.icon" => "ico",
        "audio/mpeg" => "mp3",
        "audio/mp4" | "audio/x-m4a" => "m4a",
        "audio/wav" | "audio/x-wav" => "wav",
        "audio/flac" => "flac",
        "audio/ogg" => "ogg",
        "video/mp4" => "mp4",
        "video/webm" => "webm",
        "video/x-matroska" => "mkv",
        "application/pdf" => "pdf",
        "application/zip" | "application/x-zip-compressed" => "zip",
        "application/x-msdownload" | "application/octet-stream" => "bin",
        "application/vnd.android.package-archive" => "apk",
        _ => "",
    };
    let cat = if ct.starts_with("video/") || ct.contains("mpegurl") || ct.contains("dash+xml") {
        "video"
    } else if ct.starts_with("image/") {
        "image"
    } else if ct.starts_with("audio/") {
        "audio"
    } else if ct == "application/pdf" || ct.starts_with("text/plain") || ct.starts_with("text/csv") {
        "document"
    } else if ct.contains("zip") || ct.contains("rar") || ct.contains("7z") || ct.contains("tar") || ct.contains("gzip") {
        "archive"
    } else if !ct.is_empty() && !ct.starts_with("text/html") {
        "file"
    } else {
        "unknown"
    };
    (cat, ext.to_string())
}

/// Classify a URL (and optional sniffed media URL), protecting YouTube/streaming pages
/// from ever being misclassified as images due to thumbnail URLs or query parameters.
pub fn classify_media_url(url: &str, media_url: &str) -> (String, String) {
    let u = url.trim();
    if u.starts_with("data:image/") {
        let ext = u
            .strip_prefix("data:image/")
            .and_then(|s| s.split(|c| c == ';' || c == ',').next())
            .unwrap_or("png")
            .to_lowercase();
        let norm = if ext == "jpeg" { "jpg".to_string() } else if ext.contains("svg") { "svg".to_string() } else { ext };
        return ("image".to_string(), norm);
    }
    if u.starts_with("data:audio/") {
        return ("audio".to_string(), "mp3".to_string());
    }

    let is_dedicated = has_dedicated_extractor(u);
    if is_dedicated {
        // Dedicated video/media pages always default to video unless direct path explicitly has image/audio ext
        let path_ext = extract_ext_from_url(u, false);
        if let Some(cat) = classify_ext(&path_ext) {
            if cat != "video" {
                return (cat.to_string(), path_ext);
            }
        }
        return ("video".to_string(), String::new());
    }

    let ext = extract_ext_from_url(u, true);
    if let Some(cat) = classify_ext(&ext) {
        return (cat.to_string(), ext);
    }

    if !media_url.trim().is_empty() {
        let m_ext = extract_ext_from_url(media_url, true);
        if let Some(cat) = classify_ext(&m_ext) {
            if cat == "video" {
                return ("video".to_string(), m_ext);
            }
        }
    }

    ("unknown".to_string(), String::new())
}

pub fn sanitize_filename(raw: &str) -> String {
    let cleaned: String = raw
        .trim()
        .chars()
        .map(|c| match c {
            '<' | '>' | ':' | '"' | '/' | '\\' | '|' | '?' | '*' => '_',
            c if c.is_control() => ' ',
            _ => c,
        })
        .collect();
    let collapsed = cleaned
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ");
    let trimmed = collapsed.trim_matches(|c| c == '.' || c == ' ' || c == '_');
    let mut out: String = trimmed.chars().take(160).collect();
    if out.is_empty() {
        out = "download".to_string();
    }
    out
}

pub fn pick_direct_filename(custom: &str, page_title: &str, url: &str) -> String {
    let c = sanitize_filename(custom);
    let is_generic = |s: &str| {
        let l = s.to_lowercase();
        l.is_empty() || matches!(l.as_str(), "download" | "unduh" | "file" | "index" | "get" | "media")
    };
    if !custom.trim().is_empty() && !is_generic(&c) {
        return c;
    }
    if let Ok(parsed) = Url::parse(url.trim()) {
        if let Some(seg) = parsed.path_segments().and_then(|mut s| s.next_back()) {
            let stem = match seg.rfind('.') {
                Some(idx) if idx > 0 => &seg[..idx],
                _ => seg,
            };
            let candidate = sanitize_filename(stem);
            if !is_generic(&candidate) && candidate.len() >= 3 {
                return candidate;
            }
        }
    }
    if !page_title.trim().is_empty() {
        let pt = sanitize_filename(page_title);
        if !is_generic(&pt) {
            return pt;
        }
    }
    if !c.is_empty() && c != "download" {
        return c;
    }
    format!("download_{}", chrono::Local::now().format("%Y%m%d_%H%M%S"))
}

pub fn quality_to_label(q: &str) -> String {
    match q.trim() {
        "2160" | "4K (2160p)" => "4K (2160p)",
        "1440" | "2K (1440p)" => "2K (1440p)",
        "best" | "1080" | "Best (1080p)" | "" => "Best (1080p)",
        "720" | "720p (HD)" => "720p (HD)",
        "480" | "480p (SD)" => "480p (SD)",
        "360" | "360p (Low)" => "360p (Low)",
        "audio_mp3" | "Audio Only (MP3)" => "Audio Only (MP3)",
        "audio_m4a" | "Audio Only (M4A)" => "Audio Only (M4A)",
        "audio_wav" | "Audio Only (WAV)" => "Audio Only (WAV)",
        other => return other.to_string(),
    }
    .to_string()
}

pub fn format_to_label(f: &str) -> String {
    match f.trim() {
        "mp4_h264" | "MP4 (H.264)" | "" => "MP4 (H.264)",
        "mp4_auto" | "MP4 (Auto)" | "MP4 (auto codec)" => "MP4 (Auto)",
        "mkv_h264" | "MKV (H.264)" => "MKV (H.264)",
        "mkv_auto" | "MKV (Auto)" | "MKV" => "MKV (Auto)",
        "webm" | "WEBM" => "WEBM",
        other => return other.to_string(),
    }
    .to_string()
}

pub fn normalize_output_ext(category: &str, out_format: &str, src_ext: &str) -> String {
    let f = out_format.to_lowercase();
    let src = src_ext.trim().trim_start_matches('.').to_lowercase();
    match category {
        "image" => {
            if f.contains(".png") || f == "png" {
                "png".to_string()
            } else if f.contains(".jpg") || f == "jpg" || f == "jpeg" {
                "jpg".to_string()
            } else if f.contains(".webp") || f == "webp" {
                "webp".to_string()
            } else if f.contains(".bmp") || f == "bmp" {
                "bmp".to_string()
            } else if f.contains(".ico") || f == "ico" {
                "ico".to_string()
            } else if f.contains(".gif") || f == "gif" {
                "gif".to_string()
            } else if !src.is_empty() {
                src
            } else {
                "png".to_string()
            }
        }
        "audio" => {
            if f.contains(".mp3") || f == "mp3" {
                "mp3".to_string()
            } else if f.contains(".m4a") || f == "m4a" {
                "m4a".to_string()
            } else if f.contains(".wav") || f == "wav" {
                "wav".to_string()
            } else if f.contains(".flac") || f == "flac" {
                "flac".to_string()
            } else if f.contains(".ogg") || f == "ogg" {
                "ogg".to_string()
            } else if !src.is_empty() {
                src
            } else {
                "mp3".to_string()
            }
        }
        _ => {
            if !src.is_empty() {
                src
            } else {
                "bin".to_string()
            }
        }
    }
}

pub struct YtDlpFormatSpec {
    pub format_selector: String,
    pub merge_output: Option<String>,
    pub extract_audio: Option<String>,
    pub format_sort: Option<String>,
}

pub fn build_ytdlp_format_spec(quality: &str, out_format: &str) -> YtDlpFormatSpec {
    let q = quality_to_label(quality);
    if q.contains("Audio Only") {
        let (selector, codec) = if q.contains("M4A") {
            ("bestaudio[acodec^=mp4a]/bestaudio[ext=m4a]/bestaudio/best", "m4a")
        } else if q.contains("WAV") {
            ("bestaudio/best", "wav")
        } else {
            ("bestaudio/best", "mp3")
        };
        return YtDlpFormatSpec {
            format_selector: selector.to_string(),
            merge_output: None,
            extract_audio: Some(codec.to_string()),
            format_sort: None,
        };
    }

    let max_h: u32 = if q.contains("2160") {
        2160
    } else if q.contains("1440") {
        1440
    } else if q.contains("1080") {
        1080
    } else if q.contains("720") {
        720
    } else if q.contains("480") {
        480
    } else if q.contains("360") {
        360
    } else {
        1080
    };

    let h_filter = format!("[height<={max_h}]");
    let f = format_to_label(out_format);

    if f == "WEBM" {
        return YtDlpFormatSpec {
            format_selector: format!(
                "bestvideo{h_filter}[ext=webm]+bestaudio[ext=webm]/bestvideo{h_filter}[vcodec^=vp]+bestaudio[acodec^=opus]/bestvideo{h_filter}+bestaudio/best{h_filter}/best"
            ),
            merge_output: Some("webm".to_string()),
            extract_audio: None,
            format_sort: Some("vcodec:vp9,acodec:opus".to_string()),
        };
    }

    let force_h264 = f.contains("H.264");
    let merge = if f.starts_with("MKV") { "mkv" } else { "mp4" };

    let (selector, sort) = if force_h264 {
        if max_h <= 1080 {
            (
                format!(
                    "bestvideo{h_filter}[vcodec^=avc]+bestaudio[acodec^=mp4a]/bestvideo{h_filter}[vcodec^=avc]+bestaudio/best{h_filter}[vcodec^=avc]/bestvideo{h_filter}[vcodec^=h264]+bestaudio[acodec^=mp4a]/bestvideo{h_filter}[vcodec^=h264]+bestaudio/best{h_filter}[vcodec^=h264]/bestvideo{h_filter}[vcodec!^=av01]+bestaudio[acodec^=mp4a]/bestvideo{h_filter}[vcodec!^=av01]+bestaudio/best{h_filter}[vcodec!^=av01]/bestvideo{h_filter}+bestaudio/best{h_filter}/best"
                ),
                Some("vcodec:h264,acodec:aac".to_string()),
            )
        } else {
            (
                format!(
                    "bestvideo{h_filter}[vcodec!^=av01]+bestaudio[acodec^=mp4a]/bestvideo{h_filter}[vcodec!^=av01]+bestaudio/best{h_filter}[vcodec!^=av01]/bestvideo{h_filter}+bestaudio/best{h_filter}/best"
                ),
                Some("res,vcodec:h264,acodec:aac".to_string()),
            )
        }
    } else {
        (
            format!("bestvideo{h_filter}+bestaudio/best{h_filter}/best"),
            None,
        )
    };

    YtDlpFormatSpec {
        format_selector: selector,
        merge_output: Some(merge.to_string()),
        extract_audio: None,
        format_sort: sort,
    }
}

pub fn format_bytes(bytes: u64) -> String {
    if bytes == 0 {
        return "0 B".to_string();
    }
    const UNITS: &[&str] = &["B", "KB", "MB", "GB", "TB"];
    let mut val = bytes as f64;
    let mut idx = 0;
    while val >= 1024.0 && idx < UNITS.len() - 1 {
        val /= 1024.0;
        idx += 1;
    }
    if idx == 0 {
        format!("{} B", bytes)
    } else {
        format!("{:.1} {}", val, UNITS[idx])
    }
}

pub fn format_duration(secs: f64) -> String {
    if !secs.is_finite() || secs <= 0.0 {
        return "00:00".to_string();
    }
    let total = secs.round() as u64;
    let h = total / 3600;
    let m = (total % 3600) / 60;
    let s = total % 60;
    if h > 0 {
        format!("{h:02}:{m:02}:{s:02}")
    } else {
        format!("{m:02}:{s:02}")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_youtube_never_classified_as_image() {
        assert_eq!(
            classify_media_url(
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg"
            ),
            ("video".to_string(), "".to_string())
        );
        assert_eq!(
            classify_media_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ&format=jpg", ""),
            ("video".to_string(), "".to_string())
        );
    }

    #[test]
    fn test_direct_media_classification() {
        assert_eq!(
            classify_media_url("https://pbs.twimg.com/media/xyz?format=jpg", ""),
            ("image".to_string(), "jpg".to_string())
        );
        assert_eq!(
            classify_media_url("https://cdn.site.com/audio/track.mp3", ""),
            ("audio".to_string(), "mp3".to_string())
        );
        assert_eq!(
            classify_media_url("https://site.com/files/report.pdf", ""),
            ("document".to_string(), "pdf".to_string())
        );
        assert_eq!(
            classify_media_url("https://site.com/releases/app-v1.zip", ""),
            ("archive".to_string(), "zip".to_string())
        );
        assert_eq!(
            classify_media_url("data:image/png;base64,iVBORw0=", ""),
            ("image".to_string(), "png".to_string())
        );
    }

    #[test]
    fn test_direct_filename_and_format_spec() {
        assert_eq!(
            pick_direct_filename(
                "",
                "Releases · owner/repo",
                "https://github.com/owner/repo/releases/download/v1.0/tool-win64.zip"
            ),
            "tool-win64"
        );
        let spec = build_ytdlp_format_spec("best", "mp4_h264");
        assert!(spec.format_selector.contains("vcodec^=avc"));
        assert_eq!(spec.merge_output.as_deref(), Some("mp4"));
        assert_eq!(spec.format_sort.as_deref(), Some("vcodec:h264,acodec:aac"));
        assert!(is_youtube_host("https://www.youtube.com/watch?v=yenjUPQvyb8"));
        assert!(is_youtube_host("https://youtu.be/yenjUPQvyb8"));
        assert!(!is_youtube_host("https://example.com/video.mp4"));
        let audio = build_ytdlp_format_spec("audio_mp3", "mp4_h264");
        assert_eq!(audio.extract_audio.as_deref(), Some("mp3"));
    }
}
