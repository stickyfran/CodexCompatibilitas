# Benchmarks y Hallazgos de Energía — ASUS Vivobook S 15 OLED (S5506MA)

Resultados de las pruebas reproducibles ejecutadas con [`codex-bench.sh`](../codex-bench.sh) sobre **Intel Core Ultra (Meteor Lake-H, 6P + 8E + 2LP-E = 22 hilos)** en kernel **`7.4.0-6-cachyos-bore-lto`** (`i915`, Wayland, `mpv --hwdec=vaapi`, Firefox WebRender).

## 🔬 Descubrimientos Técnicos Clave

1. **Topología SMT real de los P-cores:**
   Los pares de hermanos físicos son `(0,5)`, `(1,2)`, `(3,4)`, `(6,7)`, `(8,9)`, `(10,11)` — **no** `(0,1), (2,3)...`.
2. **Por qué `scaling_max_freq` asimétrico por núcleo + `RAPL PL4` aplasta al modo stock:**
   - De fábrica, el equipo corre con **`PL1 65W / PL4 120W`** y Turbo libre hasta `4.8 GHz`. En ráfagas (`burst`), los P-cores se disparan a **92–93 °C** quemando **~53–55 J**.
   - Topeando **solo los P-cores (`2.4 – 2.8 GHz`)** mientras los **E-cores (`3.8 GHz`) y LP-E (`2.5 GHz`) quedan libres**, bajando `PL4` a `45–55 W` y fijando la GPU en `1400 MHz`, el consumo **Package RAPL cae entre 44% y 50%** manteniendo **116–118 FPS a 120 Hz** y bajando **30 °C** de temperatura.
3. **Qué NO ganó en las pruebas:**
   - **Undervolting manual:** bloqueado por hardware/firmware en Meteor Lake-H no-HX (`MSR 0x150` / *OC Lock* + DLVR). Los topes asimétricos + PL4 logran el mismo efecto físico obligando al DLVR a trabajar en el piso de voltaje.
   - **`SMT OFF` (16 cores físicos):** no superó al perfil asimétrico con 22 hilos (`5.43 W` vs `5.22 W` en `P 2.4 GHz`).
   - **`intel_pstate=passive` + `schedutil`:** peor eficiencia que `active` HWP tanto en Equilibrado (`5.85 W`) como en Eco (`3.65 W`).
   - **`hwp_dynamic_boost=1`:** elevó el consumo en idle (`3.36 W` vs `3.01 W`) sin mejorar fluidez.
   - **Solo `cpu0 + 2 LP-E` (3 hilos, 5 W):** rompió el principio de *race-to-idle* (`52.6 FPS`, `P99 67 ms`, `9.06% stutter` y más Joules en ráfaga).
   - **GPU `1000 MHz` + `quiet` a 120 Hz:** provocó caída de FPS (`47.6 FPS`, `79% stutter`) bajo carga real de escritorio; subir el piso GPU a **`1400 MHz`** en `balanced` devolvió los `116–118 FPS`.

---

## 📊 Tanda 1 — 14 Presets Exploratorios (`20261227_173750`, Package RAPL)

| Preset | Hz | Idle W | Video W | Scroll W | **Media Pond. W** | Drops | Scroll FPS | P99 | Stutter | Burst (s / J) | TempMax |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `eco_01_current_ultra` | 60 | 2.07 | 3.25 | 4.29 | **3.20** | 30 | 49.2 | 82.5 ms | 17.48% | 5.17s / 27.48J | 50 °C |
| `eco_04_1p_4e_free_60hz` | 60 | 2.09 | 3.40 | 4.72 | **3.40** | 29 | 52.1 | 50 ms | 13.63% | 3.08s / **22.23J** | 50 °C |
| `eco_05_1p_8e_asym_120hz` | 120 | 2.26 | 3.60 | 4.94 | **3.60** | 53 | 46.9 | 50 ms | 81.49% | 2.46s / 24.39J | 58 °C |
| `eco_06_passive_schedutil_eco` | 120 | 2.33 | 3.57 | 5.04 | **3.65** | 35 | 46.9 | 42 ms | 81.24% | 2.50s / 22.35J | 51 °C |
| `eco_02_current_eco120` | 120 | 2.29 | 3.54 | 5.21 | **3.69** | 29 | 47.6 | 42 ms | 79.20% | 2.60s / 22.92J | 54 °C |
| `eco_03_2p_nosmt_4e_lpe` | 60 | 2.21 | 3.75 | 5.54 | **3.84** | 24 | 53.6 | 34 ms | 11.01% | 2.97s / 25.11J | 51 °C |
| `eq_04_p2200_e_free` | 120 | 2.72 | 4.62 | 6.90 | **4.75** | 13 | 73.5 | 33 ms | 49.59% | 2.36s / 28.52J | 56 °C |
| `eq_08_gpu_slpc_ignore` | 120 | 2.94 | 4.53 | 6.83 | **4.78** | 16 | 73.0 | 33 ms | 48.56% | 2.30s / 28.39J | 55 °C |
| `eq_07_nosmt_p2400_efree` | 120 | 2.70 | 4.74 | 7.08 | **4.84** | 13 | 70.0 | 34 ms | 52.85% | 2.13s / 27.29J | 59 °C |
| **`eq_03_p2600_e_free`** | 120 | 3.01 | 4.51 | 8.12 | **5.25** | 2 | **116.4** | 17 ms | **2.40%** | 1.99s / 28.60J | **60 °C** |
| `eq_02_no_smt_16c` | 120 | 2.95 | 5.24 | 8.31 | **5.51** | 2 | 116.1 | 17 ms | 2.67% | 1.75s / 33.33J | 71 °C |
| `eq_05_hwp_boost_pl4` | 120 | 3.36 | 5.33 | 7.95 | **5.56** | 5 | 114.4 | 17 ms | 3.84% | 2.01s / 28.66J | 59 °C |
| `eq_06_passive_schedutil` | 120 | 3.50 | 5.80 | 8.24 | **5.85** | 4 | 114.5 | 17 ms | 3.84% | 2.15s / 29.58J | 60 °C |
| `eq_01_stock_120hz` | 120 | 5.16 | 9.55 | 16.63 | **10.49** | 0 | 114.5 | 17 ms | 2.62% | 1.32s / **54.76J** | **92 °C** |

