// New message (ComposePage.xbf): "To:" with contact suggestions as you type, then the reply box.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: cp
    readonly property var suggestions: to.text.length > 0 ? messaging.searchContacts(to.text) : []

    function go() {
        var n = to.text.trim()
        if (!n)
            return
        if (body.text.trim())
            messaging.send(n, body.text)
        win.openChat(n)
    }

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: "New message"
        large: true
        back: true
        onBackClicked: win.back()
    }
    Row {
        id: toRow
        anchors.top: head.bottom
        x: 12
        width: parent.width - 24
        spacing: 8
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: "To:"
            color: Universal.baseMediumColor
            font.pixelSize: 15
        }
        TextField {
            id: to
            width: parent.width - 40
            placeholderText: "Name or phone number"
            inputMethodHints: Qt.ImhNoPredictiveText
            Component.onCompleted: forceActiveFocus()
            onAccepted: cp.go()
        }
    }
    ListView {
        id: list
        anchors.top: toRow.bottom
        anchors.topMargin: 4
        anchors.bottom: box.top
        width: parent.width
        clip: true
        model: cp.suggestions
        delegate: Item {
            width: list.width
            height: 56
            PersonPicture {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                size: 36
                name: modelData.name
            }
            Column {
                x: 60
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - 72
                Text {
                    text: modelData.name
                    color: Universal.foreground
                    font.pixelSize: 16
                    width: parent.width
                    elide: Text.ElideRight
                }
                Text {
                    text: modelData.kind + ", " + modelData.number
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                    width: parent.width
                    elide: Text.ElideRight
                }
            }
            TapArea { anchors.fill: parent; onTapped: { to.text = modelData.number; body.forceActiveFocus() } }
        }
    }
    Rectangle {
        id: box
        anchors.bottom: parent.bottom
        width: parent.width
        height: Math.min(160, Math.max(48, body.implicitHeight + 16))
        color: Universal.chromeMediumLowColor
        TextArea {
            id: body
            anchors.left: parent.left
            anchors.right: send.left
            anchors.verticalCenter: parent.verticalCenter
            anchors.leftMargin: 8
            placeholderText: "Type a message"
            wrapMode: TextArea.Wrap
            font.pixelSize: 15
            background: null
        }
        Item {
            id: send
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            width: 52
            height: 48
            opacity: to.text.trim() && body.text.trim() ? 1 : 0.4
            Glyph {
                anchors.centerIn: parent
                size: 22
                name: "document-send,mail-send"
            }
            TapArea { anchors.fill: parent; onTapped: cp.go() }
        }
    }
}
