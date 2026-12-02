#!/usr/bin/env python3
"""
bench_runner.py — Orquestador de benchmarks Energía vs. Fluidez (power-bench).

Uso:
  python3 bench_runner.py --dry-run
  sudo -E python3 bench_runner.py --quick --presets 01_stock_120hz,05_ultra_eco_60hz
  sudo -E python3 bench_runner.py
"""

import argparse
import json
import os
import signal
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List

import hardware_ctl
import telemetry
import workloads

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(BASE_DIR, "presets.json")
RESULTS_ROOT = os.path.join(BASE_DIR, "results")


def wait_for_cooldown(max_temp_c: float = 52.0, timeout_s: int = 35) -> None:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout_s:
        temp = telemetry.read_tcpu_celsius()
        if temp is None or temp <= max_temp_c:
            return
        print(f"    [cooldown] TCPU={temp:.1f}°C > {max_temp_c}°C, esperando...", flush=True)
        time.sleep(3)


def measure_stage(name: str, fn, *args, **kwargs) -> Dict[str, Any]:
    print(f"    ▸ Etapa '{name}'...", end=" ", flush=True)
    sampler = telemetry.TelemetrySampler(interval_s=0.5)
    sampler.start()
    metrics = fn(*args, **kwargs)
    tel = sampler.stop()
    bat_str = f"{tel['battery_avg_w']:.2f}W" if tel["battery_avg_w"] is not None else "AC"
    pkg_str = f"{tel['rapl_pkg_w']:.2f}W" if tel["rapl_pkg_w"] is not None else "?"
    print(f"OK (BAT={bat_str}, Pkg={pkg_str}, RC6={tel['gpu_gt0_rc6_pct']}%, C10={tel['c10_pct']}%)", flush=True)
    return {"metrics": metrics, "telemetry": tel}


def load_presets(filter_ids: List[str]) -> List[Dict[str, Any]]:
    with open(PRESETS_FILE, "r", encoding="utf-8") as f:
        presets = json.load(f)
    if filter_ids:
        wanted = set(filter_ids)
        presets = [p for p in presets if p["id"] in wanted]
    return presets


