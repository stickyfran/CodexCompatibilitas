import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as Plasma5Support

PlasmoidItem {
    id: root

    property string outputName: "eDP-1"
    property int currentHz: 60
    property bool hdrEnabled: false
    property string ecoMode: "normal"
    property string mode120Id: "1"
    property string mode60Id: "2"
    property bool busy: false

    Plasmoid.icon: "video-display"
    Plasmoid.title: "DisplayControl"
    toolTipMainText: "Pantalla (" + root.outputName + ")"
    toolTipSubText: root.currentHz + " Hz · HDR " + (root.hdrEnabled ? "ON" : "OFF") + (root.ecoMode === "ultra" ? " · Ultra Eco" : (root.ecoMode === "eco120" ? " · Eco 120" : ""))

    Plasma5Support.DataSource {
        id: executable
        engine: "executable"
        connectedSources: []

        onNewData: function(sourceName, data) {
            var stdout = data["stdout"] || "";
            disconnectSource(sourceName);

            if (sourceName.indexOf("kscreen-doctor -j") !== -1) {
                root.parseState(stdout);
                root.busy = false;
            } else if (sourceName.indexOf("cpu12/online") !== -1) {
                var parts = stdout.trim().split(/\s+/);
                var c1 = parts[0] || "1";
                var c12 = parts[1] || "1";
                var noTurbo = parts[2] || "0";
                if (c12 === "0" || noTurbo === "1") {
                    root.ecoMode = "ultra";
                } else if (c1 === "0") {
                    root.ecoMode = "eco120";
                } else {
                    root.ecoMode = "normal";
                }
            } else {
                refreshTimer.restart();
            }
        }

        function exec(cmd) {
            connectSource(cmd);
        }
    }

    Timer {
        id: refreshTimer
        interval: 250
        repeat: false
        onTriggered: root.refreshState()
    }

    function refreshState() {
        executable.exec("kscreen-doctor -j");
        executable.exec("cat /sys/devices/system/cpu/cpu1/online /sys/devices/system/cpu/cpu12/online /sys/devices/system/cpu/intel_pstate/no_turbo");
    }

    function parseState(rawJson) {
        if (!rawJson || rawJson.trim().length === 0) return;
        try {
            var data = JSON.parse(rawJson);
            if (!data.outputs || data.outputs.length === 0) return;

            var out = null;
            for (var i = 0; i < data.outputs.length; i++) {
                if (data.outputs[i].enabled) {
                    out = data.outputs[i];
                    break;
                }
            }
            if (!out) out = data.outputs[0];

            root.outputName = out.name || "eDP-1";
            root.hdrEnabled = Boolean(out.hdr);

            var currentMode = null;
            var modes = out.modes || [];
            for (var j = 0; j < modes.length; j++) {
                if (String(modes[j].id) === String(out.currentModeId)) {
                    currentMode = modes[j];
                    break;
                }
            }

            if (currentMode) {
                root.currentHz = Math.round(currentMode.refreshRate || 60);
                var w = currentMode.size.width;
                var h = currentMode.size.height;

                var best120 = null;
                var best60 = null;
                for (var k = 0; k < modes.length; k++) {
                    var m = modes[k];
                    if (m.size && m.size.width === w && m.size.height === h) {
                        var hz = Math.round(m.refreshRate || 0);
                        if (hz >= 115 && hz <= 125) {
                            best120 = String(m.id);
                        } else if (hz >= 55 && hz <= 65) {
                            best60 = String(m.id);
                        }
                    }
                }
                if (best120) root.mode120Id = best120;
                if (best60) root.mode60Id = best60;
            }
        } catch (e) {
            console.warn("DisplayControl: Error parsing kscreen-doctor JSON:", e);
        }
    }

    function setRefreshRate(targetHz) {
        if (root.busy) return;
        var targetModeId = (targetHz >= 100) ? root.mode120Id : root.mode60Id;
        root.busy = true;
        executable.exec("kscreen-doctor output." + root.outputName + ".mode." + targetModeId);
    }

    function toggleRefreshRate() {
        setRefreshRate(root.currentHz >= 100 ? 60 : 120);
    }

    function setHdr(enable) {
        if (root.busy) return;
        root.busy = true;
        var action = enable ? "enable" : "disable";
        executable.exec("kscreen-doctor output." + root.outputName + ".hdr." + action);
    }

    function toggleHdr() {
        setHdr(!root.hdrEnabled);
    }

    function setHdrAnd120(enable) {
        if (root.busy) return;
        root.busy = true;
        var targetModeId = enable ? root.mode120Id : root.mode60Id;
        var hdrAction = enable ? "enable" : "disable";
        executable.exec("kscreen-doctor output." + root.outputName + ".mode." + targetModeId + " output." + root.outputName + ".hdr." + hdrAction);
    }

    function setEcoMode(mode) {
        if (root.busy) return;
        root.busy = true;
        var ecoArg = "off";
        var ppdArg = "balanced";
        var screenCmd = "";
        if (mode === "ultra") {
            ecoArg = "on";
            ppdArg = "power-saver";
        } else if (mode === "eco120") {
            ecoArg = "eco120";
            ppdArg = "power-saver";
            screenCmd = " && kscreen-doctor output." + root.outputName + ".mode." + root.mode120Id;
        }
        executable.exec("bash -c 'powerprofilesctl set " + ppdArg + " 2>/dev/null; (sudo -n /home/kes/.local/bin/ultra-eco " + ecoArg + " || pkexec /home/kes/.local/bin/ultra-eco " + ecoArg + ")" + screenCmd + "'");
    }

    onExpandedChanged: {
        if (expanded) {
            refreshState();
        }
    }

    Component.onCompleted: {
        refreshState();
    }

    compactRepresentation: CompactRepresentation {
        plasmoidItem: root
    }

    fullRepresentation: FullRepresentation {
        plasmoidItem: root
    }
}
