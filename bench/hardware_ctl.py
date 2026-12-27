"""
hardware_ctl.py — Snapshot, aplicación de presets y rollback seguro de CPU/GPU/RAPL/Cores/Hz.
"""

import glob
import json
import os
import pwd
import subprocess
import time
from typing import Any, Dict, List, Optional

PSTATE_DIR = "/sys/devices/system/cpu/intel_pstate"
RAPL_DIR = "/sys/class/powercap/intel-rapl:0"
GPU_GT0_DIR = "/sys/class/drm/card1/gt/gt0"
PROFILE_PATH = "/sys/firmware/acpi/platform_profile"


def _read(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _write(path: str, value: str) -> bool:
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(value))
        return True
    except OSError:
        return False


def get_desktop_user() -> str:
    return os.environ.get("SUDO_USER") or os.environ.get("USER") or "kes"


def run_as_desktop_user(cmd: List[str], timeout: int = 15) -> subprocess.CompletedProcess:
    user = get_desktop_user()
    pw = pwd.getpwnam(user)
    uid = pw.pw_uid
    env = os.environ.copy()
    env["HOME"] = pw.pw_dir
    env["USER"] = user
    env["LOGNAME"] = user
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{uid}")
    if "WAYLAND_DISPLAY" not in env:
        # Detectar socket wayland activo
        for sock in sorted(glob.glob(f"/run/user/{uid}/wayland-*")):
            if not sock.endswith(".lock"):
                env["WAYLAND_DISPLAY"] = os.path.basename(sock)
                break
    if "DBUS_SESSION_BUS_ADDRESS" not in env:
        bus = f"/run/user/{uid}/bus"
        if os.path.exists(bus):
            env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={bus}"

    if os.geteuid() == 0 and uid != 0:
        def demote() -> None:
            os.setgid(pw.pw_gid)
            os.setuid(uid)
        return subprocess.run(cmd, env=env, preexec_fn=demote, capture_output=True, text=True, timeout=timeout)
    return subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout)


def get_display_info() -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "output": "eDP-1",
        "current_hz": 60,
        "hdr_enabled": False,
        "current_mode_id": None,
        "mode_60_id": None,
        "mode_120_id": None,
    }
    try:
        res = run_as_desktop_user(["kscreen-doctor", "-j"], timeout=8)
        if res.returncode != 0 or not res.stdout.strip():
            return info
        data = json.loads(res.stdout)
        outputs = data.get("outputs", [])
        out = next((o for o in outputs if o.get("enabled")), outputs[0] if outputs else None)
        if not out:
            return info
        info["output"] = out.get("name", "eDP-1")
        info["hdr_enabled"] = bool(out.get("hdr", False))
        cur_id = str(out.get("currentModeId", ""))
        info["current_mode_id"] = cur_id
        modes = out.get("modes", [])
        cur_mode = next((m for m in modes if str(m.get("id")) == cur_id), None)
        if cur_mode:
            info["current_hz"] = round(cur_mode.get("refreshRate", 60))
            w = cur_mode.get("size", {}).get("width")
            h = cur_mode.get("size", {}).get("height")
            for m in modes:
                sz = m.get("size", {})
                if sz.get("width") == w and sz.get("height") == h:
                    hz = round(m.get("refreshRate", 0))
                    if 55 <= hz <= 65:
                        info["mode_60_id"] = str(m.get("id"))
                    elif 115 <= hz <= 125:
                        info["mode_120_id"] = str(m.get("id"))
    except Exception:
        pass
    return info


def set_refresh_rate(target_hz: int, display_info: Dict[str, Any], hdr: Optional[bool] = None) -> bool:
    out = display_info.get("output", "eDP-1")
    args: List[str] = ["kscreen-doctor"]
    mode_id = display_info.get("mode_120_id") if target_hz >= 100 else display_info.get("mode_60_id")
    if mode_id:
        args.append(f"output.{out}.mode.{mode_id}")
    if hdr is not None:
        args.append(f"output.{out}.hdr.{'enable' if hdr else 'disable'}")
    if len(args) == 1:
        return False
    res = run_as_desktop_user(args, timeout=8)
    if res.returncode == 0:
        time.sleep(0.8)  # dejar estabilizar el compositor
        return True
    return False


