// A folder's tile (TileListItemControl, FolderItem and Collage states): up to four of its videos' pictures in a 2 x 2
// collage, the folder glyph, and under them a grey box (#626262, white text, padding 10,4,10,0, at least 79 px) with
// the folder's name and "N items".
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: tile
    property var folder: ({})
    signal open(string path)
    readonly property var pics: folder.thumbs || []

    Rectangle {
        id: collage
        x: 4
        y: 4
        width: tile.width - 8
        height: Math.round(width * 9 / 16)
        color: Universal.theme === Universal.Dark ? "#333333" : "#d9d9d9"
        clip: true
        Grid {
            anchors.fill: parent
            columns: tile.pics.length > 1 ? 2 : 1
            Repeater {
                model: tile.pics.length > 1 ? Math.min(4, tile.pics.length) : tile.pics.length
                delegate: Image {
                    width: tile.pics.length > 1 ? collage.width / 2 : collage.width
                    height: tile.pics.length > 2 ? collage.height / 2 : collage.height
                    source: library.thumbRevision >= 0 ? library.thumbFor(tile.pics[index]) : ""
                    sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    clip: true
                }
            }
        }
        Glyph {
            x: 8
            y: 8
            size: 20
            name: "folder-videos,folder"
            color: "#ffffff"
        }
    }
    Rectangle {
        anchors.top: collage.bottom
        x: 4
        width: collage.width
        height: Math.max(79, info.implicitHeight + 8)
        color: "#626262"
        Column {
            id: info
            x: 10
            y: 4
            width: parent.width - 20
            Text {
                width: parent.width
                text: tile.folder.name || ""
                color: "#ffffff"
                font.pixelSize: 15
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
            }
            Text {
                width: parent.width
                text: tile.folder.items || ""
                color: "#ffffff"
                font.pixelSize: 13
                elide: Text.ElideRight
            }
        }
    }
    TapArea {
        anchors.fill: parent
        onTapped: tile.open(tile.folder.path)
    }
}
