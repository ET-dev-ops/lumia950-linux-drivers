// A calendar's menu (CalendarListContextMenu): its colours as a grid of squares 2 px apart, then Rename,
// Refresh (a subscription) and Remove (asks first).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Popup {
    id: menu
    objectName: "calendarMenu"
    property var calendar: ({})
    property bool renaming: false
    property bool confirmRemove: false
    readonly property bool canRemove: calendar.kind === "subscribed" ||
                                      cal.calendars.filter(function (c) { return c.kind === "local" }).length > 1
    parent: Overlay.overlay
    x: 12
    y: Math.max(12, (parent ? parent.height : 640) / 2 - height / 2)
    width: (parent ? parent.width : 360) - 24
    modal: true
    padding: 12
    onAboutToShow: { renaming = false; confirmRemove = false; nameField.text = calendar.name || "" }
    background: Rectangle { color: Universal.chromeMediumLowColor; border.color: Universal.chromeHighColor }

    Column {
        width: menu.availableWidth
        spacing: 8
        Row {
            spacing: 10
            Rectangle {
                width: 16
                height: 16
                anchors.verticalCenter: parent.verticalCenter
                color: menu.calendar.color || Universal.accent
            }
            Text {
                text: menu.calendar.name || ""
                color: Universal.foreground
                font.pixelSize: 18
                width: menu.availableWidth - 30
                elide: Text.ElideRight
            }
        }
        Text {
            visible: menu.calendar.kind === "subscribed"
            width: parent.width
            text: menu.calendar.url || ""
            color: Universal.baseMediumColor
            font.pixelSize: 11
            elide: Text.ElideMiddle
        }
        Grid {                                  // the colours
            id: swatches
            columns: 6
            spacing: 2
            Repeater {
                model: cal.colors
                delegate: Rectangle {
                    width: (menu.availableWidth - 10) / 6
                    height: 36
                    color: modelData
                    Glyph {
                        anchors.centerIn: parent
                        visible: (menu.calendar.color || "").toLowerCase() === modelData.toLowerCase()
                        size: 16
                        name: "checkmark,dialog-ok"
                        color: "#ffffff"
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            cal.setColor(menu.calendar.id, modelData)
                            menu.calendar = Object.assign({}, menu.calendar, {color: modelData})
                        }
                    }
                }
            }
        }
        Rectangle { width: parent.width; height: 1; color: Universal.baseLowColor }
        Row {
            visible: menu.renaming
            spacing: 8
            TextField {
                id: nameField
                width: menu.availableWidth - okButton.width - 8
                placeholderText: "Name"
                onAccepted: okButton.clicked()
            }
            Button {
                id: okButton
                text: "OK"
                onClicked: {
                    cal.rename(menu.calendar.id, nameField.text)
                    menu.close()
                }
            }
        }
        Repeater {
            model: [{id: "rename", text: "Rename", show: !menu.renaming},
                    {id: "refresh", text: "Refresh", show: menu.calendar.kind === "subscribed"},
                    {id: "remove", text: menu.confirmRemove ? "Tap again to remove it" : "Remove",
                     show: menu.canRemove}]
            delegate: Item {
                visible: modelData.show
                width: menu.availableWidth
                height: visible ? 40 : 0
                Text {
                    x: 4
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData.text
                    color: modelData.id === "remove" && menu.confirmRemove ? "#e81123" : Universal.foreground
                    font.pixelSize: 15
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: {
                        if (modelData.id === "rename") {
                            menu.renaming = true
                            nameField.forceActiveFocus()
                        } else if (modelData.id === "refresh") {
                            cal.refreshCalendar(menu.calendar.id)
                            menu.close()
                        } else if (!menu.confirmRemove) {
                            menu.confirmRemove = true
                        } else {
                            cal.removeCalendar(menu.calendar.id)
                            menu.close()
                        }
                    }
                }
            }
        }
    }
}
