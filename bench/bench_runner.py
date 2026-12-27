#!/usr/bin/env python3
"""
bench_runner.py — Orquestador de benchmarks Energía vs. Fluidez (power-bench).

Uso:
  python3 bench_runner.py --dry-run --profile marathon --repeats 2
  sudo -E python3 bench_runner.py --profile quick --presets 01_stock_120hz,05_ultra_eco_60hz
  sudo -E python3 bench_runner.py --profile long --repeats 2 --min-battery 15
"""

import argparse
import json
import os
import signal
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List

import analyze
import hardware_ctl
import telemetry
import workloads

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(BASE_DIR, "presets.json")
RESULTS_ROOT = os.path.join(BASE_DIR, "results")

PROFILES: Dict[str, Dict[str, Any]] = {
    "quick": {
        "settle_s": 2,
        "idle_s": 8,
        "video_s": 10,
        "scroll_s": 10,
        "io_mb": 48,
        "archive_mb": 32,
        "burst_iters": 150,
        "est_preset_s": 45,
    },
    "standard": {
        "settle_s": 5,
        "idle_s": 25,
        "video_s": 25,
        "scroll_s": 25,
        "io_mb": 128,
        "archive_mb": 64,
        "burst_iters": 350,
        "est_preset_s": 120,
    },
    "long": {
        "settle_s": 8,
        "idle_s": 90,
        "video_s": 90,
        "scroll_s": 90,
        "io_mb": 256,
        "archive_mb": 128,
        "burst_iters": 600,
        "est_preset_s": 360,
    },
    "marathon": {
        "settle_s": 10,
        "idle_s": 180,
        "video_s": 180,
        "scroll_s": 180,
        "io_mb": 512,
        "archive_mb": 256,
        "burst_iters": 900,
        "est_preset_s": 660,
    },
}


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


def load_presets(filter_ids: List[str], presets_file: str = PRESETS_FILE) -> List[Dict[str, Any]]:
    with open(presets_file, "r", encoding="utf-8") as f:
        presets = json.load(f)
    if filter_ids:
        wanted = set(filter_ids)
        presets = [p for p in presets if p["id"] in wanted]
    return presets


