#!/usr/bin/env python3
"""
analyze.py — Analizador de frontera de Pareto Energía vs. Fluidez para power-bench.

Soporta:
  - Corridas de 1 pasada o múltiples pasadas (--repeats, orden ABBA) con ± std
  - Etapas opcionales: video_4k60_hevc, file_io_copy, archive_sim
  - Telemetría de ventiladores (RPM) y frecuencia real de GPU (MHz)
  - Exportación automática a report.md y results.csv

Uso:
  python3 analyze.py results/<run_id>
"""

import csv
import json
import os
import statistics
import sys
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple


def _w(stage: Optional[Dict[str, Any]]) -> Optional[float]:
    if not stage:
        return None
    tel = stage.get("telemetry", {})
    if tel.get("battery_avg_w") is not None:
        return tel["battery_avg_w"]
    return tel.get("rapl_pkg_w")


def _stage_j(stage: Optional[Dict[str, Any]]) -> Optional[float]:
    if not stage:
        return None
    tel = stage.get("telemetry", {})
    if tel.get("battery_avg_w") is not None and tel.get("battery_joules") is not None:
        return tel["battery_joules"]
    return tel.get("rapl_pkg_joules")


def _mean(vals: List[Optional[float]]) -> Optional[float]:
    clean = [v for v in vals if v is not None]
    if not clean:
        return None
    return round(statistics.mean(clean), 2)


def _mean_std(vals: List[Optional[float]]) -> Tuple[Optional[float], Optional[float]]:
    clean = [v for v in vals if v is not None]
    if not clean:
        return None, None
    if len(clean) == 1:
        return round(clean[0], 2), None
    return round(statistics.mean(clean), 2), round(statistics.stdev(clean), 2)


def _fmt(val: Optional[float], unit: str = "") -> str:
    if val is None:
        return "N/A"
    return f"{val:.2f}{unit}" if isinstance(val, float) else f"{val}{unit}"


