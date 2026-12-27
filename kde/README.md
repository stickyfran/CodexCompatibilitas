# Integración KDE Plasma 6 & Perfiles Zero-Daemon (`kde/`)

Sector dedicado del repositorio **CodexCompatibilitas** con el widget de Plasma 6, los scripts de control físico de CPU/GPU/RAPL calibrados por Pareto y la automatización AC ↔ Batería para KDE PowerDevil.

## 📂 Estructura

```text
kde/
├── plasmoids/
│   └── org.kes.displaycontrol/   # Widget KDE Plasma 6 (60/120Hz, HDR, 120+HDR, Ultra Eco/Eco 120/Normal)
├── scripts/
│   ├── ultra-eco                 # Controlador físico Zero-Daemon (cores, Turbo, RAPL, GPU, USB HID-safe)
│   ├── codex-ultra-eco-sleep     # Hook de systemd-sleep para evitar freezes s2idle al despertar
│   └── codex-power-tune.sh       # Ajuste persistente de cpuidle=teo, PCIe ASPM powersupersave y GRUB
├── config/
│   ├── 99-codex-pci-pm.rules     # Runtime PM automático en PCI/NVMe
│   ├── 99-codex-ananicy-battery.rules # Detiene ananicy-cpp en batería
│   ├── codex-power.conf          # tmpfiles.d para ASPM y cpuidle
│   └── powerdevilrc.snippet      # Hooks de PowerDevil (AC -> Normal, Batería -> Eco 120, Baja -> Ultra Eco)
└── install-kde-power.sh          # Instalador automático completo
```

## ⚡ Perfiles Calibrados (ASUS Vivobook S 15 OLED — Meteor Lake-H)

Resultados de 23 presets medidos con `power-bench` (`scaling_max_freq` por núcleo + `RAPL PL1/PL2/PL4`):

| Perfil | Hilos Activos | Cap P / E | RAPL (PL1/PL2/PL4) | GPU Max | Package RAPL Medio |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`ultra-eco on`** | 7 (`cpu0 + 4E + 2LPE`) | 1.4 / 2.8 GHz | 6 / 8 / 15 W | 1000 MHz | **3.44 W** *(Idle 2.12 W, Burst 22.0 J)* |
| **`ultra-eco eco120`** | 22 (sin hotplug) | 2.4 / 3.8 GHz | 20 / 28 / 45 W | 1400 MHz | **5.22 W** *(116.3 FPS @ 120 Hz, 59 °C)* |
| **`ultra-eco balanced`** | 22 (sin hotplug) | 2.8 / 3.8 GHz | 25 / 35 / 55 W | 1400 MHz | **5.56 W** *(118.0 FPS @ 120 Hz, 63 °C)* |
| **`ultra-eco off`** | 22 (`6P + 8E + 2LPE`) | Libre | 65 / 65 / 120 W | 2250 MHz | 9.97 W *(stock fábrica, 93 °C)* |

## 🚀 Instalación

```bash
chmod +x kde/install-kde-power.sh
./kde/install-kde-power.sh
```
