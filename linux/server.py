"""
Ilham Download Manager - Flask Backend Server
Receives download requests & live browser cookies from the extension on port 5000.
Supports format selection, H.264 anti-AV1 output, automatic cookie fallback,
and Pause / Resume / Retry on connection errors.
"""

import os
import sys
import json
import threading
from datetime import datetime

from app_paths import IS_FROZEN, get_data_dir, setup_ffmpeg_path, get_ffmpeg_location

setup_ffmpeg_path()

from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS

try:
    import yt_dlp
except ImportError:
    if not IS_FROZEN:
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "yt-dlp"])
        import yt_dlp
    else:
        raise RuntimeError("yt-dlp is not bundled in this build")

from downloader_core import (
    DownloadPausedError,
    DownloadCancelledError,
    get_default_browser,
    get_base_ydl_extras,
    get_resumable_ydl_opts,
    get_cookies_status,
    write_cookies_txt,
    build_ytdlp_format,
    build_cookie_strategies,
    build_http_headers,
    resolve_download_candidates,
    pick_best_title,
    pick_direct_filename,
    is_cookie_or_auth_error,
    is_dpapi_error,
    format_auth_failure_message,
    ensure_compatible_video,
    MultiStreamProgressTracker,
    resolve_output_path,
    classify_media_url,
    probe_http_resource,
    download_direct_file,
    has_dedicated_extractor,
)

app = Flask(__name__)
CORS(app)  # Allow browser extension cross-origin requests


@app.after_request
def add_pna_headers(response):
    """Allow Private Network Access requests from Chrome/Brave."""
    response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response

# ─── Configuration ───
BASE_DIR = get_data_dir()
QUEUE_FILE = os.path.join(BASE_DIR, "server_queue.json")
DOWNLOAD_FOLDER = os.path.join(os.path.expanduser("~"), "Downloads")
DEFAULT_BROWSER = get_default_browser() or "Auto (recommended)"

# ─── Download State Tracking ───
downloads = {}  # id -> dict
control_flags = {}  # id -> {"pause": threading.Event, "cancel": threading.Event}
download_counter = 0
lock = threading.Lock()

# Optional GUI bridge callbacks registered by app.py
_gui_download_handler = None
_gui_control_handler = None


def set_gui_handlers(download_handler=None, control_handler=None):
    """Register GUI handlers so extension downloads open the IDM desktop dialog."""
    global _gui_download_handler, _gui_control_handler
    _gui_download_handler = download_handler
    _gui_control_handler = control_handler


def sync_gui_state(download_id: int | None, **fields):
    """Update download state entry from GUI thread so extension reflects live status."""
    if download_id is None:
        return
    with lock:
        if download_id in downloads:
            downloads[download_id].update(fields)
            _save_queue_locked()


def remove_server_entry(download_id: int | None):
    """Remove an unconfirmed or cancelled entry from server tracking cleanly."""
    if download_id is None:
        return
    with lock:
        flags = control_flags.pop(download_id, None)
        if flags:
            flags["cancel"].set()
        if download_id in downloads:
            downloads.pop(download_id, None)
            _save_queue_locked()


