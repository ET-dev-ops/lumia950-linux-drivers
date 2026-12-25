// The status bar at the top of Start (SYSTEMTRAY in ShellChrome.dll): Wi-Fi on the left; battery and the time on
// the right. Our own drawing; the Wi-Fi strength is from /proc/net/wireless, the battery from the kernel.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: bar
    height: 24
    property date now: new Date()
    readonly property color fg: Universal.foreground

    Timer {
        interval: 15000
        running: bar.visible
        repeat: true
        triggeredOnStart: true
        onTriggered: bar.now = new Date()
    }

    Glyph {
        id: wifi
        anchors.left: parent.left
        anchors.leftMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        size: 14
        color: bar.fg
        visible: live.wifi >= 0
        name: ["network-wireless-connected-00,network-wireless-signal-none",
               "network-wireless-connected-25,network-wireless-signal-weak",
               "network-wireless-connected-50,network-wireless-signal-ok",
               "network-wireless-connected-75,network-wireless-signal-good",
               "network-wireless-connected-100,network-wireless-signal-excellent"][Math.max(0, Math.min(4, live.wifi))]
    }

    Row {
        anchors.right: parent.right
        anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6

        // The battery: an outline with its charge, and the percentage.
        Item {
            visible: live.battery >= 0
            width: 22
            height: 10
            anchors.verticalCenter: parent.verticalCenter
            Rectangle {
                width: 20
                height: 10
                color: "transparent"
                border.color: bar.fg
                border.width: 1
                radius: 1
                Rectangle {
                    x: 2
                    y: 2
                    height: 6
                    width: Math.max(1, 16 * live.battery / 100)
                    color: live.charging ? Universal.accent : (live.battery <= 15 ? "#e81123" : bar.fg)
                }
            }
            Rectangle {
                x: 20
                y: 3
                width: 2
                height: 4
                color: bar.fg
            }
        }
        Text {
            visible: live.battery >= 0
            anchors.verticalCenter: parent.verticalCenter
            text: live.battery + "%" + (live.charging ? " +" : "")
            color: bar.fg
            font.pixelSize: 11
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: Qt.formatTime(bar.now, Qt.locale().timeFormat(Locale.ShortFormat))
            color: bar.fg
            font.pixelSize: 12
        }
    }
}
