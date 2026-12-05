use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

pub fn data_dir() -> PathBuf {
    let base = std::env::var_os("XDG_DATA_HOME")
        .filter(|v| !v.is_empty())
        .map(PathBuf::from)
        .or_else(dirs::data_local_dir)
        .unwrap_or_else(|| {
            dirs::home_dir()
                .unwrap_or_else(|| PathBuf::from("."))
                .join(".local")
                .join("share")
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
    let mut candidates = vec![
        base.join("browser-extension"),
        PathBuf::from("/opt/ilham-download-manager/browser-extension"),
        PathBuf::from("/usr/share/ilham-download-manager/browser-extension"),
        base.join("..").join("browser-extension"),
        base.join("..").join("..").join("browser-extension"),
        base.join("..").join("..").join("..").join("browser-extension"),
    ];
    if let Ok(appdir) = std::env::var("APPDIR") {
        let ad = PathBuf::from(appdir);
        candidates.insert(0, ad.join("usr").join("bin").join("browser-extension"));
        candidates.insert(1, ad.join("usr").join("share").join("ilham-download-manager").join("browser-extension"));
    }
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
    match fs::rename(src, dst) {
        Ok(()) => Ok(()),
        Err(_) => {
            fs::copy(src, dst)?;
            let _ = fs::remove_file(src);
            Ok(())
        }
    }
}

pub fn set_executable(path: &Path) {
    #[cfg(unix)]
    {
        if let Ok(meta) = fs::metadata(path) {
            let mut perms = meta.permissions();
            perms.set_mode(0o755);
            let _ = fs::set_permissions(path, perms);
        }
    }
    #[cfg(not(unix))]
    {
        let _ = path;
    }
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
    let home = dirs::home_dir().unwrap_or_else(|| PathBuf::from("."));
    let xdg_cfg = std::env::var_os("XDG_CONFIG_HOME")
        .filter(|v| !v.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| home.join(".config"));

    let checks: &[(&str, Vec<PathBuf>)] = &[
        (
            "brave",
            vec![
                xdg_cfg.join("BraveSoftware/Brave-Browser"),
                home.join(".var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser"),
                home.join("snap/brave/current/.config/BraveSoftware/Brave-Browser"),
            ],
        ),
        (
            "chrome",
            vec![
                xdg_cfg.join("google-chrome"),
                home.join(".var/app/com.google.Chrome/config/google-chrome"),
            ],
        ),
        (
            "chromium",
            vec![
                xdg_cfg.join("chromium"),
                home.join("snap/chromium/common/chromium"),
                home.join(".var/app/org.chromium.Chromium/config/chromium"),
            ],
        ),
        (
            "edge",
            vec![
                xdg_cfg.join("microsoft-edge"),
                home.join(".var/app/com.microsoft.Edge/config/microsoft-edge"),
            ],
        ),
        (
            "firefox",
            vec![
                home.join(".mozilla/firefox"),
                home.join("snap/firefox/common/.mozilla/firefox"),
                home.join(".var/app/org.mozilla.firefox/.mozilla/firefox"),
            ],
        ),
        (
            "opera",
            vec![
                xdg_cfg.join("opera"),
                home.join("snap/opera/current/.config/opera"),
            ],
        ),
    ];

    let mut found = Vec::new();
    for (name, paths) in checks {
        if paths.iter().any(|p| p.is_dir()) {
            found.push((*name).to_string());
        }
    }
    found
}

fn autostart_desktop_path() -> PathBuf {
    let xdg_cfg = std::env::var_os("XDG_CONFIG_HOME")
        .filter(|v| !v.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            dirs::home_dir()
                .unwrap_or_else(|| PathBuf::from("."))
                .join(".config")
        });
    xdg_cfg.join("autostart").join("ilham-download-manager.desktop")
}

pub fn get_startup_enabled() -> bool {
    autostart_desktop_path().is_file()
}

pub fn set_startup_enabled(enabled: bool) -> bool {
    let path = autostart_desktop_path();
    if !enabled {
        if path.is_file() {
            let _ = fs::remove_file(&path);
        }
        return true;
    }

    if let Some(parent) = path.parent() {
        let _ = fs::create_dir_all(parent);
    }

    // Prefer $APPIMAGE path when launched via AppImage so reboot autostart stays valid
    let exe_str = std::env::var("APPIMAGE")
        .ok()
        .filter(|s| !s.trim().is_empty() && Path::new(s).is_file())
        .or_else(|| {
            std::env::current_exe()
                .ok()
                .map(|p| p.to_string_lossy().to_string())
        })
        .unwrap_or_default();

    if exe_str.is_empty() {
        return false;
    }

    let content = format!(
        "[Desktop Entry]\n\
         Type=Application\n\
         Name=Ilham Download Manager\n\
         Comment=Ilham Download Manager Background Tray\n\
         Exec=\"{exe_str}\" --minimized\n\
         Icon=ilham-download-manager\n\
         Terminal=false\n\
         X-GNOME-Autostart-enabled=true\n"
    );
    fs::write(&path, content).is_ok()
}

pub fn normalize_path_string(path: &Path) -> String {
    let abs = fs::canonicalize(path).unwrap_or_else(|_| path.to_path_buf());
    abs.to_string_lossy().to_string()
}

pub fn resolve_reveal_target(file_path: &str, fallback_folder: &str) -> (Option<PathBuf>, PathBuf) {
    let fp = file_path.trim();
    if !fp.is_empty() {
        let p = PathBuf::from(fp);
        if p.is_file() {
            let parent = p
                .parent()
                .map(|d| d.to_path_buf())
                .unwrap_or_else(|| PathBuf::from(default_download_folder()));
            return (Some(p), parent);
        }
        if p.is_dir() {
            return (None, p);
        }
        if let Some(parent) = p.parent() {
            if parent.is_dir() {
                return (None, parent.to_path_buf());
            }
        }
    }
    let fb = fallback_folder.trim();
    if !fb.is_empty() {
        let fb_path = PathBuf::from(fb);
        if fb_path.is_dir() {
            return (None, fb_path);
        }
    }
    (None, PathBuf::from(default_download_folder()))
}

fn spawn_desktop_open(path: &Path) {
    let norm = normalize_path_string(path);
    if let Ok(xdg) = which::which("xdg-open") {
        let _ = Command::new(xdg)
            .arg(&norm)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn();
        return;
    }
    if let Ok(gio) = which::which("gio") {
        let _ = Command::new(gio)
            .args(["open", &norm])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn();
    }
}

pub fn open_target_path(target: &str) -> bool {
    let trimmed = target.trim();
    if trimmed.is_empty() {
        return false;
    }
    let p = PathBuf::from(trimmed);
    if !p.exists() {
        return false;
    }
    std::thread::spawn(move || {
        spawn_desktop_open(&p);
    });
    true
}

pub fn reveal_in_explorer(file_path: &str, fallback_folder: &str) {
    let (exact_file, target_dir) = resolve_reveal_target(file_path, fallback_folder);
    std::thread::spawn(move || {
        if let Some(f) = exact_file {
            let abs = fs::canonicalize(&f).unwrap_or(f);
            if let Ok(uri) = url::Url::from_file_path(&abs) {
                if let Ok(dbus_send) = which::which("dbus-send") {
                    let ok = Command::new(dbus_send)
                        .args([
                            "--session",
                            "--type=method_call",
                            "--print-reply",
                            "--dest=org.freedesktop.FileManager1",
                            "/org/freedesktop/FileManager1",
                            "org.freedesktop.FileManager1.ShowItems",
                            &format!("array:string:{}", uri.as_str()),
                            "string:",
                        ])
                        .stdin(Stdio::null())
                        .stdout(Stdio::null())
                        .stderr(Stdio::null())
                        .status()
                        .map(|s| s.success())
                        .unwrap_or(false);
                    if ok {
                        return;
                    }
                }
            }
        }
        if target_dir.is_dir() {
            spawn_desktop_open(&target_dir);
        }
    });
}

pub fn kill_process_tree(pid: u32) {
    let pid_str = pid.to_string();
    let _ = Command::new("pkill")
        .args(["-TERM", "-P", &pid_str])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
    let _ = Command::new("kill")
        .args(["-TERM", &pid_str])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
    std::thread::sleep(std::time::Duration::from_millis(120));
    let _ = Command::new("pkill")
        .args(["-KILL", "-P", &pid_str])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
    let _ = Command::new("kill")
        .args(["-KILL", &pid_str])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_resolve_reveal_target_priority_and_special_chars() {
        let root = std::env::temp_dir().join(format!("idm_linux_paths_{}", uuid::Uuid::new_v4()));
        let custom_dir = root.join("Custom Folder & Anime #1");
        let default_dir = root.join("Default Downloads");
        fs::create_dir_all(&custom_dir).unwrap();
        fs::create_dir_all(&default_dir).unwrap();

        let special_file = custom_dir.join("Organdy & Video, #1 ~ 日本語.mp4");
        fs::write(&special_file, b"ok").unwrap();

        let (f, dir) = resolve_reveal_target(
            &special_file.to_string_lossy(),
            &default_dir.to_string_lossy(),
        );
        assert_eq!(f.as_deref(), Some(special_file.as_path()));
        assert_eq!(dir, custom_dir);

        let missing_file = custom_dir.join("deleted_video.mp4");
        let (f2, dir2) = resolve_reveal_target(
            &missing_file.to_string_lossy(),
            &default_dir.to_string_lossy(),
        );
        assert!(f2.is_none());
        assert_eq!(dir2, custom_dir);

        let uri = url::Url::from_file_path(&special_file).unwrap();
        assert!(uri.as_str().starts_with("file:///"));
        assert!(uri.as_str().contains("%231"));

        let _ = fs::remove_dir_all(&root);
    }
}
