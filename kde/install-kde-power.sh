#!/usr/bin/env bash
# ==============================================================================
# Instalador de Integración KDE Plasma 6 + Perfiles Zero-Daemon (CodexCompatibilitas)
# ==============================================================================
set -euo pipefail

KDE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_USER="${SUDO_USER:-$USER}"
USER_HOME="$(eval echo "~${TARGET_USER}")"

echo "=== [1/4] Instalando widget org.kes.displaycontrol en ${USER_HOME}/.local/share/plasma/plasmoids/ ==="
mkdir -p "${USER_HOME}/.local/share/plasma/plasmoids"
rm -rf "${USER_HOME}/.local/share/plasma/plasmoids/org.kes.displaycontrol"
cp -r "${KDE_DIR}/plasmoids/org.kes.displaycontrol" "${USER_HOME}/.local/share/plasma/plasmoids/"

echo "=== [2/4] Instalando scripts ultra-eco en ${USER_HOME}/.local/bin/ ==="
mkdir -p "${USER_HOME}/.local/bin"
install -m 755 "${KDE_DIR}/scripts/ultra-eco" "${USER_HOME}/.local/bin/ultra-eco"
install -m 755 "${KDE_DIR}/scripts/codex-ultra-eco-sleep" "${USER_HOME}/.local/bin/codex-ultra-eco-sleep"
install -m 755 "${KDE_DIR}/scripts/codex-power-tune.sh" "${USER_HOME}/.local/bin/codex-power-tune.sh"

echo "=== [3/4] Instalando reglas udev, tmpfiles.d, sleep hook y sudoers (requiere sudo) ==="
sudo install -m 644 "${KDE_DIR}/config/99-codex-pci-pm.rules" /etc/udev/rules.d/99-codex-pci-pm.rules
sudo install -m 644 "${KDE_DIR}/config/99-codex-ananicy-battery.rules" /etc/udev/rules.d/99-codex-ananicy-battery.rules
sudo install -m 644 "${KDE_DIR}/config/codex-power.conf" /etc/tmpfiles.d/codex-power.conf
sudo install -m 755 "${KDE_DIR}/scripts/codex-ultra-eco-sleep" /usr/lib/systemd/system-sleep/codex-ultra-eco

echo "${TARGET_USER} ALL=(root) NOPASSWD: ${USER_HOME}/.local/bin/ultra-eco" | sudo tee /etc/sudoers.d/ultra-eco >/dev/null
sudo chmod 440 /etc/sudoers.d/ultra-eco
sudo udevadm control --reload-rules

echo "=== [4/4] Recargando Plasma Shell ==="
systemctl --user restart plasma-plasmashell 2>/dev/null || true

echo ""
echo "✓ Integración KDE instalada correctamente."
echo "  Nota: si querés la automatización AC/Batería en PowerDevil, revisá config/powerdevilrc.snippet."
