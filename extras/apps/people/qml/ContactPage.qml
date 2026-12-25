// A contact's card (ContactPage.xbf, ContactDashboardControl, ContactSlabsControl): the name, a large picture, the
// Profile and History pivot items, a row for each way to reach the person and plain rows for the rest (a hold
// copies), and the command bar's Edit with Share contact and Delete under "...".
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: cp
    objectName: "contact"
    property string key
    property alias tab: pivot.currentIndex
    readonly property var c: (people.contacts, people.card(key))
    readonly property var calls: (people.contacts, people.history(key))
    readonly property bool found: c.key !== undefined
    function openMenu(open) { bar.open = open }

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: cp.found ? cp.c.name : "Unknown contact"
        large: true
        back: true
        onBackClicked: win.back()
    }
    PersonPicture {
        id: pic
        anchors.top: head.bottom
        anchors.topMargin: 4
        x: 12
        size: 96
        visible: cp.found
        name: cp.c.name || ""
        initials: cp.c.initials || ""
        source: cp.c.photo || ""
    }
    Text {
        anchors.left: pic.right
        anchors.leftMargin: 16
        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: pic.verticalCenter
        text: cp.c.company || ""
        color: Universal.baseMediumColor
        font.pixelSize: 15
        wrapMode: Text.Wrap
        maximumLineCount: 3
        elide: Text.ElideRight
    }
    Pivot {
        id: pivot
        anchors.top: pic.bottom
        anchors.topMargin: 6
        anchors.bottom: bar.top
        width: parent.width
        visible: cp.found
        titles: ["Profile", "History"]

        Item {
            ListView {
                id: slabList
                anchors.fill: parent
                clip: true
                model: cp.c.slabs || []
                delegate: Item {
                    width: slabList.width
                    readonly property bool act: modelData.uri !== undefined
                    height: col.implicitHeight + 16
                    Column {
                        id: col
                        x: 12
                        y: 8
                        width: parent.width - 24
                        Text {
                            width: parent.width
                            text: modelData.title
                            color: parent.parent.act ? Universal.foreground : Universal.baseMediumColor
                            font.pixelSize: parent.parent.act ? 17 : 13
                            elide: Text.ElideRight
                        }
                        Text {
                            width: parent.width
                            text: modelData.value
                            color: parent.parent.act ? Universal.accent : Universal.foreground
                            font.pixelSize: parent.parent.act ? 15 : 17
                            wrapMode: Text.Wrap
                        }
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: if (parent.act) win.open(modelData.uri)
                        onHeld: copyMenu.popup()
                    }
                    Menu {
                        id: copyMenu
                        MenuItem {
                            text: "Copy"
                            onTriggered: {
                                lumia.copyText(modelData.copy)
                                win.toast("Copied")
                            }
                        }
                    }
                }
            }
        }
        Item {
            ListView {
                id: callList
                anchors.fill: parent
                clip: true
                model: cp.calls
                delegate: Item {
                    width: callList.width
                    height: 58
                    Column {
                        x: 12
                        width: parent.width - 24
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            text: modelData.title
                            color: modelData.missed ? "#e81123" : Universal.foreground
                            font.pixelSize: 17
                        }
                        Text {
                            width: parent.width
                            text: modelData.detail
                            color: Universal.baseMediumColor
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: win.open("tel:" + modelData.number)
                    }
                }
            }
            EmptyText {
                y: 12
                visible: cp.calls.length === 0
                text: "Calls with this person show up here."
            }
        }
    }
    EmptyText {
        anchors.top: head.bottom
        anchors.topMargin: 12
        visible: !cp.found
        text: "Couldn't find that contact"
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        visible: cp.found
        menu: [{text: "Share contact", act: function () {
                    var f = people.share(cp.key)
                    win.toast(f ? "Saved to Downloads: " + f : "Couldn't save the contact")
                }},
               {text: "Delete", act: function () { win.askDelete([cp.key], cp.c.name) }}]
        AppBarButton {
            icon: "document-edit"
            text: "Edit"
            onClicked: win.editContact(cp.key)
        }
    }
}
