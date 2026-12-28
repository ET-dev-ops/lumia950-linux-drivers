// A button of the player's control panel: a white glyph (48 x 52), with the seconds under it for the skip buttons,
// and the accent's lighter shade while its flyout is open.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: button
    property string glyph: ""
    property string number: ""
    property bool chosen: false
    signal tapped()
    width: 48
    height: 52

    Glyph {
        anchors.horizontalCenter: parent.horizontalCenter
        y: button.number !== "" ? 10 : 16
        size: 20
        name: button.glyph
        color: button.chosen ? Qt.lighter(Universal.accent, 1.3) : "#ffffff"
    }
    Text {
        visible: button.number !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        y: 32
        text: button.number
        color: "#ffffff"
        font.pixelSize: 10
    }
    TapArea { anchors.fill: parent; onTapped: button.tapped() }
}
