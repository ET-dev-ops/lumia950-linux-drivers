// A strip under the header for the state of the line or a page ("No modem: ...", "Download complete").
// actionText adds a button on its right.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15

Rectangle {
    id: b
    property string text
    property string actionText: ""
    signal action()
    width: parent ? parent.width : 360
    height: text ? Math.max(36, label.implicitHeight + 14) : 0
    visible: text !== ""
    color: Universal.chromeMediumLowColor
    Text {
        id: label
        x: 12
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width - 24 - (act.visible ? act.width + 8 : 0)
        text: b.text
        color: Universal.foreground
        font.pixelSize: 13
        wrapMode: Text.Wrap
    }
    Text {
        id: act
        visible: b.actionText !== ""
        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        text: b.actionText
        color: Universal.accent
        font.pixelSize: 13
        font.weight: Font.DemiBold
        TapArea { anchors.fill: parent; anchors.margins: -8; wash: false; onTapped: b.action() }
    }
}
