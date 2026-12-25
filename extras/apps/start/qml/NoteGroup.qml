// One app's notifications in the Action Center (NocenterCm.dll: NOTIFICATIONLISTGROUPHEADER, NOTIFICATIONLISTITEM):
// the app's icon and name, then its notifications, newest first.
import QtQuick 2.15
import QtQuick.Window 2.15
import "icons.js" as Icons

Column {
    id: g
    property var group: ({})
    property color fg: "#ffffff"
    property color dim: "#a6a6a6"

    Item {
        width: g.width
        height: 32
        Image {
            id: icon
            x: 12
            anchors.verticalCenter: parent.verticalCenter
            width: 18
            height: 18
            sourceSize.width: Math.ceil(18 * Screen.devicePixelRatio)
            sourceSize.height: Math.ceil(18 * Screen.devicePixelRatio)
            source: Icons.url(g.group.icon || "", g.group.glyph || "", g.fg)
        }
        Text {
            anchors.left: icon.right
            anchors.leftMargin: 8
            anchors.right: parent.right
            anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            text: g.group.app || ""
            color: g.fg
            font.pixelSize: 13
            font.bold: true
            elide: Text.ElideRight
        }
    }
    Repeater {
        model: g.group.items || []
        NoteItem {
            width: g.width
            note: modelData
            fg: g.fg
            dim: g.dim
        }
    }
}
