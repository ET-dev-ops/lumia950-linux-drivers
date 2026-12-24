// A person's picture: a circle with their initials, or a person icon for a bare number.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15

Rectangle {
    id: p
    property string name
    property real size: 40
    readonly property string letters: lumia.initials(name)
    width: size
    height: size
    radius: size / 2
    color: Universal.accent
    Text {
        anchors.centerIn: parent
        visible: p.letters !== ""
        text: p.letters
        color: "#ffffff"
        font.pixelSize: p.size * 0.4
        font.weight: Font.DemiBold
    }
    Glyph {
        anchors.centerIn: parent
        visible: p.letters === ""
        size: p.size * 0.5
        name: "im-user,user-identity,user"
        color: "#ffffff"
    }
}
