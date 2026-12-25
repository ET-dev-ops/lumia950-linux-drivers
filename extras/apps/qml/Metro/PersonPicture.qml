// A person's picture: their photo in a circle (SOURCE, an image file), else a circle with their initials, or a
// person icon for a bare number. INITIALS overrides the letters taken from NAME.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import QtGraphicalEffects 1.0

Rectangle {
    id: p
    property string name
    property string initials: ""
    property string source: ""
    property real size: 40
    readonly property string letters: initials !== "" ? initials : lumia.initials(name)
    readonly property bool photo: source !== "" && img.status === Image.Ready
    width: size
    height: size
    radius: size / 2
    color: photo ? "transparent" : Universal.accent
    Text {
        anchors.centerIn: parent
        visible: !p.photo && p.letters !== ""
        text: p.letters
        color: "#ffffff"
        font.pixelSize: p.size * 0.4
        font.weight: Font.DemiBold
    }
    Glyph {
        anchors.centerIn: parent
        visible: !p.photo && p.letters === ""
        size: p.size * 0.5
        name: "im-user,user-identity,user"
        color: "#ffffff"
    }
    Image {
        id: img
        anchors.fill: parent
        visible: p.photo
        source: p.source ? "file://" + p.source : ""
        sourceSize.width: Math.ceil(p.size * 2)
        sourceSize.height: Math.ceil(p.size * 2)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        layer.enabled: p.photo
        layer.effect: OpacityMask {
            maskSource: Rectangle { width: p.size; height: p.size; radius: p.size / 2 }
        }
    }
}
