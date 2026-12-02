"""
workloads.py — Cargas reales reproducibles: Idle, Video VA-API (mpv), Web Scroll (Firefox) y Burst CPU.
"""

import concurrent.futures
import glob
import hashlib
import http.server
import json
import os
import pwd
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import zlib
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
WEB_DIR = os.path.join(BASE_DIR, "web")
TEST_VIDEO_PATH = os.path.join(ASSETS_DIR, "test_1080p60_h264.mp4")


def _desktop_user_env() -> tuple[str, int, int, Dict[str, str]]:
    user = os.environ.get("SUDO_USER") or os.environ.get("USER") or "kes"
    pw = pwd.getpwnam(user)
    uid, gid = pw.pw_uid, pw.pw_gid
    env = os.environ.copy()
    env["HOME"] = pw.pw_dir
    env["USER"] = user
    env["LOGNAME"] = user
    env["MOZ_ENABLE_WAYLAND"] = "1"
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{uid}")
    if "WAYLAND_DISPLAY" not in env:
        for sock in sorted(glob.glob(f"/run/user/{uid}/wayland-*")):
            if not sock.endswith(".lock"):
                env["WAYLAND_DISPLAY"] = os.path.basename(sock)
                break
    if "DBUS_SESSION_BUS_ADDRESS" not in env:
        bus = f"/run/user/{uid}/bus"
        if os.path.exists(bus):
            env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={bus}"
    return user, uid, gid, env


def _spawn_as_desktop_user(cmd: List[str]) -> subprocess.Popen:
    _, uid, gid, env = _desktop_user_env()
    if os.geteuid() == 0 and uid != 0:
        def demote() -> None:
            os.setgid(gid)
            os.setuid(uid)
        return subprocess.Popen(
            cmd, env=env, preexec_fn=demote, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
    return subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def ensure_test_video() -> str:
    os.makedirs(ASSETS_DIR, exist_ok=True)
    if os.path.isfile(TEST_VIDEO_PATH) and os.path.getsize(TEST_VIDEO_PATH) > 100_000:
        return TEST_VIDEO_PATH

    print("  [ffmpeg] Generando clip determinista 1080p60 H.264 (30s)...")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=60:duration=15",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        TEST_VIDEO_PATH,
    ]
    subprocess.check_call(cmd)
    # Asegurar permisos legibles por el usuario desktop si corrió con sudo
    _, uid, gid, _ = _desktop_user_env()
    try:
        os.chown(TEST_VIDEO_PATH, uid, gid)
    except OSError:
        pass
    return TEST_VIDEO_PATH


def run_idle(seconds: float) -> Dict[str, Any]:
    time.sleep(seconds)
    return {"mode": "idle", "seconds": seconds}


def _mpv_ipc_get(sock_path: str, prop: str) -> Any:
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(1.5)
            s.connect(sock_path)
            payload = json.dumps({"command": ["get_property", prop]}) + "\n"
            s.sendall(payload.encode("utf-8"))
            raw = s.recv(4096).decode("utf-8", errors="ignore")
            for line in raw.splitlines():
                msg = json.loads(line)
                if "data" in msg:
                    return msg["data"]
    except Exception:
        return None
    return None


