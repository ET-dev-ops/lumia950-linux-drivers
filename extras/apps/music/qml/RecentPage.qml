// Recent plays (Groove 10.18): the albums, artists and playlists played lately, newest first: the picture (86 px;
// round for an artist; a Play mark on it), the name (20) and what it is ("Album · Artist", 15 at 0.6). A tap opens
// it; a long press: Play, Remove from Recent. None yet: "Things you listen to will show up here." and Show my music.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    readonly property string title: "Recent plays"
    function back() { return false }

    ListView {
        id: lv
        anchors.fill: parent
        clip: true
        topMargin: 4
        bottomMargin: 12
        model: recent.items
        delegate: Item {
            width: lv.width
            height: 102
            Art {
                id: pic
                x: 12
                y: 8
                width: 86
                height: 86
                round: modelData.kind === "artist"
                glyph: modelData.kind === "artist" ? "view-media-artist,user-identity,im-user"
                       : modelData.kind === "playlist" ? "view-media-playlist,media-playlist-append"
                       : "media-album-cover,folder-sound,audio-x-generic"
                source: modelData.art
                Glyph {
                    x: 6
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 6
                    visible: !pic.round
                    size: 20
                    name: "media-playback-start"
                    color: "#ffffff"
                    z: 2
                    TapArea { anchors.fill: parent; anchors.margins: -8; wash: false
                              onTapped: win.playRecent(modelData) }
                }
            }
            Column {
                anchors.left: pic.right
                anchors.leftMargin: 12
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: pic.verticalCenter
                Text {
                    width: parent.width
                    text: modelData.title
                    color: Universal.foreground
                    font.pixelSize: 20
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: modelData.type + (modelData.sub ? " \u00b7 " + modelData.sub : "")
                    color: Universal.foreground
                    opacity: 0.6
                    font.pixelSize: 15
                    elide: Text.ElideRight
                }
            }
            TapArea {
                anchors.fill: parent
                z: -1
                onTapped: win.openRecent(modelData)
                onHeld: win.recentMenu(modelData)
            }
        }
    }
    Column {                                            // nothing yet
        visible: lv.count === 0
        x: 12
        y: 12
        width: parent.width - 24
        spacing: 12
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Things you listen to will show up here."
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            text: "Show my music"
            color: Universal.accent
            font.pixelSize: 15
            TapArea { anchors.fill: parent; anchors.margins: -10; wash: false; onTapped: win.myMusic("albums") }
        }
    }
}
