// A conversation (ChatPage, MessageList and ReplyBox of the phone's app): the name, the bubbles, the reply box.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

FocusScope {
    id: chat
    objectName: "chat"
    property string number
    property string key
    property alias draft: input.text
    property var items: messaging.messages(key)
    readonly property string name: messaging.nameFor(number)

    function reload() {
        items = messaging.messages(key)
        messaging.markRead(key)
        Qt.callLater(function () { list.positionViewAtEnd() })
    }
    function sendDraft() {
        if (!input.text.trim())
            return
        messaging.send(number, input.text)
        input.text = ""
    }
    Component.onCompleted: reload()

    Connections {
        target: messaging
        function onMessagesChanged(k) { if (k === chat.key) chat.reload() }
    }

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        large: true
        back: true
        text: chat.name || chat.number
        subtitle: chat.name ? chat.number : ""
        onBackClicked: win.back()
    }
    Banner {
        id: banner
        anchors.top: head.bottom
        text: messaging.ready ? "" : "Can't send texts: " + messaging.status
    }
    ListView {
        id: list
        anchors.top: banner.bottom
        anchors.bottom: reply.top
        width: parent.width
        clip: true
        spacing: 10
        topMargin: 8
        bottomMargin: 8
        model: chat.items
        delegate: Bubble {
            width: list.width
            msg: modelData
            onHeld: bubbleMenu.popup()
            Menu {
                id: bubbleMenu
                MenuItem { text: "Copy"; onTriggered: lumia.copyText(modelData.text) }
                MenuItem {
                    text: "Send again"
                    visible: modelData.failed && messaging.ready
                    height: visible ? implicitHeight : 0
                    onTriggered: messaging.resend(modelData.id, chat.number, modelData.text)
                }
                MenuItem { text: "Delete"; onTriggered: messaging.deleteMessage(modelData.id, chat.key) }
            }
        }
    }
    Rectangle {
        id: reply
        anchors.bottom: parent.bottom
        width: parent.width
        height: Math.min(160, Math.max(48, input.implicitHeight + 16))
        color: Universal.chromeMediumLowColor
        Flickable {
            id: flick
            anchors.left: parent.left
            anchors.right: send.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.leftMargin: 8
            contentHeight: input.implicitHeight
            clip: true
            TextArea.flickable: TextArea {
                id: input
                placeholderText: "Type a message"
                wrapMode: TextArea.Wrap
                font.pixelSize: 15
                background: null
                Keys.onReturnPressed: function (event) {
                    if (event.modifiers & Qt.ShiftModifier)
                        event.accepted = false
                    else
                        chat.sendDraft()
                }
            }
        }
        Item {
            id: send
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            width: 52
            height: 48
            opacity: input.text.trim() ? 1 : 0.4
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                y: -14
                visible: input.text !== ""
                text: messaging.counter(input.text)
                color: Universal.baseMediumColor
                font.pixelSize: 10
            }
            Glyph {
                anchors.centerIn: parent
                size: 22
                name: "document-send,mail-send"
                color: input.text.trim() ? Universal.accent : Universal.foreground
            }
            TapArea { anchors.fill: parent; onTapped: chat.sendDraft() }
        }
    }
}
