// Phone book: the desktop's contacts with a search box. A tap calls (Call a contact) or, with pick, adds the number
// to speed dial (Add to speed dial).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: pb
    property string title: "Call a contact"
    property bool pick: false
    readonly property var people: phone.searchContacts(search.text)

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: pb.title
        large: true
        back: true
        onBackClicked: win.back()
    }
    TextField {
        id: search
        anchors.top: head.bottom
        x: 12
        width: parent.width - 24
        placeholderText: "Search contacts"
    }
    ListView {
        id: list
        anchors.top: search.bottom
        anchors.topMargin: 8
        anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        model: pb.people
        delegate: Item {
            width: list.width
            height: 60
            PersonPicture {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                size: 40
                name: modelData.name
            }
            Column {
                x: 64
                width: parent.width - 76
                anchors.verticalCenter: parent.verticalCenter
                Text {
                    width: parent.width
                    text: modelData.name
                    color: Universal.foreground
                    font.pixelSize: 17
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: modelData.kind + ", " + modelData.number
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
            }
            TapArea {
                anchors.fill: parent
                onTapped: {
                    if (pb.pick) {
                        phone.addSpeedDial(modelData.name, modelData.number, modelData.kind)
                        win.back()
                    } else {
                        win.placeCall(modelData.number)
                    }
                }
            }
        }
    }
    EmptyText {
        anchors.top: search.bottom
        anchors.topMargin: 12
        visible: pb.people.length === 0
        text: search.text ? "No results"
                          : "No contacts yet. Save a number from the dial pad, or add people in KDE's address book."
    }
}
