// Move: the account's folders (MoveToFolderDialog's list); the folder the messages are in is left out.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "move"
    property var ids: []

    function icon(role) {
        return role === "inbox" ? "mail-folder-inbox,folder-mail" : role === "drafts" ? "document-edit"
             : role === "sent" ? "mail-folder-sent,mail-send" : role === "archive" ? "archive-insert,folder"
             : role === "junk" ? "mail-mark-junk,dialog-cancel" : role === "trash" ? "user-trash,edit-delete"
             : "folder"
    }

    PageHeader {
        id: head
        width: parent.width
        large: true
        back: true
        text: "Move to"
        subtitle: page.ids.length === 1 ? "1 message" : page.ids.length + " messages"
        onBackClicked: stack.pop()
    }
    ListView {
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        model: mail.folders
        delegate: Item {
            readonly property bool usable: modelData.selectable && modelData.path !== mail.currentFolder
            width: ListView.view.width
            height: 48
            Glyph {
                x: 14 + modelData.depth * 16
                anchors.verticalCenter: parent.verticalCenter
                size: 20
                name: page.icon(modelData.role)
                opacity: parent.usable ? 1 : 0.4
            }
            Text {
                x: 48 + modelData.depth * 16
                width: parent.width - x - 12
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.name
                color: parent.usable ? Universal.foreground : Universal.baseMediumColor
                font.pixelSize: 17
                elide: Text.ElideRight
            }
            TapArea {
                anchors.fill: parent
                enabled: parent.usable
                onTapped: {
                    mail.moveTo(page.ids, modelData.path)
                    stack.pop(null)
                }
            }
        }
    }
}
