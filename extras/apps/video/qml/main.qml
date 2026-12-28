// lumia-video: the window (see lumia-video for what was taken from Windows 10 Mobile's Movies & TV). Its chrome is
// the app's top navigation, not a menu: a 48 px row on the chrome colour with the page's name as a pivot item (24,
// light; the chosen one over a 4 px accent pipe), Search and "..." on the right, a back arrow while a page is
// open over Personal. The player covers the whole screen (full screen) and has its own controls.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "Movies & TV"
    width: 360
    height: 640
    visible: true
    color: Universal.background
    font.family: "Noto Sans"
    Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    readonly property var page: stack.currentItem
    readonly property bool inPlayer: page !== null && page.objectName === "player"
    property int before: Window.Maximized
    property var menuVideo: ({})
    property var menuList: []

    Component.onCompleted: player.attach(win)

    onInPlayerChanged: {
        if (inPlayer) {
            if (visibility !== Window.FullScreen)
                before = visibility
            visibility = Window.FullScreen
        } else if (visibility === Window.FullScreen) {
            visibility = before
        }
    }

    function back() {
        if (videoMenuBox.opened) {
            videoMenuBox.close()
            return
        }
        if (moreBox.opened) {
            moreBox.close()
            return
        }
        if (deleteBox.opened) {
            deleteBox.close()
            return
        }
        if (page && typeof page.back === "function" && page.back())
            return
        if (stack.depth > 1)
            stack.pop(inPlayer ? StackView.Immediate : StackView.PopTransition)
    }
    function play(path, list) {
        var start = player.savedPlace(path)
        lumia.note("play " + path + (start > 0 ? " (resume at " + start + " s?)" : ""))
        if (inPlayer)
            stack.pop(StackView.Immediate)
        stack.push(playerPage, {"path": path, "list": list, "resumeAt": start}, StackView.Immediate)
    }
    function openSearch() { stack.push(searchPage) }
    function openSettings() { stack.push(settingsPage) }
    function openFolders() { stack.push(foldersPage) }
    function openPicker() { stack.push(pickerPage) }
    function videoMenu(video, list) {
        menuVideo = video
        menuList = list
        videoMenuBox.popup()
    }

    Connections {
        target: player
        function onFinished() { if (win.inPlayer) stack.pop(StackView.Immediate) }
        function onBackKey() { win.back() }
        function onOpenFile(path) { win.play(path, [path]) }
    }
    Connections {
        target: Qt.application
        function onStateChanged() { if (Qt.application.state === Qt.ApplicationActive) library.refreshIfOld() }
    }

    Component { id: galleryPage; GalleryPage { } }
    Component { id: searchPage; SearchPage { } }
    Component { id: settingsPage; SettingsPage { } }
    Component { id: foldersPage; FoldersPage { } }
    Component { id: pickerPage; FolderPicker { } }
    Component { id: playerPage; PlayerPage { } }

    Item {
        id: keys
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()          // from the shell's Back (XF86Back), and from any page under it

        Rectangle {                                     // the top navigation (VideoAppChrome)
            id: chrome
            visible: !win.inPlayer
            width: parent.width
            height: visible ? 48 : 0
            color: Universal.chromeLowColor
            Item {
                id: backButton
                visible: stack.depth > 1
                width: visible ? 48 : 0
                height: 48
                Glyph {
                    anchors.centerIn: parent
                    size: 20
                    name: "go-previous,draw-arrow-back"
                    color: Universal.foreground
                }
                TapArea { anchors.fill: parent; onTapped: win.back() }
            }
            Item {                                      // the pivot item: the page's name over the accent pipe
                id: pivotItem
                x: backButton.width
                height: 48
                width: Math.min(pivotTitle.implicitWidth + 24, chrome.width - backButton.width - 96)
                Text {
                    id: pivotTitle
                    x: 12
                    y: 4
                    width: parent.width - 24
                    height: 40
                    verticalAlignment: Text.AlignVCenter
                    text: win.page && win.page.title ? win.page.title : ""
                    color: Universal.foreground
                    font.pixelSize: 24
                    font.weight: Font.Light
                    elide: Text.ElideRight
                }
                Rectangle {
                    x: 12
                    y: 44
                    width: parent.width - 24
                    height: 4
                    color: Universal.accent
                }
            }
            Row {
                anchors.right: parent.right
                height: 48
                Item {
                    width: 48
                    height: 48
                    Glyph {
                        anchors.centerIn: parent
                        size: 20
                        name: "edit-find,search"
                        color: Universal.foreground
                    }
                    TapArea { anchors.fill: parent; onTapped: win.openSearch() }
                }
                Item {
                    width: 48
                    height: 48
                    Glyph {
                        anchors.centerIn: parent
                        size: 20
                        name: "overflow-menu,view-more-symbolic"
                        color: Universal.foreground
                    }
                    TapArea { anchors.fill: parent; onTapped: moreBox.popup() }
                }
            }
        }
        StackView {
            id: stack
            anchors.top: chrome.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            initialItem: galleryPage
            onYChanged: if (win.inPlayer) win.page.place()     // the chrome went: the video's place moved
            onCurrentItemChanged: if (!(currentItem && currentItem.keepsFocus)) keys.forceActiveFocus()
        }
    }

    Menu {
        id: moreBox
        MenuItem { text: "Settings"; onTriggered: win.openSettings() }
    }
    Menu {
        id: videoMenuBox
        MenuItem { text: "Play"; onTriggered: win.play(win.menuVideo.path, win.menuList) }
        MenuItem { text: "Delete"; onTriggered: deleteBox.open() }
    }
    Dialog {                                            // DeletionDialog
        id: deleteBox
        modal: true
        anchors.centerIn: parent
        width: Math.min(parent.width - 24, 340)
        title: "Are you sure you want to delete this?"
        Text {
            width: deleteBox.availableWidth
            wrapMode: Text.Wrap
            text: "If you delete \u201c" + (win.menuVideo.title || "") + "\u201d it won't be on this device anymore."
            color: Universal.foreground
            font.pixelSize: 15
        }
        footer: DialogButtonBox {
            Button {
                text: "Delete"
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
            Button {
                text: "Cancel"
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
        }
        onAccepted: library.remove(win.menuVideo.path)
    }

    // test run (lumia_apps.TestRun): one page per step, on made-up clips in a temporary folder (mpv plays them
    // silently: --ao=null). The player's steps also save a picture of the screen itself (player.testShot): the
    // QML's own screenshot can't show mpv's native window.
    function firstVideo(list, name) {
        for (var i = 0; i < list.length; i++)
            if (list[i].title === name)
                return list[i]
        return list.length ? list[0] : null
    }
    function testStep(step) {
        var g = stack.get(0)
        switch (step) {
        case "videos": break
        case "folder":
            for (var i = 0; i < g.view.folders.length; i++)
                if (g.view.folders[i].name === "Holiday")
                    g.openFolder(g.view.folders[i].path)
            break
        case "allvideos": g.folder = ""; g.flat = true; break
        case "sort": g.openSort(); break
        case "az": g.closeMenus(); library.setSort("az"); break
        case "menu":
            if (g.view.videos.length)
                videoMenu(g.view.videos[0], [])
            break
        case "delete": videoMenuBox.close(); deleteBox.open(); break
        case "search":
            deleteBox.close()
            openSearch()
            page.search("o")
            break
        case "removable": stack.pop(null); g.flat = false; g.section = "removable"; break
        case "settings": g.section = "videos"; openSettings(); break
        case "folders": openFolders(); break
        case "picker": openPicker(); break
        case "player":
            stack.pop(null)
            library.setSort("added")
            var v = firstVideo(g.view.videos, "Concert")
            if (v)
                play(v.path, [v.path])
            testShot("player", 3200)
            break
        case "paused": player.playPause(); page.showControls(); testShot("paused", 1400); break
        case "skip": player.playPause(); page.skipForward(); break
        case "volume": page.openVolume(); break
        case "tracks": page.closePopups(); page.openTracks(); break
        case "more": page.closePopups(); page.openMore(); break
        case "zoom": page.closePopups(); player.toggleZoom(); page.showControls(); testShot("zoom", 1400); break
        case "resume":
            player.toggleZoom()
            var c = firstVideo(g.view.videos, "Concert")
            stack.pop(null, StackView.Immediate)
            if (c)
                play(c.path, [c.path])
            break
        case "resumed": if (page.objectName === "player") page.resume(); testShot("resumed", 2400); break
        case "end": stack.pop(null); break
        }
        return step
    }
    property string shotTag: ""
    function testShot(tag, ms) {
        shotTag = tag
        shotTimer.interval = ms
        shotTimer.restart()
    }
    Timer {
        id: shotTimer
        onTriggered: player.testShot(win.shotTag)
    }
}
