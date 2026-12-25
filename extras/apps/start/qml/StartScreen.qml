// Start: the status bar, then the tiles and, a swipe to the left, all apps (STARTPAGE and APPLICATIONSPAGE in
// startmenu.dll). The Start window of shell.qml shows it, and main.qml in the test run.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: screen
    property bool active: true          // Start is in front: the live tiles move
    property bool showStatus: true      // its own status bar (the test run); the shell has one along the top
    property alias tilesPage: tilesPage
    property alias appList: appList
    property alias flyout: flyout
    property var menuApp: null

    function launch(appId) {
        flyout.close()
        tilesPage.leaveEdit()
        shell.launch(appId)
    }
    // The Start button: from an app, Start as it was left (on the tiles); in Start, the top of the tiles.
    function goHome(was) {
        flyout.close()
        appList.closeJump()
        if (tilesPage.editing) {
            tilesPage.leaveEdit()
            return
        }
        if (pages.currentIndex !== 0)
            pages.currentIndex = 0
        else if (was)
            tilesPage.toTop()
    }
    function openApps(withSearch) {
        flyout.close()
        tilesPage.leaveEdit()
        pages.currentIndex = 1
        if (withSearch)
            appList.focusSearch()
    }
    function back() {
        if (flyout.visible) {
            flyout.close()
            return true
        }
        if (tilesPage.editing) {
            tilesPage.leaveEdit()
            return true
        }
        if (pages.currentIndex === 1) {
            if (!appList.back())
                pages.currentIndex = 0
            return true
        }
        return false
    }
    function appMenu(item, atY) {
        menuApp = item
        var pinned = tiles.isPinned(item.id)
        flyout.open([{"text": pinned ? "Unpin from Start" : "Pin to Start", "key": pinned ? "unpin" : "pin"}], atY)
    }
    function startMenu(atY) {
        flyout.open([{"text": shell.moreTiles ? "Show fewer tiles" : "Show more tiles", "key": "more"}], atY)
    }
    function picked(key) {
        if (key === "pin" && menuApp) {
            tiles.pin(menuApp.id)
            pages.currentIndex = 0
            tilesPage.toEnd()
        } else if (key === "unpin" && menuApp) {
            tiles.unpinId(menuApp.id)
        } else if (key === "more") {
            shell.setMoreTiles(!shell.moreTiles)
        }
    }

    StatusBar {
        id: status
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        visible: screen.showStatus
        height: screen.showStatus ? 24 : 0
    }

    SwipeView {
        id: pages
        anchors.top: status.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        clip: true
        interactive: !tilesPage.dragging
        onCurrentIndexChanged: {
            if (currentIndex === 0)
                appList.reset()
            else
                tilesPage.leaveEdit()
        }

        TilesPage {
            id: tilesPage
            animate: screen.active && pages.currentIndex === 0
            onLaunch: screen.launch(appId)
            onOpenApps: screen.openApps(false)
            onMenu: screen.startMenu(atY)
        }
        AppList {
            id: appList
            onLaunch: screen.launch(appId)
            onMenu: screen.appMenu(item, atY)
        }
    }

    // The Desktop tile while Plasma's desktop starts again (lumia-start stops it while the shell is in front).
    Rectangle {
        anchors.fill: parent
        visible: shell.desktopStarting
        color: lumia.dark ? "#cc000000" : "#ccffffff"
        MouseArea {
            anchors.fill: parent
        }
        Column {
            anchors.centerIn: parent
            width: parent.width - 48
            spacing: 14
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: "Starting the desktop\u2026"
                color: Universal.foreground
                font.pixelSize: 20
            }
            ProgressBar {
                width: parent.width
                indeterminate: true
            }
        }
    }

    Flyout {
        id: flyout
        anchors.fill: parent
        onPicked: screen.picked(key)
    }

    Connections {
        target: shell
        function onHome(was) { screen.goHome(was) }
        function onBackInStart() { screen.back() }
        function onOpenSearch() { screen.openApps(true) }
        function onOpenApps() { screen.openApps(false) }
    }
}
