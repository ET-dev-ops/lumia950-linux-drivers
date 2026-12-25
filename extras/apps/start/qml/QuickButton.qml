// A quick action of the Action Center (ShellChrome.dll: QUICKACTIONBUTTON.UIX; QuickActionIsActive): the accent
// colour while it is on, grey while off, its glyph and its title (or what it shows: the network, the brightness).
// A tap switches it, a hold opens its page in the settings (as Windows 10 Mobile's "Go to settings").
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: b
    property var item: ({})
    property color fg: "#ffffff"
    readonly property color ink: item.on ? "#ffffff" : fg
    color: item.on ? Universal.accent : (lumia.dark ? "#333333" : "#d4d4d4")
    opacity: item.available === false ? 0.45 : 1

    Glyph {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 9
        size: 20
        name: b.item.glyph || ""
        color: b.ink
    }
    Text {
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 6
        x: 4
        width: parent.width - 8
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        text: b.item.label || ""
        color: b.ink
        font.pixelSize: 11
    }
    TapArea {
        anchors.fill: parent
        onTapped: quick.toggle(b.item.key)
        onHeld: quick.hold(b.item.key)
    }
}
