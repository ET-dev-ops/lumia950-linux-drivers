// A context menu across the width of the screen at the place that was held (the Windows 10 Mobile flyout):
// ENTRIES [{text, key}]; a tap on one says picked(key), a tap elsewhere closes it.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: fly
    visible: false
    property var entries: []
    property real atY: 0
    signal picked(string key)

    function open(list, y) {
        entries = list
        atY = y
        visible = true
    }
    function close() { visible = false }

    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: fly.close()
    }
    Rectangle {
        id: panel
        width: parent.width
        height: col.height + 16
        y: Math.max(0, Math.min(fly.atY - height / 2, fly.height - height))
        color: Universal.chromeMediumColor
        border.color: Universal.chromeHighColor
        border.width: 1
        Column {
            id: col
            y: 8
            width: parent.width
            Repeater {
                model: fly.entries
                TapArea {
                    width: col.width
                    height: 44
                    onTapped: {
                        fly.close()
                        fly.picked(modelData.key)
                    }
                    Text {
                        x: 17
                        anchors.verticalCenter: parent.verticalCenter
                        text: modelData.text
                        color: Universal.foreground
                        font.pixelSize: 15
                    }
                }
            }
        }
    }
}
