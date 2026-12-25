// A field's label with a down arrow ("Mobile phone v"); a tap asks for another label (Change label).
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: lp
    property string text
    signal pick()
    width: parent ? parent.width : 300
    height: 24
    Row {
        spacing: 4
        anchors.verticalCenter: parent.verticalCenter
        Text {
            text: lp.text
            color: Universal.baseMediumColor
            font.pixelSize: 13
        }
        Glyph {
            anchors.verticalCenter: parent.verticalCenter
            size: 10
            name: "go-down"
            color: Universal.baseMediumColor
        }
    }
    TapArea {
        anchors.fill: parent
        wash: false
        onTapped: lp.pick()
    }
}
