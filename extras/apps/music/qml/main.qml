// lumia-music: the window, laid out like Groove Music 10.18 for Windows 10 Mobile (see lumia-music). A 48 px top
// row: the menu button, the page's title (15, bold, in capitals) and Search at the right. The navigation pane (256
// px, #2B2B2B dark / #F2F2F2 light; the menu button or a swipe in from the left edge): My music, Recent plays, Now
// playing (the chosen item with a 4 px accent bar and its 16 px icon in the accent colour), a line, Playlists with
// a "+" (New playlist) and the playlists under it, and at the bottom a line and Settings. While a song plays, the
// bar at the bottom (the accent colour): the song (18) and the artist (15, bold), Previous, Play/Pause, Next and
// "...", and the song's progress under them.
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
    readonly property bool darkMode: library.mode === "dark" || (library.mode !== "light" && lumia.dark)
    Universal.theme: darkMode ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    property string section: "mymusic"      // the pane's item: mymusic, recent, nowplaying, playlists, playlist:ID, settings
    property string collection: "songs"     // My music's pivot: songs, artists, albums
    property var menuSong: ({})
    property string menuFrom: ""            // the song menu's list: "", "queue" or "playlist:ID" (menuIndex: its place)
    property int menuIndex: -1
    property var menuAlbum: ({})
    property var menuArtist: ({})
    property var menuItem: ({})             // a Recent plays item, or a playlist
    property var addPaths: []
    property string addTarget: ""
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
    function go(which) {                                  // an item of the pane
        lumia.note("section " + which + (pane.opened ? " (from the pane)" : ""))
        pane.close()
        section = which
        stack.clear()
        if (which === "nowplaying")
            stack.push(nowPage)
        else if (which === "settings")
            stack.push(settingsPage)
        else if (which === "recent")
            stack.push(recentPage)
        else if (which === "playlists")
            stack.push(playlistsPage)
        else if (which.indexOf("playlist:") === 0)
            stack.push(playlistPage, {"pid": which.slice(9)})
        else
            stack.push(collectionPage)
    }
    function myMusic(kind) {
        collection = kind
        if (section !== "mymusic" || stack.depth > 1)
            go("mymusic")
    }
    function openAlbum(key) { stack.push(albumPage, {"key": key}) }
    function openArtist(name) { stack.push(artistPage, {"name": name}) }
    function openPlaylist(pid) { stack.push(playlistPage, {"pid": pid}) }
    function openEqualizer() { stack.push(eqPage) }
    function openNowPlaying() {
        if (!(page && page.title === "Now playing"))
            stack.push(nowPage)
    }
    function openSearch(text) {
        pane.close()
        if (page && page.title === "Search")
            page.text = text || ""
        else
            stack.push(searchPage, {"text": text || ""})
    }
    function showAlbumOf(path) {
        var key = library.albumKeyOf(path)
        if (key)
            openAlbum(key)
    }

    // play, and remember it in Recent plays
    function playSongs(paths, start) {
        if (!paths.length)
            return
        player.playList(paths, Math.max(0, start))
        recent.noteSong(paths[Math.max(0, start)])
    }
    function playAlbum(key, shuffle) {
        var paths = library.albumPaths(key)
        if (shuffle)
            player.shuffleAll(paths)
        else
            player.playList(paths, 0)
        recent.note("album", key)
    }
    function playArtist(name, shuffle) {
        var paths = library.artistPaths(name)
        if (shuffle)
            player.shuffleAll(paths)
        else
            player.playList(paths, 0)
        recent.note("artist", name)
    }
    function playPlaylist(pid, shuffle, start) {
        var paths = playlists.paths(pid)
        if (!paths.length)
            return
        if (shuffle)
            player.shuffleAll(paths)
        else
            player.playList(paths, start || 0)
        recent.note("playlist", pid)
    }
    function playRecent(item) {
        if (item.kind === "album")
            playAlbum(item.key, false)
        else if (item.kind === "artist")
            playArtist(item.key, false)
        else
            playPlaylist(item.key, false, 0)
    }
    function openRecent(item) {
        if (item.kind === "album")
            openAlbum(item.key)
        else if (item.kind === "artist")
            openArtist(item.key)
        else
            openPlaylist(item.key)
    }

    // the menus (a long press or the right button)
    function closePopups() {
        var all = [songMenuBox, albumMenuBox, artistMenuBox, recentMenuBox, playlistMenuBox, addToBox, barMenu,
                   nameDialog, deleteDialog]
        for (var i = 0; i < all.length; i++)
            all[i].close()
        if (page && typeof page.closePopups === "function")
            page.closePopups()
    }
    function songMenu(song, from, index) {
        menuSong = song
        menuFrom = from || ""
        menuIndex = index === undefined ? -1 : index
        songMenuBox.popup()
    }
    function albumMenu(album) {
        menuAlbum = album
        albumMenuBox.popup()
    }
    function artistMenu(artist) {
        menuArtist = artist
        artistMenuBox.popup()
    }
    function recentMenu(item) {
        menuItem = item
        recentMenuBox.popup()
    }
    function playlistMenu(pl) {
        menuItem = pl
        playlistMenuBox.popup()
    }
    function addTo(paths) {                               // "Add to": Now playing, New playlist, a playlist
        addPaths = paths
        addToBox.popup()
    }
    function addToPlaylist(pid, paths) {
        var n = playlists.dupes(pid, paths)
        if (n > 0) {
            addTarget = pid
            addPaths = paths
            dupDialog.count = n
            dupDialog.all = n === paths.length
            dupDialog.open()
            return
        }
        playlists.add(pid, paths, true)
    }
    function newPlaylist(paths) {
        nameDialog.pid = ""
        nameDialog.paths = paths || []
        nameDialog.open()
    }
    function renamePlaylist(pid, name) {
        nameDialog.pid = pid
        nameDialog.paths = []
        nameDialog.name = name
        nameDialog.open()
    }
    function deletePlaylist(pid) {
        deleteDialog.pid = pid
        deleteDialog.open()
    }

    Component { id: collectionPage; CollectionPage { } }
    Component { id: albumPage; AlbumPage { } }
    Component { id: artistPage; ArtistPage { } }
    Component { id: nowPage; NowPlaying { } }
    Component { id: searchPage; SearchPage { } }
    Component { id: settingsPage; SettingsPage { } }
    Component { id: recentPage; RecentPage { } }
    Component { id: playlistsPage; PlaylistsPage { } }
    Component { id: playlistPage; PlaylistPage { } }
    Component { id: eqPage; EqualizerPage { } }

    Item {
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()

        Item {                                          // the top row
            id: topRow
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
                width: parent.width - 104
                height: 48
                verticalAlignment: Text.AlignVCenter
                text: win.page ? win.page.title.toUpperCase() : ""
                color: Universal.foreground
                font.pixelSize: 15
                font.bold: true
                elide: Text.ElideRight
            }
            Item {
                anchors.right: parent.right
                width: 48
                height: 48
                visible: !(win.page && win.page.title === "Search")
                Glyph {
                    anchors.centerIn: parent
                    size: 20
                    name: "edit-find,search"
                    color: Universal.foreground
                }
                TapArea { anchors.fill: parent; onTapped: win.openSearch("") }
            }
        }
        StackView {
            id: stack
            anchors.top: topRow.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: bar.visible ? bar.top : parent.bottom
            Component.onCompleted: win.go("mymusic")
        }

        Rectangle {                                     // the Now playing bar
            id: bar
            visible: player.hasSong && !(win.page && win.page.title === "Now playing")
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 70
            color: Qt.rgba(Universal.accent.r, Universal.accent.g, Universal.accent.b, 0.9)
            Rectangle {
                anchors.fill: parent
                color: "#000000"
                opacity: 0.25
                visible: win.darkMode
            }
            TapArea { anchors.fill: parent; onTapped: win.openNowPlaying() }
            Column {
                x: 16
                y: 8
                width: parent.width - x - 12 - commands.width
                Text {
                    width: parent.width
                    text: player.song.title || ""
                    color: "#ffffff"
                    font.pixelSize: 18
                    font.weight: Font.Light
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: player.song.artist || ""
                    color: "#ffffff"
                    font.pixelSize: 15
                    font.bold: true
                    elide: Text.ElideRight
                }
            }
            Row {
                id: commands
                anchors.right: parent.right
                height: 60
                Repeater {
                    model: 4
                    delegate: Item {
                        width: index === 3 ? 50 : index === 1 ? 54 : 46
                        height: 60
                        Glyph {
                            anchors.centerIn: parent
                            size: index === 1 ? 26 : index === 3 ? 16 : 22
                            color: "#ffffff"
                            name: index === 0 ? "media-skip-backward"
                                  : index === 1 ? (player.playing ? "media-playback-pause" : "media-playback-start")
                                  : index === 2 ? "media-skip-forward"
                                  : "overflow-menu,view-more-horizontal-symbolic,view-more-symbolic,application-menu"
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: {
                                if (index === 0) player.previous()
                                else if (index === 1) player.playPause()
                                else if (index === 2) player.next()
                                else barMenu.popup()
                            }
                        }
                    }
                }
            }
            Rectangle {                                 // the song's progress
                x: 16
                y: 62
                width: parent.width - 32
                height: 2
                color: "#4dffffff"
                Rectangle {
                    width: player.duration > 0 ? parent.width * Math.min(1, player.time / player.duration) : 0
                    height: parent.height
                    color: "#ffffff"
                }
            }
        }
    }

    Drawer {                                            // the navigation pane
        id: pane
        width: 256
        height: win.height
        edge: Qt.LeftEdge
        dragMargin: 16
        background: Rectangle { color: win.darkMode ? "#2b2b2b" : "#f2f2f2" }
        Item {
            anchors.fill: parent
            Column {
                id: paneHead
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
                NavItem { which: "mymusic"; label: "My music"; icon: "folder-music,folder-sound,audio-x-generic" }
                NavItem { which: "recent"; label: "Recent plays"; icon: "document-open-recent,clock" }
                NavItem { which: "nowplaying"; label: "Now playing"; icon: "media-playback-start" }
                Rectangle {
                    x: 12
                    width: parent.width - 24
                    height: 1
                    color: win.darkMode ? "#404040" : "#d3d3d3"
                }
                Item {
                    width: parent.width
                    height: 48
                    NavItem {
                        width: parent.width - 48
                        which: "playlists"
                        label: "Playlists"
                        icon: "view-media-playlist,media-playlist-append"
                    }
                    Item {                              // "+": New playlist
                        anchors.right: parent.right
                        width: 48
                        height: 48
                        Glyph {
                            anchors.centerIn: parent
                            size: 16
                            name: "list-add"
                            color: Universal.foreground
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: {
                                pane.close()
                                win.newPlaylist([])
                            }
                        }
                    }
                }
            }
            ListView {                                  // the playlists
                id: paneLists
                anchors.top: paneHead.bottom
                anchors.bottom: paneFoot.top
                width: parent.width
                clip: true
                model: playlists.lists
                delegate: NavItem { width: paneLists.width; which: "playlist:" + modelData.id; label: modelData.name }
            }
            Column {
                id: paneFoot
                anchors.bottom: parent.bottom
                width: parent.width
                Rectangle {
                    x: 12
                    width: parent.width - 24
                    height: 1
                    color: win.darkMode ? "#404040" : "#d3d3d3"
                }
                NavItem { which: "settings"; label: "Settings"; icon: "configure,settings-configure" }
            }
        }
    }

    Menu {
        id: songMenuBox
        MenuItem { text: "Play"; onTriggered: win.playSongs([win.menuSong.path], 0) }
        MenuItem { text: "Play next"; onTriggered: player.playNext([win.menuSong.path]) }
        MenuItem { text: "Add to"; onTriggered: win.addTo([win.menuSong.path]) }
        MenuItem { text: "Show album"; onTriggered: win.showAlbumOf(win.menuSong.path) }
        MenuItem { text: "Show artist"; onTriggered: win.openArtist(win.menuSong.artist) }
        MenuItem {
            visible: win.menuFrom === "queue"
            height: visible ? implicitHeight : 0
            text: "Remove"
            onTriggered: player.removeAt(win.menuIndex)
        }
        MenuItem {
            visible: win.menuFrom.indexOf("playlist:") === 0
            height: visible ? implicitHeight : 0
            text: "Delete from playlist"
            onTriggered: playlists.removeAt(win.menuFrom.slice(9), win.menuIndex)
        }
    }
    Menu {
        id: albumMenuBox
        MenuItem { text: "Play"; onTriggered: win.playAlbum(win.menuAlbum.key, false) }
        MenuItem { text: "Play next"; onTriggered: player.playNext(library.albumPaths(win.menuAlbum.key)) }
        MenuItem { text: "Add to"; onTriggered: win.addTo(library.albumPaths(win.menuAlbum.key)) }
        MenuItem { text: "Show artist"; onTriggered: win.openArtist(win.menuAlbum.artist) }
    }
    Menu {
        id: artistMenuBox
        MenuItem { text: "Play"; onTriggered: win.playArtist(win.menuArtist.name, false) }
        MenuItem { text: "Play next"; onTriggered: player.playNext(library.artistPaths(win.menuArtist.name)) }
        MenuItem { text: "Add to"; onTriggered: win.addTo(library.artistPaths(win.menuArtist.name)) }
    }
    Menu {
        id: recentMenuBox
        MenuItem { text: "Play"; onTriggered: win.playRecent(win.menuItem) }
        MenuItem { text: "Remove from Recent"; onTriggered: recent.remove(win.menuItem.kind, win.menuItem.key) }
    }
    Menu {
        id: playlistMenuBox
        MenuItem { text: "Play"; onTriggered: win.playPlaylist(win.menuItem.id, false, 0) }
        MenuItem { text: "Add to"; onTriggered: win.addTo(playlists.paths(win.menuItem.id)) }
        MenuItem { text: "Rename"; onTriggered: win.renamePlaylist(win.menuItem.id, win.menuItem.name) }
        MenuItem { text: "Delete"; onTriggered: win.deletePlaylist(win.menuItem.id) }
    }
    Menu {
        id: addToBox
        MenuItem { text: "Now playing"; onTriggered: player.addToQueue(win.addPaths) }
        MenuItem { text: "New playlist"; onTriggered: win.newPlaylist(win.addPaths) }
        Repeater {
            model: playlists.lists
            delegate: MenuItem {
                text: modelData.name
                onTriggered: win.addToPlaylist(modelData.id, win.addPaths)
            }
        }
    }
    Menu {                                              // the bar's "..."
        id: barMenu
        MenuItem { text: "Show album"; onTriggered: win.showAlbumOf(player.song.path) }
        MenuItem { text: "Show artist"; onTriggered: win.openArtist(player.song.artist) }
        MenuItem { text: "Add to"; onTriggered: win.addTo([player.song.path]) }
        MenuItem { text: "Clear Now playing"; onTriggered: player.clearQueue() }
    }

    Dialog {                                            // Name this playlist (or Rename)
        id: nameDialog
        property string pid: ""
        property var paths: []
        property alias name: nameField.text
        parent: Overlay.overlay
        modal: true
        x: 12
        y: 72
        width: win.width - 24
        title: pid ? "Rename" : "Name this playlist"
        onAboutToShow: {
            if (!pid)
                nameField.text = playlists.newName()
            nameField.selectAll()
            nameField.forceActiveFocus()
        }
        contentItem: TextField {
            id: nameField
            onAccepted: nameDialog.accept()
        }
        footer: DialogButtonBox {
            Button {
                text: nameDialog.pid ? "Rename" : "Create playlist"
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
            Button {
                text: "Cancel"
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
        }
        onAccepted: {
            if (pid) {
                playlists.rename(pid, nameField.text)
                return
            }
            var made = playlists.create(nameField.text, paths)
            if (!paths.length)
                win.go("playlist:" + made)
        }
    }
    Dialog {                                            // Duplicate song(s)
        id: dupDialog
        property int count: 0
        property bool all: true
        parent: Overlay.overlay
        modal: true
        closePolicy: Popup.NoAutoClose
        x: 12
        y: 120
        width: win.width - 24
        title: count === 1 ? "Duplicate song" : "Duplicate songs"
        contentItem: Text {
            wrapMode: Text.Wrap
            color: Universal.foreground
            font.pixelSize: 15
            text: dupDialog.count === 1
                  ? (dupDialog.all ? "This song is already in your playlist. Do you want to add it?"
                                   : "One of these songs is already in your playlist. Do you want to add it?")
                  : (dupDialog.all ? "All of these songs are already in your playlist. Do you want to add them?"
                                   : "Some of these songs are already in your playlist. Do you want to add them?")
        }
        footer: DialogButtonBox {
            Button { text: "Add"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: "Don't add"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
        onAccepted: playlists.add(win.addTarget, win.addPaths, true)
        onRejected: playlists.add(win.addTarget, win.addPaths, false)
    }
    Dialog {                                            // Delete a playlist
        id: deleteDialog
        property string pid: ""
        parent: Overlay.overlay
        modal: true
        x: 12
        y: 120
        width: win.width - 24
        title: "Are you sure you want to delete this?"
        footer: DialogButtonBox {
            Button { text: "Delete"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
        onAccepted: {
            playlists.deleteList(pid)
            if (win.section === "playlist:" + pid || (win.page && win.page.pid === pid))
                win.go("playlists")
        }
    }

    // test run (lumia_apps.TestRun): one page per step, on made-up songs in a temporary folder (mpv plays them
    // silently: --ao=null); the demo has one playlist
    function testStep(step) {
        closePopups()
        switch (step) {
        case "songs": myMusic("songs"); break
        case "artists": myMusic("artists"); break
        case "albums": myMusic("albums"); break
        case "sort": if (page && typeof page.openSort === "function") page.openSort(); break
        case "album": if (library.albumList.length) openAlbum(library.albumList[0].key); break
        case "artist": if (library.artistList.length) openArtist(library.artistList[0].name); break
        case "playing": if (library.albumList.length) playAlbum(library.albumList[0].key, false); break
        case "nowplaying": openNowPlaying(); break
        case "more": if (page && typeof page.openMore === "function") page.openMore(); break
        case "queue": if (page && page.title === "Now playing") page.queueShown = true; break
        case "menu":
            myMusic("songs")
            if (library.songList.length)
                songMenu(library.songList[0])
            break
        case "addto": if (library.songList.length) addTo([library.songList[0].path]); break
        case "recent": go("recent"); break
        case "playlists": go("playlists"); break
        case "playlist": if (playlists.lists.length) go("playlist:" + playlists.lists[0].id); break
        case "newplaylist": newPlaylist([]); break
        case "search": openSearch("lake"); break
        case "pane": pane.open(); break
        case "settings": go("settings"); break
        case "equalizer": openEqualizer(); break
        case "back": go("mymusic"); break
        }
        return step
    }
}