def main() -> None:
    parser = argparse.ArgumentParser(description="power-bench — Benchmark Energía vs. Fluidez (Meteor Lake)")
    parser.add_argument("--dry-run", action="store_true", help="Verificar sensores, video y presets sin modificar hardware")
    parser.add_argument("--quick", action="store_true", help="Duraciones reducidas (~35s/preset) para pruebas rápidas")
    parser.add_argument("--presets", type=str, default="", help="Lista de IDs separados por coma (ej. 01_stock_120hz,05_ultra_eco_60hz)")
    parser.add_argument("--no-cooldown", action="store_true", help="Omitir espera de enfriamiento térmico entre presets")
    args = parser.parse_args()

    filter_ids = [x.strip() for x in args.presets.split(",") if x.strip()]
    presets = load_presets(filter_ids)
    if not presets:
        print("❌ No se encontraron presets válidos.")
        sys.exit(1)

    print("========================================================================")
    print("  ⚡ power-bench — Laboratorio Energía vs. Fluidez (ASUS S5506MA)")
    print("========================================================================")

    sensors = telemetry.check_sensors_summary()
    disp_info = hardware_ctl.get_display_info()
    print(f"• Batería : {sensors['battery_status']} ({sensors['battery_w']} W)")
    print(f"• RAPL OK : {sensors['rapl_readable']} | GPU RC6 OK: {sensors['gpu_rc6_readable']} | TCPU: {sensors['tcpu_c']}°C")
    print(f"• Pantalla: {disp_info['output']} actual={disp_info['current_hz']}Hz (60Hz id={disp_info['mode_60_id']}, 120Hz id={disp_info['mode_120_id']})")
    print(f"• Presets : {len(presets)} seleccionados")

    video_path = workloads.ensure_test_video()
    print(f"• Video   : {video_path}")

    if args.dry_run:
        print("\n[DRY-RUN] Presets cargados:")
        for p in presets:
            print(f"  - {p['id']}: {p['refresh_hz']}Hz | no_turbo={p['no_turbo']} | PL1={p['rapl_pl1_w']}W | GPU={p['gpu_max_mhz']}MHz | offline={len(p['offline_cpus'])} CPUs")
        print("\n✓ Dry-run completado sin errores.")
        return

    if os.geteuid() != 0:
        print("\n❌ Para aplicar presets de CPU/GPU/RAPL se requiere root.")
        print("   Ejecutá: sudo -E python3 bench_runner.py ...")
        sys.exit(1)

    if sensors["battery_status"] != "Discharging":
        print("\n⚠️  AVISO: La laptop NO está descargando (conectada a AC). Se medirá RAPL, pero BAT0 no reflejará el consumo total.")

    dur_idle = 8 if args.quick else 25
    dur_video = 10 if args.quick else 25
    dur_scroll = 10 if args.quick else 25
    burst_iters = 150 if args.quick else 350

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = os.path.join(RESULTS_ROOT, run_id)
    os.makedirs(run_dir, exist_ok=True)

    snapshot = hardware_ctl.capture_snapshot()
    restored = False

    def safe_restore(*_args) -> None:
        nonlocal restored
        if not restored:
            print("\n🔄 Restaurando configuración original de hardware y pantalla...", flush=True)
            hardware_ctl.restore_snapshot(snapshot)
            restored = True

    signal.signal(signal.SIGINT, lambda s, f: (safe_restore(), sys.exit(130)))
    signal.signal(signal.SIGTERM, lambda s, f: (safe_restore(), sys.exit(143)))

    all_results: List[Dict[str, Any]] = []
    try:
        for idx, preset in enumerate(presets, 1):
            print(f"\n[{idx}/{len(presets)}] Aplicando preset: {preset['id']} — {preset['description']}")
            if not args.no_cooldown and idx > 1:
                wait_for_cooldown()

            hardware_ctl.apply_preset(preset, disp_info)
            target_hz = int(preset.get("refresh_hz", disp_info.get("current_hz", 60)))

            stages = {
                "idle": measure_stage("idle", workloads.run_idle, dur_idle),
                "video_vaapi": measure_stage("video_vaapi", workloads.run_video_vaapi, dur_video),
                "web_scroll": measure_stage("web_scroll", workloads.run_web_scroll, dur_scroll, target_hz),
                "burst": measure_stage("burst", workloads.run_burst, burst_iters),
            }

            record = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "preset": preset,
                "stages": stages,
            }
            all_results.append(record)

            out_path = os.path.join(run_dir, f"{preset['id']}.json")
            with open(out_path, "w", encoding="utf-8") as jf:
                json.dump(record, jf, indent=2, ensure_ascii=False)
    finally:
        safe_restore()

    summary_path = os.path.join(run_dir, "summary.json")
    with open(summary_path, "w", encoding="utf-8") as sf:
        json.dump(
            {"run_id": run_id, "quick": args.quick, "initial_sensors": sensors, "results": all_results},
            sf,
            indent=2,
            ensure_ascii=False,
        )

    # Ajustar dueño de results/ al usuario desktop para que pueda leerlo sin sudo
    _, uid, gid, _ = workloads._desktop_user_env()
    for root, dirs, files in os.walk(RESULTS_ROOT):
        try:
            os.chown(root, uid, gid)
            for fn in files:
                os.chown(os.path.join(root, fn), uid, gid)
        except OSError:
            pass

    print(f"\n✓ Corrida finalizada. Resultados guardados en: {run_dir}")
    print(f"  Generando reporte: python3 {os.path.join(BASE_DIR, 'analyze.py')} {run_dir}")


if __name__ == "__main__":
    main()
