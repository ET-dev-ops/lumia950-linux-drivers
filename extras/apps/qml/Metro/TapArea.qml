// A press area with the Windows 10 Mobile pressed look (a light wash over the item), a tap and, from
// lumia-touch's long-press right-click or a mouse's right button, a hold.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15

MouseArea {
    id: area
    signal tapped()
    signal held(real x, real y)
    property bool wash: true
    acceptedButtons: Qt.LeftButton | Qt.RightButton
    onClicked: function (mouse) {
        if (mouse.button === Qt.RightButton)
            area.held(mouse.x, mouse.y)
        else
            area.tapped()
    }
    onPressAndHold: function (mouse) { area.held(mouse.x, mouse.y) }
    Rectangle {
        anchors.fill: parent
        visible: area.wash && area.pressed
        color: Universal.listMediumColor
    }
}
