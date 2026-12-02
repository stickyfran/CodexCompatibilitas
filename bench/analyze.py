#!/usr/bin/env python3
"""
analyze.py — Analizador de frontera de Pareto Energía vs. Fluidez para power-bench.

Uso:
  python3 analyze.py results/<run_id>
"""

import json
import os
import sys
from typing import Any, Dict, List, Optional


def _w(stage: Dict[str, Any]) -> Optional[float]:
    tel = stage.get("telemetry", {})
    if tel.get("battery_avg_w") is not None:
        return tel["battery_avg_w"]
    return tel.get("rapl_pkg_w")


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

    rows: List[Dict[str, Any]] = []
    for item in summary.get("results", []):
        p = item["preset"]
        st = item["stages"]

        w_idle = _w(st["idle"])
        w_vid = _w(st["video_vaapi"])
        w_scr = _w(st["web_scroll"])
        pkg_vid = st["video_vaapi"]["telemetry"].get("rapl_pkg_w")
        pkg_scr = st["web_scroll"]["telemetry"].get("rapl_pkg_w")

        # Promedio ponderado de uso real: 35% idle + 35% web scroll + 30% video
        valid_w = [x for x in (w_idle, w_vid, w_scr) if x is not None]
        if w_idle is not None and w_vid is not None and w_scr is not None:
            w_weighted = round(0.35 * w_idle + 0.35 * w_scr + 0.30 * w_vid, 2)
        elif valid_w:
            w_weighted = round(sum(valid_w) / len(valid_w), 2)
        else:
            w_weighted = None

        vid_m = st["video_vaapi"]["metrics"]
        scr_m = st["web_scroll"]["metrics"]
        burst_m = st["burst"]["metrics"]
        burst_j = st["burst"]["telemetry"].get("rapl_pkg_joules")

        hdr_raw = p.get("hdr")
        hdr_str = "ON" if hdr_raw is True else ("OFF" if hdr_raw is False else "-")
        rows.append({
            "id": p["id"],
            "hz": p.get("refresh_hz", 60),
            "hdr": hdr_str,
            "w_idle": w_idle,
            "w_vid": w_vid,
            "w_scr": w_scr,
            "w_weighted": w_weighted,
            "pkg_vid": pkg_vid,
            "pkg_scr": pkg_scr,
            "dropped": vid_m.get("dropped_frames", 0),
            "hwdec": vid_m.get("hwdec_active", "?"),
            "fps": scr_m.get("avg_fps"),
            "p99_ms": scr_m.get("p99_ms"),
            "stutter_pct": scr_m.get("stutter_pct", 100.0),
            "burst_s": burst_m.get("elapsed_s"),
            "burst_j": burst_j,
            "preset": p,
        })

    # Ordenar por Watts ponderados ascendente
    rows.sort(key=lambda r: r["w_weighted"] if r["w_weighted"] is not None else 999.0)

    lines = [
        f"# Reporte power-bench — Run `{summary.get('run_id', os.path.basename(run_dir))}`",
        "",
        "| Preset | Hz | HDR | Idle W | Video W | Scroll W | **Media Pond. W** | Video Drops | Scroll FPS | P99 (ms) | Stutter % | Burst (s / J) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in rows:
        burst_str = f"{_fmt(r['burst_s'], 's')} / {_fmt(r['burst_j'], 'J')}"
        lines.append(
            f"| `{r['id']}` | {r['hz']} | {r['hdr']} | {_fmt(r['w_idle'])} | {_fmt(r['w_vid'])} | {_fmt(r['w_scr'])} "
            f"| **{_fmt(r['w_weighted'])}** | {r['dropped']} | {_fmt(r['fps'])} | {_fmt(r['p99_ms'])} "
            f"| {_fmt(r['stutter_pct'], '%')} | {burst_str} |"
        )

    # Ganadores Pareto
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
