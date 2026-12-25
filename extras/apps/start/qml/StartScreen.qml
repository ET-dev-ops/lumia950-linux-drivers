// Start: the status bar, then the tiles and, a swipe to the left, all apps (STARTPAGE and APPLICATIONSPAGE in
// startmenu.dll), over Start's background picture when it is "Full screen picture" (moved by the tiles' scrolling,
// shaded behind All apps: AllAppsListBackgroundShadingAlpha), and Start's settings page on top when open. The
// Start window of shell.qml shows it, and main.qml in the test run.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import QtQuick.Window 2.15
import Metro 1.0
import "icons.js" as Icons

Item {
    id: screen
    property bool active: true          // Start is in front: the live tiles move
    property bool showStatus: true      // its own status bar (the test run); the shell has one along the top
    property alias tilesPage: tilesPage
    property alias appList: appList
    property alias flyout: flyout
    property alias settingsPage: settingsPage
    property var menuApp: null

    function launch(appId) {
        flyout.close()
        tilesPage.leaveEdit()
        shell.launch(appId)
    }
    // The Start button: from an app, Start as it was left (on the tiles); in Start, the top of the tiles.
    function goHome(was) {
        flyout.close()
        settingsPage.close()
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
        settingsPage.close()
        tilesPage.leaveEdit()
        pages.currentIndex = 1
        if (withSearch)
            appList.focusSearch()
    }
    function back() {
        if (settingsPage.back())
            return true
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
        flyout.open([{"text": shell.moreTiles ? "Show fewer tiles" : "Show more tiles", "key": "more"},
                     {"text": "Start settings", "key": "settings"}], atY)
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
        } else if (key === "settings") {
            openSettings()
        }
    }
    function openSettings() {
        flyout.close()
        tilesPage.leaveEdit()
        settingsPage.open()
    }

    StatusBar {
        id: status
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        visible: screen.showStatus
        height: screen.showStatus ? 24 : 0
    }

    // Full screen picture: the picture behind the see-through tiles, and behind All apps with a shade over it.
    Item {
        anchors.fill: pages
        clip: true
        visible: shell.backgroundMode === "full"
        Image {
            y: -tilesPage.pictureShift
            width: parent.width
            height: parent.height + tilesPage.pictureExtra
            source: parent.visible ? shell.backgroundImage : ""
            sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
            sourceSize.height: Math.ceil(height * Screen.devicePixelRatio)
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
        }
        Rectangle {
            anchors.fill: parent
            color: Universal.background
            opacity: shell.allAppsShading * Math.max(0, Math.min(1, pages.contentItem.contentX / Math.max(1, pages.width)))
        }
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

    StartSettings {
        id: settingsPage
        anchors.fill: parent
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

    // Loading (ShellChrome.dll's LoadingResumingOverlay): over Start from the tap until the app's window is up
    // (lumia-start: launching, launchInfo). An app with a splash screen in its manifest (Word, Excel, PowerPoint, the
    // browser) shows its colour and its logo, here its tile's glyph; the phone's own apps have none: the theme's
    // background, and once the text timer ran (300 ms), "Loading..." (ShellFrameRes.dll.mui) under the moving dots
    // (LoadingResuming_ProgressBarMargins: 6 below them). The dots show on a splash colour too: ours, so a slow app
    // still shows it is coming. It takes the taps meanwhile, with the wait cursor (ShowWaitCursor).
    Rectangle {
        id: loading
        objectName: "loading"
        anchors.fill: parent
        z: 100
        visible: opacity > 0
        opacity: shell.launching ? 1 : 0
        Behavior on opacity { enabled: !shell.launching; NumberAnimation { duration: 150 } }
        readonly property var info: shell.launchInfo || ({})
        readonly property bool image: !!info.image
        property bool textShown: false
        color: info.color || Universal.background

        Connections {
            target: shell
            function onLaunchChanged() {
                loading.textShown = false
                if (shell.launching)
                    textTimer.restart()
                else
                    textTimer.stop()
            }
        }
        Timer {
            id: textTimer
            interval: shell.loadingTextMs
            onTriggered: loading.textShown = true
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.BusyCursor
        }
        Image {
            visible: loading.image
            anchors.centerIn: parent
            width: 96
            height: 96
            sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
            sourceSize.height: Math.ceil(height * Screen.devicePixelRatio)
            source: loading.image ? Icons.url(loading.info.icon || "", loading.info.glyph || "", "#ffffff") : ""
            fillMode: Image.PreserveAspectFit
        }
        Column {
            visible: loading.textShown
            width: parent.width
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: loading.image ? 120 : 0
            spacing: 6
            ProgressBar {
                width: parent.width
                indeterminate: true
                Universal.accent: loading.image ? "#ffffff" : screen.Universal.accent    // white on a splash colour
            }
            Text {
                visible: !loading.image
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: "Loading..."
                color: Universal.foreground
                font.pixelSize: 15
            }
        }
    }
}
