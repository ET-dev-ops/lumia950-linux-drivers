// A playlist (Groove 10.18's playlist page): a header over the art of its songs (darkened), the picture (140 px),
// the name (20), "Created by you", "N songs · length", and the commands Play, Shuffle, Rename, Delete; then its
// songs (a long press: Play, Play next, Add to, Show album, Show artist, Delete from playlist). Empty: "What's a
// playlist without music?" and "Add songs from my collection" (Go to Albums).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property string pid
    readonly property var info: { playlists.lists; return playlists.playlist(pid) }    // again when they change
    readonly property string title: "Playlist"
    function back() { return false }

    ListView {
        id: lv
        anchors.fill: parent
        clip: true
        bottomMargin: 12
        model: page.info.songs || []
        header: Item {
            width: lv.width
            height: 268
            Image {
                anchors.fill: parent
                source: page.info.art || ""
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                sourceSize.width: 120
                opacity: 0.5
                clip: true
            }
            Rectangle { anchors.fill: parent; color: Universal.background; opacity: 0.55 }
            Art {
                id: cover
                x: 12
                y: 16
                width: 140
                height: 140
                glyph: "view-media-playlist,media-playlist-append"
                source: page.info.art || ""
            }
            Column {
                anchors.left: cover.right
                anchors.leftMargin: 12
                anchors.right: parent.right
                anchors.rightMargin: 12
                y: 16
                spacing: 4
                Text {
                    width: parent.width
                    text: page.info.name || ""
                    color: Universal.foreground
                    font.pixelSize: 20
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: "Created by you"
                    color: Universal.foreground
                    font.pixelSize: 13
                }
                Text {
                    width: parent.width
                    text: (page.info.count || 0) + ((page.info.count || 0) === 1 ? " song" : " songs")
                          + ((page.info.count || 0) > 0 ? " \u00b7 " + page.info.duration : "")
                    color: Universal.foreground
                    opacity: 0.6
                    font.pixelSize: 13
                }
            }
            Row {
                x: 4
                y: 172
                Repeater {
                    model: [["media-playback-start", "Play"], ["media-playlist-shuffle", "Shuffle"],
                            ["edit-rename,document-edit", "Rename"], ["edit-delete,user-trash", "Delete"]]
                    delegate: Item {
                        width: (lv.width - 8) / 4
                        height: 80
                        opacity: index < 2 && !(page.info.count > 0) ? 0.4 : 1
                        Glyph {
                            anchors.horizontalCenter: parent.horizontalCenter
                            y: 8
                            size: 24
                            name: modelData[0]
                            color: Universal.foreground
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            y: 40
                            width: parent.width - 8
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            text: modelData[1]
                            color: Universal.foreground
                            font.pixelSize: 12
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: {
                                if (index < 2)
                                    win.playPlaylist(page.pid, index === 1, 0)
                                else if (index === 2)
                                    win.renamePlaylist(page.pid, page.info.name)
                                else
                                    win.deletePlaylist(page.pid)
                            }
                        }
                    }
                }
            }
        }
        delegate: SongRow {
            width: lv.width
            song: modelData
            onPlay: win.playPlaylist(page.pid, false, index)
            onMenu: win.songMenu(modelData, "playlist:" + page.pid, index)
        }
        footer: Item {                                  // empty
            visible: lv.count === 0
            width: lv.width
            height: visible ? emptyText.height + 8 : 0
            Column {
                id: emptyText
                x: 12
                width: parent.width - 24
                spacing: 8
                Text {
                    width: parent.width
                    topPadding: 8
                    wrapMode: Text.Wrap
                    text: "What's a playlist without music?"
                    color: Universal.foreground
                    font.pixelSize: 20
                }
                Text {
                    width: parent.width
                    wrapMode: Text.Wrap
                    text: "Add songs from my collection"
                    color: Universal.foreground
                    opacity: 0.6
                    font.pixelSize: 15
                }
                Text {
                    text: "Go to Albums"
                    color: Universal.accent
                    font.pixelSize: 15
                    TapArea { anchors.fill: parent; anchors.margins: -10; wash: false; onTapped: win.myMusic("albums") }
                }
            }
        }
    }
}
