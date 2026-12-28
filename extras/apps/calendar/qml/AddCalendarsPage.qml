// Add calendars: a new calendar on this phone (a name and a colour), or a subscription to a calendar on the web
// by its iCal address (read-only, refreshed every few hours), e.g. Google Calendar's "Secret address in iCal
// format" or an Outlook.com calendar published as ICS. (The phone's own app adds accounts here; ours has none.)
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "addCalendars"
    property string color: cal.colors[cal.calendars.length % cal.colors.length]

    PageHeader {
        id: header
        width: parent.width
        text: "Add calendars"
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
            spacing: 8

            Label { text: "A calendar on this phone"; font.pixelSize: 18; topPadding: 4 }
            TextField {
                id: nameField
                width: parent.width
                placeholderText: "Name, e.g. Family"
            }
            Grid {
                columns: 6
                spacing: 2
                Repeater {
                    model: cal.colors
                    delegate: Rectangle {
                        width: (col.width - 10) / 6
                        height: 30
                        color: modelData
                        Glyph {
                            anchors.centerIn: parent
                            visible: page.color === modelData
                            size: 14
                            name: "checkmark,dialog-ok"
                            color: "#ffffff"
                        }
                        TapArea { anchors.fill: parent; onTapped: page.color = modelData }
                    }
                }
            }
            Button {
                text: "Add"
                enabled: nameField.text.trim() !== ""
                onClicked: {
                    cal.addCalendar(nameField.text, page.color)
                    win.toast(nameField.text.trim() + " added.")
                    nameField.text = ""
                    win.back()
                }
            }

            Rectangle { width: parent.width; height: 1; color: Universal.baseLowColor }
            Label { text: "Subscribe to a calendar on the web"; font.pixelSize: 18; topPadding: 8 }
            TextField {
                id: urlField
                width: parent.width
                placeholderText: "https://... or webcal://... (.ics)"
                inputMethodHints: Qt.ImhUrlCharactersOnly | Qt.ImhNoAutoUppercase
            }
            TextField {
                id: subName
                width: parent.width
                placeholderText: "Name (optional)"
            }
            Label {
                id: subError
                visible: text !== ""
                width: parent.width
                color: "#e81123"
                wrapMode: Text.Wrap
                text: ""
            }
            Button {
                text: "Subscribe"
                enabled: urlField.text.trim() !== ""
                onClicked: {
                    var err = cal.subscribe(urlField.text, subName.text)
                    subError.text = err
                    if (err === "") {
                        win.toast("Downloading the calendar...")
                        win.back()
                    }
                }
            }
            Text {
                width: parent.width
                topPadding: 8
                wrapMode: Text.Wrap
                color: Universal.baseMediumColor
                font.pixelSize: 13
                text: "Google Calendar: on a computer, open the calendar's Settings and copy \"Secret address in " +
                      "iCal format\".\nOutlook.com: Settings, Calendar, Shared calendars, Publish a calendar, " +
                      "then copy the ICS link.\nSubscribed calendars are read-only here and refresh every 3 hours " +
                      "while Calendar is open."
            }
        }
    }
}
