// The account in a circle (myTube's accountEllipse): the account's picture from YouTube once signed in, else a
// person glyph. RING draws a thin circle round the glyph (on the coloured top bar); FILL is the circle's colour.
import QtQuick 2.15
import QtGraphicalEffects 1.0
import Metro 1.0

Rectangle {
    id: pic
    property string avatar: ""
    property real size: 28
    property color ring: "transparent"
    property color fill: "transparent"
    property color glyphColor: ring
    readonly property bool photo: avatar !== "" && img.status === Image.Ready
    width: size
    height: size
    radius: size / 2
    color: photo ? "transparent" : fill
    border.width: photo || ring.a === 0 ? 0 : 1
    border.color: Qt.rgba(ring.r, ring.g, ring.b, 0.6)
    Glyph {
        anchors.centerIn: parent
        visible: !pic.photo
        size: pic.size * 0.55
        name: "im-user,user-identity,user"
        color: pic.glyphColor
    }
    Image {
        id: img
        anchors.fill: parent
        visible: pic.photo
        source: pic.avatar
        sourceSize.width: Math.ceil(pic.size * 2)
        sourceSize.height: Math.ceil(pic.size * 2)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        layer.enabled: pic.photo
        layer.effect: OpacityMask {
            maskSource: Rectangle { width: pic.size; height: pic.size; radius: pic.size / 2 }
        }
    }
}
