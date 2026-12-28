// A settings row that opens another page: its name and a line under it.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: linkRow
    property string text
    property string detail
    signal tapped()
    width: parent ? parent.width : 300
    height: Math.max(48, lines.implicitHeight + 16)
    Column {
        id: lines
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        Text { text: linkRow.text; color: Universal.foreground; font.pixelSize: 17 }
        Text {
            visible: text !== ""
            width: parent.width
            text: linkRow.detail
            color: Universal.baseMediumColor
            font.pixelSize: 13
            wrapMode: Text.Wrap
        }
    }
    TapArea {
        anchors.fill: parent
        anchors.leftMargin: -12
        anchors.rightMargin: -12
        onTapped: linkRow.tapped()
    }
}
