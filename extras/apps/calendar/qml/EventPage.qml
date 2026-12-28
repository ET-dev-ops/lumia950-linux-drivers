// An event (SmallItemDetailsView): the calendar's colour, the subject, then rows with an icon each: the time
// (15 px) with its repeat line, the location, the reminder, the calendar, the organizer; the notes below.
// The command bar: Edit and Delete (not for a subscribed, read-only calendar).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "event"
    property string key
    property var ev: ({})
    function load() {
        var e = cal.event(key)
        if (!e.key) {                          // gone (deleted elsewhere)
            if (StackView.status === StackView.Active)
                stack.pop()
            return
        }
        ev = e
    }
    Component.onCompleted: load()
    Connections {
        target: cal
        function onChanged() { page.load() }
    }
    function edit() {
        if (ev.recurring)
            win.askScope(key, "edit", function (scope) { win.editEvent(page.key, scope) })
        else
            win.editEvent(key, "all")
    }

    Rectangle { width: 6; height: parent.height - bar.height; color: page.ev.color || Universal.accent }
    PageHeader {
        id: header
        x: 6
        width: parent.width - 6
        text: "Calendar"
        back: true
        onBackClicked: win.back()
    }
    Flickable {
        y: header.height
        x: 6
        width: parent.width - 6
        height: parent.height - y - bar.height
        contentHeight: body.height + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollIndicator.vertical: ScrollIndicator {}
        Column {
            id: body
            x: 14
            width: parent.width - 34
            spacing: 14
            Text {
                width: parent.width
                text: page.ev.title || ""
                color: Universal.foreground
                font.pixelSize: 28
                font.weight: Font.Light
                wrapMode: Text.Wrap
            }
            DetailRow {
                icon: "clock,chronometer"
                text: page.ev.start !== undefined ? win.rangeText(page.ev) : ""
                sub: page.ev.repeat || ""
                subIcon: page.ev.repeat ? "appointment-recurring,view-refresh" : ""
            }
            DetailRow {
                visible: !!page.ev.location
                icon: "map-flat,find-location"
                text: page.ev.location || ""
                link: true
                onClicked: lumia.openExternally("https://www.openstreetmap.org/search?query=" +
                                                encodeURIComponent(page.ev.location))
            }
            DetailRow {
                icon: "notifications,appointment-reminder"
                text: page.ev.reminder >= 0 ? "Reminder: " + page.ev.reminderText : "No reminder"
            }
            DetailRow {
                icon: "view-calendar"
                text: (page.ev.calendarName || "") + (page.ev.readOnly ? "  (read-only)" : "")
                swatch: page.ev.color || ""
            }
            DetailRow {
                visible: !!page.ev.organizer
                icon: "im-user,view-pim-contacts"
                text: "Organizer: " + (page.ev.organizer || "")
            }
            Rectangle { visible: !!page.ev.notes; width: parent.width; height: 1; color: Universal.baseLowColor }
            Text {
                visible: !!page.ev.notes
                width: parent.width
                text: page.ev.notes || ""
                color: Universal.foreground
                font.pixelSize: 15
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
        }
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        more: false
        AppBarButton {
            objectName: "editButton"
            visible: !page.ev.readOnly
            icon: "document-edit,edit-entry"
            text: "Edit"
            onClicked: page.edit()
        }
        AppBarButton {
            visible: !page.ev.readOnly
            icon: "edit-delete,delete"
            text: "Delete"
            onClicked: win.deleteEvent(page.key, page.ev.recurring, page.ev.title)
        }
    }
}
