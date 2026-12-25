// lumia-music: the window (see lumia-music for what was taken from Windows 10 Mobile's Groove Music). A 48 px top
// row: the menu button and the page's title (15, bold, in capitals). The menu opens the navigation pane (256 px):
// search, Albums, Artists, Songs, Now playing (the chosen one with a 4 px accent bar and its icon in the accent
// colour), a line, Settings. While a song plays, the bar at the bottom (the accent colour at 0.9): its art, title
// and artist (a tap: Now playing), Play/Pause and Next.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "Music"
    width: 360
    height: 640
    visible: true
    color: Universal.background
    font.family: "Noto Sans"
    Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    property string section: "albums"
    property var menuSong: ({})
    property var menuAlbum: ({})
    readonly property var page: stack.currentItem

    function back() {
        if (pane.opened) {
            pane.close()
            return
        }
        if (page && typeof page.back === "function" && page.back())
            return
        if (stack.depth > 1)
            stack.pop()
    }
    function go(which) {                                  // a page of the pane
        lumia.note("section " + which + (pane.opened ? " (from the pane)" : ""))
        pane.close()
        section = which
        stack.clear()
        if (which === "nowplaying")
            stack.push(nowPage)
        else if (which === "settings")
            stack.push(settingsPage)
        else
            stack.push(collectionPage, {"kind": which})
    }
    function openAlbum(key) { stack.push(albumPage, {"key": key}) }
    function openArtist(name) { stack.push(artistPage, {"name": name}) }
    function openNowPlaying() {
        if (section !== "nowplaying" && !(page && page.title === "Now playing"))
            stack.push(nowPage)
    }
    function search(text) {
        pane.close()
        if (text.trim() !== "")
            stack.push(searchPage, {"text": text.trim()})
    }
    function songMenu(song) {
        menuSong = song
        songMenuBox.popup()
    }
    function albumMenu(album) {
        menuAlbum = album
        albumMenuBox.popup()
    }

    Component { id: collectionPage; CollectionPage { } }
    Component { id: albumPage; AlbumPage { } }
    Component { id: artistPage; ArtistPage { } }
    Component { id: nowPage; NowPlaying { } }
    Component { id: searchPage; SearchPage { } }
    Component { id: settingsPage; SettingsPage { } }

    Item {
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()

        Item {                                          // the top row
            id: top
            width: parent.width
            height: 48
            Item {
                width: 48
                height: 48
                Glyph {
                    anchors.centerIn: parent
                    size: 20
                    name: "application-menu,open-menu,format-justify-fill"
                    color: Universal.foreground
                }
                TapArea { anchors.fill: parent; onTapped: pane.open() }
            }
            Text {
                x: 56
                width: parent.width - 68
                height: 48
                verticalAlignment: Text.AlignVCenter
                text: win.page ? win.page.title.toUpperCase() : ""
                color: Universal.foreground
                font.pixelSize: 15
                font.bold: true
                elide: Text.ElideRight
            }
        }
        StackView {
            id: stack
            anchors.top: top.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: mini.visible ? mini.top : parent.bottom
            Component.onCompleted: win.go("albums")
        }

        Rectangle {                                     // the mini player
            id: mini
            visible: player.hasSong && !(win.page && win.page.title === "Now playing")
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 64
            color: Qt.rgba(Universal.accent.r, Universal.accent.g, Universal.accent.b, 0.9)
            Rectangle {
                anchors.fill: parent
                color: "#000000"
                opacity: 0.25
                visible: Universal.theme === Universal.Dark
            }
            Art {
                id: miniArt
                x: 8
                y: 8
                width: 48
                height: 48
                source: player.song.art || ""
            }
            Column {
                anchors.left: miniArt.right
                anchors.leftMargin: 10
                anchors.right: buttons.left
                anchors.verticalCenter: parent.verticalCenter
                Text {
                    width: parent.width
                    text: player.song.title || ""
                    color: "#ffffff"
                    font.pixelSize: 15
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: player.song.artist || ""
                    color: "#ffffff"
                    opacity: 0.6
                    font.pixelSize: 15
                    elide: Text.ElideRight
                }
            }
            TapArea { anchors.fill: parent; onTapped: win.openNowPlaying() }
            Row {
                id: buttons
                anchors.right: parent.right
                height: parent.height
                Repeater {
                    model: 2
                    delegate: Item {
                        width: 48
                        height: 64
                        Glyph {
                            anchors.centerIn: parent
                            size: 20
                            color: "#ffffff"
                            name: index === 0 ? (player.playing ? "media-playback-pause" : "media-playback-start")
                                              : "media-skip-forward"
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: index === 0 ? player.playPause() : player.next()
                        }
                    }
                }
            }
        }
    }

    Drawer {                                            // the navigation pane
        id: pane
        width: 256
        height: win.height
        edge: Qt.LeftEdge
        background: Rectangle { color: Universal.chromeLowColor }
        Column {
            width: parent.width
            Item {
                width: parent.width
                height: 48
                Glyph {
                    x: 14
                    anchors.verticalCenter: parent.verticalCenter
                    size: 20
                    name: "application-menu,open-menu,format-justify-fill"
                    color: Universal.foreground
                }
                TapArea { width: 48; height: 48; onTapped: pane.close() }
            }
            TextField {
                id: searchBox
                x: 12
                width: parent.width - 24
                placeholderText: "Search"
                onAccepted: {
                    win.search(text)
                    text = ""
                }
            }
            Item { width: 1; height: 8 }
            Repeater {
                model: [["albums", "Albums", "media-album-cover,folder-sound"],
                        ["artists", "Artists", "view-media-artist,user-identity"],
                        ["songs", "Songs", "audio-x-generic,view-media-track"],
                        ["nowplaying", "Now playing", "media-playback-start,view-media-playlist"]]
                delegate: Item {
                    width: pane.width
                    height: 48
                    readonly property bool chosen: win.section === modelData[0]
                    Rectangle {
                        visible: parent.chosen
                        width: 4
                        height: parent.height
                        color: Universal.accent
                    }
                    Glyph {
                        x: 16
                        anchors.verticalCenter: parent.verticalCenter
                        size: 16
                        name: modelData[2]
                        color: parent.chosen ? Universal.accent : Universal.foreground
                    }
                    Text {
                        x: 48
                        anchors.verticalCenter: parent.verticalCenter
                        text: modelData[1]
                        color: Universal.foreground
                        font.pixelSize: 15
                    }
                    TapArea { anchors.fill: parent; onTapped: win.go(modelData[0]) }
                }
            }
            Rectangle {
                x: 12
                width: parent.width - 24
                height: 1
                color: Universal.theme === Universal.Dark ? "#404040" : "#d3d3d3"
            }
            Item { width: 1; height: 6 }
            Item {
                width: pane.width
                height: 48
                readonly property bool chosen: win.section === "settings"
                Rectangle {
                    visible: parent.chosen
                    width: 4
                    height: parent.height
                    color: Universal.accent
                }
                Glyph {
                    x: 16
                    anchors.verticalCenter: parent.verticalCenter
                    size: 16
                    name: "configure,settings-configure"
                    color: parent.chosen ? Universal.accent : Universal.foreground
                }
                Text {
                    x: 48
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Settings"
                    color: Universal.foreground
                    font.pixelSize: 15
                }
                TapArea { anchors.fill: parent; onTapped: win.go("settings") }
            }
        }
    }

    Menu {
        id: songMenuBox
        MenuItem { text: "Play"; onTriggered: player.playList([win.menuSong.path], 0) }
        MenuItem { text: "Add to Now playing"; onTriggered: player.playNext([win.menuSong.path]) }
        MenuItem {
            text: "See album"
            onTriggered: {
                var all = library.albumList
                for (var i = 0; i < all.length; i++)
                    if (all[i].title === win.menuSong.album) {
                        win.openAlbum(all[i].key)
                        return
                    }
            }
        }
        MenuItem { text: "See artist"; onTriggered: win.openArtist(win.menuSong.artist) }
    }
    Menu {
        id: albumMenuBox
        MenuItem { text: "Play"; onTriggered: player.playList(library.albumPaths(win.menuAlbum.key), 0) }
        MenuItem { text: "Add to Now playing"; onTriggered: player.playNext(library.albumPaths(win.menuAlbum.key)) }
        MenuItem { text: "See artist"; onTriggered: win.openArtist(win.menuAlbum.artist) }
    }

    // test run (lumia_apps.TestRun): one page per step, on made-up songs in a temporary folder (mpv plays them
    // silently: --ao=null)
    function testStep(step) {
        switch (step) {
        case "songs": go("songs"); break
        case "albums": go("albums"); break
        case "artists": go("artists"); break
        case "album": go("albums"); if (library.albumList.length) openAlbum(library.albumList[0].key); break
        case "playing":
            if (library.albumList.length)
                player.playList(library.albumPaths(library.albumList[0].key), 0)
            break
        case "nowplaying": openNowPlaying(); break
        case "queue": if (page && page.title === "Now playing") page.queueShown = true; break
        case "menu":
            back()
            go("songs")
            if (library.songList.length)
                songMenu(library.songList[0])
            break
        case "search": songMenuBox.close(); search("lake"); break
        case "pane": pane.open(); break
        case "settings": go("settings"); break
        case "back": go("albums"); break
        }
        return step
    }
}
