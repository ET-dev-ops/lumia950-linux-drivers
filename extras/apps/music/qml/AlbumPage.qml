// An album (Groove's album page): a header over the album art (darkened: our Qt has no blur here), the art (140 px),
// the title, "by Artist" (a tap opens the artist), the year, songs and length, a row of commands (Play, Shuffle,
// Add to Now playing); then its songs with their track numbers.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property string key
    readonly property var album: library.album(key)
    readonly property string title: "Album"
    function back() { return false }

    ListView {
        id: lv
        anchors.fill: parent
        clip: true
        bottomMargin: 12
        model: page.album.songs || []
        header: Item {
            width: lv.width
            height: 268
            Image {
                anchors.fill: parent
                source: page.album.art || ""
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
                source: page.album.art || ""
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
                    text: page.album.title || ""
                    color: Universal.foreground
                    font.pixelSize: 20
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: "by " + (page.album.artist || "")
                    color: Universal.accent
                    font.pixelSize: 13
                    elide: Text.ElideRight
                    TapArea { anchors.fill: parent; wash: false; onTapped: win.openArtist(page.album.artist) }
                }
                Text {
                    width: parent.width
                    text: (page.album.year ? page.album.year + " \u00b7 " : "") + (page.album.songs || []).length
                          + " songs \u00b7 " + (page.album.duration || "")
                    color: Universal.foreground
                    opacity: 0.6
                    font.pixelSize: 13
                    wrapMode: Text.Wrap
                }
            }
            Row {
                x: 4
                y: 172
                Repeater {
                    model: [["media-playback-start", "Play"], ["media-playlist-shuffle", "Shuffle"],
                            ["list-add", "Add to Now playing"]]
                    delegate: Item {
                        width: (lv.width - 8) / 3
                        height: 80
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
                                var paths = library.albumPaths(page.key)
                                if (index === 0)
                                    player.playList(paths, 0)
                                else if (index === 1)
                                    player.shuffleAll(paths)
                                else
                                    player.playNext(paths)
                            }
                        }
                    }
                }
            }
        }
        delegate: SongRow {
            width: lv.width
            song: modelData
            number: modelData.track || index + 1
            showAlbum: false
            onPlay: player.playList(library.albumPaths(page.key), index)
            onMenu: win.songMenu(modelData)
        }
    }
}
