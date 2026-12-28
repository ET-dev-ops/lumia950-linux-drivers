// Settings: the phone's Mail settings list, with the ones that apply here.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "settings"

    PageHeader {
        id: head
        width: parent.width
        large: true
        back: true
        text: "Settings"
        onBackClicked: stack.pop()
    }
    ListView {
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        model: [{kind: "accounts", text: "Manage accounts", detail: "Add, change or remove accounts"},
                {kind: "list", text: "Message list", detail: "Swipe actions, preview text, sender pictures"},
                {kind: "reading", text: "Reading pane", detail: "Next item, marking as read, pictures"},
                {kind: "signature", text: "Signature", detail: ""},
                {kind: "notifications", text: "Notifications", detail: ""},
                {kind: "about", text: "About", detail: ""}]
        delegate: Item {
            width: ListView.view.width
            height: modelData.detail ? 60 : 48
            Column {
                x: 12
                width: parent.width - 24
                anchors.verticalCenter: parent.verticalCenter
                Text { text: modelData.text; color: Universal.foreground; font.pixelSize: 17 }
                Text { visible: text !== ""; width: parent.width; text: modelData.detail
                       color: Universal.baseMediumColor; font.pixelSize: 13; elide: Text.ElideRight }
            }
            TapArea { anchors.fill: parent; onTapped: win.openSettings(modelData.kind) }
        }
    }
}
