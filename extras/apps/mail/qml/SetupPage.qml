// Add an account (ChooseAccountView, SelectAccountTypePage): the providers, Other account and Advanced setup.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "setup"
    property bool canCancel: true

    PageHeader {
        id: head
        width: parent.width
        large: true
        back: page.canCancel
        text: "Add an account"
        onBackClicked: stack.pop()
    }
    Text {
        id: intro
        anchors.top: head.bottom
        x: 12
        width: parent.width - 24
        text: page.canCancel ? "Choose an account" : "Welcome to Mail. Choose an account to start."
        color: Universal.baseMediumColor
        font.pixelSize: 14
        wrapMode: Text.Wrap
    }
    ListView {
        anchors.top: intro.bottom
        anchors.topMargin: 12
        anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        model: mail.providers
        delegate: Item {
            width: ListView.view.width
            height: 64
            Rectangle {
                id: providerBox
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                width: 40
                height: 40
                color: modelData.id === "advanced" ? "transparent" : Universal.accent
                Glyph {
                    anchors.centerIn: parent
                    size: 22
                    name: modelData.id === "advanced" ? "configure,settings-configure" : "mail-message,internet-mail"
                    color: modelData.id === "advanced" ? Universal.foreground : "#ffffff"
                }
            }
            Column {
                anchors.left: providerBox.right
                anchors.leftMargin: 12
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                Text { width: parent.width; text: modelData.name; color: Universal.foreground; font.pixelSize: 17
                       elide: Text.ElideRight }
                Text { width: parent.width; text: modelData.detail; color: Universal.baseMediumColor
                       font.pixelSize: 13; elide: Text.ElideRight }
            }
            TapArea {
                anchors.fill: parent
                onTapped: stack.push(signInPage, {provider: modelData.id})
            }
        }
    }
}
