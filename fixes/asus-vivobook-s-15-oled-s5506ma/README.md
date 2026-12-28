# ASUS Vivobook S 15 OLED (S5506MA) — Guía Maestra en Linux

> **Paridad completa de fábrica (Audio Dolby/Harman, OLED 2.8K 120 Hz + HDR + DisplayP3, Teclado RGB 1-Zona, Gestión Térmica DPTF, Energía Zero-Daemon, `PC8/PC10` y Widget KDE Plasma 6).**
>
> **Filosofía:** 0% consumo de CPU/RAM en segundo plano (sin daemons residentes innecesarios). Todos los perfiles mantienen los **22 hilos online** (cero problemas de suspensión `s2idle`).

---

## 📑 Índice

1. [Especificaciones y Topología Verificada](#-especificaciones-y-topología-verificada)
2. [Instalación Rápida (Todo-en-Uno)](#-instalación-rápida-todo-en-uno)
3. [Perfiles de Energía Calibrados (`ultra-eco`)](#-perfiles-de-energía-calibrados-ultra-eco)
4. [Resultados Reales en Batería (`BAT0` ABBA ×2)](#-resultados-reales-en-batería-bat0-abba-2)
5. [Desbloqueo de `PC8/PC10` (`PMC0:XHCI` `ltr_ignore=4`)](#-desbloqueo-de-pc8pc10-pmc0xhci-ltr_ignore4)
6. [Widget KDE Plasma 6 (`org.kes.displaycontrol`)](#-widget-kde-plasma-6-orgkesdisplaycontrol)
7. [Automatización AC ↔ Batería (KDE PowerDevil)](#-automatización-ac--batería-kde-powerdevil)
8. [Optimizaciones de Kernel, PCIe y `udev`](#-optimizaciones-de-kernel-pcie-y-udev)
9. [Audio (Dolby Atmos / Harman Kardon / ALC294)](#-audio-dolby-atmos--harman-kardon--alc294)
10. [Pantalla OLED 2.8K, Color y HDR](#-pantalla-oled-28k-color-y-hdr)
11. [Teclado RGB 1-Zona (`hid-asus-lamparray`)](#-teclado-rgb-1-zona-hid-asus-lamparray)
12. [Benchmarking Propio (`codex-bench.sh`)](#-benchmarking-propio-codex-benchsh)
13. [Preguntas Frecuentes y Solución de Problemas](#-preguntas-frecuentes-y-solución-de-problemas)

---

## 💻 Especificaciones y Topología Verificada

| Subsistema | Hardware Detectado | Notas Técnicas |
| :--- | :--- | :--- |
| **Modelo / DMI** | `ASUS Vivobook S 15 S5506MA_S5506MA` | BIOS probada: `S5506MA.318` |
| **CPU** | Intel Core Ultra (Meteor Lake-H) | **6 P-cores + 8 E-cores + 2 LP-E = 22 hilos** |
| **Pares SMT (P-cores)** | `(0,5), (1,2), (3,4), (6,7), (8,9), (10,11)` | No asumir pares consecutivos |
| **E-cores / LP-E** | E: `cpu12–19` (900–3800 MHz) · LP-E: `cpu20–21` (700–2500 MHz) | P base: `1400 MHz`, turbo: `4500–4800 MHz` |
| **GPU Integrada** | Intel Arc (Meteor Lake-P, `i915` / `xe` disponible) | `gt0`: `800–2250 MHz` · `gt1` (media): `100 MHz+` |
| **NPU / VPU** | Intel AI Boost (`00:0b.0`, `intel_vpu`) | `runtime_status=suspended` en reposo |
| **Pantalla** | OLED 15.6" `2880×1620` @ `60 / 120 Hz` + HDR | `eDP-1`, `enable_psr=2`, `enable_fbc=1`, `enable_dc=4` |
| **Audio** | Realtek `ALC294` + Intel Meteor Lake HDMI | DSP PipeWire en [`audio/`](audio/) |
| **Teclado RGB** | ITE / ASUS 1-Zona RGB | Exposto en `/sys/class/leds/asus::kbd_backlight_rgb` |
| **Térmico / DPTF** | `INTC1042:00` (`data_vault` GDDV 1114 bytes) | `thermald --adaptive` lee la tabla nativa del BIOS |
| **SSD / Wi-Fi / BT** | Micron 2400 NVMe · Intel CNVi Wi-Fi · BT `8087:0033` | NVMe LTR `5.08 ms` (permite `PC10`) |
| **Batería** | 75 Wh diseño (~67.6 Wh real probada) | Límite de salud recomendado: `80%` |
| **Kernel probado** | `7.4.0-6-cachyos-bore-lto` (CachyOS / Arch) | VA-API: `Intel iHD driver 26.3.5` |

> **¿Se puede hacer undervolting manual?**  
> **No.** En Meteor Lake-H no-HX, Intel bloquea `MSR 0x150` (*OC Lock* + *Plundervolt*) y el regulador interno **DLVR** queda bajo control del pCode. Los topes asimétricos `scaling_max_freq` + `RAPL PL1/PL2/PL4` de `ultra-eco` logran el mismo efecto físico obligando al DLVR a trabajar en el piso mínimo de voltaje.

---

## 🚀 Instalación Rápida (Todo-en-Uno)

### 1. Instalar parches base del modelo (Audio, Color, Térmico, Kmod Teclado)
```bash
git clone --depth 1 https://github.com/stickyfran/CodexCompatibilitas.git
cd CodexCompatibilitas/fixes/asus-vivobook-s-15-oled-s5506ma
./install-all.sh
```

### 2. Instalar Widget KDE Plasma 6 + Perfiles `ultra-eco` + Reglas Zero-Daemon
```bash
cd ../../kde
chmod +x install-kde-power.sh
./install-kde-power.sh
```

Esto instala:
- Widget `org.kes.displaycontrol` en `~/.local/share/plasma/plasmoids/`
- Scripts `ultra-eco` y `codex-power-tune.sh` en `~/.local/bin/`
- Reglas `udev` (`/etc/udev/rules.d/99-codex-pci-pm.rules`, `99-codex-ananicy-battery.rules`)
- Persistencia `tmpfiles.d` (`/etc/tmpfiles.d/codex-power.conf`)
- Permiso `NOPASSWD` en `/etc/sudoers.d/ultra-eco` para cambio en 1 clic desde el widget y PowerDevil.

### 3. Activar `PC8/PC10` permanente en todos los modos (`ltr_ignore=4`)
```bash
sudo install -m 644 config/codex-xhci-ltr-ignore.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now codex-xhci-ltr-ignore.service
```

---

## ⚡ Perfiles de Energía Calibrados (`ultra-eco`)

Script: [`../../kde/scripts/ultra-eco`](../../kde/scripts/ultra-eco). Todos mantienen los **22 hilos online** y usan límites asimétricos por tipo de núcleo (`scaling_max_freq` en P/E/LP-E) + `RAPL PL1/PL2/PL4`:

| Comando | Perfil | Hilos | Cap P / E / LP-E | RAPL (PL1/PL2/PL4) | GPU Max | Perfil ACPI / EPP |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `sudo ultra-eco on` | **Ultra-Eco** (`eco_v3_all22`) | 22 | `1.4 / 2.6 / 2.2 GHz` | `8 / 10 / 18 W` | `1000 MHz` | `quiet` / `power` |
| `sudo ultra-eco eco120` | **Eco-120** (`eq_r2_p2400`) | 22 | `2.4 / 3.8 / 2.5 GHz` | `20 / 28 / 45 W` | `1400 MHz` | `balanced` / `balance_power` |
| `sudo ultra-eco balanced` | **Equilibrado Opt** (`eq_r2_p2800`) | 22 | `2.8 / 3.8 / 2.5 GHz` | `25 / 35 / 55 W` | `1400 MHz` | `balanced` / `balance_power` |
| `sudo ultra-eco off` | **Normal / Stock** | 22 | Libre (`4.5–4.8 / 3.8`) | `65 / 65 / 120 W` | `2250 MHz` | `balanced` / `balance_performance` |
| `ultra-eco status` | Muestra estado y Watts | — | — | — | — | — |

- En **`on`** y **`eco120`**, también se aplica `echo 4 > /sys/kernel/debug/pmc_core/ltr_ignore` y se mantiene el USB HID **siempre en `on`** (cero cortes del mouse).
- En **`on`**, se activa `vm.laptop_mode=5` y `dirty_writeback_centisecs=6000` (en `eco120`: `2` / `1500`).

---

## 🔋 Resultados Reales en Batería (`BAT0` ABBA ×2)

Medición real con [`codex-bench.sh`](../../codex-bench.sh) (`--profile standard --repeats 2` en orden espejo ABBA, brillo fijo **50%**, `1080p60`, `4K60 HEVC`, `web_scroll`, copia NVMe real, `tar+zstd`, `burst` y RPM de ventiladores). Ver reporte completo de 23 presets en [`../../docs/BENCHMARKS_S5506MA.md`](../../docs/BENCHMARKS_S5506MA.md).

| Preset | Hz | Idle W | Video W | 4K60 W (drops) | Scroll W | **Media Pond. W** | FPS / P99 / Stutter | I/O (MB/s / J) | Archive (s / J) | Fan Max |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`ultra-eco on`** (`eco_v3_all22`) | 60 | **6.88** | **8.94** | 8.72 (162) | 11.15 | **9.49** ±0.08 | 54.2 / 34ms / 10.1% | **2484 / 12.4 J** | **0.27s / 6.3 J** | 2580 RPM |
| **`ultra-eco eco120`** (`eq_r2_p2400`) | 120 | 7.89 | 9.94 | **12.82 (0)** | **14.62** | **12.19** ±0.20 | **118.0 / 12.5ms / 1.0%** | **2899 / 13.7 J** | **0.24s / 7.2 J** | 2580 RPM |
| **`ultra-eco balanced`** (`eq_r2_p2800`) | 120 | 8.55 | 10.33 | **13.05 (0)** | 14.97 | **12.56** ±0.14 | 117.8 / 13ms / 1.4% | 2696 / 13.3 J | 0.24s / 7.3 J | 2610 RPM |
| **`ultra-eco off`** (Stock fábrica) | 120 | 11.44 | 13.69 | 16.88 (0) | 23.31 | **18.20** ±0.16 | 119.4 / 9ms / 0.5% | 5143 / 13.1 J | 0.15s / 6.9 J | 2940 RPM |

- **`eco120` vs Stock:** **`-6.01 W` (-33% consumo total)**, **`-8.69 W` haciendo scroll web**, **0 drops incluso en 4K60 HEVC**, **1.00% stutter** y **-360 RPM** de ventilador.
- **¿Por qué no apagar P-cores?** Apagar `cpu1–15` (7 hilos) fue **peor** que mantener los 22 hilos limitados por `scaling_max_freq`: dio Idle `8.41 W` vs **`6.88 W`** (`+1.53 W` más), I/O `1.8×` más lento (`+70% J`) y `tar+zstd` `5×` más lento (`4.3×` más Joules).

---

## 💤 Desbloqueo de `PC8/PC10` (`PMC0:XHCI` `ltr_ignore=4`)

En reposo con pantalla quieta, los núcleos llegaban a **93.6% C10**, pero el paquete se quedaba clavado en **`Pkg%pc8 = 0.00%` / `Pk%pc10 = 0.00%`** (`UncMHz = 1800 MHz`, `2.67 W`).

Mediante `/sys/kernel/debug/pmc_core/ltr_show` se identificó al único bloqueador:
- `PMC0:XHCI` (índice **`4`**) votaba un LTR de **`0.30 ms` (`307200 ns`)** por el receptor inalámbrico USB Logitech (`046d:c539`).

Ignorando ese voto (`echo 4 > /sys/kernel/debug/pmc_core/ltr_ignore`) **sin activar autosuspend en el mouse**:

| Métrica (`turbostat -i 5`) | Antes (`LTR_IGNORE=0`) | **Con `LTR_IGNORE=1` (dongle `on`)** | Impacto |
| :--- | :---: | :---: | :---: |
| **`Pkg%pc8 + Pk%pc10`** | `0.00%` | **`31.3% – 46.4%`** | Desbloqueado |
| **`UncMHz`** | `1800 MHz` | **`1000 – 1700 MHz`** | Hasta `-800 MHz` |
| **`PkgWatt`** | `2.67 W` | **`1.49 – 1.66 W`** | **`-1.0 a -1.18 W` (-44%)** |
| **`IRQ` (en 5 s)** | `12.977` | **`3.539 – 4.020`** | **`-70%` aprox.** |

- Para revertir: `sudo systemctl disable codex-xhci-ltr-ignore.service` y reiniciar.
- *Trade-off:* aplica a todos los puertos USB del controlador `xHCI` (`00:14.0`). Para mouse, teclado, pendrives y webcam funciona perfecto; si usás una interfaz/DAC de audio USB profesional sensible a latencia, deshabilitalo temporalmente.

---

## 🖥️ Widget KDE Plasma 6 (`org.kes.displaycontrol`)

Ubicación en repo: [`../../kde/plasmoids/org.kes.displaycontrol/`](../../kde/plasmoids/org.kes.displaycontrol/)

Controles disponibles en 1 clic:
1. **Frecuencia de pantalla:** `60 Hz` / `120 Hz` (`kscreen-doctor`).
2. **HDR:** `HDR OFF` / `HDR ON`.
3. **Switch rápido en la cabecera:** `120+HDR` (activa o desactiva ambos a la vez).
4. **3 botones de energía** (sincronizados con `powerprofilesctl` y `ultra-eco`), con subtítulos claros, **tooltips técnicos** y línea contextual inferior:
   - **`Ultra Eco`** (*Máx. batería*) → `ultra-eco on` + `power-saver`
   - **`Eco 120`** (*Fluido · -48% W*) → `ultra-eco eco120` + `balanced` + `120 Hz`
   - **`Normal`** (*Potencia máx.*) → `ultra-eco off` + `balanced`

---

## 🔄 Automatización AC ↔ Batería (KDE PowerDevil)

Sin daemons adicionales, se integran los hooks en `~/.config/powerdevilrc` (ver [`../../kde/config/powerdevilrc.snippet`](../../kde/config/powerdevilrc.snippet)):
- **Enchufado (`[AC]`):** `ultra-eco off` (22 hilos, 65 W) + `balanced`.
- **En batería (`[Battery]`):** `power-saver` + `ultra-eco eco120`.
- **Batería baja < 25% (`[LowBattery]`):** `power-saver` + `ultra-eco on`.

Aplicar cambios: `systemctl --user restart plasma-powerdevil.service`.

---

## 🛠️ Optimizaciones de Kernel, PCIe y `udev`

Script: [`../../kde/scripts/codex-power-tune.sh`](../../kde/scripts/codex-power-tune.sh)

1. **Parámetros de kernel (`GRUB_CMDLINE_LINUX_DEFAULT`):**
   - `nowatchdog nmi_watchdog=0`
   - `iwlwifi.power_save=1`
   - `cpuidle.governor=teo` *(reemplaza `nap`)*
   - `pcie_aspm.policy=powersupersave`
2. **Runtime PM PCI/NVMe (`99-codex-pci-pm.rules`):**
   - Deja todos los dispositivos PCI (NVMe Micron 2400, Wi-Fi CNVi, GNA, NPU) en `power/control=auto`.
3. **`ananicy-cpp` por energía (`99-codex-ananicy-battery.rules`):**
   - Detiene `ananicy-cpp` al pasar a batería (evita ~940 wakeups/s) y lo reactiva al enchufar AC.

---

## 🔊 Audio (Dolby Atmos / Harman Kardon / ALC294)

Los archivos DSP se encuentran en [`audio/`](audio/) y se instalan en `~/.config/pipewire/pipewire.conf.d/99-asus-s5506ma-audio.conf`.

- **Arquitectura:** filtro Biquad nativo en PipeWire (`effect_input.asus_s5506ma_dolby`) extraído de los XML/tablas `RTAIODAT` OEM, con `node.passive = true` (0% consumo en silencio).
- **Gotcha de volumen bajo:** ver sección [Preguntas Frecuentes](#-preguntas-frecuentes-y-solución-de-problemas).

---

## 🌈 Pantalla OLED 2.8K, Color y HDR

Los perfiles calibrados se encuentran en [`display/`](display/) (incluye `ASUS_DisplayP3.icm`).

- **`i915` ya optimizado de fábrica en kernel `7.4`:** `enable_psr=2`, `enable_psr2_sel_fetch=Y`, `enable_fbc=1`, `enable_dc=4`.
- **Decodificación por hardware (VA-API):** verificada con `Intel iHD driver 26.3.5` (H.264, HEVC 8/10-bit, VP8, VP9).
- **HDR ON vs OFF (mismo brillo en escritorio SDR):** en pruebas comparativas (`10_eco120_hdr_on` vs `11_eco120_hdr_off`), el flag HDR por sí solo no dispara el consumo — lo que consume es cuando el contenido o el brillo automático eleva la luminancia del OLED.

---

## ⌨️ Teclado RGB 1-Zona (`hid-asus-lamparray`)

Módulo y reglas en [`kmod/`](kmod/). Expone los controles estándar del kernel sin daemons:
- `/sys/class/leds/asus::kbd_backlight` (`0–3`)
- `/sys/class/leds/asus::kbd_backlight_rgb` (`0–255`)

---

## 🧪 Benchmarking Propio (`codex-bench.sh`)

En la raíz del repositorio: [`../../codex-bench.sh`](../../codex-bench.sh).

Incluye `systemd-inhibit` (evita atenuación/suspensión), fijado y restauración de brillo (`--brightness`), orden espejo **ABBA**, telemetría de ventiladores (RPM) y GPU (MHz reales), `--resume`, exportación a `results.csv` y cargas reales (`idle`, `1080p60`, `4K60 HEVC`, `web_scroll`, copia NVMe real con SHA-256, `tar+zstd` y `burst`).

```bash
# Prueba rápida (~5 min)
sudo -E ./codex-bench.sh --profile quick --brightness 50

# Validación de alta precisión en batería (~25 min, orden espejo ABBA)
sudo -E ./codex-bench.sh --profile standard --repeats 2 --brightness 50 --min-battery 30
```

---

## ❓ Preguntas Frecuentes y Solución de Problemas

### 1. El volumen está al 100% en KDE pero suena bajo
El slider de KDE mueve el filtro virtual Dolby (`effect_input.asus_s5506ma_dolby`), pero el parlante físico de ALSA (`Meteor Lake-P HD Audio Controller Speaker`) puede haber quedado atenuado (ej. `59%` / `-13.50 dB`). Solución:
```bash
# Listar nodos de audio y buscar el ID de "Speaker"
wpctl status | sed -n '/Audio/,/Video/p'
# Subir el parlante físico al 100% (reemplazar <ID> por el número real, ej. 89)
wpctl set-volume <ID> 1.00
```

### 2. El blur de KWin no se aplica tras activarlo en `kwinrc`
En KWin 6, `qdbus6 org.kde.KWin /KWin reconfigure` no siempre carga el efecto recién activado en memoria:
```bash
kwriteconfig6 --file kwinrc --group Plugins --key blurEnabled true
qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect blur
```

### 3. Al hacer clic derecho en el escritorio el texto se ve negro sobre fondo oscuro
Revisar que `ColorScheme` no haya quedado en `BreezeLight`:
```bash
plasma-apply-colorscheme BreezeDark
```

### 4. Apps Electron / navegadores disparan el consumo
- Lanzar apps Electron (VS Code, Antigravity, Discord) en **Wayland nativo** (`--ozone-platform=wayland --enable-wayland-ime`) para evitar la cadena `App → Xwayland → kwin_wayland`.
- Verificar que reproductores de video usen **`--hwdec=vaapi`** (`iHD`). Un solo reproductor decodificando en render/CPU puede disparar el paquete a **94 °C** y consumir **+6 a +10 W**.

### 5. Usando shell `fish`
`fish` no soporta heredocs de Bash (`<<'EOF'`). Usá archivos `.sh`/`.service` con `sudo install` en una línea o envolvé en `bash -c '...'`.

### 6. ¿Necesito el hook de `systemd-sleep` (`codex-ultra-eco-sleep`)?
**No** con la versión actual de `ultra-eco`, porque los 4 perfiles (`on`, `eco120`, `balanced`, `off`) mantienen siempre los **22 hilos online**. Solo era necesario en la versión anterior que apagaba `cpu1–15`.
