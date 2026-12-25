// The Glance screen settings (glancescreen.appx: MainPage, its strings in resources.pri): Mode, Always show glance
// screen when charging, Content (Date, Notification icons, Detailed app status), Night mode with its start and end
// times. The phone's Background photo and glance apps are left out; Double-tap to wake (the phone's Touch settings)
// is here instead.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: sp
    objectName: "settings"
    readonly property var s: glance.settings
    property alias modeBox: modeBox
    function toEnd() { flick.contentY = Math.max(0, flick.contentHeight - flick.height) }
    function toTop() { flick.contentY = 0 }

    Rectangle {
        anchors.fill: parent
        color: Universal.background
    }
    PageHeader {
        id: head
        width: parent.width
        text: "Glance screen"
        large: true
    }
    Banner {
        id: banner
        anchors.top: head.bottom
        text: glance.daemonStatus
    }
    Flickable {
        id: flick
        anchors.top: banner.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        contentHeight: col.height + 24
        clip: true
        Column {
            id: col
            x: 12
            width: parent.width - 24
            spacing: 4

            Heading { text: "Mode" }
            Text {
                width: parent.width
                text: "Show the time and notifications in standby for the selected period."
                color: Universal.baseMediumColor
                wrapMode: Text.Wrap
                font.pixelSize: 13
            }
            ComboBox {
                id: modeBox
                width: parent.width
                readonly property var keys: ["off", "30s", "15m", "always"]
                model: ["Off", "30 seconds", "15 minutes", "Always on"]
                currentIndex: Math.max(0, keys.indexOf(sp.s.mode))
                onActivated: function (i) { glance.setOption("mode", keys[i]) }
            }
            ToggleRow {
                text: "Always show glance screen when charging"
                checked: sp.s.charging
                onToggled: function (on) { glance.setOption("charging", on) }
            }

            Heading { text: "Content" }
            ToggleRow {
                text: "Date"
                checked: sp.s.date
                onToggled: function (on) { glance.setOption("date", on) }
            }
            ToggleRow {
                text: "Notification icons"
                caption: "One icon for each app with notifications you haven't seen, and how many."
                checked: sp.s.icons
                onToggled: function (on) { glance.setOption("icons", on) }
            }
            Text {
                topPadding: 8
                text: "Detailed app status"
                color: Universal.foreground
                font.pixelSize: 15
            }
            ComboBox {
                width: parent.width
                readonly property var keys: ["off", "title", "detailed"]
                model: ["Off", "Title only", "Detailed"]
                currentIndex: Math.max(0, keys.indexOf(sp.s.detail))
                onActivated: function (i) { glance.setOption("detail", keys[i]) }
            }
            Text {
                width: parent.width
                text: "Shows the newest notification."
                color: Universal.baseMediumColor
                wrapMode: Text.Wrap
                font.pixelSize: 13
            }

            Heading { text: "Night mode" }
            ComboBox {
                width: parent.width
                readonly property var keys: ["off", "red", "green", "blue", "hide"]
                model: ["Off", "Red", "Green", "Blue", "Hide glance screen"]
                currentIndex: Math.max(0, keys.indexOf(sp.s.night))
                onActivated: function (i) { glance.setOption("night", keys[i]) }
            }
            Text {
                width: parent.width
                visible: sp.s.night !== "off"
                text: (sp.s.night === "hide" ? "Hides glance screen during the set time range."
                                             : "Dims glance screen during the set time range.")
                      + " Night mode overrides charging settings."
                color: Universal.baseMediumColor
                wrapMode: Text.Wrap
                font.pixelSize: 13
            }
            Repeater {
                model: sp.s.night !== "off" ? [["nightStart", "Start time"], ["nightEnd", "End time"]] : []
                Item {
                    width: col.width
                    height: 54
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            text: modelData[1]
                            color: Universal.foreground
                            font.pixelSize: 15
                        }
                        Text {
                            text: glance.minuteText(sp.s[modelData[0]])
                            color: Universal.accent
                            font.pixelSize: 17
                        }
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: win.pickTime(modelData[0])
                    }
                }
            }

            Heading { text: "Wake up" }
            ToggleRow {
                text: "Double-tap to wake up the phone"
                caption: "Otherwise the power button wakes it."
                checked: sp.s.doubleTap
                onToggled: function (on) { glance.setOption("doubleTap", on) }
            }
            Text {
                width: parent.width
                topPadding: 18
                text: "The glance screen shows when the screen goes off: with the power button, or after the time "
                      + "set in System Settings, Power Management. Notifications are the desktop's, as Plasma "
                      + "shows them."
                color: Universal.baseMediumColor
                wrapMode: Text.Wrap
                font.pixelSize: 13
            }
        }
    }
}
