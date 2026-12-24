// A row of the hub: the site's tile, the title and a second line; a tap opens, holding shows MENU
// ([{text, act}]).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: r
    property string title
    property string detail
    property string host
    property var menu: []
    signal tapped()
    height: 60

    SiteTile {
        x: 12
        anchors.verticalCenter: parent.verticalCenter
        width: 36
        height: 36
        host: r.host
    }
    Column {
        x: 60
        width: parent.width - 72
        anchors.verticalCenter: parent.verticalCenter
        Text {
            width: parent.width
            text: r.title
            color: Universal.foreground
            font.pixelSize: 16
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            text: r.detail
            color: Universal.baseMediumColor
            font.pixelSize: 12
            elide: Text.ElideRight
        }
    }
    TapArea {
        anchors.fill: parent
        onTapped: r.tapped()
        onHeld: if (r.menu.length) popup.popup()
    }
    Menu {                          // two entries at most (Open in new tab, Delete)
        id: popup
        MenuItem {
            text: r.menu.length > 0 ? r.menu[0].text : ""
            onTriggered: r.menu[0].act()
        }
        MenuItem {
            visible: r.menu.length > 1
            height: visible ? implicitHeight : 0
            text: r.menu.length > 1 ? r.menu[1].text : ""
            onTriggered: r.menu[1].act()
        }
    }
}