def _set_bluetooth(block: bool) -> None:
    try:
        subprocess.run(["rfkill", "block" if block else "unblock", "bluetooth"], capture_output=True, timeout=5)
    except Exception:
        pass


def _is_bt_blocked() -> bool:
    try:
        r = subprocess.run(["rfkill", "list", "bluetooth"], capture_output=True, text=True, timeout=5)
        return "Soft blocked: yes" in r.stdout
    except Exception:
        return False


P_CORES = list(range(0, 12))
E_CORES = list(range(12, 20))
LPE_CORES = [20, 21]


def _set_per_core_max_freq(p_mhz: Optional[int], e_mhz: Optional[int], lpe_mhz: Optional[int]) -> None:
    for cid in P_CORES:
        f = f"/sys/devices/system/cpu/cpu{cid}/cpufreq/scaling_max_freq"
        info_f = f"/sys/devices/system/cpu/cpu{cid}/cpufreq/cpuinfo_max_freq"
        if os.path.exists(f):
            target = str(int(p_mhz * 1000)) if p_mhz else _read(info_f)
            if target:
                _write(f, target)
    for cid in E_CORES:
        f = f"/sys/devices/system/cpu/cpu{cid}/cpufreq/scaling_max_freq"
        info_f = f"/sys/devices/system/cpu/cpu{cid}/cpufreq/cpuinfo_max_freq"
        if os.path.exists(f):
            target = str(int(e_mhz * 1000)) if e_mhz else _read(info_f)
            if target:
                _write(f, target)
    for cid in LPE_CORES:
        f = f"/sys/devices/system/cpu/cpu{cid}/cpufreq/scaling_max_freq"
        info_f = f"/sys/devices/system/cpu/cpu{cid}/cpufreq/cpuinfo_max_freq"
        if os.path.exists(f):
            target = str(int(lpe_mhz * 1000)) if lpe_mhz else _read(info_f)
            if target:
                _write(f, target)


def _set_governor(gov: str) -> None:
    for g in glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"):
        _write(g, gov)


def get_backlight_info() -> Dict[str, Any]:
    for bl in sorted(glob.glob("/sys/class/backlight/*")):
        b_file = os.path.join(bl, "brightness")
        m_file = os.path.join(bl, "max_brightness")
        if os.path.exists(b_file) and os.path.exists(m_file):
            cur = _read(b_file)
            mx = _read(m_file)
            if cur.isdigit() and mx.isdigit() and int(mx) > 0:
                return {"path": b_file, "current": int(cur), "max": int(mx)}
    return {}


def set_backlight_pct(pct: int, bl_info: Dict[str, Any]) -> bool:
    if not bl_info.get("path") or not bl_info.get("max"):
        return False
    clamped = max(5, min(100, int(pct)))
    target = int(round((clamped / 100.0) * int(bl_info["max"])))
    return _write(bl_info["path"], str(target))


