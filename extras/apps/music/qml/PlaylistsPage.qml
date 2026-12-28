// Playlists (Groove 10.18): New playlist at the top, then the user's playlists A to Z: a picture (the art of a song
// in it, 86 px), the name (20) and "N songs" (15 at 0.6). A tap opens one; a long press: Play, Add to, Rename,
// Delete. None yet: "Add some playlists".
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    readonly property string title: "Playlists"
    function back() { return false }

    ListView {
        id: lv
        anchors.fill: parent
        clip: true
        bottomMargin: 12
        model: playlists.lists
        header: Item {
            width: lv.width
            height: 52
            Glyph {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                size: 20
                name: "list-add"
                color: Universal.foreground
            }
            Text {
                x: 46
                anchors.verticalCenter: parent.verticalCenter
                text: "New playlist"
                color: Universal.foreground
                font.pixelSize: 15
            }
            TapArea { anchors.fill: parent; onTapped: win.newPlaylist([]) }
        }
        delegate: Item {
            width: lv.width
            height: 102
            Art {
                id: pic
                x: 12
                y: 8
                width: 86
                height: 86
                glyph: "view-media-playlist,media-playlist-append"
                source: modelData.art
            }
            Column {
                anchors.left: pic.right
                anchors.leftMargin: 12
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: pic.verticalCenter
                Text {
                    width: parent.width
                    text: modelData.name
                    color: Universal.foreground
                    font.pixelSize: 20
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: modelData.count + (modelData.count === 1 ? " song" : " songs")
                    color: Universal.foreground
                    opacity: 0.6
                    font.pixelSize: 15
                }
            }
            TapArea {
                anchors.fill: parent
                onTapped: win.go("playlist:" + modelData.id)
                onHeld: win.playlistMenu(modelData)
            }
        }
    }
    EmptyText {
        visible: lv.count === 0
        y: 64
        text: "Add some playlists"
    }
}
