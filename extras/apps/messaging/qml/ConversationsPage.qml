// CONVERSATIONS (ConversationPage.xbf): a row per conversation, New / Select / Search in the command bar.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property bool selecting: false
    property var chosen: ({})
    function openMenu(open) { bar.open = open }

    PageHeader {
        id: head
        width: parent.width
        text: "Conversations"
    }
    Banner {
        id: banner
        anchors.top: head.bottom
        text: messaging.ready ? "" : messaging.status
    }
    ListView {
        id: list
        anchors.top: banner.bottom
        anchors.bottom: bar.top
        width: parent.width
        clip: true
        model: messaging.threads
        delegate: Item {
            width: list.width
            height: 72
            readonly property bool picked: !!page.chosen[modelData.key]
            function pick(on) {
                var c = Object.assign({}, page.chosen)
                c[modelData.key] = on
                page.chosen = c
            }
            CheckBox {
                visible: page.selecting
                x: 4
                anchors.verticalCenter: parent.verticalCenter
                checked: parent.picked
                onClicked: parent.pick(checked)
            }
            PersonPicture {
                id: pic
                x: page.selecting ? 52 : 12
                anchors.verticalCenter: parent.verticalCenter
                size: 48
                name: modelData.name
            }
            Text {
                id: when
                anchors.right: parent.right
                anchors.rightMargin: 12
                y: 12
                text: modelData.time
                color: modelData.unread ? Universal.accent : Universal.baseMediumColor
                font.pixelSize: 13
            }
            Column {
                anchors.left: pic.right
                anchors.leftMargin: 12
                anchors.right: when.left
                anchors.rightMargin: 8
                y: 10
                Text {
                    width: parent.width
                    text: modelData.title
                    color: Universal.foreground
                    font.pixelSize: 18
                    font.weight: modelData.unread ? Font.DemiBold : Font.Normal
                    elide: Text.ElideRight
                }
                Text {
                    width: list.width - pic.x - pic.width - 24
                    text: modelData.text
                    color: modelData.unread ? Universal.accent : Universal.baseMediumColor
                    font.pixelSize: 14
                    maximumLineCount: 2
                    wrapMode: Text.Wrap
                    elide: Text.ElideRight
                }
            }
            TapArea {
                anchors.fill: parent
                onTapped: {
                    if (page.selecting)
                        parent.pick(!parent.picked)
                    else
                        win.openChat(modelData.number)
                }
                onHeld: rowMenu.popup()
            }
            Menu {
                id: rowMenu
                MenuItem { text: "Delete"; onTriggered: messaging.deleteThread(modelData.key) }
            }
        }
    }
    EmptyText {
        anchors.top: banner.bottom
        anchors.topMargin: 12
        visible: messaging.threads.length === 0
        text: "No messages"
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        AppBarButton {
            icon: "list-add"
            text: "New"
            visible: !page.selecting
            onClicked: stack.push(composePage)
        }
        AppBarButton {
            icon: "edit-select-all,edit-select"
            text: "Select"
            visible: !page.selecting
            onClicked: { page.chosen = ({}); page.selecting = true }
        }
        AppBarButton {
            icon: "edit-find"
            text: "Search"
            visible: !page.selecting
            onClicked: stack.push(searchPage)
        }
        AppBarButton {
            icon: "edit-delete"
            text: "Delete"
            visible: page.selecting
            onClicked: {
                for (var k in page.chosen)
                    if (page.chosen[k])
                        messaging.deleteThread(k)
                page.selecting = false
            }
        }
        AppBarButton {
            icon: "window-close"
            text: "Cancel"
            visible: page.selecting
            onClicked: page.selecting = false
        }
    }
}
