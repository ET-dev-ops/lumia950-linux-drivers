// lumia-start's windows (the test run uses main.qml instead): Start, the status bar, the navigation bar, the task
// switcher, the Action Center and the toasts. lumia-start's Shell shows them: Start maximized under the apps and left
// out of the task bar; the status bar along the top and the navigation bar along the bottom as docks with struts
// (kept above, never focused; maximized apps fit between them); the switcher, the Action Center and the toasts over
// everything but the navigation bar (override-redirect, so no app loses its focus). A finger pulled down from the
// status bar pulls the Action Center down with it.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15

QtObject {
    id: root

    property Window startWindow: Window {
        id: startWin
        title: "Start"
        flags: Qt.Window | Qt.FramelessWindowHint
        color: lumia.dark ? "#000000" : "#ffffff"
        y: shell.statusHeight
        width: Screen.width
        height: Screen.height - shell.navHeight - shell.statusHeight
        visible: false
        Item {
            anchors.fill: parent
            Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
            Universal.accent: lumia.accent
            StartScreen {
                anchors.fill: parent
                showStatus: false
                active: startWin.active && startWin.visible
            }
        }
    }

    property Window statusWindow: Window {
        id: statusWin
        title: "Status bar"
        flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
        color: "#000000"
        x: 0
        y: 0
        width: Screen.width
        height: shell.statusHeight
        visible: false
        Item {
            anchors.fill: parent
            Universal.theme: Universal.Dark
            Universal.accent: lumia.accent
            StatusBar {
                anchors.fill: parent
            }
            // A pull down brings the Action Center after the finger (X keeps sending this window the finger's
            // moves below it: the pointer grab of the press); a tap opens it.
            MouseArea {
                anchors.fill: parent
                property real startY: 0
                onPressed: function (mouse) { startY = mouse.y }
                onPositionChanged: function (mouse) {
                    if (ac.dragging || mouse.y - startY > 6)
                        ac.dragTo(mouse.y)
                }
                onReleased: function (mouse) {
                    if (ac.dragging)
                        ac.release()
                    else if (Math.abs(mouse.y - startY) < 6)
                        ac.open("full")
                }
            }
        }
    }

    property Window navWindow: Window {
        id: navWin
        title: "Navigation bar"
        flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
        color: "#000000"
        x: 0
        y: Screen.height - shell.navHeight
        width: Screen.width
        height: shell.navHeight
        visible: false
        Item {
            anchors.fill: parent
            Universal.theme: Universal.Dark
            Universal.accent: lumia.accent
            NavBar {
                anchors.fill: parent
            }
        }
    }

    property Window switcherWindow: Window {
        id: switchWin
        title: "Task switcher"
        flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.X11BypassWindowManagerHint
               | Qt.WindowDoesNotAcceptFocus
        color: "#000000"
        x: 0
        y: 0
        width: Screen.width
        height: Screen.height - shell.navHeight
        visible: false
        Item {
            anchors.fill: parent
            Universal.theme: Universal.Dark
            Universal.accent: lumia.accent
            Switcher {
                anchors.fill: parent
            }
        }
    }

    // Transparent where the panel does not reach (lumia-start gives this window an alpha channel).
    property Window actionWindow: Window {
        id: acWin
        title: "Action Center"
        flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.X11BypassWindowManagerHint
               | Qt.WindowDoesNotAcceptFocus
        color: "transparent"
        x: 0
        y: 0
        width: Screen.width
        height: Screen.height - shell.navHeight
        visible: false
        Item {
            anchors.fill: parent
            Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
            Universal.accent: lumia.accent
            ActionCenter {
                id: ac
                anchors.fill: parent
            }
        }
    }

    property Window toastWindow: Window {
        id: toastWin
        title: "Notification"
        flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.X11BypassWindowManagerHint
               | Qt.WindowDoesNotAcceptFocus
        color: lumia.dark ? "#1f1f1f" : "#f2f2f2"
        x: 0
        y: 0
        width: Screen.width
        height: 68
        visible: false
        Item {
            anchors.fill: parent
            Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
            Universal.accent: lumia.accent
            Toast {
                anchors.fill: parent
            }
        }
    }

    property Connections shellEvents: Connections {
        target: shell
        function onActionCenter(m) {
            if (m === "")
                ac.close()
            else
                ac.open(m)
        }
    }

    Component.onCompleted: shell.attach(startWindow, navWindow, switcherWindow, statusWindow, actionWindow,
                                        toastWindow)
}
