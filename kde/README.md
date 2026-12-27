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

| Perfil | Hilos Activos | Turbo / Max Perf | RAPL (PL1/PL2) | GPU Max | Consumo Medio |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`ultra-eco on`** | 7 (`cpu0 + 4E + 2LPE`) | OFF / 35% | 6 W / 8 W | 800 MHz | **~7.2 W** (Idle 4.87 W) |
| **`ultra-eco eco120`** | 11 (`cpu0 + 8E + 2LPE`) | ON / 60% | 10 W / 12 W | 1000 MHz | **~8.1 W** @ 120 Hz |
| **`ultra-eco off`** | 22 (`6P + 8E + 2LPE`) | ON / 100% | 65 W / 65 W | 2250 MHz | Modo fábrica / AC |

## 🚀 Instalación

```bash
chmod +x kde/install-kde-power.sh
./kde/install-kde-power.sh
```
