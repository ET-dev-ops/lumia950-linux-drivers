// The navigation pane (CalendarListPane): New event at the top; the calendars under their group (AccountHeader:
// a chevron and the group's name, 18 px) with check boxes filled in each calendar's colour (CalendarListItem);
// hold one for its colour, Rename, Refresh and Remove (CalendarListContextMenu); Add calendars; and the bottom
// row: Mail, People, Settings.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: nav
    objectName: "pane"
    property bool open: false
    property var collapsed: ({})
    signal closeRequested()
    signal calendarHeld(var c)
    visible: open || panel.x > -panel.width

    function groups() {
        var g = [{name: "This phone", kind: "local", items: []}, {name: "Subscriptions", kind: "subscribed", items: []}]
        var cs = cal.calendars
        for (var i = 0; i < cs.length; i++)
            (cs[i].kind === "local" ? g[0] : g[1]).items.push(cs[i])
        return g[1].items.length ? g : [g[0]]
    }
    function toggleGroup(kind) {
        var c = Object.assign({}, collapsed)
        c[kind] = !c[kind]
        collapsed = c
    }

    Rectangle {                              // the dimmed page behind
        anchors.fill: parent
        color: "#000000"
        opacity: nav.open ? 0.5 : 0
        Behavior on opacity { NumberAnimation { duration: 150 } }
        MouseArea { anchors.fill: parent; enabled: nav.open; onClicked: nav.closeRequested() }
    }

    Rectangle {
        id: panel
        width: Math.min(300, nav.width - 48)
        height: parent.height
        x: nav.open ? 0 : -width
        color: Universal.chromeMediumLowColor
        Behavior on x { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
        MouseArea { anchors.fill: parent }   // taps here don't reach the page

        Item {
            id: top
            width: parent.width
            height: 48
            Item {
                width: 48
                height: 48
                Glyph { anchors.centerIn: parent; size: 20; name: "application-menu,open-menu,format-justify-fill" }
                TapArea { anchors.fill: parent; onTapped: nav.closeRequested() }
            }
        }
        Item {
            id: newRow
            y: top.height
            width: parent.width
            height: 48
            Rectangle {
                x: 12
                width: parent.width - 24
                height: 40
                anchors.verticalCenter: parent.verticalCenter
                color: Universal.accent
                Row {
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 10
                    Glyph { size: 16; name: "list-add,appointment-new"; color: "#ffffff" }
                    Text { text: "New event"; color: "#ffffff"; font.pixelSize: 15 }
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: { nav.closeRequested(); win.newEvent(0, false) }
                }
            }
        }

        Flickable {
            id: flick
            y: newRow.y + newRow.height + 8
            width: parent.width
            height: bottomRow.y - y
            contentHeight: listCol.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator {}
            Column {
                id: listCol
                width: flick.width
                Repeater {
                    model: cal.version >= 0 ? nav.groups() : []
                    delegate: Column {
                        id: group
                        readonly property var info: modelData
                        width: listCol.width
                        Item {                       // AccountHeader
                            width: parent.width
                            height: 44
                            Glyph {
                                x: 14
                                anchors.verticalCenter: parent.verticalCenter
                                size: 12
                                name: nav.collapsed[group.info.kind] ? "go-next,arrow-right" : "go-down,arrow-down"
                            }
                            Text {
                                x: 36
                                anchors.verticalCenter: parent.verticalCenter
                                text: group.info.name
                                color: Universal.foreground
                                font.pixelSize: 18
                                font.weight: Font.DemiBold
                            }
                            TapArea { anchors.fill: parent; onTapped: nav.toggleGroup(group.info.kind) }
                        }
                        Repeater {
                            model: nav.collapsed[group.info.kind] ? [] : group.info.items
                            delegate: Item {          // CalendarListItem
                                id: calRow
                                readonly property var c: modelData
                                width: group.width
                                height: c.error ? 56 : 44
                                Rectangle {           // the check box in the calendar's colour
                                    id: box
                                    x: 36
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.verticalCenterOffset: calRow.c.error ? -6 : 0
                                    width: 20
                                    height: 20
                                    color: calRow.c.checked ? calRow.c.color : "transparent"
                                    border.width: 2
                                    border.color: calRow.c.color
                                    Glyph {
                                        anchors.centerIn: parent
                                        visible: calRow.c.checked
                                        size: 12
                                        name: "checkmark,dialog-ok"
                                        color: "#ffffff"
                                    }
                                }
                                Text {
                                    id: calName
                                    x: box.x + box.width + 12
                                    width: parent.width - x - 12
                                    anchors.verticalCenter: box.verticalCenter
                                    text: calRow.c.name
                                    color: Universal.foreground
                                    font.pixelSize: 15
                                    elide: Text.ElideRight
                                }
                                Text {
                                    visible: calRow.c.error !== undefined && calRow.c.error !== ""
                                    x: calName.x
                                    anchors.top: calName.bottom
                                    width: calName.width
                                    text: calRow.c.error || ""
                                    color: Universal.baseMediumColor
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                }
                                TapArea {
                                    anchors.fill: parent
                                    onTapped: cal.setChecked(calRow.c.id, !calRow.c.checked)
                                    onHeld: nav.calendarHeld(calRow.c)
                                }
                            }
                        }
                    }
                }
                Item {
                    width: listCol.width
                    height: 48
                    Row {
                        x: 14
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 12
                        Glyph { size: 16; name: "list-add" }
                        Text { text: "Add calendars"; color: Universal.foreground; font.pixelSize: 15 }
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: { nav.closeRequested(); win.openAddCalendars() }
                    }
                }
                Text {
                    x: 14
                    width: listCol.width - 28
                    topPadding: 4
                    text: "Hold a calendar to change its colour or name."
                    color: Universal.baseMediumColor
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
            }
        }

        Rectangle {
            id: bottomRow
            y: parent.height - height
            width: parent.width
            height: 48
            color: Universal.chromeMediumColor
            Row {
                anchors.fill: parent
                Repeater {
                    model: [{icon: "mail-message,mail-unread", app: "lumia-mail", text: "Mail"},
                            {icon: "view-pim-contacts,im-user", app: "lumia-people", text: "People"},
                            {icon: "configure,settings-configure", app: "", text: "Settings"}]
                    delegate: Item {
                        width: bottomRow.width / 3
                        height: 48
                        opacity: modelData.app === "" || cal.hasApp(modelData.app) ? 1 : 0.4
                        Glyph { anchors.centerIn: parent; size: 20; name: modelData.icon }
                        TapArea {
                            anchors.fill: parent
                            onTapped: {
                                if (modelData.app === "") {
                                    nav.closeRequested()
                                    win.openSettings()
                                } else if (cal.hasApp(modelData.app)) {
                                    cal.launch(modelData.app)
                                    nav.closeRequested()
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
