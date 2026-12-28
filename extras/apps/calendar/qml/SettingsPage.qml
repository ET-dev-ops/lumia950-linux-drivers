// Calendar settings (CalendarSettings): First day of week, Week numbers, Working hours (shaded outside in Day
// and 3 days) and the reminder new events get.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "settings"
    readonly property var dayChoices: [-1, 0, 1, 6]

    PageHeader {
        id: header
        width: parent.width
        text: "Calendar settings"
        large: true
        back: true
        onBackClicked: win.back()
    }
    Flickable {
        y: header.height
        width: parent.width
        height: parent.height - y
        contentHeight: col.height + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: col
            x: 12
            width: parent.width - 24
            spacing: 6

            Label { text: "First day of week"; topPadding: 8; font.pixelSize: 15 }
            ComboBox {
                width: parent.width
                model: ["Your region's (" + Qt.locale().dayName(Qt.locale().firstDayOfWeek % 7) + ")",
                        Qt.locale().dayName(0), Qt.locale().dayName(1), Qt.locale().dayName(6)]
                currentIndex: Math.max(0, page.dayChoices.indexOf(cal.setting("firstDay", -1)))
                onActivated: function (i) { cal.setSetting("firstDay", page.dayChoices[i]) }
            }

            Switch {
                text: "Week numbers"
                checked: win.weekNumbers
                onToggled: cal.setSetting("weekNumbers", checked)
            }

            Label { text: "Working hours"; topPadding: 8; font.pixelSize: 15 }
            Row {
                spacing: 8
                ComboBox {
                    width: (col.width - 40) / 2
                    model: 24
                    displayText: win.hourText(currentIndex)
                    delegate: ItemDelegate { width: parent ? parent.width : 100; text: win.hourText(index) }
                    currentIndex: win.workStart
                    onActivated: function (i) { cal.setSetting("workStart", Math.min(i, win.workEnd - 1)) }
                }
                Label { text: "to"; anchors.verticalCenter: parent.verticalCenter }
                ComboBox {
                    width: (col.width - 40) / 2
                    model: 24
                    displayText: win.hourText(currentIndex)
                    delegate: ItemDelegate { width: parent ? parent.width : 100; text: win.hourText(index) }
                    currentIndex: win.workEnd
                    onActivated: function (i) { cal.setSetting("workEnd", Math.max(i, win.workStart + 1)) }
                }
            }

            Label { text: "Reminder for new events"; topPadding: 8; font.pixelSize: 15 }
            ComboBox {
                width: parent.width
                textRole: "text"
                model: cal.reminderChoices
                property int value: cal.setting("defaultReminder", 15)
                currentIndex: {
                    for (var i = 0; i < model.length; i++)
                        if (model[i].minutes === value)
                            return i
                    return 0
                }
                displayText: value < 0 ? "None" : cal.reminderText(value)
                onActivated: function (i) {
                    value = model[i].minutes
                    cal.setSetting("defaultReminder", model[i].minutes)
                }
            }

            Text {
                width: parent.width
                topPadding: 16
                wrapMode: Text.Wrap
                color: Universal.baseMediumColor
                font.pixelSize: 13
                text: "Reminders show as notifications, also when Calendar is closed. Calendars on this phone are " +
                      "kept in ~/.local/share/lumia-calendar as .ics files."
            }
        }
    }
}
