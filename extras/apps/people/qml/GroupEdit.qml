// Making or editing a group (GroupCreationPage.xbf, GroupEditPage.xbf): NAME THE GROUP or EDIT GROUP, the group's
// name, and every contact with a check box for its members; Save and Cancel.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: ge
    objectName: "groupedit"
    property string group               // "" for a new group
    property var chosen: ({})
    property int count: 0
    readonly property var all: (people.contacts, people.search(""))

    Component.onCompleted: {
        var s = {}
        var mem = group ? people.members(group) : []
        for (var i = 0; i < mem.length; i++)
            s[mem[i].key] = true
        chosen = s
        count = mem.length
        nameField.text = group
    }
    function toggle(key) {
        var s = Object.assign({}, chosen)
        if (s[key])
            delete s[key]
        else
            s[key] = true
        chosen = s
        count = Object.keys(s).length
    }
    function save() {
        if (!nameField.text.trim()) {
            nameField.forceActiveFocus()
            return
        }
        if (!people.saveGroup(group, nameField.text, Object.keys(chosen))) {
            var e = people.lastError()
            win.showError(e.indexOf("already a group") >= 0 ? "Name in use" : "Couldn't save the group", e)
            return
        }
        var name = nameField.text.trim()
        var w = win
        var s = stack
        s.pop()
        if (s.currentItem.objectName === "group")
            s.currentItem.group = name
        else
            w.openGroup(name)
    }

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: ge.group ? "Edit group" : "Name the group"
    }
    TextField {
        id: nameField
        anchors.top: head.bottom
        x: 12
        width: parent.width - 24
        placeholderText: "Group name"
    }
    Text {
        id: membersLabel
        anchors.top: nameField.bottom
        anchors.topMargin: 12
        x: 12
        text: ge.count === 1 ? "1 member" : ge.count + " members"
        color: Universal.baseMediumColor
        font.pixelSize: 13
    }
    ListView {
        id: list
        anchors.top: membersLabel.bottom
        anchors.topMargin: 4
        anchors.bottom: bar.top
        width: parent.width
        clip: true
        model: ge.all
        delegate: Item {
            width: list.width
            height: 52
            CheckBox {
                id: check
                x: 4
                anchors.verticalCenter: parent.verticalCenter
                checkable: false
                checked: !!ge.chosen[modelData.key]
            }
            PersonPicture {
                id: pic
                anchors.left: check.right
                anchors.verticalCenter: parent.verticalCenter
                size: 36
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
                font.pixelSize: 17
                elide: Text.ElideRight
            }
            TapArea {
                anchors.fill: parent
                onTapped: ge.toggle(modelData.key)
            }
        }
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        AppBarButton {
            icon: "document-save"
            text: "Save"
            onClicked: ge.save()
        }
        AppBarButton {
            icon: "dialog-cancel,window-close"
            text: "Cancel"
            onClicked: stack.pop()
        }
    }
}
