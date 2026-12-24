// A page's title. Small: the app's name in capitals at the top (PHONE, CONVERSATIONS). Large: a page title
// (Settings, a contact's name). back shows an arrow (Linux has no hardware back key).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15

Item {
    id: h
    property string text
    property bool large: false
    property bool back: false
    property string subtitle: ""
    signal backClicked()
    height: large ? (subtitle ? 76 : 60) : 40
    implicitWidth: 200

    Item {
        id: arrow
        width: h.back ? 44 : 0
        height: 40
        visible: h.back
        Glyph {
            anchors.centerIn: parent
            size: 18
            name: "go-previous,arrow-left"
        }
        TapArea { anchors.fill: parent; onTapped: h.backClicked() }
    }
    Text {
        id: title
        x: h.back ? arrow.width : 12
        y: h.large ? 12 : 12
        width: parent.width - x - 12
        text: h.large ? h.text : h.text.toUpperCase()
        color: Universal.foreground
        font.pixelSize: h.large ? 28 : 15
        font.weight: h.large ? Font.Light : Font.DemiBold
        elide: Text.ElideRight
    }
    Text {
        x: title.x
        anchors.top: title.bottom
        width: title.width
        visible: h.subtitle !== ""
        text: h.subtitle
        color: Universal.baseMediumColor
        font.pixelSize: 13
        elide: Text.ElideRight
    }
}
