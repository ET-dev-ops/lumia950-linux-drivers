// A video's tile (Movies & TV's TileListItemControl, MediaItem state): the picture (16:9, cropped), the watched part
// along its bottom (WatchProgressControl, 6 px, the accent), then the title (2 lines at most) and the length in grey
// (its text block at least 66 px). A tap plays it; a hold opens its menu.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: tile
    property var video: ({})
    property var list: []
    readonly property string thumb: library.thumbRevision >= 0 && video.path ? library.thumbFor(video.path) : ""
    readonly property real watched: library.placeRevision >= 0 && video.path ? library.progressFor(video.path) : 0

    Rectangle {
        id: art
        x: 4
        y: 4
        width: tile.width - 8
        height: Math.round(width * 9 / 16)
        color: Universal.theme === Universal.Dark ? "#333333" : "#d9d9d9"
        clip: true
        Glyph {
            visible: pic.status !== Image.Ready
            anchors.centerIn: parent
            size: Math.max(16, art.height * 0.35)
            name: "video-x-generic,videoclip-amarok"
            color: Universal.foreground
            opacity: 0.5
        }
        Image {
            id: pic
            anchors.fill: parent
            source: tile.thumb
            sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
        }
        Rectangle {
            visible: tile.watched > 0
            anchors.bottom: parent.bottom
            width: parent.width
            height: 6
            color: "#80000000"
            Rectangle {
                width: parent.width * tile.watched
                height: parent.height
                color: Universal.accent
            }
        }
    }
    Column {
        anchors.top: art.bottom
        anchors.topMargin: 6
        x: 4
        width: art.width
        Text {
            width: parent.width
            text: tile.video.title || ""
            color: Universal.foreground
            font.pixelSize: 15
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            text: tile.video.length || ""
            color: Universal.baseMediumColor
            font.pixelSize: 13
            elide: Text.ElideRight
        }
    }
    TapArea {
        anchors.fill: parent
        onTapped: win.play(tile.video.path, tile.list)
        onHeld: win.videoMenu(tile.video, tile.list)
    }
}
