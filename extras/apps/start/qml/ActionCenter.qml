// The Action Center, pulled down from the status bar (ShellChrome.dll: ACTIONCENTERSLIDEDOWNPANEL, ACTIONCENTERHANDLEBAR,
// QUICKACTIONCENTERVIEW; NocenterCm.dll: the notification list). Its states are the FFU's: closed, quick (the
// "quick" snap: the pinned quick actions and the handle) and maximized (to the navigation bar: the date, the quick
// actions with Expand / Collapse, the notifications by app, Clear all). Like the original it does not slide in as one
// sheet: the top stays put and the panel grows down after the finger (ActionCenterSquishFactor), the handle at its
// bottom edge. The handle drags it; Back, Start, a tap below it or a notification's app opening closes it.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: ac
    property real pos: 0                    // how far the panel reaches down (its visible height)
    property string mode: "closed"          // closed, quick, full
    property bool dragging: false
    property bool expanded: false           // all quick actions (Expand), in the full state
    property date now: new Date()
    readonly property bool shown: pos > 0.5 || mode !== "closed"
    // The notifications (and Expand, Clear all): open fully, or pulled well past the quick row. From the panel's
    // state only, not the list's own height (that was a binding loop through the footer, test boot 75e501dc).
    readonly property bool listShown: mode === "full" || (dragging && pos > quickH + 60)
    readonly property color chrome: lumia.dark ? "#1f1f1f" : "#f2f2f2"
    readonly property color fg: lumia.dark ? "#ffffff" : "#000000"
    readonly property color dim: lumia.dark ? "#a6a6a6" : "#595959"
    readonly property real handleH: 22
    // How far it opens: its own height, or, before its window was first shown (the window has no size yet), the
    // screen above the navigation bar. With its own height alone the first pull after a boot opened nothing
    // (test boot 31f22560).
    readonly property real fullH: height > 0 ? height : Math.max(0, Screen.height - shell.navHeight)
    readonly property real tileH: 58
    readonly property real quickH: header.height + 8 + tileH + 8 + handleH

    function target(m) {
        return m === "full" ? fullH : (m === "quick" ? quickH : 0)
    }
    function open(m) {
        dragging = false
        if (m !== "full")
            expanded = false
        mode = m
        pos = target(m)
    }
    function close() {
        dragging = false
        mode = "closed"
        expanded = false
        pos = 0
    }
    // The finger at Y (this item's coordinates): the handle follows it.
    function dragTo(y) {
        dragging = true
        pos = Math.max(0, Math.min(fullH, y + handleH / 2))
    }
    function release() {
        if (!dragging)
            return
        dragging = false
        if (pos < quickH * 0.6)
            close()
        else if (pos < Math.max(quickH * 1.5, fullH * 0.4))
            open("quick")
        else
            open("full")
    }

    onFullHChanged: {
        if (!dragging && mode !== "closed")
            pos = target(mode)
    }
    Behavior on pos {
        enabled: !ac.dragging
        NumberAnimation { duration: 220; easing.type: Easing.OutCubic }
    }
    onShownChanged: {
        if (shown)
            now = new Date()
        shell.setActionCenter(shown)
    }
    Timer {
        interval: 15000
        running: ac.shown
        repeat: true
        onTriggered: ac.now = new Date()
    }

    // Below the panel: the app shows through; a tap there closes the Action Center.
    MouseArea {
        anchors.fill: parent
        enabled: ac.shown
        onClicked: ac.close()
    }

    Rectangle {
        id: panel
        width: parent.width
        height: ac.pos
        visible: ac.pos > 0.5
        color: ac.chrome
        clip: true

        MouseArea {
            anchors.fill: parent            // taps on the panel's own background do not close it
        }

        Item {
            id: header
            width: parent.width
            height: 30
            Text {
                anchors.left: parent.left
                anchors.leftMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                text: Qt.formatDate(ac.now, "dddd, MMMM d")
                color: ac.fg
                font.pixelSize: 13
            }
            Text {
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                text: Qt.formatTime(ac.now, Qt.locale().timeFormat(Locale.ShortFormat))
                color: ac.fg
                font.pixelSize: 13
            }
        }

        Grid {
            id: grid
            anchors.top: header.bottom
            anchors.topMargin: 8
            x: 8
            width: parent.width - 16
            columns: 4
            spacing: 4
            Repeater {
                model: ac.expanded ? quick.items : quick.items.slice(0, quick.pinned)
                QuickButton {
                    width: (grid.width - 3 * grid.spacing) / 4
                    height: ac.tileH
                    item: modelData
                    fg: ac.fg
                }
            }
        }

        Item {
            id: expandRow
            anchors.top: grid.bottom
            width: parent.width
            height: ac.listShown ? 34 : 0
            visible: height > 0
            Text {
                id: expandText
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                text: ac.expanded ? "Collapse" : "Expand"
                color: ac.fg
                font.pixelSize: 13
            }
            TapArea {
                anchors.fill: expandText
                anchors.margins: -8
                onTapped: ac.expanded = !ac.expanded
            }
        }

        Rectangle {
            id: rule
            anchors.top: expandRow.bottom
            x: 12
            width: parent.width - 24
            height: 1
            color: lumia.dark ? "#3a3a3a" : "#cccccc"
            visible: ac.listShown
        }

        ListView {
            id: list
            anchors.top: rule.bottom
            anchors.topMargin: 4
            anchors.bottom: footer.top
            width: parent.width
            visible: ac.listShown
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: notes.groups
            delegate: NoteGroup {
                width: list.width
                group: modelData
                fg: ac.fg
                dim: ac.dim
            }
        }
        Text {
            anchors.horizontalCenter: list.horizontalCenter
            anchors.top: list.top
            anchors.topMargin: 24
            visible: ac.listShown && notes.count === 0
            text: "No notifications"
            color: ac.dim
            font.pixelSize: 15
        }

        Item {
            id: footer
            anchors.bottom: handle.top
            width: parent.width
            height: ac.listShown && notes.count > 0 ? 34 : 0
            visible: height > 0
            Text {
                id: clearText
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                text: "Clear all"
                color: ac.fg
                font.pixelSize: 13
            }
            TapArea {
                anchors.fill: clearText
                anchors.margins: -8
                onTapped: notes.clearAll()
            }
        }

        // The handle (Handlebar): drags the panel; a tap opens it fully or back to the quick row.
        Item {
            id: handle
            anchors.bottom: parent.bottom
            width: parent.width
            height: ac.handleH
            Rectangle {
                anchors.centerIn: parent
                width: 36
                height: 3
                radius: 1.5
                color: ac.dim
            }
            MouseArea {
                anchors.fill: parent
                preventStealing: true
                property real startY: 0
                property real startPos: 0
                property bool moved: false
                onPressed: function (mouse) {
                    startY = mapToItem(ac, mouse.x, mouse.y).y
                    startPos = ac.pos
                    moved = false
                }
                onPositionChanged: function (mouse) {
                    var y = mapToItem(ac, mouse.x, mouse.y).y
                    if (!moved && Math.abs(y - startY) < 6)
                        return
                    moved = true
                    ac.dragging = true
                    ac.pos = Math.max(0, Math.min(ac.fullH, startPos + y - startY))
                }
                onReleased: {
                    if (moved)
                        ac.release()
                    else
                        ac.open(ac.mode === "full" ? "quick" : "full")
                }
            }
        }
    }
}