def capture_snapshot() -> Dict[str, Any]:
    online_map: Dict[int, int] = {}
    max_freq_map: Dict[int, str] = {}
    for cpu_dir in sorted(glob.glob("/sys/devices/system/cpu/cpu[0-9]*")):
        cid = int(os.path.basename(cpu_dir)[3:])
        online_file = os.path.join(cpu_dir, "online")
        if os.path.exists(online_file):
            val = _read(online_file)
            online_map[cid] = int(val) if val.isdigit() else 1
        mf = os.path.join(cpu_dir, "cpufreq/scaling_max_freq")
        if os.path.exists(mf):
            max_freq_map[cid] = _read(mf)

    usb_ctrl_map: Dict[str, str] = {}
    for p in glob.glob("/sys/bus/usb/devices/*/power/control"):
        usb_ctrl_map[p] = _read(p)

    disp = get_display_info()
    ppd_profile = ""
    try:
        r = run_as_desktop_user(["powerprofilesctl", "get"], timeout=5)
        if r.returncode == 0:
            ppd_profile = r.stdout.strip()
    except Exception:
        pass

    return {
        "pstate_status": _read(f"{PSTATE_DIR}/status"),
        "hwp_dynamic_boost": _read(f"{PSTATE_DIR}/hwp_dynamic_boost"),
        "scaling_governor": _read("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"),
        "no_turbo": _read(f"{PSTATE_DIR}/no_turbo"),
        "max_perf_pct": _read(f"{PSTATE_DIR}/max_perf_pct"),
        "rapl_pl1_uw": _read(f"{RAPL_DIR}/constraint_0_power_limit_uw"),
        "rapl_pl1_win_us": _read(f"{RAPL_DIR}/constraint_0_time_window_us"),
        "rapl_pl2_uw": _read(f"{RAPL_DIR}/constraint_1_power_limit_uw"),
        "rapl_pl4_uw": _read(f"{RAPL_DIR}/constraint_2_power_limit_uw"),
        "gpu_max_mhz": _read(f"{GPU_GT0_DIR}/rps_max_freq_mhz"),
        "gpu_boost_mhz": _read(f"{GPU_GT0_DIR}/rps_boost_freq_mhz"),
        "slpc_ignore_eff_freq": _read(f"{GPU_GT0_DIR}/slpc_ignore_eff_freq"),
        "platform_profile": _read(PROFILE_PATH),
        "epp": _read("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference"),
        "ppd_profile": ppd_profile,
        "online_map": online_map,
        "max_freq_map": max_freq_map,
        "bt_blocked": _is_bt_blocked(),
        "usb_ctrl_map": usb_ctrl_map,
        "dirty_writeback": _read("/proc/sys/vm/dirty_writeback_centisecs"),
        "laptop_mode": _read("/proc/sys/vm/laptop_mode"),
        "backlight": get_backlight_info(),
        "display": disp,
    }


def _set_online_cpus(offline_cpus: List[int]) -> None:
    offline_set = set(offline_cpus)
    for cpu_dir in sorted(glob.glob("/sys/devices/system/cpu/cpu[0-9]*")):
        cid = int(os.path.basename(cpu_dir)[3:])
        if cid == 0:
            continue
        online_file = os.path.join(cpu_dir, "online")
        if not os.path.exists(online_file):
            continue
        desired = "0" if cid in offline_set else "1"
        if _read(online_file) != desired:
            _write(online_file, desired)


def _set_ppd_profile(profile_name: str) -> None:
    if not profile_name:
        return
    try:
        run_as_desktop_user(["powerprofilesctl", "set", profile_name], timeout=5)
    except Exception:
        pass