def get_settings():
    """Load settings from settings.json if exists."""
    settings_path = os.path.join(BASE_DIR, "settings.json")
    try:
        with open(settings_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_queue_locked():
    """Persist recent/unfinished server downloads to server_queue.json (caller holds lock)."""
    try:
        # Never persist transient awaiting_confirm dialogs across restarts
        items = [d for d in downloads.values() if d.get("status") != "awaiting_confirm"][-40:]
        serializable = []
        for item in items:
            copy_item = dict(item)
            if copy_item.get("status") in ("queued", "fetching_info", "downloading", "processing", "converting"):
                copy_item["status"] = "paused"
                copy_item["speed"] = ""
                copy_item["eta"] = ""
            serializable.append(copy_item)
        tmp_path = QUEUE_FILE + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump({"counter": download_counter, "items": serializable}, f, indent=2)
        os.replace(tmp_path, QUEUE_FILE)
    except Exception:
        pass


def _load_queue():
    """Restore previous server downloads on startup so paused/errored items can be resumed."""
    global download_counter
    if not os.path.isfile(QUEUE_FILE):
        return
    try:
        with open(QUEUE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        items = data.get("items", []) if isinstance(data, dict) else []
        max_id = int(data.get("counter", 0)) if isinstance(data, dict) else 0
        with lock:
            for item in items:
                did = int(item["id"])
                max_id = max(max_id, did)
                if item.get("status") == "awaiting_confirm":
                    continue
                if item.get("status") in ("queued", "fetching_info", "downloading", "processing", "converting"):
                    item["status"] = "paused"
                item["speed"] = ""
                item["eta"] = ""
                downloads[did] = item
                control_flags[did] = {
                    "pause": threading.Event(),
                    "cancel": threading.Event(),
                }
            download_counter = max_id
    except Exception:
        pass


def _ensure_flags(download_id: int) -> dict:
    with lock:
        if download_id not in control_flags:
            control_flags[download_id] = {
                "pause": threading.Event(),
                "cancel": threading.Event(),
            }
        return control_flags[download_id]


def do_download(
    download_id,
    url,
    quality="best",
    out_format="mp4_h264",
    browser=None,
    save_folder=None,
    is_resume=False,
    media_url="",
    page_title="",
    referer="",
    user_agent="",
    media_category="",
    detected_ext="",
):
    """Perform download in background thread for any file type (video, image, audio, doc, archive) with pause/resume."""
    settings = get_settings()
    if not save_folder or not os.path.isdir(save_folder):
        save_folder = settings.get("download_folder", DOWNLOAD_FOLDER)
    if not os.path.isdir(save_folder):
        save_folder = DOWNLOAD_FOLDER

    if not browser:
        browser = settings.get("browser", "Auto (recommended)")

    flags = _ensure_flags(download_id)
    pause_ev = flags["pause"]
    cancel_ev = flags["cancel"]

    def check_control():
        if cancel_ev.is_set():
            raise DownloadCancelledError("Download cancelled by user")
        if pause_ev.is_set():
            raise DownloadPausedError("Download paused by user")

    def on_direct_progress(pct, speed_str, eta_str, dl_bytes, tot_bytes, _stage):
        with lock:
            if download_id in downloads:
                downloads[download_id].update({
                    "status": "downloading",
                    "percent": round(pct, 1),
                    "downloaded_bytes": int(dl_bytes or 0),
                    "total_bytes": int(tot_bytes or 0),
                    "speed": speed_str or "",
                    "eta": eta_str or "",
                    "error": "",
                })

    def on_direct_status(st_key, _msg):
        with lock:
            if download_id in downloads:
                downloads[download_id]["status"] = st_key

    def on_direct_postprocess(_msg):
        with lock:
            if download_id in downloads:
                downloads[download_id]["status"] = "processing"

    def run_direct(target_url, cat, ext_hint):
        final_path = download_direct_file(
            target_url,
            save_folder=save_folder,
            custom_filename="",
            category=cat,
            out_format=out_format,
            detected_ext=ext_hint,
            base_dir=BASE_DIR,
            referer=referer or url,
            user_agent=user_agent,
            is_resume=is_resume,
            check_control=check_control,
            on_progress=on_direct_progress,
            on_status=on_direct_status,
            on_postprocess=on_direct_postprocess,
        )
        actual_size = os.path.getsize(final_path) if final_path and os.path.isfile(final_path) else 0
        with lock:
            if download_id in downloads:
                payload = {
                    "status": "complete",
                    "percent": 100,
                    "title": page_title or os.path.basename(final_path) or "Downloaded File",
                    "speed": "",
                    "eta": "",
                    "error": "",
                }
                if actual_size > 0:
                    payload["total_bytes"] = actual_size
                    payload["downloaded_bytes"] = actual_size
                downloads[download_id].update(payload)
                _save_queue_locked()

    def run_direct_safe(target_url, cat_arg, ext_arg):
        try:
            run_direct(target_url, cat_arg, ext_arg)
        except (DownloadCancelledError, DownloadPausedError) as ctrl_err:
            st = "cancelled" if isinstance(ctrl_err, DownloadCancelledError) else "paused"
            with lock:
                if download_id in downloads:
                    downloads[download_id].update({"status": st, "speed": "", "eta": ""})
                    _save_queue_locked()
        except Exception as exc:
            with lock:
                if download_id in downloads:
                    downloads[download_id].update({
                        "status": "error", "speed": "", "eta": "", "error": str(exc)[:260]
                    })
                    _save_queue_locked()

    candidates = resolve_download_candidates(url, media_url)
    guessed_cat, guessed_ext = classify_media_url(url, media_url)
    cat = (media_category or guessed_cat or "").lower()
    ext_hint = detected_ext or guessed_ext

    # Route known non-video URLs or probed direct files immediately
    if cat in ("image", "audio", "document", "archive", "file"):
        run_direct_safe(candidates[0] if candidates else url, cat, ext_hint)
        return

    for cand_url in candidates:
        if not has_dedicated_extractor(cand_url):
            probe = probe_http_resource(cand_url, base_dir=BASE_DIR, referer=referer or url, user_agent=user_agent)
            if probe.get("ok") and probe.get("category") in ("image", "audio", "document", "archive", "file"):
                with lock:
                    if download_id in downloads:
                        downloads[download_id]["title"] = pick_direct_filename(
                            probe.get("filename", ""),
                            page_title,
                            probe.get("url") or cand_url,
                        )
                run_direct_safe(probe.get("url") or cand_url, probe["category"], probe.get("ext", ""))
                return

    fmt_spec = build_ytdlp_format(quality, out_format)
    strategies = build_cookie_strategies(browser, BASE_DIR)
    has_cookies_txt, _ = get_cookies_status(BASE_DIR)

    postprocessed_files = []
    downloaded_files = []
    tracker = MultiStreamProgressTracker()

    def progress_hook(d):
        check_control()
        if d["status"] == "downloading":
            percent, combined_dl, combined_total = tracker.update(d)
            with lock:
                if download_id in downloads:
                    downloads[download_id].update({
                        "status": "downloading",
                        "percent": round(percent, 1),
                        "downloaded_bytes": combined_dl,
                        "total_bytes": combined_total,
                        "speed": d.get("_speed_str", ""),
                        "eta": d.get("_eta_str", ""),
                        "error": "",
                    })
        elif d["status"] == "finished":
            tracker.update(d)
            fn = d.get("filename")
            if fn:
                downloaded_files.append(fn)
            with lock:
                if download_id in downloads:
                    downloads[download_id]["status"] = "processing"
                    downloads[download_id]["percent"] = 100

    def postprocessor_hook(d):
        if d["status"] == "finished":
            fp = d.get("info_dict", {}).get("filepath")
            if fp:
                postprocessed_files.append(fp)

    base_opts = {
        **get_base_ydl_extras(),
        **get_resumable_ydl_opts(is_resume=is_resume),
        "format": fmt_spec["format"],
        "outtmpl": os.path.join(save_folder, "%(title)s.%(ext)s"),
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
        "quiet": True,
        "no_warnings": True,
        "postprocessors": fmt_spec["postprocessors"],
    }

    if fmt_spec["merge_output_format"]:
        base_opts["merge_output_format"] = fmt_spec["merge_output_format"]
    if fmt_spec["format_sort"]:
        base_opts["format_sort"] = fmt_spec["format_sort"]

    last_error = None
    had_dpapi_error = False

    for cand_url in candidates:
        headers = build_http_headers(cand_url, referer or url, user_agent)
        for _, cookie_opts in strategies:
            postprocessed_files.clear()
            downloaded_files.clear()
            try:
                check_control()
                attempt_opts = {**base_opts, **cookie_opts}
                if headers:
                    attempt_opts["http_headers"] = headers
                with yt_dlp.YoutubeDL(attempt_opts) as ydl:
                    with lock:
                        if download_id in downloads:
                            downloads[download_id]["status"] = "fetching_info"
                    info = ydl.extract_info(cand_url, download=False)
                    check_control()

                    tracker.seed_from_info(info)
                    title = pick_best_title(info.get("title", ""), page_title, media_url)
                    if title != info.get("title"):
                        attempt_opts["outtmpl"] = os.path.join(save_folder, f"{title}.%(ext)s")
                    with lock:
                        if download_id in downloads:
                            downloads[download_id]["title"] = title
                            _save_queue_locked()

                    if attempt_opts["outtmpl"] != base_opts["outtmpl"]:
                        with yt_dlp.YoutubeDL(attempt_opts) as ydl2:
                            ydl2.download([cand_url])
                            final_path = resolve_output_path(
                                ydl2, info, fmt_spec["merge_output_format"],
                                postprocessed_files, downloaded_files
                            )
                    else:
                        ydl.download([cand_url])
                        final_path = resolve_output_path(
                            ydl, info, fmt_spec["merge_output_format"],
                            postprocessed_files, downloaded_files
                        )

                def _on_transcode_status(_msg):
                    with lock:
                        if download_id in downloads:
                            downloads[download_id]["status"] = "converting"

                ensure_compatible_video(
                    final_path,
                    info,
                    force_h264=fmt_spec["force_h264"],
                    merge_ext=fmt_spec["merge_output_format"],
                    target_height=fmt_spec["target_height"],
                    on_status=_on_transcode_status,
                )

                actual_size = os.path.getsize(final_path) if final_path and os.path.isfile(final_path) else 0
                with lock:
                    if download_id in downloads:
                        update_payload = {
                            "status": "complete",
                            "percent": 100,
                            "speed": "",
                            "eta": "",
                            "error": "",
                        }
                        if actual_size > 0:
                            update_payload["total_bytes"] = actual_size
                            update_payload["downloaded_bytes"] = actual_size
                        downloads[download_id].update(update_payload)
                        _save_queue_locked()
                return

            except Exception as e:
                if isinstance(e, DownloadCancelledError) or cancel_ev.is_set():
                    with lock:
                        if download_id in downloads:
                            downloads[download_id].update({
                                "status": "cancelled",
                                "speed": "",
                                "eta": "",
                            })
                            _save_queue_locked()
                    return

                if isinstance(e, DownloadPausedError) or pause_ev.is_set():
                    with lock:
                        if download_id in downloads:
                            downloads[download_id].update({
                                "status": "paused",
                                "speed": "",
                                "eta": "",
                            })
                            _save_queue_locked()
                    return

                err_str = str(e)
                if is_dpapi_error(err_str):
                    had_dpapi_error = True
                last_error = e
                if is_cookie_or_auth_error(err_str):
                    continue
                # Non-auth error (e.g. Unsupported URL on page): break inner loop to try next candidate URL
                break

    msg = format_auth_failure_message(last_error, had_dpapi_error, has_cookies_txt)
    with lock:
        if download_id in downloads:
            downloads[download_id].update({
                "status": "error",
                "speed": "",
                "eta": "",
                "error": msg[:260],
            })
            _save_queue_locked()


# Load previous queue on import
_load_queue()


# ─── API Routes ───

@app.route("/")
def index():
    """Simple status page."""
    has_cookies, cookie_count = get_cookies_status(BASE_DIR)
    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head><title>Ilham Download Manager</title>
    <style>
        body { font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif; background: #0B1120; color: #F8FAFC;
               display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; }
        .card { background: #111827; padding: 36px 44px; border-radius: 20px; text-align: center;
                border: 1px solid #1F2937; box-shadow: 0 20px 50px rgba(0, 0, 0, 0.45); max-width: 440px; }
        h1 { color: #F8FAFC; margin: 0 0 8px 0; font-size: 22px; letter-spacing: -0.3px; }
        .badge { display: inline-block; background: rgba(37,99,235,0.22); border: 1px solid rgba(59,130,246,0.4);
                 color: #93C5FD; font-size: 11px; font-weight: 700; padding: 3px 10px; border-radius: 999px; margin-bottom: 14px; }
        p { color: #94A3B8; margin: 0 0 18px 0; font-size: 14px; }
        .status { background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.35); padding: 14px 24px;
                  border-radius: 12px; color: #6EE7B7; font-weight: 600; font-size: 13px; line-height: 1.6; }
        .active { color: #10B981; }
    </style></head>
    <body>
        <div class="card">
            <h1>Ilham Download Manager</h1>
            <div class="badge">Version 1.0.2</div>
            <p>Integrated backend server is active and ready for browser extension requests.</p>
            <div class="status">
                <span class="active">● Online</span> &bull; Port 5000
                <br><small>{{ count }} tracked items &bull; Cookies: {{ cookies_info }}</small>
            </div>
        </div>
    </body></html>
    """, count=len(downloads), cookies_info=f"{cookie_count} synced" if has_cookies else "not synced")


@app.route("/sync-cookies", methods=["POST"])
def sync_cookies():
    """Receive decrypted Netscape cookies.txt from browser extension."""
    data = request.get_json(force=True) if request.is_json else {}
    cookies_txt = data.get("cookies_txt", "")
    ok, count = write_cookies_txt(cookies_txt, BASE_DIR)
    if not ok:
        return jsonify({"success": False, "error": "No valid cookies provided"}), 400
    return jsonify({"success": True, "count": count})


@app.route("/download", methods=["POST"])
def start_download():
    """Start a new download. Called by browser extension."""
    global download_counter

    data = request.get_json(force=True) if request.is_json else request.form.to_dict()

    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "No URL provided"}), 400

    cookies_txt = data.get("cookies_txt")
    if cookies_txt:
        write_cookies_txt(cookies_txt, BASE_DIR)

    quality = data.get("quality", "best")
    out_format = data.get("format", "mp4_h264")
    browser = data.get("browser", None)
    media_url = (data.get("media_url") or "").strip()
    page_title = (data.get("page_title") or "").strip()
    referer = (data.get("referer") or "").strip()
    user_agent = (data.get("user_agent") or "").strip()
    media_category = (data.get("media_category") or "").strip().lower()
    detected_ext = (data.get("detected_ext") or "").strip().lower()
    settings = get_settings()
    save_folder = settings.get("download_folder", DOWNLOAD_FOLDER)
    use_idm_dialog = bool(_gui_download_handler) and bool(settings.get("auto_open_idm", True))
    init_title = (page_title[:80] if page_title else "Fetching info...")

    with lock:
        download_counter += 1
        did = download_counter
        downloads[did] = {
            "id": did,
            "url": url,
            "media_url": media_url,
            "page_title": page_title,
            "referer": referer,
            "user_agent": user_agent,
            "media_category": media_category,
            "detected_ext": detected_ext,
            "title": init_title,
            "quality": quality,
            "format": out_format,
            "browser": browser or settings.get("browser", "Auto (recommended)"),
            "save_folder": save_folder,
            "status": "awaiting_confirm" if use_idm_dialog else "queued",
            "percent": 0,
            "speed": "",
            "eta": "",
            "error": "",
            "managed_by_gui": bool(_gui_download_handler),
            "started": datetime.now().isoformat(),
        }
        control_flags[did] = {
            "pause": threading.Event(),
            "cancel": threading.Event(),
        }
        _save_queue_locked()

    if use_idm_dialog and _gui_download_handler:
        _gui_download_handler(
            did, url, quality, out_format, browser,
            media_url, page_title, referer, user_agent,
            media_category, detected_ext,
        )
        return jsonify({
            "success": True,
            "download_id": did,
            "message": f"IDM dialog opened for #{did}",
        })

    thread = threading.Thread(
        target=do_download,
        args=(
            did, url, quality, out_format, browser, save_folder, False,
            media_url, page_title, referer, user_agent, media_category, detected_ext,
        ),
        daemon=True,
    )
    thread.start()

    return jsonify({
        "success": True,
        "download_id": did,
        "message": f"Download #{did} started!",
    })


@app.route("/pause/<int:download_id>", methods=["POST"])
def pause_download(download_id):
    """Pause an active download while preserving .part progress."""
    with lock:
        if download_id not in downloads:
            return jsonify({"success": False, "error": "Download not found"}), 404
        dl = downloads[download_id]
        managed = dl.get("managed_by_gui")
        if dl["status"] not in ("queued", "fetching_info", "downloading"):
            return jsonify({"success": False, "error": f"Cannot pause in status: {dl['status']}"}), 400
        flags = control_flags.setdefault(download_id, {"pause": threading.Event(), "cancel": threading.Event()})
        flags["pause"].set()
        dl["status"] = "paused"
        dl["speed"] = ""
        dl["eta"] = ""
        _save_queue_locked()
    if managed and _gui_control_handler:
        _gui_control_handler(download_id, "pause")
    return jsonify({"success": True, "download_id": download_id, "status": "paused"})


@app.route("/resume/<int:download_id>", methods=["POST"])
def resume_download(download_id):
    """Resume a paused, errored, or cancelled download from its .part file."""
    data = request.get_json(silent=True) or {}
    cookies_txt = data.get("cookies_txt")
    if cookies_txt:
        write_cookies_txt(cookies_txt, BASE_DIR)

    with lock:
        if download_id not in downloads:
            return jsonify({"success": False, "error": "Download not found"}), 404
        dl = downloads[download_id]
        managed = dl.get("managed_by_gui")
        if dl["status"] in ("queued", "fetching_info", "downloading", "processing", "converting"):
            return jsonify({"success": False, "error": "Download is already active"}), 400
        flags = control_flags.setdefault(download_id, {"pause": threading.Event(), "cancel": threading.Event()})
        flags["pause"].clear()
        flags["cancel"].clear()
        dl["status"] = "queued"
        dl["error"] = ""
        dl["speed"] = ""
        dl["eta"] = ""
        _save_queue_locked()

        url = dl["url"]
        quality = dl.get("quality", "best")
        out_format = dl.get("format", "mp4_h264")
        browser = dl.get("browser")
        save_folder = dl.get("save_folder")
        media_url = dl.get("media_url", "")
        page_title = dl.get("page_title", "")
        referer = dl.get("referer", "")
        user_agent = dl.get("user_agent", "")
        media_category = dl.get("media_category", "")
        detected_ext = dl.get("detected_ext", "")

    if managed and _gui_control_handler:
        _gui_control_handler(download_id, "resume")
        return jsonify({
            "success": True,
            "download_id": download_id,
            "message": f"Download #{download_id} resumed!",
        })

    thread = threading.Thread(
        target=do_download,
        args=(
            download_id, url, quality, out_format, browser, save_folder, True,
            media_url, page_title, referer, user_agent, media_category, detected_ext,
        ),
        daemon=True,
    )
    thread.start()

    return jsonify({
        "success": True,
        "download_id": download_id,
        "message": f"Download #{download_id} resumed!",
    })


@app.route("/cancel/<int:download_id>", methods=["POST"])
def cancel_download(download_id):
    """Cancel a download."""
    with lock:
        if download_id not in downloads:
            return jsonify({"success": False, "error": "Download not found"}), 404
        managed = downloads[download_id].get("managed_by_gui")
        flags = control_flags.setdefault(download_id, {"pause": threading.Event(), "cancel": threading.Event()})
        flags["cancel"].set()
        downloads[download_id].update({"status": "cancelled", "speed": "", "eta": ""})
        _save_queue_locked()
    if managed and _gui_control_handler:
        _gui_control_handler(download_id, "cancel")
    return jsonify({"success": True, "download_id": download_id, "status": "cancelled"})


@app.route("/remove/<int:download_id>", methods=["POST", "DELETE"])
def remove_download(download_id):
    """Remove a download entry (including stale awaiting_confirm entries) from tracking list."""
    with lock:
        if download_id not in downloads:
            return jsonify({"success": True, "download_id": download_id})
        managed = downloads[download_id].get("managed_by_gui")
        was_waiting = downloads[download_id].get("status") == "awaiting_confirm"
        flags = control_flags.pop(download_id, None)
        if flags:
            flags["cancel"].set()
        downloads.pop(download_id, None)
        _save_queue_locked()
    if managed and _gui_control_handler:
        _gui_control_handler(download_id, "dismiss_prompt" if was_waiting else "remove")
    return jsonify({"success": True, "download_id": download_id})


@app.route("/clear-completed", methods=["POST", "DELETE"])
def clear_completed():
    """Clear finished, cancelled, and stale awaiting_confirm entries from extension queue."""
    removed_ids = []
    with lock:
        for did, dl in list(downloads.items()):
            if dl.get("status") in ("complete", "cancelled", "awaiting_confirm"):
                removed_ids.append(did)
                flags = control_flags.pop(did, None)
                if flags:
                    flags["cancel"].set()
                downloads.pop(did, None)
        _save_queue_locked()
    return jsonify({"success": True, "removed": removed_ids})


@app.route("/status", methods=["GET"])
def get_status():
    """Get status of all downloads."""
    with lock:
        return jsonify(list(downloads.values()))


@app.route("/status/<int:download_id>", methods=["GET"])
def get_download_status(download_id):
    """Get status of a specific download."""
    with lock:
        if download_id in downloads:
            return jsonify(downloads[download_id])
        return jsonify({"error": "Download not found"}), 404


@app.route("/settings", methods=["GET", "POST"])
def handle_server_settings():
    """Get or update persistent settings."""
    settings_path = os.path.join(BASE_DIR, "settings.json")
    if request.method == "POST":
        incoming = request.get_json(silent=True) or {}
        cur = get_settings()
        for key in ("language", "theme", "download_folder", "browser", "resolution", "format", "sound_enabled"):
            if key in incoming:
                cur[key] = incoming[key]
        try:
            with open(settings_path, "w", encoding="utf-8") as f:
                json.dump(cur, f, indent=2)
        except Exception:
            pass
    settings = get_settings()
    has_cookies, cookie_count = get_cookies_status(BASE_DIR)
    return jsonify({
        "download_folder": settings.get("download_folder", DOWNLOAD_FOLDER),
        "browser": settings.get("browser", DEFAULT_BROWSER),
        "resolution": settings.get("resolution", "Best (1080p)"),
        "format": settings.get("format", "MP4 (H.264)"),
        "language": settings.get("language", "en"),
        "sound_enabled": settings.get("sound_enabled", True),
        "cookies_synced": has_cookies,
        "cookies_count": cookie_count,
    })


@app.route("/history", methods=["GET", "DELETE"])
def server_history():
    """Read or clear persistent download history."""
    hist_path = os.path.join(BASE_DIR, "history.json")
    if request.method == "DELETE":
        try:
            with open(hist_path, "w", encoding="utf-8") as f:
                json.dump([], f)
        except Exception:
            pass
        return jsonify({"success": True, "items": []})
    try:
        with open(hist_path, "r", encoding="utf-8") as f:
            items = json.load(f)
        if not isinstance(items, list):
            items = []
    except Exception:
        items = []
    return jsonify({"items": items})


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint for the extension."""
    settings = get_settings()
    has_cookies, cookie_count = get_cookies_status(BASE_DIR)
    return jsonify({
        "status": "ok",
        "version": "1.0.2",
        "language": settings.get("language", "en"),
        "sound_enabled": settings.get("sound_enabled", True),
        "cookies_synced": has_cookies,
        "cookies_count": cookie_count,
        "ffmpeg_ready": bool(get_ffmpeg_location()),
    })


@app.route("/wakeup", methods=["GET", "POST"])
def wakeup():
    """Bring the desktop GUI window back to front (e.g., when minimized to tray)."""
    if _gui_control_handler:
        _gui_control_handler(None, "wakeup")
        return jsonify({"success": True, "woken": True})
    return jsonify({"success": True, "woken": False})


if __name__ == "__main__":
    print("=" * 50)
    print("  Ilham Download Manager - Backend Server v1.0.2")
    print("  Running on http://localhost:5000")
    print("=" * 50)
    print(f"  Download folder: {DOWNLOAD_FOLDER}")
    print(f"  Default browser: {DEFAULT_BROWSER}")
    print("=" * 50)
    app.run(host="127.0.0.1", port=5000, debug=False)