---

## 📊 Tanda 2 — 9 Presets Finalistas (`20261227_174735`, Package RAPL)

| Preset | Hz | Idle W | Video W | Scroll W | **Media Pond. W** | Drops | Scroll FPS | P99 | Stutter | Burst (s / J) | TempMax |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`eco_r2_1p4e_asym_gpu1000_60`** | 60 | 2.12 | 3.44 | 4.77 | **3.44** | 33 | 53.0 | 50 ms | 11.49% | 3.01s / **22.03J** | **50 °C** |
| `eco_r2_all22_p1400_e2600_60` | 60 | 2.22 | 3.82 | 6.01 | **4.03** | 31 | 53.9 | 34 ms | 10.58% | 2.76s / 27.53J | 52 °C |
| `eco_r2_all22_p1600_e3000_120` | 120 | 3.02 | 4.70 | 6.76 | **4.83** | 41 | 48.0 | 42 ms | 82.12% | 2.59s / 29.09J | 55 °C |
| **`eq_r2_p2400_gpu1400_bal`** | 120 | 3.02 | 4.29 | 8.21 | **5.22** | 3 | **116.3** | 17 ms | 2.58% | 2.24s / 28.66J | **59 °C** |
| `eq_r2_nosmt_p2600_bal` | 120 | 3.01 | 4.71 | 8.48 | **5.43** | 3 | 117.3 | 17 ms | 2.05% | 1.97s / 28.25J | 60 °C |
| **`eq_r2_p2800_gpu1400_bal`** | 120 | 3.09 | 4.57 | 8.88 | **5.56** | **0** | **118.0** | 17 ms | **1.44%** | 1.96s / 30.63J | **63 °C** |
| `eq_r2_p2600_gpu1200_bal` | 120 | 2.98 | 5.55 | 8.42 | **5.65** | 4 | 116.4 | 17 ms | 2.06% | 2.08s / 29.00J | 61 °C |
| `eq_r2_p2600_gpu1400_bal` | 120 | 3.21 | 5.48 | 8.39 | **5.70** | 3 | 116.2 | 17 ms | 2.75% | 1.99s / 28.84J | 60 °C |
| `eq_r2_stock_baseline` | 120 | 4.87 | 9.20 | 15.74 | **9.97** | 0 | 119.1 | 9 ms | 0.67% | 1.31s / **53.38J** | **93 °C** |

## 🏆 Perfiles Adoptados en `kde/scripts/ultra-eco` (Finales — Todos 22 hilos sin hotplug)

- **`ultra-eco on`** → `eco_v3_all22_p1400_e2600_60` (22 hilos, P `1.4 GHz` / E `2.6 GHz` / LP-E `2.2 GHz`, `PL1/PL2/PL4 = 8/10/18 W`, GPU `1000 MHz`)
- **`ultra-eco eco120`** → `eq_r2_p2400_gpu1400_bal` (22 hilos, P `2.4 GHz` / E `3.8 GHz`, `PL1/PL2/PL4 = 20/28/45 W`, GPU `1400 MHz`)
- **`ultra-eco balanced`** → `eq_r2_p2800_gpu1400_bal` (22 hilos, P `2.8 GHz` / E `3.8 GHz`, `PL1/PL2/PL4 = 25/35/55 W`, GPU `1400 MHz`)
- **`ultra-eco off`** → Stock fábrica (`22 hilos`, `PL1/PL2/PL4 = 65/65/120 W`, GPU `2250 MHz`)

