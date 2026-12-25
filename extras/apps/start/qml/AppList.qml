// All apps (APPLICATIONSPAGE in startmenu.dll): a search box, "Recently added" (the newest 3, NumberOfAppsInCollapsed-
// RecentlyInstalledList; Expand shows the rest), then every app under its letter. A tap on a letter opens the jump
// list; a hold on an app offers Pin to Start. The apps are the desktop's menu entries (lumia-start's Apps), read
// again when an app is installed or removed.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: list
    property bool expanded: false
    property alias searchText: search.text
    readonly property var results: search.text.trim() !== "" ? apps.search(search.text) : []
    signal launch(string appId)
    signal menu(var item, real atY)

    function focusSearch() { search.forceActiveFocus() }
    function reset() {
        search.text = ""
        search.focus = false
        jump.visible = false
        expanded = false
        view.positionViewAtBeginning()
    }
    function openJump() { jump.visible = true }
    function closeJump() { jump.visible = false }
    function back() {
        if (jump.visible) {
            jump.visible = false
            return true
        }
        if (search.text !== "") {
            search.text = ""
            return true
        }
        return false
    }
    function jumpTo(letter) {
        jump.visible = false
        var all = apps.all
        for (var i = 0; i < all.length; i++) {
            if (all[i].letter === letter) {
                view.positionViewAtIndex(i, ListView.Beginning)
                return
            }
        }
    }

    TextField {
        id: search
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.topMargin: 8
        anchors.leftMargin: 17
        anchors.rightMargin: 17
        placeholderText: "Search apps"
        font.pixelSize: 15
        rightPadding: 34
        inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
        onAccepted: {
            if (list.results.length > 0)
                list.launch(list.results[0].id)
        }
        Glyph {
            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            size: 18
            name: "search,edit-find,system-search"
        }
    }

    ListView {
        id: view
        anchors.top: search.bottom
        anchors.topMargin: 6
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        visible: search.text.trim() === ""
        clip: true
        cacheBuffer: 600
        model: apps.all
        header: Column {
            width: view.width
            readonly property var recent: apps.recent
            Item {
                visible: parent.recent.length > 0
                width: parent.width
                height: visible ? 36 : 0
                Text {
                    x: 17
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Recently added"
                    color: Universal.foreground
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                TapArea {
                    anchors.right: parent.right
                    width: clearText.width + 34
                    height: parent.height
                    onTapped: apps.clearRecent()
                    Text {
                        id: clearText
                        anchors.centerIn: parent
                        text: "Clear"
                        color: Universal.baseMediumColor
                        font.pixelSize: 13
                    }
                }
            }
            Repeater {
                model: list.expanded ? parent.recent : parent.recent.slice(0, 3)
                AppRow {
                    width: view.width
                    item: modelData
                    onTapped: list.launch(modelData.id)
                    onHeldAt: list.menu(modelData, atY)
                }
            }
            TapArea {
                visible: parent.recent.length > 3 && !list.expanded
                width: parent.width
                height: visible ? 36 : 0
                onTapped: list.expanded = true
                Row {
                    x: 17
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 6
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: "Expand"
                        color: Universal.foreground
                        font.pixelSize: 15
                    }
                    Glyph {
                        anchors.verticalCenter: parent.verticalCenter
                        size: 14
                        name: "go-down,arrow-down"
                    }
                }
            }
            Item {
                width: 1
                height: parent.recent.length > 0 ? 8 : 0
            }
        }
        delegate: Column {
            width: view.width
            // The letter, before the first app that starts with it.
            Item {
                visible: modelData.first
                width: parent.width
                height: visible ? 51 : 0
                Rectangle {
                    x: 17
                    y: 6
                    width: 39
                    height: 39
                    color: "transparent"
                    border.color: Universal.accent
                    border.width: 2
                    Text {
                        anchors.left: parent.left
                        anchors.bottom: parent.bottom
                        anchors.leftMargin: 5
                        anchors.bottomMargin: 1
                        text: modelData.letter
                        color: Universal.accent
                        font.pixelSize: 22
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: list.openJump()
                    }
                }
            }
            AppRow {
                width: parent.width
                item: modelData
                onTapped: list.launch(modelData.id)
                onHeldAt: list.menu(modelData, atY)
            }
        }
    }

    ListView {
        id: found
        anchors.fill: view
        visible: !view.visible
        clip: true
        model: list.results
        delegate: AppRow {
            width: found.width
            item: modelData
            onTapped: list.launch(modelData.id)
            onHeldAt: list.menu(modelData, atY)
        }
    }
    Text {
        visible: found.visible && list.results.length === 0
        anchors.top: search.bottom
        anchors.topMargin: 24
        x: 17
        width: parent.width - 34
        wrapMode: Text.Wrap
        text: "No apps match \"" + search.text.trim() + "\"."
        color: Universal.baseMediumColor
        font.pixelSize: 15
    }

    JumpList {
        id: jump
        anchors.fill: parent
        visible: false
        letters: apps.letters
        onPicked: list.jumpTo(letter)
        onDismissed: jump.visible = false
    }
}
