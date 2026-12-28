// An item of the navigation pane (Groove 10.18's): 48 high, the icon (16) in a 48 px column and the label (15); the
// chosen one has a 4 px accent bar at the left and its icon in the accent colour. A tap goes to WHICH (win.go).
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: nav
    property string which: ""
    property string label: ""
    property string icon: ""
    readonly property bool chosen: win.section === nav.which
    width: parent ? parent.width : 256
    height: 48
    Rectangle {
        visible: nav.chosen
        width: 4
        height: parent.height
        color: Universal.accent
    }
    Glyph {
        visible: nav.icon !== ""
        x: 16
        anchors.verticalCenter: parent.verticalCenter
        size: 16
        name: nav.icon
        color: nav.chosen ? Universal.accent : Universal.foreground
    }
    Text {
        x: 48
        width: parent.width - 56
        anchors.verticalCenter: parent.verticalCenter
        text: nav.label
        color: Universal.foreground
        font.pixelSize: 15
        elide: Text.ElideRight
    }
    TapArea { anchors.fill: parent; onTapped: win.go(nav.which) }
}
