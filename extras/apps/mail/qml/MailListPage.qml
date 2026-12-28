// The message list (MessageListHeaderSmall, MailList, MailListHeader): the menu button, the folder in bold with the
// account's name, the filter; the date groups; New mail / Select / Sync / Search at the bottom.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "list"
    property bool selecting: false
    property var chosen: ({})
    property bool searching: false
    readonly property var prefs: mail.prefs

    function openMenu(open) { bar.open = open }
    function openPane(open) { pane.open = open }
    function openFilter() { filterMenu.popup(filterButton, 0, filterButton.height) }
    function closeFilter() { filterMenu.close() }
    function startSelect() { chosen = ({}); selecting = true }
    function stopSelect() { selecting = false; chosen = ({}) }
    function startSearch(text) {
        searching = true
        searchField.text = text || ""
        mail.setSearch(searchField.text, false)
        if (!text)
            searchField.forceActiveFocus()
    }
    function stopSearch() {
        searching = false
        searchField.text = ""
        mail.setSearch("", false)
    }
    function chosenIds() {
        var out = []
        for (var k in chosen)
            if (chosen[k])
                out.push(parseInt(k))
        return out
    }
    function pick(id, on) {
        var c = Object.assign({}, chosen)
        c[id] = on
        chosen = c
    }
    function doSwipe(id, action) {
        var m = null
        var ms = mail.messages
        for (var i = 0; i < ms.length; i++)
            if (ms[i].id === id)
                m = ms[i]
        if (!m)
            return
        if (action === "flag")
            mail.setFlag([id], !m.flagged)
        else if (action === "read")
            mail.setRead([id], m.unread)
        else if (action === "archive") {
            var err = mail.archive([id])
            if (err)
                win.showNotice(err)
        } else if (action === "delete")
            mail.delete([id])
        else if (action === "move")
            win.chooseFolder([id])
    }

    Rectangle {
        id: head
        width: parent.width
        height: 48
        color: Universal.background
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Universal.baseLowColor }
        Item {
            id: menuButton
            width: 48
            height: 48
            Glyph { anchors.centerIn: parent; size: 20; name: "application-menu,open-menu" }
            TapArea { anchors.fill: parent; onTapped: pane.open = true }
        }
        Row {
            anchors.left: menuButton.right
            anchors.right: filterButton.left
            anchors.verticalCenter: parent.verticalCenter
            spacing: 6
            clip: true
            Text {
                id: folderLabel
                text: page.searching ? "Search" : mail.folderName
                color: Universal.foreground
                font.pixelSize: 15
                font.weight: Font.Bold
            }
            Text {
                width: parent.width - folderLabel.width - 6
                text: mail.accountName
                color: Universal.baseMediumColor
                font.pixelSize: 15
                elide: Text.ElideRight
            }
        }
        Item {
            id: filterButton
            anchors.right: parent.right
            width: filterText.implicitWidth + 40
            height: 48
            visible: !page.searching
            Text {
                id: filterText
                x: 10
                anchors.verticalCenter: parent.verticalCenter
                text: mail.listFilter === "unread" ? "Unread" : mail.listFilter === "flagged" ? "Flagged" : "All"
                color: Universal.foreground
                font.pixelSize: 14
            }
            Glyph {
                anchors.left: filterText.right
                anchors.leftMargin: 6
                anchors.verticalCenter: parent.verticalCenter
                size: 12
                name: "arrow-down,go-down"
            }
            TapArea { anchors.fill: parent; onTapped: page.openFilter() }
        }
    }
    Menu {
        id: filterMenu
        MenuItem { text: "All"; onTriggered: mail.setFilter("all") }
        MenuItem { text: "Unread"; onTriggered: mail.setFilter("unread") }
        MenuItem { text: "Flagged"; onTriggered: mail.setFilter("flagged") }
    }

    Column {
        id: searchBox
        anchors.top: head.bottom
        width: parent.width
        visible: page.searching
        height: visible ? implicitHeight : 0
        Item {
            width: parent.width
            height: 48
            TextField {
                id: searchField
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - 64
                placeholderText: "Search"
                inputMethodHints: Qt.ImhNoPredictiveText
                onTextChanged: mail.setSearch(text, allFolders.checked)
            }
            Item {
                anchors.right: parent.right
                width: 48
                height: 48
                Glyph { anchors.centerIn: parent; size: 16; name: "window-close" }
                TapArea { anchors.fill: parent; onTapped: page.stopSearch() }
            }
        }
        CheckBox {
            id: allFolders
            x: 6
            text: "Search all folders"
            onToggled: mail.setSearch(searchField.text, checked)
        }
    }

    ProgressBar {
        id: progress
        anchors.top: searchBox.bottom
        width: parent.width
        indeterminate: true
        visible: mail.busy
        height: visible ? implicitHeight : 0
    }
    Banner {
        id: banner
        anchors.top: progress.bottom
        text: mail.status
        actionText: mail.status ? "Settings" : ""
        onAction: win.openSettings("account", mail.currentAccount)
    }

    ListView {
        id: list
        anchors.top: banner.bottom
        anchors.bottom: bar.top
        width: parent.width
        clip: true
        model: mail.messages
        boundsBehavior: Flickable.DragOverBounds
        onDragEnded: if (verticalOvershoot < -64) mail.sync()
        flickableDirection: Flickable.VerticalFlick
        delegate: MailRow {
            width: list.width
            m: modelData
            heading: page.searching ? "" : (modelData.head || "")
            selecting: page.selecting
            picked: !!page.chosen[modelData.id]
            showPicture: page.prefs.pictures
            showPreview: page.prefs.preview
            swipeOn: page.prefs.swipe && !page.searching
            rightAction: page.prefs.swipeRight
            leftAction: page.prefs.swipeLeft
            onTapped: {
                if (page.selecting)
                    page.pick(modelData.id, !picked)
                else
                    win.openMessage(modelData.id)
            }
            onHeld: rowMenu.popup()
            onSwiped: function (action) { page.doSwipe(modelData.id, action) }
            Menu {
                id: rowMenu
                MenuItem { text: modelData.unread ? "Mark as read" : "Mark as unread"
                           onTriggered: mail.setRead([modelData.id], modelData.unread) }
                MenuItem { text: modelData.flagged ? "Clear flag" : "Set flag"
                           onTriggered: mail.setFlag([modelData.id], !modelData.flagged) }
                MenuItem { text: "Archive"; onTriggered: page.doSwipe(modelData.id, "archive") }
                MenuItem { text: "Move"; onTriggered: win.chooseFolder([modelData.id]) }
                MenuItem { text: "Delete"; onTriggered: mail.delete([modelData.id]) }
            }
        }
        header: Item {
            width: list.width
            height: 0
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                y: -Math.min(48, -list.verticalOvershoot) + 14
                visible: list.verticalOvershoot < -16
                text: list.verticalOvershoot < -64 ? "Release to sync" : "Pull to sync"
                color: Universal.baseMediumColor
                font.pixelSize: 13
            }
        }
        footer: Item { width: list.width; height: 28 }
    }
    EmptyText {
        anchors.top: banner.bottom
        anchors.topMargin: 20
        visible: list.count === 0
        horizontalAlignment: Text.AlignHCenter
        text: page.searching ? (searchField.text ? "We didn't find anything to show here." : "")
              : !mail.folderSynced && mail.busy ? "Getting your messages..."
              : mail.listFilter === "unread" ? "You've read everything here."
              : mail.listFilter === "flagged" ? "Nothing is flagged."
              : mail.folderRole === "inbox" ? "Nothing has arrived yet." : "There's nothing in this folder."
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        menu: page.selecting ? [
            {text: "Mark as unread", act: function () { mail.setRead(page.chosenIds(), false); page.stopSelect() }},
            {text: "Clear flag", act: function () { mail.setFlag(page.chosenIds(), false); page.stopSelect() }},
            {text: "Move", act: function () { var ids = page.chosenIds(); page.stopSelect(); win.chooseFolder(ids) }},
            {text: "Move to Junk", act: function () { mail.junk(page.chosenIds()); page.stopSelect() }},
            {text: "Select all", act: function () {
                var c = {}
                var ms = mail.messages
                for (var i = 0; i < ms.length; i++)
                    c[ms[i].id] = true
                page.chosen = c
            }}
        ] : [
            {text: "Mark all as read", act: function () {
                var ids = []
                var ms = mail.messages
                for (var i = 0; i < ms.length; i++)
                    if (ms[i].unread)
                        ids.push(ms[i].id)
                if (ids.length)
                    mail.setRead(ids, true)
            }},
            {text: "Settings", act: function () { win.openSettings("") }}
        ]
        AppBarButton {
            icon: "mail-message-new,document-new"
            text: "New mail"
            visible: !page.selecting
            onClicked: win.compose("new", 0)
        }
        AppBarButton {
            icon: "edit-select-all,edit-select"
            text: "Select"
            visible: !page.selecting
            onClicked: page.startSelect()
        }
        AppBarButton {
            icon: "view-refresh"
            text: "Sync"
            visible: !page.selecting
            onClicked: mail.sync()
        }
        AppBarButton {
            icon: "edit-find"
            text: "Search"
            visible: !page.selecting
            onClicked: page.searching ? page.stopSearch() : page.startSearch("")
        }
        AppBarButton {
            icon: "edit-delete"
            text: "Delete"
            visible: page.selecting
            enabled: page.chosenIds().length > 0
            onClicked: { mail.delete(page.chosenIds()); page.stopSelect() }
        }
        AppBarButton {
            icon: "archive-insert,folder"
            text: "Archive"
            visible: page.selecting
            enabled: page.chosenIds().length > 0
            onClicked: {
                var err = mail.archive(page.chosenIds())
                if (err)
                    win.showNotice(err)
                page.stopSelect()
            }
        }
        AppBarButton {
            icon: "flag,mail-mark-important"
            text: "Flag"
            visible: page.selecting
            enabled: page.chosenIds().length > 0
            onClicked: { mail.setFlag(page.chosenIds(), true); page.stopSelect() }
        }
        AppBarButton {
            icon: "mail-mark-read,mail-read"
            text: "Mark as read"
            visible: page.selecting
            enabled: page.chosenIds().length > 0
            onClicked: { mail.setRead(page.chosenIds(), true); page.stopSelect() }
        }
    }

    NavPane {
        id: pane
        anchors.fill: parent
        z: 100
    }
}
