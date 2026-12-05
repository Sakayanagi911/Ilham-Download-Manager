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

pub fn normalize_path_string(path: &Path) -> String {
    let abs = fs::canonicalize(path).unwrap_or_else(|_| path.to_path_buf());
    #[cfg(windows)]
    {
        let raw = abs.to_string_lossy().replace('/', "\\");
        if let Some(stripped) = raw.strip_prefix(r"\\?\UNC\") {
            format!(r"\\{stripped}")
        } else if let Some(stripped) = raw.strip_prefix(r"\\?\") {
            if stripped.len() < 255 {
                stripped.to_string()
            } else {
                raw
            }
        } else {
            raw
        }
    }
    #[cfg(not(windows))]
    {
        abs.to_string_lossy().to_string()
    }
}

#[cfg(windows)]
mod win_shell {
    use std::ffi::{c_void, OsStr};
    use std::os::windows::ffi::OsStrExt;
    use std::path::Path;

    const SW_SHOWNORMAL: i32 = 1;
    const COINIT_APARTMENTTHREADED: u32 = 0x2;

    #[link(name = "shell32")]
    extern "system" {
        fn ShellExecuteW(
            hwnd: *mut c_void,
            lp_operation: *const u16,
            lp_file: *const u16,
            lp_parameters: *const u16,
            lp_directory: *const u16,
            n_show_cmd: i32,
        ) -> isize;

        fn SHParseDisplayName(
            psz_name: *const u16,
            pbc: *mut c_void,
            ppidl: *mut *mut c_void,
            sfgao_in: u32,
            psfgao_out: *mut u32,
        ) -> i32;

        fn SHOpenFolderAndSelectItems(
            pidl_folder: *const c_void,
            cidl: u32,
            apidl: *const *const c_void,
            dw_flags: u32,
        ) -> i32;

        fn ILFree(pidl: *mut c_void);
    }

    #[link(name = "ole32")]
    extern "system" {
        fn CoInitializeEx(pv_reserved: *mut c_void, dw_coinit: u32) -> i32;
        fn CoUninitialize();
    }

    fn to_wide_null(s: &str) -> Vec<u16> {
        OsStr::new(s)
            .encode_wide()
            .chain(std::iter::once(0))
            .collect()
    }

    /// Launch a file or directory directly via Win32 ShellExecuteW (no cmd.exe metachar bugs).
    pub fn shell_open(path: &Path) -> bool {
        let norm = super::normalize_path_string(path);
        let verb = to_wide_null("open");
        let file = to_wide_null(&norm);
        let dir = if path.is_dir() {
            Some(to_wide_null(&norm))
        } else {
            path.parent()
                .filter(|p| p.is_dir())
                .map(|p| to_wide_null(&super::normalize_path_string(p)))
        };
        let dir_ptr = dir.as_ref().map(|v| v.as_ptr()).unwrap_or(std::ptr::null());
        unsafe {
            let res = ShellExecuteW(
                std::ptr::null_mut(),
                verb.as_ptr(),
                file.as_ptr(),
                std::ptr::null(),
                dir_ptr,
                SW_SHOWNORMAL,
            );
            res > 32
        }
    }

    /// Open exact parent folder in File Explorer and highlight the exact file via PIDL.
    /// Handles &, #, %, !, ~, commas, spaces, Japanese/Unicode, and emoji reliably.
    pub fn reveal_file(path: &Path) -> bool {
        let norm = super::normalize_path_string(path);
        let wide = to_wide_null(&norm);
        unsafe {
            let hr_co = CoInitializeEx(std::ptr::null_mut(), COINIT_APARTMENTTHREADED);
            let mut pidl: *mut c_void = std::ptr::null_mut();
            let hr_parse = SHParseDisplayName(
                wide.as_ptr(),
                std::ptr::null_mut(),
                &mut pidl,
                0,
                std::ptr::null_mut(),
            );
            let ok = if hr_parse >= 0 && !pidl.is_null() {
                let hr_open = SHOpenFolderAndSelectItems(pidl, 0, std::ptr::null(), 0);
                ILFree(pidl);
                hr_open >= 0
            } else {
                false
            };
            if hr_co >= 0 {
                CoUninitialize();
            }
            ok
        }
    }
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
        // Prefer the file's actual parent directory before falling back to global default folder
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

pub fn open_target_path(target: &str) -> bool {
    let trimmed = target.trim();
    if trimmed.is_empty() {
        return false;
    }
    let p = PathBuf::from(trimmed);
    if !p.exists() {
        return false;
    }
    #[cfg(windows)]
    {
        std::thread::spawn(move || {
            win_shell::shell_open(&p);
        });
        true
    }
    #[cfg(not(windows))]
    {
        let _ = p;
        false
    }
}

pub fn reveal_in_explorer(file_path: &str, fallback_folder: &str) {
    let (exact_file, target_dir) = resolve_reveal_target(file_path, fallback_folder);
    #[cfg(windows)]
    {
        std::thread::spawn(move || {
            if let Some(f) = exact_file {
                if win_shell::reveal_file(&f) {
                    return;
                }
            }
            if target_dir.is_dir() {
                win_shell::shell_open(&target_dir);
            }
        });
    }
    #[cfg(not(windows))]
    {
        let _ = (exact_file, target_dir);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_resolve_reveal_target_priority_and_special_chars() {
        let root = std::env::temp_dir().join(format!("idm_paths_test_{}", uuid::Uuid::new_v4()));
        let custom_dir = root.join("Custom Folder & Anime #1");
        let default_dir = root.join("Default Downloads");
        fs::create_dir_all(&custom_dir).unwrap();
        fs::create_dir_all(&default_dir).unwrap();

        let special_file = custom_dir.join("Organdy & Video, #1 ~ 日本語.mp4");
        fs::write(&special_file, b"ok").unwrap();

        // 1. Existing file with &, commas, #, ~, Unicode resolves as exact file
        let (f, dir) = resolve_reveal_target(
            &special_file.to_string_lossy(),
            &default_dir.to_string_lossy(),
        );
        assert_eq!(f.as_deref(), Some(special_file.as_path()));
        assert_eq!(dir, custom_dir);

        // 2. Deleted/moved file inside custom folder still opens custom_dir, NOT default_dir
        let missing_file = custom_dir.join("deleted_video.mp4");
        let (f2, dir2) = resolve_reveal_target(
            &missing_file.to_string_lossy(),
            &default_dir.to_string_lossy(),
        );
        assert!(f2.is_none());
        assert_eq!(dir2, custom_dir);

        // 3. Normalized path has no \\?\ prefix for normal paths
        let norm = normalize_path_string(&special_file);
        assert!(!norm.starts_with(r"\\?\"));

        let _ = fs::remove_dir_all(&root);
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
