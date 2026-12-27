import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.extras as PlasmaExtras
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid

PlasmaExtras.Representation {
    id: fullRep

    required property PlasmoidItem plasmoidItem

    Layout.minimumWidth: 285
    Layout.preferredWidth: 305
    Layout.minimumHeight: 260
    Layout.preferredHeight: 275

    header: RowLayout {
        Layout.fillWidth: true
        Layout.margins: 4

        Kirigami.Heading {
            text: "🖥️ Pantalla"
            level: 3
            Layout.fillWidth: true
        }

        QQC2.Switch {
            id: quickMaxSwitch
            checked: fullRep.plasmoidItem.currentHz >= 100 && fullRep.plasmoidItem.hdrEnabled
            enabled: !fullRep.plasmoidItem.busy
            text: "120+HDR"
            font.pixelSize: 11
            scale: 0.88
            QQC2.ToolTip.text: "Activar/desactivar 120 Hz y HDR juntos"
            QQC2.ToolTip.visible: hovered
            onToggled: fullRep.plasmoidItem.setHdrAnd120(checked)
        }

        QQC2.ToolButton {
            icon.name: "view-refresh"
            enabled: !fullRep.plasmoidItem.busy
            QQC2.ToolTip.text: "Refrescar estado"
            QQC2.ToolTip.visible: hovered
            onClicked: fullRep.plasmoidItem.refreshState()
        }
    }

    contentItem: ColumnLayout {
        spacing: 12
        anchors.margins: 8

        // --- Refresh Rate ---
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Rectangle {
                    id: btn60
                    readonly property bool isActive: fullRep.plasmoidItem.currentHz < 100
                    Layout.fillWidth: true
                    Layout.preferredHeight: 68
                    radius: 12
                    color: isActive ? "#2563EB" : Qt.rgba(1, 1, 1, 0.08)
                    border.width: isActive ? 0 : 1
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    opacity: fullRep.plasmoidItem.busy ? 0.6 : (ma60.pressed ? 0.8 : 1.0)

                    Behavior on color { ColorAnimation { duration: 150 } }

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 2

                        QQC2.Label {
                            text: "60 Hz"
                            font.pixelSize: 16
                            font.bold: true
                            color: btn60.isActive ? "#FFFFFF" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: "Ahorro"
                            font.pixelSize: 11
                            opacity: 0.8
                            color: btn60.isActive ? "#E0E7FF" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                    }

                    MouseArea {
                        id: ma60
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (!btn60.isActive) {
                                fullRep.plasmoidItem.setRefreshRate(60);
                            }
                        }
                    }
                }

                Rectangle {
                    id: btn120
                    readonly property bool isActive: fullRep.plasmoidItem.currentHz >= 100
                    Layout.fillWidth: true
                    Layout.preferredHeight: 68
                    radius: 12
                    color: isActive ? "#2563EB" : Qt.rgba(1, 1, 1, 0.08)
                    border.width: isActive ? 0 : 1
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    opacity: fullRep.plasmoidItem.busy ? 0.6 : (ma120.pressed ? 0.8 : 1.0)

                    Behavior on color { ColorAnimation { duration: 150 } }

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 2

                        QQC2.Label {
                            text: "120 Hz"
                            font.pixelSize: 16
                            font.bold: true
                            color: btn120.isActive ? "#FFFFFF" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: "Fluido"
                            font.pixelSize: 11
                            opacity: 0.8
                            color: btn120.isActive ? "#E0E7FF" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                    }

                    MouseArea {
                        id: ma120
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (!btn120.isActive) {
                                fullRep.plasmoidItem.setRefreshRate(120);
                            }
                        }
                    }
                }
            }
        }

        // --- HDR ---
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Rectangle {
                    id: btnHdrOff
                    readonly property bool isActive: !fullRep.plasmoidItem.hdrEnabled
                    Layout.fillWidth: true
                    Layout.preferredHeight: 68
                    radius: 12
                    color: isActive ? "#475569" : Qt.rgba(1, 1, 1, 0.08)
                    border.width: isActive ? 0 : 1
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    opacity: fullRep.plasmoidItem.busy ? 0.6 : (maHdrOff.pressed ? 0.8 : 1.0)

                    Behavior on color { ColorAnimation { duration: 150 } }

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 2

                        QQC2.Label {
                            text: "HDR OFF"
                            font.pixelSize: 15
                            font.bold: true
                            color: btnHdrOff.isActive ? "#FFFFFF" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: "Estándar (SDR)"
                            font.pixelSize: 11
                            opacity: 0.8
                            color: btnHdrOff.isActive ? "#E2E8F0" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                    }

                    MouseArea {
                        id: maHdrOff
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (!btnHdrOff.isActive) {
                                fullRep.plasmoidItem.setHdr(false);
                            }
                        }
                    }
                }

                Rectangle {
                    id: btnHdrOn
                    readonly property bool isActive: fullRep.plasmoidItem.hdrEnabled
                    Layout.fillWidth: true
                    Layout.preferredHeight: 68
                    radius: 12
                    color: isActive ? "#D97706" : Qt.rgba(1, 1, 1, 0.08)
                    border.width: isActive ? 0 : 1
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    opacity: fullRep.plasmoidItem.busy ? 0.6 : (maHdrOn.pressed ? 0.8 : 1.0)

                    Behavior on color { ColorAnimation { duration: 150 } }

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 2

                        QQC2.Label {
                            text: "HDR ON"
                            font.pixelSize: 15
                            font.bold: true
                            color: btnHdrOn.isActive ? "#FFFFFF" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: "Alto brillo"
                            font.pixelSize: 11
                            opacity: 0.8
                            color: btnHdrOn.isActive ? "#FEF3C7" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                    }

                    MouseArea {
                        id: maHdrOn
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (!btnHdrOn.isActive) {
                                fullRep.plasmoidItem.setHdr(true);
                            }
                        }
                    }
                }
            }
        }

        // --- Energía (Ultra Eco / Eco 120 / Normal) ---
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Rectangle {
                    id: btnEcoUltra
                    readonly property bool isActive: fullRep.plasmoidItem.ecoMode === "ultra"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 68
                    radius: 12
                    color: isActive ? "#16A34A" : Qt.rgba(1, 1, 1, 0.08)
                    border.width: isActive ? 0 : 1
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    opacity: fullRep.plasmoidItem.busy ? 0.6 : (maEcoUltra.pressed ? 0.8 : 1.0)

                    Behavior on color { ColorAnimation { duration: 150 } }

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 2

                        QQC2.Label {
                            text: "Ultra Eco"
                            font.pixelSize: 13
                            font.bold: true
                            color: btnEcoUltra.isActive ? "#FFFFFF" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: "7 hilos · 6W"
                            font.pixelSize: 10
                            opacity: 0.85
                            color: btnEcoUltra.isActive ? "#DCFCE7" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                    }

                    MouseArea {
                        id: maEcoUltra
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (!btnEcoUltra.isActive) {
                                fullRep.plasmoidItem.setEcoMode("ultra");
                            }
                        }
                    }
                }

                Rectangle {
                    id: btnEco120
                    readonly property bool isActive: fullRep.plasmoidItem.ecoMode === "eco120"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 68
                    radius: 12
                    color: isActive ? "#0284C7" : Qt.rgba(1, 1, 1, 0.08)
                    border.width: isActive ? 0 : 1
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    opacity: fullRep.plasmoidItem.busy ? 0.6 : (maEco120.pressed ? 0.8 : 1.0)

                    Behavior on color { ColorAnimation { duration: 150 } }

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 2

                        QQC2.Label {
                            text: "Eco 120"
                            font.pixelSize: 13
                            font.bold: true
                            color: btnEco120.isActive ? "#FFFFFF" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: "P2.4 · 22 hilos"
                            font.pixelSize: 10
                            opacity: 0.85
                            color: btnEco120.isActive ? "#E0F2FE" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                    }

                    MouseArea {
                        id: maEco120
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (!btnEco120.isActive) {
                                fullRep.plasmoidItem.setEcoMode("eco120");
                            }
                        }
                    }
                }

                Rectangle {
                    id: btnEcoOff
                    readonly property bool isActive: fullRep.plasmoidItem.ecoMode === "normal"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 68
                    radius: 12
                    color: isActive ? "#475569" : Qt.rgba(1, 1, 1, 0.08)
                    border.width: isActive ? 0 : 1
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    opacity: fullRep.plasmoidItem.busy ? 0.6 : (maEcoOff.pressed ? 0.8 : 1.0)

                    Behavior on color { ColorAnimation { duration: 150 } }

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 2

                        QQC2.Label {
                            text: "Normal"
                            font.pixelSize: 13
                            font.bold: true
                            color: btnEcoOff.isActive ? "#FFFFFF" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: "22 hilos · 65W"
                            font.pixelSize: 10
                            opacity: 0.8
                            color: btnEcoOff.isActive ? "#E2E8F0" : Kirigami.Theme.textColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                    }

                    MouseArea {
                        id: maEcoOff
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (!btnEcoOff.isActive) {
                                fullRep.plasmoidItem.setEcoMode("normal");
                            }
                        }
                    }
                }
            }
        }
    }
}
