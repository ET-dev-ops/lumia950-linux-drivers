// Albums (AlbumsControl, AlbumStyles): each folder of pictures as an album, two to a row on the phone (below 660 px:
// padding 6,12,6,0, 12 px under each): a stack of three rectangles (#1F1F1F, #2B2B2B 4 px in, #333333 8 px in with
// the cover cropped to fill), the name (SemiBold, 2 lines at most) and the count in grey.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import Metro 1.0

GridView {
    id: g
    signal open(string path, string name)
    clip: true
    leftMargin: 6
    rightMargin: 6
    topMargin: 12
    bottomMargin: 24
    cellWidth: Math.floor((width - leftMargin - rightMargin) / 2)
    cellHeight: cellWidth + 64
    model: photos.albums
    boundsBehavior: Flickable.StopAtBounds

    delegate: Item {
        width: g.cellWidth
        height: g.cellHeight
        Item {
            id: stack
            x: 6
            width: parent.width - 12
            height: width
            Rectangle { width: parent.width - 8; height: parent.height - 8; color: "#1f1f1f" }
            Rectangle { x: 4; y: 4; width: parent.width - 8; height: parent.height - 8; color: "#2b2b2b" }
            Rectangle {
                x: 8
                y: 8
                width: parent.width - 8
                height: parent.height - 8
                color: "#333333"
                Image {
                    anchors.fill: parent
                    source: modelData.cover
                    sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
                    sourceSize.height: Math.ceil(height * Screen.devicePixelRatio)
                    fillMode: Image.PreserveAspectCrop
                    autoTransform: true
                    asynchronous: true
                    clip: true
                }
            }
        }
        Text {
            id: title
            anchors.top: stack.bottom
            anchors.topMargin: 6
            x: 6
            width: parent.width - 12
            text: modelData.name
            color: "#ffffff"
            font.pixelSize: 17
            font.weight: Font.DemiBold
            maximumLineCount: 2
            wrapMode: Text.Wrap
            elide: Text.ElideRight
        }
        Text {
            anchors.top: title.bottom
            x: 6
            width: parent.width - 12
            text: modelData.count
            color: "#99ffffff"
            font.pixelSize: 12
            elide: Text.ElideRight
        }
        TapArea {
            anchors.fill: parent
            onTapped: g.open(modelData.path, modelData.name)
        }
    }

    Column {
        visible: g.count === 0
        anchors.centerIn: parent
        width: parent.width - 24
        spacing: 12
        Glyph {
            anchors.horizontalCenter: parent.horizontalCenter
            size: 48
            name: "folder-pictures,folder-images,folder"
            color: "#ffffff"
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: "Enjoy your albums here"
            color: "#ffffff"
            font.pixelSize: 24
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: "Each folder of pictures in Pictures shows up here as an album."
            color: "#ffffff"
            font.pixelSize: 15
        }
    }
}
