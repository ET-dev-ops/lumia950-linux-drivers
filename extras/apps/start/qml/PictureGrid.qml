// Pictures three to a row, cropped square; a tap picks one (PicturePicker). A cell shows the picture's thumbnail,
// which a worker of lumia-start makes the first time (shell.wantThumb, shell.thumbReady): a 5120x2880 PNG
// wallpaper took Qt seconds to read on the phone.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

GridView {
    id: g
    property string empty: ""
    signal picked(string path)
    clip: true
    leftMargin: 10
    rightMargin: 10
    topMargin: 6
    cellWidth: Math.floor((width - leftMargin - rightMargin) / 3)
    cellHeight: cellWidth
    delegate: Item {
        id: cell
        width: g.cellWidth
        height: g.cellHeight
        property string thumb: modelData.url
        Component.onCompleted: if (thumb === "") shell.wantThumb(modelData.path)
        Connections {
            target: shell
            function onThumbReady(path, url) {
                if (path === modelData.path)
                    cell.thumb = url
            }
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: 2
            color: Universal.baseLowColor
            Image {
                anchors.fill: parent
                source: cell.thumb
                sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
                sourceSize.height: Math.ceil(height * Screen.devicePixelRatio)
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
            }
        }
        TapArea {
            anchors.fill: parent
            onTapped: g.picked(modelData.path)
        }
    }

    EmptyText {
        y: 12
        visible: g.count === 0
        text: g.empty
    }
}
