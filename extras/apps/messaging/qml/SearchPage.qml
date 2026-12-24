// "Search your conversations" (SearchPage.xbf): messages that contain the words, newest first.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: sp
    property alias query: field.text
    readonly property var results: messaging.search(field.text)

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: "Search"
        back: true
        onBackClicked: win.back()
    }
    TextField {
        id: field
        anchors.top: head.bottom
        x: 12
        width: parent.width - 24
        placeholderText: "Search your conversations"
        Component.onCompleted: forceActiveFocus()
    }
    ListView {
        id: list
        anchors.top: field.bottom
        anchors.topMargin: 8
        anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        model: sp.results
        delegate: Item {
            width: list.width
            height: 64
            Text {
                id: who
                x: 12
                y: 8
                width: parent.width - 90
                text: modelData.title
                color: Universal.foreground
                font.pixelSize: 16
                elide: Text.ElideRight
            }
            Text {
                anchors.right: parent.right
                anchors.rightMargin: 12
                y: 10
                text: modelData.time
                color: Universal.baseMediumColor
                font.pixelSize: 13
            }
            Text {
                x: 12
                anchors.top: who.bottom
                width: parent.width - 24
                text: modelData.text
                color: Universal.baseMediumColor
                font.pixelSize: 14
                elide: Text.ElideRight
            }
            TapArea { anchors.fill: parent; onTapped: win.openChat(modelData.number) }
        }
    }
    EmptyText {
        anchors.top: field.bottom
        anchors.topMargin: 12
        visible: field.text.trim() !== "" && sp.results.length === 0
        text: "No results for " + field.text.trim()
    }
}
