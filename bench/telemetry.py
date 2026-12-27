"""
telemetry.py — Muestreador en segundo plano de consumo (BAT0, RAPL), RC6, C-states y temperatura.
"""

import glob
import os
import statistics
import threading
import time
from typing import Any, Dict, List, Optional


def _read_int(path: str) -> Optional[int]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def _read_str(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _find_battery_dir() -> Optional[str]:
    for bat in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        if os.path.isdir(bat):
            return bat
    return None


def _find_drm_gt_dir(gt_name: str = "gt0") -> Optional[str]:
    for card in sorted(glob.glob("/sys/class/drm/card[0-9]*")):
        gt = os.path.join(card, "gt", gt_name)
        if os.path.isdir(gt):
            return gt
    return None


def read_battery_watts() -> Optional[float]:
    bat_dir = _find_battery_dir()
    if not bat_dir:
        return None
    p_now = _read_int(os.path.join(bat_dir, "power_now"))
    if p_now is not None:
        return p_now / 1e6
    c_now = _read_int(os.path.join(bat_dir, "current_now"))
    v_now = _read_int(os.path.join(bat_dir, "voltage_now"))
    if c_now is not None and v_now is not None:
        return (c_now * v_now) / 1e12
    return None


def read_battery_status() -> str:
    bat_dir = _find_battery_dir()
    if not bat_dir:
        return "Unknown"
    return _read_str(os.path.join(bat_dir, "status")) or "Unknown"


def read_battery_capacity() -> Optional[int]:
    bat_dir = _find_battery_dir()
    if not bat_dir:
        return None
    return _read_int(os.path.join(bat_dir, "capacity"))


def _trimmed_mean(values: List[float], trim_ratio: float = 0.1) -> Optional[float]:
    if not values:
        return None
    s = sorted(values)
    n = len(s)
    k = int(n * trim_ratio)
    trimmed = s[k:n - k] if n - 2 * k >= 1 else s
    return statistics.mean(trimmed)


def read_tcpu_celsius() -> Optional[float]:
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        ztype = _read_str(os.path.join(z, "type"))
        if ztype in ("TCPU", "x86_pkg_temp"):
            val = _read_int(os.path.join(z, "temp"))
            if val is not None:
                return val / 1000.0
    return None


def _read_cpuidle_totals() -> Dict[str, int]:
    totals = {"C1E": 0, "C6": 0, "C10": 0, "online_cpus": 0}
    for cpu_dir in glob.glob("/sys/devices/system/cpu/cpu[0-9]*"):
        online_file = os.path.join(cpu_dir, "online")
        if os.path.exists(online_file) and _read_int(online_file) == 0:
            continue
        totals["online_cpus"] += 1
        for state_dir in glob.glob(os.path.join(cpu_dir, "cpuidle/state*")):
            name = _read_str(os.path.join(state_dir, "name"))
            if name in totals:
                t = _read_int(os.path.join(state_dir, "time"))
                if t is not None:
                    totals[name] += t
    return totals


def _rapl_delta_joules(start_uj: Optional[int], end_uj: Optional[int], max_uj: Optional[int]) -> Optional[float]:
    if start_uj is None or end_uj is None:
        return None
    delta = end_uj - start_uj
    if delta < 0 and max_uj:
        delta += max_uj
    return max(0.0, delta / 1e6)


class TelemetrySampler:
    """Recolecta muestras de energía/temperatura cada `interval_s` segundos."""

    def __init__(self, interval_s: float = 0.5) -> None:
        self.interval_s = interval_s
        self._stop_evt = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._bat_samples: List[float] = []
        self._temp_samples: List[float] = []
        self._start_time: float = 0.0
        self._end_time: float = 0.0
        self._start_snap: Dict[str, Any] = {}
        self._end_snap: Dict[str, Any] = {}

    def _take_counter_snapshot(self) -> Dict[str, Any]:
        gt0 = _find_drm_gt_dir("gt0")
        gt1 = _find_drm_gt_dir("gt1")
        return {
            "pkg_uj": _read_int("/sys/class/powercap/intel-rapl:0/energy_uj"),
            "pkg_max_uj": _read_int("/sys/class/powercap/intel-rapl:0/max_energy_range_uj"),
            "core_uj": _read_int("/sys/class/powercap/intel-rapl:0:0/energy_uj"),
            "core_max_uj": _read_int("/sys/class/powercap/intel-rapl:0:0/max_energy_range_uj"),
            "uncore_uj": _read_int("/sys/class/powercap/intel-rapl:0:1/energy_uj"),
            "uncore_max_uj": _read_int("/sys/class/powercap/intel-rapl:0:1/max_energy_range_uj"),
            "gt0_rc6_ms": _read_int(os.path.join(gt0, "rc6_residency_ms")) if gt0 else None,
            "gt1_rc6_ms": _read_int(os.path.join(gt1, "rc6_residency_ms")) if gt1 else None,
            "cpuidle": _read_cpuidle_totals(),
        }

    def _loop(self) -> None:
        while not self._stop_evt.is_set():
            bw = read_battery_watts()
            if bw is not None and bw > 0.1:
                self._bat_samples.append(bw)
            tc = read_tcpu_celsius()
            if tc is not None:
                self._temp_samples.append(tc)
            self._stop_evt.wait(self.interval_s)

    def start(self) -> None:
        self._bat_samples.clear()
        self._temp_samples.clear()
        self._stop_evt.clear()
        self._start_time = time.monotonic()
        self._start_snap = self._take_counter_snapshot()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> Dict[str, Any]:
        self._stop_evt.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        self._end_time = time.monotonic()
        self._end_snap = self._take_counter_snapshot()

        duration = max(0.001, self._end_time - self._start_time)

        pkg_j = _rapl_delta_joules(
            self._start_snap["pkg_uj"], self._end_snap["pkg_uj"], self._start_snap["pkg_max_uj"]
        )
        core_j = _rapl_delta_joules(
            self._start_snap["core_uj"], self._end_snap["core_uj"], self._start_snap["core_max_uj"]
        )
        uncore_j = _rapl_delta_joules(
            self._start_snap["uncore_uj"], self._end_snap["uncore_uj"], self._start_snap["uncore_max_uj"]
        )

        def rc6_pct(key: str) -> Optional[float]:
            a = self._start_snap.get(key)
            b = self._end_snap.get(key)
            if a is None or b is None or b < a:
                return None
            return round(min(100.0, ((b - a) / (duration * 1000.0)) * 100.0), 1)

        c1 = self._start_snap["cpuidle"]
        c2 = self._end_snap["cpuidle"]
        online = max(1, c2.get("online_cpus", 1))
        total_cpu_us = duration * 1e6 * online

        def cstate_pct(name: str) -> float:
            delta = max(0, c2.get(name, 0) - c1.get(name, 0))
            return round(min(100.0, (delta / total_cpu_us) * 100.0), 1)

        bat_avg = round(statistics.mean(self._bat_samples), 2) if self._bat_samples else None
        bat_trimmed = round(_trimmed_mean(self._bat_samples, 0.1), 2) if self._bat_samples else None
        bat_med = round(statistics.median(self._bat_samples), 2) if self._bat_samples else None
        bat_std = round(statistics.stdev(self._bat_samples), 2) if len(self._bat_samples) >= 2 else 0.0
        bat_effective = bat_trimmed if bat_trimmed is not None else bat_avg
        bat_joules = round(bat_effective * duration, 2) if bat_effective is not None else None

        return {
            "duration_s": round(duration, 2),
            "battery_status": read_battery_status(),
            "battery_capacity_pct": read_battery_capacity(),
            "battery_avg_w": bat_effective,
            "battery_raw_avg_w": bat_avg,
            "battery_median_w": bat_med,
            "battery_std_w": bat_std,
            "battery_samples": len(self._bat_samples),
            "battery_joules": bat_joules,
            "rapl_pkg_w": round(pkg_j / duration, 2) if pkg_j is not None else None,
            "rapl_pkg_joules": round(pkg_j, 2) if pkg_j is not None else None,
            "rapl_core_w": round(core_j / duration, 2) if core_j is not None else None,
            "rapl_gpu_w": round(uncore_j / duration, 2) if uncore_j is not None else None,
            "gpu_gt0_rc6_pct": rc6_pct("gt0_rc6_ms"),
            "gpu_gt1_rc6_pct": rc6_pct("gt1_rc6_ms"),
            "c1e_pct": cstate_pct("C1E"),
            "c6_pct": cstate_pct("C6"),
            "c10_pct": cstate_pct("C10"),
            "online_cpus": online,
            "temp_avg_c": round(statistics.mean(self._temp_samples), 1) if self._temp_samples else None,
            "temp_max_c": round(max(self._temp_samples), 1) if self._temp_samples else None,
        }


def check_sensors_summary() -> Dict[str, Any]:
    gt0 = _find_drm_gt_dir("gt0")
    return {
        "battery_status": read_battery_status(),
        "battery_capacity_pct": read_battery_capacity(),
        "battery_w": round(read_battery_watts(), 2) if read_battery_watts() is not None else None,
        "rapl_readable": _read_int("/sys/class/powercap/intel-rapl:0/energy_uj") is not None,
        "gpu_rc6_readable": bool(gt0 and _read_int(os.path.join(gt0, "rc6_residency_ms")) is not None),
        "tcpu_c": read_tcpu_celsius(),
    }
