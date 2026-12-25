// A group (GroupPage.xbf): its name, its members (a tap opens a card), and the command bar's Email and Edit with
// Delete under "...". Groups are the cards' CATEGORIES, as KDE's address book keeps them.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: gp
    objectName: "group"
    property string group
    readonly property var list: (people.contacts, people.groups, people.members(group))
    readonly property var emails: list.map(function (x) { return x.email }).filter(function (x) { return x })
    function edit() { win.editGroup(gp.group) }

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: gp.group
        subtitle: gp.list.length === 1 ? "1 member" : gp.list.length + " members"
        large: true
        back: true
        onBackClicked: win.back()
    }
    ListView {
        id: memberList
        anchors.top: head.bottom
        anchors.topMargin: 8
        anchors.bottom: bar.top
        width: parent.width
        clip: true
        model: gp.list
        delegate: Item {
            width: memberList.width
            height: 60
            PersonPicture {
                id: pic
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                size: 44
                name: modelData.name
                initials: modelData.initials
                source: modelData.photo
            }
            Column {
                anchors.left: pic.right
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
                    width: parent.width
                    visible: text !== ""
                    text: modelData.phone || modelData.email
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
            }
            TapArea {
                anchors.fill: parent
                onTapped: win.openContact(modelData.key)
            }
        }
    }
    EmptyText {
        anchors.top: head.bottom
        anchors.topMargin: 12
        visible: gp.list.length === 0
        text: "Tap Edit to add people to this group."
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        menu: [{text: "Delete", act: function () { deleteAsk.open() }}]
        AppBarButton {
            icon: "mail-message-new,mail-send"
            text: "Email"
            enabled: gp.emails.length > 0
            onClicked: win.open("mailto:" + gp.emails.join(","))
        }
        AppBarButton {
            icon: "document-edit"
            text: "Edit"
            onClicked: gp.edit()
        }
    }

    Dialog {
        id: deleteAsk
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: "Delete group?"
        Label {
            width: deleteAsk.availableWidth
            wrapMode: Text.Wrap
            text: gp.group + " will be deleted. The people in it stay in your contacts."
        }
        footer: DialogButtonBox {
            Button { text: "Delete"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
        onAccepted: {
            people.deleteGroup(gp.group)
            stack.pop()
        }
    }
}
