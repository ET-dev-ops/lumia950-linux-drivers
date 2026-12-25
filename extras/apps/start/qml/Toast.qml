// A toast: the banner a new notification shows at the top for a few seconds (ShellChrome.dll: MESSAGETOASTS,
// MESSAGETOASTINSTANCEUI, MESSAGETOASTCONTENT; MessageToast_DismissThreshold). The app's icon, the title and the
// text. A tap opens it; a flick to the right or up puts it away (it stays in the Action Center).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15
import "icons.js" as Icons

Rectangle {
    id: t
    property var note: notes.toast
    readonly property color fg: lumia.dark ? "#ffffff" : "#000000"
    color: lumia.dark ? "#1f1f1f" : "#f2f2f2"
    clip: true

    Item {
        id: content
        width: t.width
        height: t.height
        y: t.note ? 0 : -t.height
        Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        opacity: 1 - Math.max(0, x) / Math.max(1, t.width)

        Image {
            id: icon
            x: 12
            y: 12
            width: 24
            height: 24
            sourceSize.width: Math.ceil(24 * Screen.devicePixelRatio)
            sourceSize.height: Math.ceil(24 * Screen.devicePixelRatio)
            source: t.note ? Icons.url(t.note.icon || "", t.note.glyph || "", t.fg) : ""
        }
        Text {
            id: title
            anchors.left: icon.right
            anchors.leftMargin: 12
            anchors.right: parent.right
            anchors.rightMargin: 12
            y: 9
            text: t.note ? (t.note.summary || t.note.app) : ""
            color: t.fg
            font.pixelSize: 14
            font.bold: true
            elide: Text.ElideRight
        }
        Text {
            anchors.left: title.left
            anchors.right: title.right
            anchors.top: title.bottom
            anchors.topMargin: 1
            text: t.note ? (t.note.body || t.note.app) : ""
            color: t.fg
            opacity: 0.8
            font.pixelSize: 13
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }
    }
    Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: 1
        color: Universal.accent
    }

    MouseArea {
        anchors.fill: parent
        property real sx: 0
        property real sy: 0
        property bool moved: false
        onPressed: function (mouse) {
            sx = mouse.x
            sy = mouse.y
            moved = false
        }
        onPositionChanged: function (mouse) {
            var dx = mouse.x - sx, dy = mouse.y - sy
            if (!moved && Math.abs(dx) < 8 && Math.abs(dy) < 8)
                return
            moved = true
            content.x = Math.max(0, dx)
        }
        onReleased: function (mouse) {
            var dx = mouse.x - sx, dy = mouse.y - sy
            if (!moved)
                notes.toastTapped()
            else if (dx > t.width * 0.3 || dy < -t.height * 0.3)
                notes.dismissToast()
            content.x = 0
        }
    }
}
