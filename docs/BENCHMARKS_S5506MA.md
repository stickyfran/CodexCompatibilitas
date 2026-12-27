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

## 🏆 Perfiles Adoptados en `kde/scripts/ultra-eco`

- **`ultra-eco on`** → `eco_r2_1p4e_asym_gpu1000_60` (7 hilos, P `1.4 GHz` / E `2.8 GHz` / LP-E `2.0 GHz`, `PL1/PL2/PL4 = 6/8/15 W`, GPU `1000 MHz`)
- **`ultra-eco eco120`** → `eq_r2_p2400_gpu1400_bal` (22 hilos sin hotplug, P `2.4 GHz` / E `3.8 GHz`, `PL1/PL2/PL4 = 20/28/45 W`, GPU `1400 MHz`)
- **`ultra-eco balanced`** → `eq_r2_p2800_gpu1400_bal` (22 hilos sin hotplug, P `2.8 GHz` / E `3.8 GHz`, `PL1/PL2/PL4 = 25/35/55 W`, GPU `1400 MHz`)
- **`ultra-eco off`** → Stock fábrica (`22 hilos`, `PL1/PL2/PL4 = 65/65/120 W`, GPU `2250 MHz`)
