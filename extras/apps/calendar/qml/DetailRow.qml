// One row of the event page: an icon, the text (15 px), an optional second line with its own icon, an optional
// colour square (the calendar), and a tap when `link`.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: row
    property string icon
    property string text
    property string sub: ""
    property string subIcon: ""
    property string swatch: ""
    property bool link: false
    signal clicked()
    width: parent ? parent.width : 300
    height: visible ? Math.max(24, col.height) : 0

    Glyph { y: 2; size: 18; name: row.icon }
    Rectangle {
        visible: row.swatch !== ""
        x: 30
        y: 4
        width: 14
        height: 14
        color: row.swatch || "transparent"
    }
    Column {
        id: col
        x: row.swatch !== "" ? 52 : 30
        width: row.width - x
        spacing: 4
        Text {
            width: parent.width
            text: row.text
            color: row.link ? Universal.accent : Universal.foreground
            font.pixelSize: 15
            wrapMode: Text.Wrap
        }
        Row {
            visible: row.sub !== ""
            spacing: 6
            Glyph { visible: row.subIcon !== ""; size: 13; name: row.subIcon; color: Universal.baseMediumColor; y: 1 }
            Text {
                width: col.width - 20
                text: row.sub
                color: Universal.baseMediumColor
                font.pixelSize: 13
                wrapMode: Text.Wrap
            }
        }
    }
    TapArea {
        anchors.fill: parent
        enabled: row.link
        wash: row.link
        onTapped: row.clicked()
    }
}
