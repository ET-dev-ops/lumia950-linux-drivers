// One row of the call history: picture, name or number with a count, "Mobile, Outgoing, 3:42 PM"; a tap calls back,
// the card icon opens the details, a hold (long-press right-click) opens Details / Add to speed dial / Delete.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: r
    property var row
    height: 64

    PersonPicture {
        x: 12
        anchors.verticalCenter: parent.verticalCenter
        size: 44
        name: r.row.name
    }
    Column {
        x: 68
        width: parent.width - 68 - 52
        anchors.verticalCenter: parent.verticalCenter
        Row {
            width: parent.width
            spacing: 6
            Text {
                id: title
                width: Math.min(implicitWidth, parent.width - count.width - 6)
                text: r.row.title
                color: Universal.foreground
                font.pixelSize: 18
                elide: Text.ElideRight
            }
            Text {
                id: count
                visible: r.row.count > 1
                text: "(" + r.row.count + ")"
                color: Universal.foreground
                font.pixelSize: 18
            }
        }
        Text {
            width: parent.width
            text: r.row.detail
            color: r.row.kind === "missed" ? "#e81123" : Universal.baseMediumColor
            font.pixelSize: 13
            elide: Text.ElideRight
        }
    }
    TapArea {
        anchors.fill: parent
        anchors.rightMargin: 52
        onTapped: win.placeCall(r.row.number)
        onHeld: rowMenu.popup()
    }
    Item {
        anchors.right: parent.right
        width: 52
        height: parent.height
        Glyph {
            anchors.centerIn: parent
            size: 20
            name: "user-properties,view-pim-contacts"
        }
        TapArea {
            anchors.fill: parent
            onTapped: stack.push(detailsPage, {row: r.row})
        }
    }
    Menu {
        id: rowMenu
        MenuItem { text: "Details"; onTriggered: stack.push(detailsPage, {row: r.row}) }
        MenuItem {
            text: "Add to speed dial"
            onTriggered: phone.addSpeedDial(r.row.name, r.row.number, "")
        }
        MenuItem { text: "Delete"; onTriggered: phone.deleteHistory(r.row.ids) }
    }
}
