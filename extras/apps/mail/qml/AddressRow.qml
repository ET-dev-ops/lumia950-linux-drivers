// A To:, Cc: or Bcc: line of the compose page (CompoundAddressing): the label, the addresses, a line under them.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15

Item {
    id: addressRow
    property alias label: rowLabel.text
    property alias text: rowField.text
    readonly property bool typing: rowField.activeFocus
    function focusField() { rowField.forceActiveFocus() }
    width: parent ? parent.width : 360
    height: 44
    Text {
        id: rowLabel
        x: 16
        anchors.verticalCenter: parent.verticalCenter
        color: Universal.baseMediumColor
        font.pixelSize: 14
    }
    TextField {
        id: rowField
        anchors.left: rowLabel.right
        anchors.leftMargin: 6
        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        inputMethodHints: Qt.ImhEmailCharactersOnly | Qt.ImhNoAutoUppercase
        background: Item {}
        font.pixelSize: 15
    }
    Rectangle {
        anchors.bottom: parent.bottom
        x: 12
        width: parent.width - 24
        height: 1
        color: Universal.baseLowColor
    }
}
