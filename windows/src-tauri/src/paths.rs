use std::fs;
use std::path::{Path, PathBuf};

#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[cfg(windows)]
pub const CREATE_NO_WINDOW: u32 = 0x08000000;

pub fn data_dir() -> PathBuf {
    let base = dirs::data_local_dir().unwrap_or_else(|| {
        dirs::home_dir()
            .unwrap_or_else(|| PathBuf::from("."))
            .join("AppData")
            .join("Local")
    });
    let dir = base.join("IlhamDownloadManager");
    let _ = fs::create_dir_all(&dir);
    dir
}

pub fn managed_bin_dir(data_root: &Path) -> PathBuf {
    let dir = data_root.join("bin");
    let _ = fs::create_dir_all(&dir);
    dir
}

pub fn exe_dir() -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|d| d.to_path_buf()))
        .unwrap_or_else(|| std::env::current_dir().unwrap_or_else(|_| PathBuf::from(".")))
}

pub fn extension_dir() -> PathBuf {
    let base = exe_dir();
    let candidates = [
        base.join("browser-extension"),
        base.join("..").join("browser-extension"),
        base.join("..").join("..").join("browser-extension"),
        base.join("..").join("..").join("..").join("browser-extension"),
    ];
    for c in candidates {
        if c.is_dir() {
            return c;
        }
    }
    base.join("browser-extension")
}

pub fn default_download_folder() -> String {
    dirs::download_dir()
        .or_else(|| dirs::home_dir().map(|h| h.join("Downloads")))
        .unwrap_or_else(|| PathBuf::from("."))
        .to_string_lossy()
        .to_string()
}

pub fn settings_path(data_root: &Path) -> PathBuf {
    data_root.join("settings.json")
}

pub fn queue_path(data_root: &Path) -> PathBuf {
    data_root.join("queue.json")
}

pub fn history_path(data_root: &Path) -> PathBuf {
    data_root.join("history.json")
}

pub fn cookies_path(data_root: &Path) -> PathBuf {
    data_root.join("cookies.txt")
}

pub fn cookies_status(data_root: &Path) -> (bool, usize) {
    let p = cookies_path(data_root);
    let Ok(content) = fs::read_to_string(&p) else {
        return (false, 0);
    };
    let count = content
        .lines()
        .filter(|l| {
            let t = l.trim();
            !t.is_empty() && !t.starts_with('#') && t.contains('\t')
        })
        .count();
    (count > 0, count)
}

pub fn replace_file(src: &Path, dst: &Path) -> std::io::Result<()> {
    #[cfg(windows)]
    {
        if dst.exists() {
            let _ = fs::remove_file(dst);
        }
    }
    fs::rename(src, dst)
}

pub fn write_cookies_txt(data_root: &Path, cookies_txt: &str) -> usize {
    let p = cookies_path(data_root);
    let tmp = data_root.join("cookies.txt.tmp");
    let count = cookies_txt
        .lines()
        .filter(|l| {
            let t = l.trim();
            !t.is_empty() && !t.starts_with('#') && t.contains('\t')
        })
        .count();
    if count == 0 {
        return 0;
    }
    if fs::write(&tmp, cookies_txt).is_ok() {
        let _ = replace_file(&tmp, &p);
    }
    count
}

pub fn clear_cookies_file(data_root: &Path) {
    let p = cookies_path(data_root);
    if p.is_file() {
        let _ = fs::remove_file(p);
    }
}

pub fn detect_browsers() -> Vec<String> {
    let mut found = Vec::new();
    let local = std::env::var("LOCALAPPDATA").unwrap_or_default();
    let roaming = std::env::var("APPDATA").unwrap_or_default();
    let checks = [
        ("brave", Path::new(&local).join("BraveSoftware").join("Brave-Browser").join("User Data")),
        ("chrome", Path::new(&local).join("Google").join("Chrome").join("User Data")),
        ("edge", Path::new(&local).join("Microsoft").join("Edge").join("User Data")),
        ("firefox", Path::new(&roaming).join("Mozilla").join("Firefox").join("Profiles")),
        ("opera", Path::new(&roaming).join("Opera Software").join("Opera Stable")),
    ];
    for (name, path) in checks {
        if path.exists() {
            found.push(name.to_string());
        }
    }
    found
}

#[cfg(windows)]
pub fn get_windows_startup_enabled() -> bool {
    use winreg::enums::*;
    use winreg::RegKey;
    let hkcu = RegKey::predef(HKEY_CURRENT_USER);
    let Ok(key) = hkcu.open_subkey(r"Software\Microsoft\Windows\CurrentVersion\Run") else {
        return false;
    };
    key.get_value::<String, _>("IlhamDownloadManager").is_ok()
}

#[cfg(not(windows))]
pub fn get_windows_startup_enabled() -> bool {
    false
}

#[cfg(windows)]
pub fn set_windows_startup(enabled: bool) -> bool {
    use winreg::enums::*;
    use winreg::RegKey;
    let hkcu = RegKey::predef(HKEY_CURRENT_USER);
    let Ok((key, _)) = hkcu.create_subkey(r"Software\Microsoft\Windows\CurrentVersion\Run") else {
        return false;
    };
    if enabled {
        let exe = std::env::current_exe()
            .map(|p| p.to_string_lossy().to_string())
            .unwrap_or_default();
        if exe.is_empty() {
            return false;
        }
        let val = format!("\"{}\" --minimized", exe);
        key.set_value("IlhamDownloadManager", &val).is_ok()
    } else {
        let _ = key.delete_value("IlhamDownloadManager");
        true
    }
}

#[cfg(not(windows))]
pub fn set_windows_startup(_enabled: bool) -> bool {
    false
}

pub fn open_target_path(target: &str) {
    if target.is_empty() || !Path::new(target).exists() {
        return;
    }
    #[cfg(windows)]
    {
        let mut cmd = std::process::Command::new("cmd");
        cmd.args(["/C", "start", "", target]);
        cmd.creation_flags(CREATE_NO_WINDOW);
        let _ = cmd.spawn();
    }
}

pub fn reveal_in_explorer(file_path: &str, fallback_folder: &str) {
    #[cfg(windows)]
    {
        if !file_path.is_empty() && Path::new(file_path).is_file() {
            let norm = file_path.replace('/', "\\");
            let _ = std::process::Command::new("explorer")
                .args(["/select,", &norm])
                .spawn();
            return;
        }
        let folder = if !fallback_folder.is_empty() && Path::new(fallback_folder).is_dir() {
            fallback_folder.to_string()
        } else {
            Path::new(file_path)
                .parent()
                .map(|p| p.to_string_lossy().to_string())
                .unwrap_or_else(default_download_folder)
        };
        if Path::new(&folder).is_dir() {
            let _ = std::process::Command::new("explorer").arg(&folder).spawn();
        }
    }
    #[cfg(not(windows))]
    {
        let _ = (file_path, fallback_folder);
    }
}

pub fn kill_process_tree(pid: u32) {
    #[cfg(windows)]
    {
        let mut cmd = std::process::Command::new("taskkill");
        cmd.args(["/F", "/T", "/PID", &pid.to_string()]);
        cmd.creation_flags(CREATE_NO_WINDOW);
        let _ = cmd.output();
    }
    #[cfg(not(windows))]
    {
        let _ = pid;
    }
}