def analyze_run(run_dir: str) -> str:
    summary_path = os.path.join(run_dir, "summary.json")
    if not os.path.isfile(summary_path):
        raise FileNotFoundError(f"No se encontró {summary_path}")

    with open(summary_path, "r", encoding="utf-8") as f:
        summary = json.load(f)

    results = summary.get("results", [])
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for item in results:
        grouped[item["preset"]["id"]].append(item)

    has_4k = any("video_4k60_hevc" in item.get("stages", {}) for item in results)
    has_io = any("file_io_copy" in item.get("stages", {}) for item in results)
    has_arch = any("archive_sim" in item.get("stages", {}) for item in results)
    has_fan = any(
        st.get("telemetry", {}).get("fan_max_rpm") is not None
        for item in results
        for st in item.get("stages", {}).values()
    )
    has_gpu_mhz = any(
        item.get("stages", {}).get("web_scroll", {}).get("telemetry", {}).get("gpu_act_avg_mhz") is not None
        for item in results
    )
    has_repeats = any(len(items) > 1 for items in grouped.values())

    rows: List[Dict[str, Any]] = []
    for pid, items in grouped.items():
        p = items[0]["preset"]
        w_idle_list: List[Optional[float]] = []
        w_vid_list: List[Optional[float]] = []
        w_4k_list: List[Optional[float]] = []
        w_scr_list: List[Optional[float]] = []
        w_io_list: List[Optional[float]] = []
        w_arch_list: List[Optional[float]] = []
        w_weighted_list: List[Optional[float]] = []

        dropped_list: List[Optional[float]] = []
        dropped_4k_list: List[Optional[float]] = []
        fps_list: List[Optional[float]] = []
        p99_list: List[Optional[float]] = []
        stutter_list: List[Optional[float]] = []
        burst_s_list: List[Optional[float]] = []
        burst_j_list: List[Optional[float]] = []
        io_mbs_list: List[Optional[float]] = []
        io_j_list: List[Optional[float]] = []
        arch_s_list: List[Optional[float]] = []
        arch_j_list: List[Optional[float]] = []
        fan_max_list: List[Optional[float]] = []
        gpu_mhz_list: List[Optional[float]] = []

        for item in items:
            st = item.get("stages", {})
            wi = _w(st.get("idle"))
            wv = _w(st.get("video_vaapi"))
            w4k = _w(st.get("video_4k60_hevc"))
            ws = _w(st.get("web_scroll"))
            wio = _w(st.get("file_io_copy"))
            war = _w(st.get("archive_sim"))

            w_idle_list.append(wi)
            w_vid_list.append(wv)
            w_4k_list.append(w4k)
            w_scr_list.append(ws)
            w_io_list.append(wio)
            w_arch_list.append(war)

            if has_4k and has_io and has_arch and all(x is not None for x in (wi, ws, wv, w4k, wio, war)):
                ww = round(0.20 * wi + 0.25 * ws + 0.15 * wv + 0.15 * w4k + 0.15 * wio + 0.10 * war, 2)
            elif has_io and has_arch and all(x is not None for x in (wi, ws, wv, wio, war)):
                ww = round(0.25 * wi + 0.25 * ws + 0.25 * wv + 0.15 * wio + 0.10 * war, 2)
            elif all(x is not None for x in (wi, wv, ws)):
                ww = round(0.35 * wi + 0.35 * ws + 0.30 * wv, 2)
            else:
                valid = [x for x in (wi, wv, w4k, ws, wio, war) if x is not None]
                ww = round(sum(valid) / len(valid), 2) if valid else None
            w_weighted_list.append(ww)

            vid_m = st.get("video_vaapi", {}).get("metrics", {})
            vid4k_m = st.get("video_4k60_hevc", {}).get("metrics", {})
            scr_m = st.get("web_scroll", {}).get("metrics", {})
            burst_m = st.get("burst", {}).get("metrics", {})
            io_m = st.get("file_io_copy", {}).get("metrics", {})
            arch_m = st.get("archive_sim", {}).get("metrics", {})

            dropped_list.append(vid_m.get("dropped_frames", 0))
            if "video_4k60_hevc" in st:
                dropped_4k_list.append(vid4k_m.get("dropped_frames", 0))
            fps_list.append(scr_m.get("avg_fps"))
            p99_list.append(scr_m.get("p99_ms"))
            stutter_list.append(scr_m.get("stutter_pct", 100.0))
            burst_s_list.append(burst_m.get("elapsed_s"))
            burst_j_list.append(st.get("burst", {}).get("telemetry", {}).get("rapl_pkg_joules"))

            if "file_io_copy" in st:
                io_mbs_list.append(io_m.get("throughput_mb_s"))
                io_j_list.append(_stage_j(st.get("file_io_copy")))
            if "archive_sim" in st:
                arch_s_list.append(arch_m.get("elapsed_s"))
                arch_j_list.append(_stage_j(st.get("archive_sim")))

            stage_fans = [
                sv.get("telemetry", {}).get("fan_max_rpm")
                for sv in st.values()
                if sv.get("telemetry", {}).get("fan_max_rpm") is not None
            ]
            if stage_fans:
                fan_max_list.append(max(stage_fans))
            gmhz = st.get("web_scroll", {}).get("telemetry", {}).get("gpu_act_avg_mhz")
            if gmhz is not None:
                gpu_mhz_list.append(gmhz)

        w_weighted_mean, w_weighted_std = _mean_std(w_weighted_list)
        hdr_raw = p.get("hdr")
        hdr_str = "ON" if hdr_raw is True else ("OFF" if hdr_raw is False else "-")

        rows.append({
            "id": pid,
            "n": len(items),
            "hz": p.get("refresh_hz", 60),
            "hdr": hdr_str,
            "w_idle": _mean(w_idle_list),
            "w_vid": _mean(w_vid_list),
            "w_4k": _mean(w_4k_list),
            "w_scr": _mean(w_scr_list),
            "w_weighted": w_weighted_mean,
            "w_weighted_std": w_weighted_std,
            "dropped": round(_mean(dropped_list) or 0),
            "dropped_4k": round(_mean(dropped_4k_list) or 0) if dropped_4k_list else None,
            "fps": _mean(fps_list),
            "p99_ms": _mean(p99_list),
            "stutter_pct": _mean(stutter_list) if _mean(stutter_list) is not None else 100.0,
            "burst_s": _mean(burst_s_list),
            "burst_j": _mean(burst_j_list),
            "io_mbs": _mean(io_mbs_list),
            "io_j": _mean(io_j_list),
            "arch_s": _mean(arch_s_list),
            "arch_j": _mean(arch_j_list),
            "fan_max_rpm": round(_mean(fan_max_list)) if fan_max_list else None,
            "gpu_mhz": round(_mean(gpu_mhz_list)) if gpu_mhz_list else None,
            "preset": p,
        })

    rows.sort(key=lambda r: r["w_weighted"] if r["w_weighted"] is not None else 999.0)

    # Exportar results.csv
    csv_path = os.path.join(run_dir, "results.csv")
    csv_fields = [
        "id", "n", "hz", "hdr", "w_idle", "w_vid", "w_4k", "w_scr", "w_weighted", "w_weighted_std",
        "dropped", "dropped_4k", "fps", "p99_ms", "stutter_pct", "io_mbs", "io_j", "arch_s", "arch_j",
        "burst_s", "burst_j", "fan_max_rpm", "gpu_mhz",
    ]
    with open(csv_path, "w", encoding="utf-8", newline="") as cf:
        writer = csv.DictWriter(cf, fieldnames=csv_fields)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k) for k in csv_fields})

    profile_label = summary.get("profile", "quick" if summary.get("quick") else "standard")
    rep_label = f", repeats={summary.get('repeats', 1)}" if has_repeats or summary.get("repeats", 1) > 1 else ""
    order_label = f", {summary.get('order')}" if summary.get("order") else ""
    lines = [
        f"# Reporte power-bench — Run `{summary.get('run_id', os.path.basename(run_dir))}` ({profile_label}{rep_label}{order_label})",
        "",
    ]

    headers = ["Preset", "Hz", "HDR", "Idle W", "Video W"]
    aligns = [":---", ":---:", ":---:", ":---:", ":---:"]
    if has_4k:
        headers.append("4K60 W (drops)")
        aligns.append(":---:")
    headers.extend(["Scroll W", "**Media Pond. W**", "Drops", "FPS", "P99", "Stutter"])
    aligns.extend([":---:", ":---:", ":---:", ":---:", ":---:", ":---:"])
    if has_io:
        headers.append("I/O (MB/s / J)")
        aligns.append(":---:")
    if has_arch:
        headers.append("Archive (s / J)")
        aligns.append(":---:")
    headers.append("Burst (s / J)")
    aligns.append(":---:")
    if has_fan:
        headers.append("Fan Max")
        aligns.append(":---:")
    if has_gpu_mhz:
        headers.append("GPU Act")
        aligns.append(":---:")

    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(aligns) + " |")

    for r in rows:
        w_str = f"**{_fmt(r['w_weighted'])}**"
        if has_repeats and r["w_weighted_std"] is not None:
            w_str += f" ±{r['w_weighted_std']:.2f}"
        cells = [
            f"`{r['id']}`",
            str(r["hz"]),
            r["hdr"],
            _fmt(r["w_idle"]),
            _fmt(r["w_vid"]),
        ]
        if has_4k:
            cells.append(f"{_fmt(r['w_4k'])} ({r['dropped_4k'] if r['dropped_4k'] is not None else '-'})")
        cells.extend([
            _fmt(r["w_scr"]),
            w_str,
            str(r["dropped"]),
            _fmt(r["fps"]),
            _fmt(r["p99_ms"], "ms"),
            _fmt(r["stutter_pct"], "%"),
        ])
        if has_io:
            cells.append(f"{_fmt(r['io_mbs'], ' MB/s')} / {_fmt(r['io_j'], 'J')}")
        if has_arch:
            cells.append(f"{_fmt(r['arch_s'], 's')} / {_fmt(r['arch_j'], 'J')}")
        cells.append(f"{_fmt(r['burst_s'], 's')} / {_fmt(r['burst_j'], 'J')}")
        if has_fan:
            cells.append(f"{r['fan_max_rpm']} RPM" if r["fan_max_rpm"] is not None else "N/A")
        if has_gpu_mhz:
            cells.append(f"{r['gpu_mhz']} MHz" if r["gpu_mhz"] is not None else "N/A")
        lines.append("| " + " | ".join(cells) + " |")

    lines.append("")
    lines.append("## 🏆 Recomendaciones Automáticas (Frontera de Pareto)")

    eco_candidates = [r for r in rows if r["dropped"] <= 1 and (r["stutter_pct"] or 0) <= 3.0]
    if eco_candidates:
        best_eco = eco_candidates[0]
        lines.append(
            f"- **Mejor Ultra-Eco (mínimo consumo fluido):** `{best_eco['id']}` "
            f"({best_eco['w_weighted']} W ponderados, {best_eco['dropped']} video drops, {best_eco['stutter_pct']}% stutter)."
        )
    else:
        lines.append("- **Mejor Ultra-Eco:** Ningún preset cumplió `drops <= 1` y `stutter <= 3%`; revisar resultados individuales.")

    fluid_120 = [r for r in rows if r["hz"] >= 100 and r["dropped"] <= 1 and (r["stutter_pct"] or 0) <= 2.0]
    if fluid_120:
        best_120 = fluid_120[0]
        lines.append(
            f"- **Mejor 120 Hz eficiente:** `{best_120['id']}` "
            f"({best_120['w_weighted']} W ponderados, {best_120['fps']} FPS, P99 {best_120['p99_ms']} ms)."
        )

    if rows:
        best_burst = min(rows, key=lambda r: r["burst_j"] if r["burst_j"] is not None else 99999.0)
        lines.append(
            f"- **Mejor Race-to-Idle (menor energía total en ráfaga):** `{best_burst['id']}` "
            f"({best_burst['burst_s']}s, {best_burst['burst_j']} J)."
        )

    if has_io and rows:
        best_io = min(rows, key=lambda r: r["io_j"] if r["io_j"] is not None else 99999.0)
        lines.append(
            f"- **Mejor I/O NVMe (menor energía por copia):** `{best_io['id']}` "
            f"({best_io['io_mbs']} MB/s, {best_io['io_j']} J)."
        )

    if has_fan and rows:
        quietest = min(rows, key=lambda r: r["fan_max_rpm"] if r["fan_max_rpm"] is not None else 99999)
        if quietest["fan_max_rpm"] is not None:
            lines.append(f"- **Más silencioso (menor RPM pico):** `{quietest['id']}` ({quietest['fan_max_rpm']} RPM).")

    lines.append(f"\n*CSV exportado en `{os.path.basename(csv_path)}`.*")

    report_md = "\n".join(lines) + "\n"
    report_path = os.path.join(run_dir, "report.md")
    with open(report_path, "w", encoding="utf-8") as rf:
        rf.write(report_md)
    return report_md


def main() -> None:
    if len(sys.argv) < 2:
        print("Uso: python3 analyze.py <directorio_de_run>")
        sys.exit(1)
    run_dir = sys.argv[1]
    report = analyze_run(run_dir)
    print(report)


if __name__ == "__main__":
    main()
