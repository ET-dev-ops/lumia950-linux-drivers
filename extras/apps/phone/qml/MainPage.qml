// The main page: PHONE, the History and Speed dial tabs, and the command bar (MainPage.xbf of the phone's app).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property alias tab: pivot.currentIndex
    property bool searching: false
    property string filter: ""
    function openMenu(open) { bar.open = open }

    readonly property var rows: {
        var all = phone.history
        if (!filter)
            return all
        var f = filter.toLowerCase(), d = filter.replace(/\D/g, "")
        return all.filter(function (r) {
            return r.title.toLowerCase().indexOf(f) >= 0 || (d && r.number.replace(/\D/g, "").indexOf(d) >= 0)
        })
    }

    PageHeader {
        id: head
        width: parent.width
        text: "Phone"
    }
    Banner {
        id: banner
        anchors.top: head.bottom
        text: phone.ready ? "" : phone.status
    }
    Pivot {
        id: pivot
        anchors.top: banner.bottom
        anchors.bottom: bar.top
        width: parent.width
        titles: ["History", "Speed dial"]
        glyphs: ["clock,view-history", "rating,bookmarks"]

        Item {
            TextField {
                id: search
                x: 12
                width: parent.width - 24
                height: page.searching ? implicitHeight : 0
                visible: page.searching
                placeholderText: "Name or phone number"
                text: page.filter
                onTextChanged: page.filter = text
                onVisibleChanged: if (visible) forceActiveFocus()
            }
            ListView {
                id: historyList
                anchors.top: search.bottom
                anchors.topMargin: page.searching ? 8 : 0
                anchors.bottom: parent.bottom
                width: parent.width
                clip: true
                model: page.rows
                delegate: HistoryRow {
                    width: historyList.width
                    row: modelData
                }
            }
            EmptyText {
                anchors.top: search.bottom
                anchors.topMargin: 12
                visible: page.rows.length === 0
                text: page.filter ? "No results"
                                  : "Your calls show up here once you make or get one."
            }
        }

        Item {
            ListView {
                id: speedList
                anchors.fill: parent
                clip: true
                model: phone.speedDial
                delegate: Item {
                    width: speedList.width
                    height: 64
                    PersonPicture {
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        size: 44
                        name: modelData.name
                    }
                    Column {
                        x: 68
                        width: parent.width - 80
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            width: parent.width
                            text: modelData.name
                            color: Universal.foreground
                            font.pixelSize: 18
                            elide: Text.ElideRight
                        }
                        Text {
                            width: parent.width
                            text: (modelData.kind ? modelData.kind + ", " : "") + modelData.number
                            color: Universal.baseMediumColor
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: win.placeCall(modelData.number)
                        onHeld: speedMenu.popup()
                    }
                    Menu {
                        id: speedMenu
                        MenuItem { text: "Remove"; onTriggered: phone.removeSpeedDial(index) }
                    }
                }
            }
            EmptyText {
                y: 12
                visible: phone.speedDial.length === 0
                text: "Tap + below to put the people you call most here."
            }
        }
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        menu: pivot.currentIndex === 0
              ? [{text: "Delete all", enabled: phone.history.length > 0, act: function () { clearAsk.open() }}]
              : []
        AppBarButton {
            icon: "input-dialpad"
            text: "Dial pad"
            onClicked: win.openDialPad("")
        }
        AppBarButton {
            icon: "view-pim-contacts,x-office-contact"
            text: "Phone book"
            visible: pivot.currentIndex === 0
            onClicked: stack.push(phoneBookPage, {title: "Call a contact"})
        }
        AppBarButton {
            icon: "edit-find"
            text: "Search"
            visible: pivot.currentIndex === 0
            checked: page.searching
            onClicked: {
                page.searching = !page.searching
                if (!page.searching)
                    page.filter = ""
            }
        }
        AppBarButton {
            icon: "list-add"
            text: "Add"
            visible: pivot.currentIndex === 1
            onClicked: stack.push(phoneBookPage, {title: "Add to speed dial", pick: true})
        }
    }

    Dialog {
        id: clearAsk
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: "Delete calls?"
        standardButtons: Dialog.Ok | Dialog.Cancel
        Label {
            width: clearAsk.availableWidth      // not parent.width: a binding loop on implicitHeight
            wrapMode: Text.Wrap
            text: "All calls will be deleted from your call history."
        }
        onAccepted: phone.clearHistory()
    }
}
