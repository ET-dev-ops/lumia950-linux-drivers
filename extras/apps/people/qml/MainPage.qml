// The main page (MainPage.xbf): PEOPLE, the Contacts and Groups pivot items and the command bar. Contacts
// (ContactListSectionControl, ContactListControl): Search, "Showing: all", the list under letter tiles, a tap on a
// tile for the grid of letters, a hold for Edit and Delete; Select for deleting several.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property alias tab: pivot.currentIndex
    property alias searchText: search.text
    property bool selecting: false
    property var selected: ({})
    property int selectedCount: 0
    property bool jump: false
    readonly property var rows: (people.contacts, search.text ? people.search(search.text) : people.contacts)

    function openMenu(open) { bar.open = open }
    function openJump(open) { page.jump = open }
    function toggle(key) {
        var s = Object.assign({}, page.selected)
        if (s[key])
            delete s[key]
        else
            s[key] = true
        page.selected = s
        page.selectedCount = Object.keys(s).length
    }
    function clearSelection() {
        page.selected = ({})
        page.selectedCount = 0
    }
    function selectAll() {
        var s = {}
        for (var i = 0; i < page.rows.length; i++)
            s[page.rows[i].key] = true
        page.selected = s
        page.selectedCount = page.rows.length
    }
    function scrollTo(letter) {
        for (var i = 0; i < page.rows.length; i++) {
            if (page.rows[i].letter === letter) {
                list.positionViewAtIndex(i, ListView.Beginning)
                break
            }
        }
        page.jump = false
    }

    PageHeader {
        id: head
        width: parent.width
        text: "People"
    }
    Pivot {
        id: pivot
        anchors.top: head.bottom
        anchors.bottom: bar.top
        width: parent.width
        titles: ["Contacts", "Groups"]
        interactive: !page.selecting

        Item {          // contacts
            TextField {
                id: search
                x: 12
                width: parent.width - 24
                height: visible ? implicitHeight : 0
                visible: !page.selecting
                placeholderText: "Search"
            }
            Item {
                id: showing
                anchors.top: search.bottom
                width: parent.width
                height: search.text || page.selecting ? 4 : 34
                Row {
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 6
                    visible: parent.height > 4
                    Text {
                        text: "Showing"
                        color: Universal.baseMediumColor
                        font.pixelSize: 13
                    }
                    Text {
                        text: people.options.hideNoPhone ? "contacts with phone numbers" : "all"
                        color: Universal.accent
                        font.pixelSize: 13
                    }
                }
                TapArea {
                    anchors.fill: parent
                    enabled: parent.height > 4
                    onTapped: win.openFilter()
                }
            }
            ListView {
                id: list
                anchors.top: showing.bottom
                anchors.bottom: parent.bottom
                width: parent.width
                clip: true
                model: page.rows
                // Letter tiles: a ListView makes no sections from a JS array (the rows are a QVariantList), so a
                // row draws the tile itself when its letter differs from the row before.
                delegate: Column {
                    width: list.width
                    readonly property bool newLetter: !search.text &&
                                                      (index === 0 || page.rows[index - 1].letter !== modelData.letter)
                    Item {
                        width: parent.width
                        height: 54
                        visible: parent.newLetter
                        Rectangle {
                            x: 12
                            anchors.verticalCenter: parent.verticalCenter
                            width: 40
                            height: 40
                            color: "transparent"
                            border.color: Universal.accent
                            border.width: 2
                            Text {
                                x: 6
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: 1
                                text: modelData.letter.toLowerCase()
                                color: Universal.accent
                                font.pixelSize: 24
                            }
                            TapArea {
                                anchors.fill: parent
                                enabled: !page.selecting
                                onTapped: page.jump = true
                            }
                        }
                    }
                    Item {
                        width: parent.width
                        height: 56
                        CheckBox {
                            id: check
                            x: 4
                            anchors.verticalCenter: parent.verticalCenter
                            visible: page.selecting
                            width: visible ? implicitWidth : 0
                            checkable: false
                            checked: !!page.selected[modelData.key]
                        }
                        PersonPicture {
                            id: pic
                            anchors.left: check.right
                            anchors.leftMargin: page.selecting ? 0 : 12
                            anchors.verticalCenter: parent.verticalCenter
                            size: 44
                            name: modelData.name
                            initials: modelData.initials
                            source: modelData.photo
                        }
                        Text {
                            anchors.left: pic.right
                            anchors.leftMargin: 12
                            anchors.right: parent.right
                            anchors.rightMargin: 12
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData.name
                            color: Universal.foreground
                            font.pixelSize: 18
                            elide: Text.ElideRight
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: page.selecting ? page.toggle(modelData.key) : win.openContact(modelData.key)
                            onHeld: if (!page.selecting) rowMenu.popup()
                        }
                        Menu {
                            id: rowMenu
                            MenuItem {
                                text: "Edit"
                                onTriggered: win.editContact(modelData.key)
                            }
                            MenuItem {
                                text: "Delete"
                                onTriggered: win.askDelete([modelData.key], modelData.name)
                            }
                        }
                    }
                }
            }
            EmptyText {
                anchors.top: showing.bottom
                anchors.topMargin: 12
                visible: page.rows.length === 0
                text: search.text ? "No results"
                      : people.total ? "All your contacts are hidden, but you can still find them by searching. " +
                                       "To see them all, tap Showing."
                                     : "No contacts yet. Tap + to add someone, or import a vCard file in Settings."
            }
        }

        Item {          // groups
            ListView {
                id: groupList
                anchors.fill: parent
                clip: true
                model: people.groups
                delegate: Item {
                    width: groupList.width
                    height: 64
                    Rectangle {
                        id: tile
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        width: 44
                        height: 44
                        color: Universal.accent
                        Glyph {
                            anchors.centerIn: parent
                            size: 24
                            name: "user-group-properties,im-user"
                            color: "#ffffff"
                        }
                    }
                    Column {
                        anchors.left: tile.right
                        anchors.leftMargin: 12
                        anchors.right: parent.right
                        anchors.rightMargin: 12
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            width: parent.width
                            text: modelData.name
                            color: Universal.foreground
                            font.pixelSize: 18
                            elide: Text.ElideRight
                        }
                        Text {
                            text: modelData.count === 1 ? "1 member" : modelData.count + " members"
                            color: Universal.baseMediumColor
                            font.pixelSize: 13
                        }
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: win.openGroup(modelData.name)
                    }
                }
            }
            EmptyText {
                y: 12
                visible: people.groups.length === 0
                text: "Gather your friends and family together. Tap + to make a group, then email them all at once."
            }
        }
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        menu: page.selecting
              ? [{text: "Select all contacts", act: function () { page.selectAll() }},
                 {text: "Unselect all", enabled: page.selectedCount > 0, act: function () { page.clearSelection() }}]
              : [{text: "Refresh", act: function () { people.refresh() }},
                 {text: "Settings", act: function () { stack.push(settingsPage) }}]
        AppBarButton {
            icon: "contact-new,list-add"
            text: "New"
            visible: !page.selecting && pivot.currentIndex === 0
            onClicked: win.editContact("")
        }
        AppBarButton {
            icon: "format-list-unordered,checkbox"
            text: "Select"
            visible: !page.selecting && pivot.currentIndex === 0 && people.total > 0
            onClicked: {
                page.clearSelection()
                page.selecting = true
            }
        }
        AppBarButton {
            icon: "user-group-new,list-add"
            text: "New"
            visible: pivot.currentIndex === 1
            onClicked: win.editGroup("")
        }
        AppBarButton {
            icon: "edit-delete"
            text: "Delete"
            visible: page.selecting
            enabled: page.selectedCount > 0
            onClicked: win.askDelete(Object.keys(page.selected), "")
        }
        AppBarButton {
            icon: "dialog-cancel,window-close"
            text: "Cancel"
            visible: page.selecting
            onClicked: {
                page.selecting = false
                page.clearSelection()
            }
        }
    }

    Rectangle {                          // the grid of letters (SemanticZoom's zoomed-out view)
        id: jumpGrid
        anchors.fill: parent
        visible: page.jump
        z: 60
        color: Qt.rgba(Universal.background.r, Universal.background.g, Universal.background.b, 0.94)
        readonly property var tiles: {
            var out = ["#"].concat("ABCDEFGHIJKLMNOPQRSTUVWXYZ".split(""))
            var ls = people.letters
            for (var i = 0; i < ls.length; i++)
                if (out.indexOf(ls[i]) < 0)
                    out.push(ls[i])
            return out
        }
        TapArea {
            anchors.fill: parent
            wash: false
            onTapped: page.jump = false
        }
        Flickable {
            anchors.fill: parent
            anchors.topMargin: 12
            contentHeight: grid.height + 24
            clip: true
            Grid {
                id: grid
                x: 16
                columns: 4
                spacing: 8
                Repeater {
                    model: jumpGrid.tiles
                    delegate: Rectangle {
                        readonly property bool has: people.letters.indexOf(modelData) >= 0
                        width: (page.width - 32 - 24) / 4
                        height: width
                        color: has ? Universal.accent : Universal.chromeMediumLowColor
                        Text {
                            x: 8
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 4
                            text: modelData.toLowerCase()
                            color: parent.has ? "#ffffff" : Universal.baseLowColor
                            font.pixelSize: 30
                        }
                        TapArea {
                            anchors.fill: parent
                            enabled: parent.has
                            onTapped: page.scrollTo(modelData)
                        }
                    }
                }
            }
        }
    }
}
