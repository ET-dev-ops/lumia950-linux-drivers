// An artist (Groove's artist page): the name over a round picture, Play and Shuffle, then "Albums" (15 SemiBold) and
// the albums, then "Songs".
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property string name
    readonly property var artist: library.artist(name)
    readonly property string title: "Artist"
    function back() { return false }

    ListView {
        id: lv
        anchors.fill: parent
        clip: true
        bottomMargin: 12
        model: page.artist.songs || []
        header: Column {
            width: lv.width
            Item {
                width: parent.width
                height: 120
                Art {
                    id: pic
                    x: 12
                    y: 14
                    width: 92
                    height: 92
                    round: true
                    glyph: "view-media-artist,user-identity,im-user"
                }
                Text {
                    anchors.left: pic.right
                    anchors.leftMargin: 12
                    anchors.right: parent.right
                    anchors.rightMargin: 12
                    anchors.verticalCenter: pic.verticalCenter
                    text: page.name
                    color: Universal.foreground
                    font.pixelSize: 24
                    font.weight: Font.Light
                    wrapMode: Text.Wrap
                }
            }
            Row {
                x: 12
                spacing: 24
                Repeater {
                    model: [["media-playback-start", "Play"], ["media-playlist-shuffle", "Shuffle"]]
                    delegate: Row {
                        spacing: 8
                        height: 48
                        Glyph {
                            anchors.verticalCenter: parent.verticalCenter
                            size: 20
                            name: modelData[0]
                            color: Universal.foreground
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData[1]
                            color: Universal.foreground
                            font.pixelSize: 15
                            TapArea {
                                anchors.fill: parent
                                anchors.margins: -12
                                onTapped: {
                                    var paths = library.artistPaths(page.name)
                                    if (index === 0)
                                        player.playList(paths, 0)
                                    else
                                        player.shuffleAll(paths)
                                }
                            }
                        }
                    }
                }
            }
            Text {
                x: 12
                height: 40
                verticalAlignment: Text.AlignBottom
                text: "Albums"
                color: Universal.foreground
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }
            Repeater {
                model: page.artist.albums || []
                delegate: Item {
                    width: lv.width
                    height: 76
                    Art {
                        id: cover
                        x: 12
                        y: 6
                        width: 64
                        height: 64
                        source: modelData.art
                    }
                    Column {
                        anchors.left: cover.right
                        anchors.leftMargin: 12
                        anchors.right: parent.right
                        anchors.rightMargin: 12
                        anchors.verticalCenter: cover.verticalCenter
                        Text {
                            width: parent.width
                            text: modelData.title
                            color: Universal.foreground
                            font.pixelSize: 17
                            elide: Text.ElideRight
                        }
                        Text {
                            visible: modelData.year > 0
                            text: modelData.year
                            color: Universal.foreground
                            opacity: 0.6
                            font.pixelSize: 13
                        }
                    }
                    TapArea { anchors.fill: parent; onTapped: win.openAlbum(modelData.key) }
                }
            }
            Text {
                x: 12
                height: 40
                verticalAlignment: Text.AlignBottom
                text: "Songs"
                color: Universal.foreground
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }
        }
        delegate: SongRow {
            width: lv.width
            song: modelData
            onPlay: player.playList(library.artistPaths(page.name), index)
            onMenu: win.songMenu(modelData)
        }
    }
}
