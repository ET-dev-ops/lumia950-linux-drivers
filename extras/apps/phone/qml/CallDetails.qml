// Details of a history row (CallDetailsPanel.xbf): who, the calls, and Call, Text, Add to speed dial, Save.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: d
    property var row
    readonly property var actions: [
        {icon: "call-start", text: "Call " + row.number, act: function () { win.placeCall(row.number) }},
        {icon: "mail-message,dialog-messages", text: "Text " + row.number,
         act: function () { lumia.openExternally("sms:" + row.number) }},
        {icon: "rating", text: "Add to speed dial", act: function () { phone.addSpeedDial(row.name, row.number, "") }},
        {icon: "contact-new", text: "Save", hide: !!row.name, act: function () { win.openDialPad(row.number) }}]

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: "Details"
        back: true
        onBackClicked: win.back()
    }
    PersonPicture {
        id: pic
        anchors.top: head.bottom
        anchors.topMargin: 8
        x: 12
        size: 72
        name: d.row.name
    }
    Column {
        anchors.left: pic.right
        anchors.leftMargin: 12
        anchors.verticalCenter: pic.verticalCenter
        width: d.width - pic.width - 36
        Text {
            width: parent.width
            text: d.row.title
            color: Universal.foreground
            font.pixelSize: 26
            font.weight: Font.Light
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            visible: !!d.row.name
            text: d.row.number
            color: Universal.baseMediumColor
            font.pixelSize: 15
        }
    }
    Column {
        id: calls
        anchors.top: pic.bottom
        anchors.topMargin: 16
        x: 12
        width: parent.width - 24
        spacing: 4
        Text {
            text: d.row.count > 1 ? d.row.count + " calls" : "1 call"
            color: Universal.baseMediumColor
            font.pixelSize: 13
        }
        Text {
            width: parent.width
            text: d.row.detail + (d.row.kind !== "missed" && d.row.duration !== "0:00" ? ", " + d.row.duration : "")
            color: d.row.kind === "missed" ? "#e81123" : Universal.foreground
            font.pixelSize: 15
            wrapMode: Text.Wrap
        }
    }
    Column {
        anchors.top: calls.bottom
        anchors.topMargin: 16
        width: parent.width
        Repeater {
            model: d.actions.length
            delegate: Item {
                width: parent.width
                readonly property var a: d.actions[index]
                height: a.hide ? 0 : 52
                visible: !a.hide
                Glyph { x: 16; anchors.verticalCenter: parent.verticalCenter; size: 20; name: parent.a.icon }
                Text {
                    x: 52
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 64
                    text: parent.a.text
                    color: Universal.foreground
                    font.pixelSize: 17
                    elide: Text.ElideRight
                }
                TapArea { anchors.fill: parent; onTapped: parent.a.act() }
            }
        }
    }
}