def apply_preset(preset: Dict[str, Any], display_info: Dict[str, Any]) -> None:
    # 1. Traer primero todos los cores online y sincronizar power-profiles-daemon
    _set_online_cpus([])

    # Resetear intel_pstate mode primero (active por defecto)
    desired_pstate = str(preset.get("pstate_mode", "active"))
    if _read(f"{PSTATE_DIR}/status") != desired_pstate:
        _write(f"{PSTATE_DIR}/status", desired_pstate)
        time.sleep(0.15)

    if "platform_profile" in preset:
        ppd_map = {"quiet": "power-saver", "balanced": "balanced", "performance": "performance"}
        ppd_target = ppd_map.get(str(preset["platform_profile"]), "balanced")
        _set_ppd_profile(ppd_target)
        time.sleep(0.2)
        _write(PROFILE_PATH, str(preset["platform_profile"]))

    # Re-asegurar pstate_mode por si PPD lo tocó
    if _read(f"{PSTATE_DIR}/status") != desired_pstate:
        _write(f"{PSTATE_DIR}/status", desired_pstate)

    if desired_pstate == "passive" and "scaling_governor" in preset:
        _set_governor(str(preset["scaling_governor"]))
    elif desired_pstate == "active":
        _set_governor(str(preset.get("scaling_governor", "powersave")))

    if "hwp_dynamic_boost" in preset:
        _write(f"{PSTATE_DIR}/hwp_dynamic_boost", str(preset["hwp_dynamic_boost"]))
    else:
        _write(f"{PSTATE_DIR}/hwp_dynamic_boost", "0")

    if "no_turbo" in preset:
        _write(f"{PSTATE_DIR}/no_turbo", str(preset["no_turbo"]))
    if "max_perf_pct" in preset:
        _write(f"{PSTATE_DIR}/max_perf_pct", str(preset["max_perf_pct"]))

    # Resetear/aplicar topes de frecuencia por tipo de core
    _set_per_core_max_freq(
        preset.get("p_max_mhz"),
        preset.get("e_max_mhz"),
        preset.get("lpe_max_mhz"),
    )

    if "rapl_pl1_w" in preset:
        _write(f"{RAPL_DIR}/constraint_0_power_limit_uw", str(int(preset["rapl_pl1_w"] * 1_000_000)))
    if "rapl_pl1_win_s" in preset:
        _write(f"{RAPL_DIR}/constraint_0_time_window_us", str(int(preset["rapl_pl1_win_s"] * 1_000_000)))
    if "rapl_pl2_w" in preset:
        _write(f"{RAPL_DIR}/constraint_1_power_limit_uw", str(int(preset["rapl_pl2_w"] * 1_000_000)))
    if "rapl_pl4_w" in preset:
        _write(f"{RAPL_DIR}/constraint_2_power_limit_uw", str(int(preset["rapl_pl4_w"] * 1_000_000)))
    else:
        _write(f"{RAPL_DIR}/constraint_2_power_limit_uw", "120000000")

    if "gpu_max_mhz" in preset:
        mhz = str(int(preset["gpu_max_mhz"]))
        _write(f"{GPU_GT0_DIR}/rps_max_freq_mhz", mhz)
        _write(f"{GPU_GT0_DIR}/rps_boost_freq_mhz", mhz)
    if "slpc_ignore_eff_freq" in preset:
        _write(f"{GPU_GT0_DIR}/slpc_ignore_eff_freq", str(preset["slpc_ignore_eff_freq"]))
    else:
        _write(f"{GPU_GT0_DIR}/slpc_ignore_eff_freq", "0")

    if "epp" in preset and desired_pstate == "active":
        for epp_file in glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference"):
            _write(epp_file, str(preset["epp"]))

    # 2. Apagar cores especificados (ej. P-cores 1-11 o 1-19)
    if preset.get("offline_cpus"):
        _set_online_cpus(preset["offline_cpus"])

    # 3. Aplicar extras de ahorro extremo (Bluetooth, USB autosuspend, VM laptop_mode)
    if "bluetooth_off" in preset:
        _set_bluetooth(bool(preset["bluetooth_off"]))
    if preset.get("usb_autosuspend"):
        for dev in glob.glob("/sys/bus/usb/devices/[0-9]*-[0-9]*"):
            ctrl_f = os.path.join(dev, "power", "control")
            if not os.path.exists(ctrl_f):
                continue
            is_hid = any(_read(c) == "03" for c in glob.glob(os.path.join(dev, "*-*", "bInterfaceClass")))
            _write(ctrl_f, "on" if is_hid else "auto")
    if preset.get("vm_laptop_mode"):
        _write("/proc/sys/vm/dirty_writeback_centisecs", "6000")
        _write("/proc/sys/vm/laptop_mode", "5")
    else:
        _write("/proc/sys/vm/dirty_writeback_centisecs", "500")
        _write("/proc/sys/vm/laptop_mode", "0")

    # 4. Aplicar frecuencia de pantalla (60 Hz vs 120 Hz) y HDR (ON/OFF)
    if "refresh_hz" in preset or "hdr" in preset:
        hz = int(preset.get("refresh_hz", display_info.get("current_hz", 60)))
        hdr_val = preset.get("hdr", None)
        set_refresh_rate(hz, display_info, hdr=hdr_val)

    time.sleep(0.5)