def run_video_vaapi(seconds: float) -> Dict[str, Any]:
    video_path = ensure_test_video()
    _, uid, gid, _ = _desktop_user_env()
    ipc_dir = tempfile.mkdtemp(prefix="pb-mpv-")
    try:
        os.chown(ipc_dir, uid, gid)
    except OSError:
        pass
    sock_path = os.path.join(ipc_dir, "mpv.sock")

    cmd = [
        "mpv",
        "--no-config",
        "--hwdec=vaapi",
        "--vo=gpu",
        "--gpu-context=wayland",
        "--loop-file=inf",
        "--mute=yes",
        "--geometry=1280x720+100+100",
        f"--input-ipc-server={sock_path}",
        video_path,
    ]
    proc = _spawn_as_desktop_user(cmd)
    try:
        time.sleep(seconds)
        dropped = _mpv_ipc_get(sock_path, "frame-drop-count")
        dec_dropped = _mpv_ipc_get(sock_path, "decoder-frame-drop-count")
        delayed = _mpv_ipc_get(sock_path, "vo-delayed-frame-count")
        hwdec_cur = _mpv_ipc_get(sock_path, "hwdec-current")
        fps = _mpv_ipc_get(sock_path, "estimated-vf-fps")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(ipc_dir, ignore_errors=True)

    return {
        "hwdec_active": hwdec_cur or "unknown",
        "estimated_fps": round(fps, 1) if isinstance(fps, (int, float)) else None,
        "dropped_frames": int(dropped) if isinstance(dropped, (int, float)) else 0,
        "decoder_dropped_frames": int(dec_dropped) if isinstance(dec_dropped, (int, float)) else 0,
        "vo_delayed_frames": int(delayed) if isinstance(delayed, (int, float)) else 0,
    }


def run_web_scroll(seconds: float, target_hz: int = 60) -> Dict[str, Any]:
    result_holder: Dict[str, Any] = {}
    done_evt = threading.Event()
    html_path = os.path.join(WEB_DIR, "scroll_bench.html")

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            if self.path.startswith("/scroll_bench.html"):
                with open(html_path, "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self) -> None:
            if self.path == "/report":
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                try:
                    result_holder["data"] = json.loads(raw.decode("utf-8"))
                except Exception:
                    result_holder["error"] = "invalid_json"
                self.send_response(200)
                self.end_headers()
                done_evt.set()
            else:
                self.send_response(404)
                self.end_headers()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    _, uid, gid, _ = _desktop_user_env()
    prof_dir = tempfile.mkdtemp(prefix="pb-ff-")
    # Evitar cartel de bienvenida / restauración de sesión en Firefox
    with open(os.path.join(prof_dir, "user.js"), "w", encoding="utf-8") as uf:
        uf.write('user_pref("browser.shell.checkDefaultBrowser", false);\n')
        uf.write('user_pref("browser.startup.homepage_override.mstone", "ignore");\n')
        uf.write('user_pref("datareporting.policy.firstRunURL", "");\n')
        uf.write('user_pref("trailhead.firstrun.didSeeAboutWelcome", true);\n')
        uf.write('user_pref("gfx.webrender.all", true);\n')
    try:
        os.chown(prof_dir, uid, gid)
        os.chown(os.path.join(prof_dir, "user.js"), uid, gid)
    except OSError:
        pass

    url = f"http://127.0.0.1:{port}/scroll_bench.html?duration={seconds}&hz={target_hz}"
    cmd = ["firefox", "--new-instance", "--profile", prof_dir, "--width", "1280", "--height", "800", url]
    proc = _spawn_as_desktop_user(cmd)

    try:
        done_evt.wait(timeout=seconds + 20)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.kill()
        server.shutdown()
        server.server_close()
        shutil.rmtree(prof_dir, ignore_errors=True)

    return result_holder.get("data", {"error": "timeout_no_report", "stutter_pct": 100.0})


def _burst_worker(seed: int, iterations: int) -> int:
    # Buffer determinista de ~512 KB con entropía variada para simular carga real de CPU
    chunk = bytearray(512 * 1024)
    val = (seed + 1) * 1315423911
    for i in range(0, len(chunk), 8):
        val = (val * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        chunk[i:i + 8] = val.to_bytes(8, "little")
    data = bytes(chunk)
    total = 0
    for i in range(iterations):
        comp = zlib.compress(data, level=5)
        h = hashlib.sha256(comp).digest()
        total += h[0] + i
    return total


def run_burst(iterations: int = 35) -> Dict[str, Any]:
    t0 = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(_burst_worker, idx, iterations) for idx in range(4)]
        for f in futs:
            f.result()
    elapsed = time.monotonic() - t0
    return {
        "iterations_per_worker": iterations,
        "workers": 4,
        "elapsed_s": round(elapsed, 3),
    }
