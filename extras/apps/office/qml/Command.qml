// One command of the ribbon: a full-width row (an icon and its label) or, with square, a 44 px button of a row
// (Bold, Italic, the alignments). Chosen: the app's colour behind it, as the ribbon shows a format that is on.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: cmd
    property string icon
    property string text
    property string letter: ""             // a letter in place of the icon ("B", "I", "U")
    property bool square: false
    property bool checked: false
    property real textSize: 15
    property bool textBold: false
    signal clicked()
    width: square ? 44 : (parent ? parent.width : 300)
    height: 44
    opacity: enabled ? 1 : 0.4

    Rectangle {
        anchors.fill: parent
        anchors.margins: cmd.square ? 2 : 0
        color: cmd.checked ? Universal.accent : "transparent"
    }
    Glyph {
        visible: cmd.letter === "" && cmd.icon !== ""
        x: cmd.square ? (parent.width - width) / 2 : 12
        anchors.verticalCenter: parent.verticalCenter
        size: 20
        name: cmd.icon
        color: cmd.checked ? "#ffffff" : "#333333"
    }
    Text {
        visible: cmd.letter !== ""
        x: cmd.square ? (parent.width - width) / 2 : 12
        anchors.verticalCenter: parent.verticalCenter
        text: cmd.letter
        color: cmd.checked ? "#ffffff" : "#000000"
        font.pixelSize: 18
        font.bold: cmd.letter === "B"
        font.italic: cmd.letter === "I"
        font.underline: cmd.letter === "U"
        font.family: "Noto Serif"
    }
    Text {
        visible: !cmd.square
        x: 46
        width: parent.width - 58
        anchors.verticalCenter: parent.verticalCenter
        text: cmd.text
        color: cmd.checked ? "#ffffff" : "#000000"
        font.pixelSize: cmd.textSize
        font.bold: cmd.textBold
        elide: Text.ElideRight
    }
    TapArea {
        anchors.fill: parent
        enabled: cmd.enabled
        onTapped: cmd.clicked()
    }
}
