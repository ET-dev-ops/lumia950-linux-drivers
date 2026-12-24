// A primary command of the bottom command bar: a 20 px icon in a 68 px wide button; its label shows when the bar
// is opened with its "..." button (Windows 10 Mobile's AppBarButton).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15

Item {
    id: b
    property string icon
    property string text
    property bool checked: false
    property bool badge: false
    property string badgeText: ""
    signal clicked()
    readonly property bool open: parent && parent.open === true
    width: visible ? 68 : 0
    height: 48
    opacity: enabled ? 1 : 0.4

    Rectangle {
        anchors.fill: parent
        anchors.bottomMargin: b.open ? -24 : 0
        visible: tap.pressed
        color: Universal.listMediumColor
    }
    Rectangle {                      // a checked toggle: the accent behind the icon
        anchors.centerIn: icon
        width: 32
        height: 32
        radius: 2
        visible: b.checked
        color: Universal.accent
    }
    Glyph {
        id: icon
        anchors.horizontalCenter: parent.horizontalCenter
        y: 14
        size: 20
        name: b.icon
        color: b.checked ? "#ffffff" : Universal.foreground
    }
    Rectangle {
        visible: b.badge || b.badgeText !== ""
        x: icon.x + icon.width - 4
        y: icon.y - 6
        width: Math.max(14, badgeLabel.implicitWidth + 6)
        height: 14
        radius: 7
        color: Universal.accent
        Text {
            id: badgeLabel
            anchors.centerIn: parent
            text: b.badgeText
            color: "#ffffff"
            font.pixelSize: 10
        }
    }
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 44
        width: parent.width - 4
        horizontalAlignment: Text.AlignHCenter
        visible: b.open
        text: b.text
        color: Universal.foreground
        font.pixelSize: 12
        elide: Text.ElideRight
        maximumLineCount: 2
        wrapMode: Text.Wrap
    }
    TapArea {
        id: tap
        anchors.fill: parent
        anchors.bottomMargin: b.open ? -24 : 0
        wash: false
        onTapped: if (b.enabled) b.clicked()
    }
}