---

## 🔋 Tanda 3 — Validación Final Real en Batería `BAT0` (ABBA ×2, Brillo 50%, `20261227_190227`)

| Preset | Hz | Idle W | Video W | 4K60 W (drops) | Scroll W | **Media Pond. W** | FPS / P99 / Stutter | I/O (MB/s / J) | Archive (s / J) | Burst (s / J) | Fan Max |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `eco_r2_1p4e_asym_gpu1000_60` *(7 hilos)* | 60 | 8.41 | 9.04 | 8.32 (184) | 9.73 | **9.11** ±0.59 | 53.35 / 34ms / 11.56% | 1360.6 / 21.0J | 1.34s / 27.3J | 6.88s / 50.0J | 2580 RPM |
| **`eco_v3_all22_p1400_e2600_60`** *(22 hilos)* | 60 | **6.88** | **8.94** | 8.72 (162) | 11.15 | **9.49** ±0.08 | 54.20 / 34ms / 10.14% | **2483.6 / 12.4J** | **0.27s / 6.32J** | 6.56s / 63.2J | 2580 RPM |
| `eq_v3_p2200_gpu1400_bal` | 120 | 7.75 | 10.16 | 13.32 (2) | 14.48 | **12.14** ±0.42 | 117.00 / 17ms / 1.88% | 2864.3 / 14.4J | 0.27s / 7.64J | 5.41s / 63.9J | 2580 RPM |
| **`eq_r2_p2400_gpu1400_bal`** | 120 | 7.89 | 9.94 | **12.82 (0)** | **14.62** | **12.19** ±0.20 | **117.95 / 12.5ms / 1.00%** | **2898.8 / 13.7J** | **0.24s / 7.24J** | 4.79s / 63.7J | 2580 RPM |
| **`eq_r2_p2800_gpu1400_bal`** | 120 | 8.55 | 10.33 | **13.05 (0)** | 14.97 | **12.56** ±0.14 | 117.80 / 13ms / 1.44% | 2695.8 / 13.3J | 0.24s / 7.33J | 4.26s / 66.6J | 2610 RPM |
| `eq_r2_stock_baseline` | 120 | 11.44 | 13.69 | 16.88 (0) | 23.31 | **18.20** ±0.16 | 119.40 / 9ms / 0.47% | 5142.6 / 13.1J | 0.15s / 6.93J | 3.11s / 115.5J | 2940 RPM |

## 💤 Hallazgo Crítico: Bloqueador de `PC8/PC10` (`PMC0:XHCI` / Dongle USB Logitech)

Mediante `turbostat` y `/sys/kernel/debug/pmc_core/ltr_show` se confirmó que:
- El driver gráfico `i915` ya venía óptimo de fábrica (`enable_psr=2`, `enable_psr2_sel_fetch=Y`, `enable_fbc=1`, `enable_dc=4`).
- El NVMe Micron (`PMC0:SOUTHPORT_C`) reporta LTR de `5.08 ms` (permite `PC10`).
- **El único bloqueador era `PMC0:XHCI`** con LTR `0.30 ms` (`307200 ns`) provocado por el receptor USB Logitech (`046d:c539`) en `power/control=on`.

| Métrica (`turbostat -i 5`) | Con dongle (`on`) | Sin dongle | **Con dongle (`on`) + `ltr_ignore=4`** |
| :--- | :---: | :---: | :---: |
| **`Pkg%pc8`** | `0.00%` | `8.41%` | **`39.72%`** |
| **`Pk%pc10`** | `0.00%` | `40.07%` | **`5.61%`** *(45.3% PC8+PC10)* |
| **`UncMHz`** | `1800 MHz` | `1800 MHz` | **`1200 MHz`** *(-600 MHz)* |
| **`PkgWatt`** | `2.67 W` | `1.67 W` | **`1.49 W`** *(-1.18 W / -44%)* |
| **`Busy%`** | `1.25%` | `0.52%` | **`0.51%`** |
| **`IRQ` (en 5 s)** | `12.977` | `5.784` | **`3.539`** *(-73%)* |

**Solución adoptada en `kde/scripts/ultra-eco`:**
- En **`ultra-eco on`** y **`ultra-eco eco120`**, se mantiene el receptor USB HID **siempre en `on`** (0 cortes, 0 lag) y se aplica `echo 4 > /sys/kernel/debug/pmc_core/ltr_ignore` para ignorar el veto de `0.30 ms` de `PMC0:XHCI`.
- En **`balanced`** y **`off`**, el mouse permanece en `on` (y `ltr_ignore` se limpia automáticamente al reiniciar si alguna vez se usa un DAC de audio USB sensible a latencia).