def main() -> None:
    parser = argparse.ArgumentParser(description="power-bench — Benchmark Energía vs. Fluidez (Meteor Lake)")
    parser.add_argument("--dry-run", action="store_true", help="Verificar sensores, video y presets sin modificar hardware")
    parser.add_argument(
        "--profile",
        choices=list(PROFILES.keys()),
        default="standard",
        help="Perfil de duración: quick (~45s/p), standard (~2m/p), long (~6m/p), marathon (~11m/p)",
    )
    parser.add_argument("--quick", action="store_true", help="Alias de --profile quick (compatibilidad)")
    parser.add_argument("--repeats", type=int, default=1, help="Número de pasadas intercaladas sobre todos los presets")
    parser.add_argument("--min-battery", type=int, default=15, help="Porcentaje mínimo de batería antes de detener limpio")
    parser.add_argument("--presets", type=str, default="", help="Lista de IDs separados por coma")
    parser.add_argument("--presets-file", type=str, default=PRESETS_FILE, help="Ruta a archivo JSON de presets alternativo")
    parser.add_argument("--no-cooldown", action="store_true", help="Omitir espera de enfriamiento térmico entre presets")
    args = parser.parse_args()

    profile_name = "quick" if args.quick else args.profile
    cfg = PROFILES[profile_name]
    repeats = max(1, int(args.repeats))

    filter_ids = [x.strip() for x in args.presets.split(",") if x.strip()]
    presets = load_presets(filter_ids, args.presets_file)
    if not presets:
        print("❌ No se encontraron presets válidos.")
        sys.exit(1)

    total_runs = len(presets) * repeats
    est_min = round((total_runs * cfg["est_preset_s"]) / 60.0, 1)

    print("========================================================================")
    print("  ⚡ power-bench — Laboratorio Energía vs. Fluidez (ASUS S5506MA)")
    print("========================================================================")

    sensors = telemetry.check_sensors_summary()
    disp_info = hardware_ctl.get_display_info()
    cap_str = f"{sensors.get('battery_capacity_pct')}%" if sensors.get("battery_capacity_pct") is not None else "?"
    print(f"• Batería : {sensors['battery_status']} ({cap_str}, {sensors['battery_w']} W) | corte={args.min_battery}%")
    print(f"• RAPL OK : {sensors['rapl_readable']} | GPU RC6 OK: {sensors['gpu_rc6_readable']} | TCPU: {sensors['tcpu_c']}°C")
    print(f"• Pantalla: {disp_info['output']} actual={disp_info['current_hz']}Hz (60Hz id={disp_info['mode_60_id']}, 120Hz id={disp_info['mode_120_id']})")
    print(f"• Perfil  : {profile_name} | Presets: {len(presets)} | Repeats: {repeats} (est. ~{est_min} min)")
    print(
        f"• Etapas  : settle={cfg['settle_s']}s, idle={cfg['idle_s']}s, video={cfg['video_s']}s, "
        f"scroll={cfg['scroll_s']}s, io={cfg['io_mb']}MB, archive={cfg['archive_mb']}MB, burst={cfg['burst_iters']}"
    )

    video_path = workloads.ensure_test_video()
    print(f"• Video   : {video_path}")

    if args.dry_run:
        print("\n[DRY-RUN] Presets cargados:")
        for p in presets:
            print(
                f"  - {p['id']}: {p['refresh_hz']}Hz | no_turbo={p.get('no_turbo', 0)} | "
                f"PL1={p.get('rapl_pl1_w', '?')}W | GPU={p.get('gpu_max_mhz', '?')}MHz | offline={len(p.get('offline_cpus', []))} CPUs"
            )
        print("\n✓ Dry-run completado sin errores.")
        return

    if os.geteuid() != 0:
        print("\n❌ Para aplicar presets de CPU/GPU/RAPL se requiere root.")
        print("   Ejecutá: sudo -E python3 bench_runner.py ...")
        sys.exit(1)

    if sensors["battery_status"] != "Discharging":
        print("\n⚠️  AVISO: La laptop NO está descargando (conectada a AC). Se medirá RAPL, pero BAT0 no reflejará el consumo total.")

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
    aborted_low_bat = False
    step_idx = 0

    try:
        for rep in range(1, repeats + 1):
            if aborted_low_bat:
                break
            if repeats > 1:
                print(f"\n==================== PASADA {rep}/{repeats} ====================")

            for preset in presets:
                step_idx += 1
                bat_status = telemetry.read_battery_status()
                bat_cap = telemetry.read_battery_capacity()
                if bat_status == "Discharging" and bat_cap is not None and bat_cap <= args.min_battery:
                    print(
                        f"\n⚠️  Batería baja ({bat_cap}% <= {args.min_battery}%). "
                        f"Deteniendo limpio y guardando {len(all_results)} resultados completados.",
                        flush=True,
                    )
                    aborted_low_bat = True
                    break

                print(f"\n[{step_idx}/{total_runs}] (r{rep}) Aplicando preset: {preset['id']} — {preset['description']}")
                if not args.no_cooldown and step_idx > 1:
                    wait_for_cooldown()

                hardware_ctl.apply_preset(preset, disp_info)
                target_hz = int(preset.get("refresh_hz", disp_info.get("current_hz", 60)))

                if cfg["settle_s"] > 0:
                    print(f"    [settle] Estabilizando {cfg['settle_s']}s antes de medir idle...", flush=True)
                    time.sleep(cfg["settle_s"])

                stages = {
                    "idle": measure_stage("idle", workloads.run_idle, cfg["idle_s"]),
                    "video_vaapi": measure_stage("video_vaapi", workloads.run_video_vaapi, cfg["video_s"]),
                    "web_scroll": measure_stage("web_scroll", workloads.run_web_scroll, cfg["scroll_s"], target_hz),
                    "file_io_copy": measure_stage("file_io_copy", workloads.run_file_io_copy, cfg["io_mb"]),
                    "archive_sim": measure_stage("archive_sim", workloads.run_archive_sim, cfg["archive_mb"]),
                    "burst": measure_stage("burst", workloads.run_burst, cfg["burst_iters"]),
                }

                record = {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "repeat": rep,
                    "profile": profile_name,
                    "preset": preset,
                    "stages": stages,
                }
                all_results.append(record)

                fname = f"{preset['id']}_r{rep}.json" if repeats > 1 else f"{preset['id']}.json"
                out_path = os.path.join(run_dir, fname)
                with open(out_path, "w", encoding="utf-8") as jf:
                    json.dump(record, jf, indent=2, ensure_ascii=False)
    finally:
        safe_restore()

    summary_path = os.path.join(run_dir, "summary.json")
    with open(summary_path, "w", encoding="utf-8") as sf:
        json.dump(
            {
                "run_id": run_id,
                "profile": profile_name,
                "quick": profile_name == "quick",
                "repeats": repeats,
                "aborted_low_battery": aborted_low_bat,
                "initial_sensors": sensors,
                "results": all_results,
            },
            sf,
            indent=2,
            ensure_ascii=False,
        )

    if all_results:
        try:
            report_md = analyze.analyze_run(run_dir)
            print("\n" + report_md)
        except Exception as e:
            print(f"⚠️  No se pudo generar report.md automáticamente: {e}")

    # Ajustar dueño de results/ al usuario desktop para que pueda leerlo sin sudo
    _, uid, gid, _ = workloads._desktop_user_env()
    for root, _dirs, files in os.walk(RESULTS_ROOT):
        try:
            os.chown(root, uid, gid)
            for fn in files:
                os.chown(os.path.join(root, fn), uid, gid)
        except OSError:
            pass

    print(f"\n✓ Corrida finalizada. Resultados guardados en: {run_dir}")


if __name__ == "__main__":
    main()
