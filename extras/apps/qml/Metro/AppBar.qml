// The bottom command bar of a Windows 10 Mobile page: icon buttons at the right, then "...", which opens the bar
// upwards: labels under the icons and the secondary commands as a list (CommandBar, as Phone and Messaging use it).
// menu: [{text: "Settings", act: function () {...}, enabled: true}]
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15

Item {
    id: bar
    property bool open: false
    property var menu: []
    property bool more: true
    property color background: Universal.chromeMediumColor
    default property alias buttons: row.data
    property alias leftContent: left.data
    height: 48
    z: 50

    MouseArea {                      // a tap outside closes it
        parent: bar.parent
        anchors.fill: parent
        visible: bar.open
        z: bar.z - 1
        onClicked: bar.open = false
    }
    Rectangle {
        id: panel
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: bar.open ? 72 + list.height : 48
        color: bar.background
        Behavior on height { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
        clip: true

        Item {
            id: left
            anchors.left: parent.left
            anchors.right: row.left
            height: 48
        }
        Row {
            id: row
            property bool open: bar.open
            anchors.right: moreButton.left
            height: 48
        }
        Item {
            id: moreButton
            anchors.right: parent.right
            width: bar.more ? 48 : 0
            height: 48
            visible: bar.more
            Row {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: bar.open ? -8 : 0
                spacing: 4
                Repeater {
                    model: 3
                    Rectangle { width: 3.5; height: 3.5; radius: 1.75; color: Universal.foreground }
                }
            }
            TapArea { anchors.fill: parent; onTapped: bar.open = !bar.open }
        }
        Column {
            id: list
            anchors.left: parent.left
            anchors.right: parent.right
            y: 72
            Repeater {
                model: bar.menu
                delegate: Item {
                    width: list.width
                    height: 44
                    opacity: modelData.enabled === false ? 0.4 : 1
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        x: 12
                        width: parent.width - 24
                        text: modelData.text
                        color: Universal.foreground
                        font.pixelSize: 15
                        elide: Text.ElideRight
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            var item = bar.menu[index]      // the JS object itself, with its function
                            if (item.enabled === false)
                                return
                            bar.open = false
                            item.act()
                        }
                    }
                }
            }
            Item { width: 1; height: 8 }
        }
    }
}
