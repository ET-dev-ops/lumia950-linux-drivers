// lumia-start --test-run: Start, the navigation bar and the task switcher in one window, with demo live data; the
// tiles and app list are the phone's real ones, nothing is launched and no window is touched (see lumia-start).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "Start"
    width: 360
    height: 640
    visible: true
    font.family: "Noto Sans"
    color: lumia.dark ? "#000000" : "#ffffff"
    Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    StartScreen {
        id: screen
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: nav.top
        active: true
    }
    Switcher {
        anchors.fill: screen
        visible: shell.switcherOpen
    }
    NavBar {
        id: nav
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: shell.navHeight
    }
    ActionCenter {
        id: ac
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: nav.top
    }
    Toast {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 68
        visible: !!notes.toast
    }
    Connections {
        target: shell
        function onActionCenter(m) {
            if (m === "")
                ac.close()
            else
                ac.open(m)
        }
    }

    function testStep(step) {
        switch (step) {
        case "tiles":
            shell.startPressed()
            break
        case "scrolled":
            screen.tilesPage.toEnd()
            break
        case "edit":
            screen.tilesPage.toTop()
            screen.tilesPage.editAt(1)
            break
        case "resized":
            screen.tilesPage.resizeSelected()
            break
        case "moretiles":
            screen.tilesPage.leaveEdit()
            shell.setMoreTiles(true)
            break
        case "apps":
            shell.setMoreTiles(false)
            screen.openApps(false)
            break
        case "search":
            shell.searchPressed()
            screen.appList.searchText = "se"
            break
        case "jumplist":
            screen.appList.searchText = ""
            screen.appList.openJump()
            break
        case "menu":
            screen.appList.closeJump()
            screen.appMenu(apps.all[0], 220)
            break
        case "switcher":
            screen.flyout.close()
            shell.backHeld()
            break
        case "tiles-again":
            shell.backPressed()
            shell.startPressed()
            break
        case "toast":
            notes.demoToast()
            break
        case "quick":
            notes.dismissToast()
            ac.open("quick")
            break
        case "actioncenter":
            ac.open("full")
            break
        case "expanded":
            ac.expanded = true
            quick.toggle("bluetooth")
            break
        case "closed":
            shell.backPressed()
            break
        case "startsettings":
            screen.openSettings()
            break
        case "picker":
            screen.settingsPage.picker.open()
            screen.settingsPage.picker.pivot.currentIndex = 1
            break
        case "fullscreen":
            var samples = shell.pictures("samples")
            if (samples.length > 0)
                shell.setBackgroundImage(samples[0].path)
            shell.setBackgroundMode("full")
            screen.settingsPage.close()
            screen.goHome(false)
            break
        case "transparency":
            shell.setTileTransparency(30)
            break
        case "apps-picture":
            shell.setTileTransparency(60)
            screen.openApps(false)
            break
        case "tilepicture":
            shell.setBackgroundMode("tile")
            screen.goHome(false)
            break
        case "nopicture":
            shell.setBackgroundMode("none")
            break
        case "loading":                     // Loading for an app without a splash screen ("Loading...")
            screen.launch("lumia-music")
            break
        case "loading-splash":              // and for one with a splash colour
            screen.launch("lumia-word")
            break
        case "loading-done":
            shell.startPressed()
            break
        case "startup":                     // Startup switched off (the test run keeps settings in memory only)
            screen.openSettings()
            shell.setStartAtStartup(false)
            screen.settingsPage.showEnd()
            break
        }
        return step
    }
}
