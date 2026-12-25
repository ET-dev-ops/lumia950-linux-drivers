// A file of the start page's lists (a heading row when ROW has head): a tile in the app's colour, the file's name,
// and where it is and when it was last opened. A long press: held(path) (Recent's "Remove from list").
import QtQuick 2.15
import Metro 1.0

Item {
    id: fr
    property var row: ({})
    property string icon
    signal held(string path)
    readonly property bool isHead: row.head !== undefined
    height: isHead ? 40 : 64

    Text {
        visible: fr.isHead
        x: 12
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 6
        text: fr.row.head || ""
        color: office.brand
        font.pixelSize: 15
    }
    Rectangle {
        visible: !fr.isHead
        x: 12
        anchors.verticalCenter: parent.verticalCenter
        width: 40
        height: 40
        color: office.brand
        Glyph {
            anchors.centerIn: parent
            size: 24
            name: fr.icon
            color: "#ffffff"
        }
    }
    Column {
        visible: !fr.isHead
        x: 64
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width - 76
        Text {
            width: parent.width
            text: fr.row.name || ""
            color: "#000000"
            font.pixelSize: 17
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            text: (fr.row.place || "") + (fr.row.when ? "  \u00b7  " + fr.row.when : "")
            color: "#767676"
            font.pixelSize: 13
            elide: Text.ElideRight
        }
    }
    TapArea {
        visible: !fr.isHead
        anchors.fill: parent
        onTapped: office.open(fr.row.path)
        onHeld: fr.held(fr.row.path)
    }
}
