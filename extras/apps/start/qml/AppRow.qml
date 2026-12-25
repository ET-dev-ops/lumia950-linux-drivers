// One app in the app list: its icon on a 39 px accent square, its name at 15 px (startmenu's AppIconSize 117 and
// AppTitleFontSize 45 at 1080x1920s20; left padding 52, icon gap 38, row spacing 25: all / 3 here).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0
import "icons.js" as Icons

TapArea {
    id: row
    property var item: ({})
    signal heldAt(real atY)
    height: 47
    onHeld: function (mx, my) { row.heldAt(row.mapToItem(null, mx, my).y) }

    Rectangle {
        id: box
        x: 17
        anchors.verticalCenter: parent.verticalCenter
        width: 39
        height: 39
        color: Universal.accent
        Image {
            anchors.centerIn: parent
            width: 26
            height: 26
            sourceSize.width: Math.ceil(26 * Screen.devicePixelRatio)
            sourceSize.height: Math.ceil(26 * Screen.devicePixelRatio)
            source: Icons.url(row.item.icon || "", row.item.glyph || "", "#ffffff")
            fillMode: Image.PreserveAspectFit
            smooth: true
            mipmap: true
        }
    }
    Text {
        anchors.left: box.right
        anchors.leftMargin: 13
        anchors.right: parent.right
        anchors.rightMargin: 17
        anchors.verticalCenter: parent.verticalCenter
        text: row.item.name || ""
        color: Universal.foreground
        font.pixelSize: 15
        elide: Text.ElideRight
    }
}
