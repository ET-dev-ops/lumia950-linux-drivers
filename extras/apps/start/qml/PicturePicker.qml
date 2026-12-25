// The photo picker of Start's settings ("Choose a photo to set as your background", ShellFrameRes.dll.mui): the
// settings' two sources, My pictures (~/Pictures, newest first) and Sample images (the desktop's wallpapers).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: pp
    objectName: "picturePicker"
    property alias pivot: pivot
    signal picked(string path)

    function open() {
        mine.model = shell.pictures("mine")
        samples.model = shell.pictures("samples")
        pivot.currentIndex = mine.model.length > 0 ? 0 : 1
        visible = true
    }

    Rectangle {
        anchors.fill: parent
        color: Universal.background
    }
    MouseArea {
        anchors.fill: parent
    }
    PageHeader {
        id: head
        width: parent.width
        text: "Choose a photo"
        subtitle: "to set as your background"
        large: true
        back: true
        onBackClicked: pp.visible = false
    }
    Pivot {
        id: pivot
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        titles: ["My pictures", "Sample images"]

        Item {
            PictureGrid {
                id: mine
                anchors.fill: parent
                empty: "There are no pictures in Pictures yet."
                onPicked: function (path) { pp.picked(path) }
            }
        }
        Item {
            PictureGrid {
                id: samples
                anchors.fill: parent
                empty: "The desktop has no wallpapers."
                onPicked: function (path) { pp.picked(path) }
            }
        }
    }
}
