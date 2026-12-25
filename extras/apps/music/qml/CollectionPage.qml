// Albums, Artists and Songs (Groove's collection pages): the sort in the accent colour under the title (a tap lists
// the choices), Shuffle all, then the list. A to Z lists have letter headings (15 SemiBold, accent); a tap on one
// shows the letters to jump to (64 px tiles, the letter at 34). Albums: 92 px art, the title (20, two lines at
// most), the artist (15), and a Play mark on the art; Artists: a round picture and the name (20).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property string kind: "songs"
    readonly property string title: kind === "albums" ? "Albums" : kind === "artists" ? "Artists" : "Songs"
    readonly property var sorts: kind === "songs" ? [["az", "A to Z"], ["added", "Date added"], ["artist", "Artist"],
                                                     ["album", "Album"]]
                                 : kind === "albums" ? [["az", "A to Z"], ["added", "Date added"], ["artist", "Artist"]]
                                 : [["az", "A to Z"]]
    readonly property string sortName: {
        for (var i = 0; i < sorts.length; i++)
            if (sorts[i][0] === library.sort)
                return sorts[i][1]
        return "A to Z"
    }
    readonly property bool lettered: kind === "artists" || library.sort === "az" || sorts.length === 1
    readonly property var rows: build()
    property alias list: lv

    function build() {
        var src = kind === "albums" ? library.albumList : kind === "artists" ? library.artistList : library.songList
        var out = [], last = null
        for (var i = 0; i < src.length; i++) {
            if (lettered && src[i].letter !== last) {
                out.push({"head": src[i].letter})
                last = src[i].letter
            }
            out.push(src[i])
        }
        return out
    }
    function jumpTo(letter) {
        jump.visible = false
        for (var i = 0; i < rows.length; i++)
            if (rows[i].head === letter) {
                lv.positionViewAtIndex(i, ListView.Beginning)
                return
            }
    }
    function back() {
        if (jump.visible) {
            jump.visible = false
            return true
        }
        return false
    }

    ListView {
        id: lv
        anchors.fill: parent
        clip: true
        bottomMargin: 12
        model: page.rows
        header: Column {
            width: lv.width
            Text {
                x: 12
                height: 36
                verticalAlignment: Text.AlignVCenter
                text: page.sortName + (page.sorts.length > 1 ? "  \u25be" : "")
                color: Universal.accent
                font.pixelSize: 15
                TapArea {
                    anchors.fill: parent
                    anchors.margins: -6
                    wash: false
                    enabled: page.sorts.length > 1
                    onTapped: sortMenu.popup()
                }
            }
            Item {                                      // Shuffle all
                visible: library.count > 0
                width: parent.width
                height: 48
                Glyph {
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    size: 20
                    name: "media-playlist-shuffle,media-random-tracks-amarok"
                    color: Universal.foreground
                }
                Text {
                    x: 46
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Shuffle all (" + library.count + ")"
                    color: Universal.foreground
                    font.pixelSize: 15
                }
                TapArea { anchors.fill: parent; onTapped: player.shuffleAll(library.allPaths()) }
            }
        }
        delegate: Loader {
            width: lv.width
            property var row: modelData
            sourceComponent: row.head !== undefined ? headRow : page.kind === "albums" ? albumRow
                             : page.kind === "artists" ? artistRow : songRow
        }
    }
    Component {
        id: headRow
        Item {
            height: 44
            Text {
                x: 12
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 6
                text: row.head
                color: Universal.accent
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }
            TapArea { anchors.fill: parent; wash: false; onTapped: jump.visible = true }
        }
    }
    Component {
        id: songRow
        SongRow {
            song: row
            onPlay: {
                var paths = library.allPaths()
                player.playList(paths, paths.indexOf(row.path))
            }
            onMenu: win.songMenu(row)
        }
    }
    Component {
        id: albumRow
        Item {
            height: 108
            Art {
                id: cover
                x: 12
                y: 8
                width: 92
                height: 92
                source: row.art
                Glyph {
                    x: 6
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 6
                    size: 20
                    name: "media-playback-start"
                    color: "#ffffff"
                    z: 2
                    TapArea { anchors.fill: parent; anchors.margins: -8; wash: false
                              onTapped: player.playList(library.albumPaths(row.key), 0) }
                }
            }
            Column {
                anchors.left: cover.right
                anchors.leftMargin: 12
                anchors.right: parent.right
                anchors.rightMargin: 12
                y: 8
                Text {
                    width: parent.width
                    text: row.title
                    color: Universal.foreground
                    font.pixelSize: 20
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: row.artist
                    color: Universal.foreground
                    opacity: 0.6
                    font.pixelSize: 15
                    elide: Text.ElideRight
                }
            }
            TapArea {
                anchors.fill: parent
                z: -1
                onTapped: win.openAlbum(row.key)
                onHeld: win.albumMenu(row)
            }
        }
    }
    Component {
        id: artistRow
        Item {
            height: 108
            Art {
                id: pic
                x: 12
                y: 8
                width: 92
                height: 92
                round: true
                glyph: "view-media-artist,user-identity,im-user"
            }
            Column {
                anchors.left: pic.right
                anchors.leftMargin: 12
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: pic.verticalCenter
                Text {
                    width: parent.width
                    text: row.name
                    color: Universal.foreground
                    font.pixelSize: 20
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: row.albums + (row.albums === 1 ? " album" : " albums") + " \u00b7 " + row.songs
                          + (row.songs === 1 ? " song" : " songs")
                    color: Universal.foreground
                    opacity: 0.6
                    font.pixelSize: 13
                }
            }
            TapArea { anchors.fill: parent; onTapped: win.openArtist(row.name) }
        }
    }

    Column {                                            // nothing yet
        visible: library.count === 0 && !library.busy
        y: 100
        width: parent.width
        Text {
            x: 12
            width: parent.width - 24
            topPadding: 12
            bottomPadding: 8
            wrapMode: Text.Wrap
            text: "Get some music"
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            x: 12
            width: parent.width - 24
            wrapMode: Text.Wrap
            text: "Put songs in your Music folder (~/Music), from a computer over USB or from Dolphin, and they show up here."
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 15
        }
    }
    BusyIndicator {
        visible: library.busy && library.count === 0
        running: visible
        anchors.centerIn: parent
    }

    Rectangle {                                         // the letters to jump to
        id: jump
        visible: false
        anchors.fill: parent
        color: Universal.theme === Universal.Dark ? "#e6000000" : "#e6ffffff"
        z: 10
        GridView {
            anchors.fill: parent
            anchors.margins: 12
            cellWidth: 72
            cellHeight: 72
            model: ["#", "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S",
                    "T", "U", "V", "W", "X", "Y", "Z"]
            delegate: Item {
                width: 72
                height: 72
                readonly property bool has: {
                    for (var i = 0; i < page.rows.length; i++)
                        if (page.rows[i].head === modelData)
                            return true
                    return false
                }
                Rectangle {
                    width: 64
                    height: 64
                    color: parent.has ? Universal.accent : "transparent"
                    border.color: Universal.foreground
                    border.width: parent.has ? 0 : 1
                    opacity: parent.has ? 1 : 0.3
                    Text {
                        x: 6
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 2
                        text: modelData
                        color: "#ffffff"
                        font.pixelSize: 34
                    }
                }
                TapArea { anchors.fill: parent; enabled: parent.has; onTapped: page.jumpTo(modelData) }
            }
        }
    }

    Menu {
        id: sortMenu
        Repeater {
            model: page.sorts
            delegate: MenuItem {
                text: modelData[1]
                onTriggered: library.setSort(modelData[0])
            }
        }
    }
}
