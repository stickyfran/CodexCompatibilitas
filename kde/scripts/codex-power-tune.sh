#!/usr/bin/env bash
# ==============================================================================
# CodexCompatibilitas — Optimización Zero-Daemon de Energía (Meteor Lake)
# 1. cpuidle governor -> teo (en vivo + GRUB)
# 2. PCIe ASPM -> powersupersave + Runtime PM auto en PCI/NVMe (en vivo + udev + GRUB)
# 3. ananicy-cpp -> detenido automáticamente en batería, activo en AC (udev)
# ==============================================================================
set -euo pipefail

if [ "$EUID" -ne 0 ]; then
    echo "❌ Ejecutá este script con sudo: sudo bash $0"
    exit 1
fi

echo "=== [1/4] Cambiando governor de cpuidle a 'teo' ==="
if [ -w /sys/devices/system/cpu/cpuidle/current_governor ]; then
    echo teo > /sys/devices/system/cpu/cpuidle/current_governor
    echo "✓ cpuidle governor actual: $(cat /sys/devices/system/cpu/cpuidle/current_governor)"
fi

echo ""
echo "=== [2/4] Activando PCIe ASPM 'powersupersave' y Runtime PM 'auto' en PCI/NVMe ==="
if [ -w /sys/module/pcie_aspm/parameters/policy ]; then
    echo powersupersave > /sys/module/pcie_aspm/parameters/policy 2>/dev/null || true
    echo "✓ PCIe ASPM actual: $(cat /sys/module/pcie_aspm/parameters/policy)"
fi

# Aplicar Runtime PM auto en vivo a los dispositivos PCI
for dev in /sys/bus/pci/devices/*/power/control; do
    echo auto > "$dev" 2>/dev/null || true
done
echo "✓ Runtime PM 'auto' aplicado a dispositivos PCI/NVMe en vivo."

# Regla udev Zero-Daemon para persistencia de PCI Runtime PM
cat <<'EOF' > /etc/udev/rules.d/99-codex-pci-pm.rules
# Habilitar Runtime PM automático en dispositivos PCI (NVMe, Wi-Fi, GNA, etc.) para permitir PC8/PC10
ACTION=="add", SUBSYSTEM=="pci", ATTR{power/control}="auto"
EOF

# Persistencia tmpfiles.d para ASPM y cpuidle
cat <<'EOF' > /etc/tmpfiles.d/codex-power.conf
w /sys/module/pcie_aspm/parameters/policy - - - - powersupersave
w /sys/devices/system/cpu/cpuidle/current_governor - - - - teo
EOF
echo "✓ Reglas persistentes creadas en /etc/udev/rules.d/99-codex-pci-pm.rules y /etc/tmpfiles.d/codex-power.conf"

echo ""
echo "=== [3/4] Configurando ananicy-cpp automático (OFF en batería / ON en AC) ==="
cat <<'EOF' > /etc/udev/rules.d/99-codex-ananicy-battery.rules
# Detener ananicy-cpp en batería para evitar ~940 wakeups/s, reactivar al enchufar AC
SUBSYSTEM=="power_supply", KERNEL=="ADP0", ATTR{online}=="0", RUN+="/usr/bin/systemctl stop ananicy-cpp.service"
SUBSYSTEM=="power_supply", KERNEL=="ADP0", ATTR{online}=="1", RUN+="/usr/bin/systemctl start ananicy-cpp.service"
EOF
udevadm control --reload-rules

if [ "$(cat /sys/class/power_supply/ADP0/online 2>/dev/null || echo 1)" = "0" ]; then
    systemctl stop ananicy-cpp.service 2>/dev/null || true
    echo "✓ En batería ahora: ananicy-cpp detenido."
else
    echo "✓ En AC ahora: regla udev instalada para cuando desconectes el cargador."
fi

echo ""
echo "=== [4/4] Actualizando parámetros de kernel en /etc/default/grub ==="
GRUB_FILE="/etc/default/grub"
cp "$GRUB_FILE" "${GRUB_FILE}.bak-codex"

for param in "cpuidle.governor=teo" "pcie_aspm.policy=powersupersave"; do
    if ! grep -q "$param" "$GRUB_FILE"; then
        sed -i "s|^\(GRUB_CMDLINE_LINUX_DEFAULT=\"[^\"]*\)\"|\1 ${param}\"|" "$GRUB_FILE"
        echo "  + Agregado a GRUB: $param"
    else
        echo "  ✓ Ya presente en GRUB: $param"
    fi
done

echo "Regenerando /boot/grub/grub.cfg..."
grub-mkconfig -o /boot/grub/grub.cfg

echo ""
echo "========================================================================"
echo "✓ ¡Listo! Todos los ajustes Zero-Daemon quedaron aplicados y persistentes."
echo "========================================================================"