def restore_snapshot(snap: Dict[str, Any]) -> None:
    # 1. Restaurar CPUs online y perfil de power-profiles-daemon primero
    online_map: Dict[int, int] = snap.get("online_map", {})
    offline_orig = [cid for cid, st in online_map.items() if st == 0]
    _set_online_cpus(offline_orig)

    if snap.get("ppd_profile"):
        _set_ppd_profile(snap["ppd_profile"])
        time.sleep(0.2)

    if snap.get("pstate_status"):
        _write(f"{PSTATE_DIR}/status", snap["pstate_status"])
        time.sleep(0.15)
    if snap.get("scaling_governor"):
        _set_governor(snap["scaling_governor"])
    if snap.get("hwp_dynamic_boost"):
        _write(f"{PSTATE_DIR}/hwp_dynamic_boost", snap["hwp_dynamic_boost"])
    if snap.get("no_turbo"):
        _write(f"{PSTATE_DIR}/no_turbo", snap["no_turbo"])
    if snap.get("max_perf_pct"):
        _write(f"{PSTATE_DIR}/max_perf_pct", snap["max_perf_pct"])
    for cid, mf_val in snap.get("max_freq_map", {}).items():
        if mf_val:
            _write(f"/sys/devices/system/cpu/cpu{cid}/cpufreq/scaling_max_freq", mf_val)
    if snap.get("rapl_pl1_uw"):
        _write(f"{RAPL_DIR}/constraint_0_power_limit_uw", snap["rapl_pl1_uw"])
    if snap.get("rapl_pl1_win_us"):
        _write(f"{RAPL_DIR}/constraint_0_time_window_us", snap["rapl_pl1_win_us"])
    if snap.get("rapl_pl2_uw"):
        _write(f"{RAPL_DIR}/constraint_1_power_limit_uw", snap["rapl_pl2_uw"])
    if snap.get("rapl_pl4_uw"):
        _write(f"{RAPL_DIR}/constraint_2_power_limit_uw", snap["rapl_pl4_uw"])
    if snap.get("gpu_max_mhz"):
        _write(f"{GPU_GT0_DIR}/rps_max_freq_mhz", snap["gpu_max_mhz"])
    if snap.get("gpu_boost_mhz"):
        _write(f"{GPU_GT0_DIR}/rps_boost_freq_mhz", snap["gpu_boost_mhz"])
    if snap.get("slpc_ignore_eff_freq"):
        _write(f"{GPU_GT0_DIR}/slpc_ignore_eff_freq", snap["slpc_ignore_eff_freq"])
    if snap.get("platform_profile"):
        _write(PROFILE_PATH, snap["platform_profile"])
    if snap.get("epp"):
        for epp_file in glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference"):
            _write(epp_file, snap["epp"])

    if "bt_blocked" in snap:
        _set_bluetooth(bool(snap["bt_blocked"]))
    for p, val in snap.get("usb_ctrl_map", {}).items():
        if val:
            _write(p, val)
    if snap.get("dirty_writeback"):
        _write("/proc/sys/vm/dirty_writeback_centisecs", snap["dirty_writeback"])
    if snap.get("laptop_mode"):
        _write("/proc/sys/vm/laptop_mode", snap["laptop_mode"])

    bl = snap.get("backlight", {})
    if bl.get("path") and bl.get("current") is not None:
        _write(bl["path"], str(bl["current"]))

    disp = snap.get("display", {})
    if disp.get("current_hz"):
        set_refresh_rate(int(disp["current_hz"]), disp, hdr=disp.get("hdr_enabled"))
