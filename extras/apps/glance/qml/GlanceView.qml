// The glance: the time, the date, the battery, the newest notification and one icon per app with its count, in one
// colour on black (NlpmService's layout: the clock, a row of status icons, an app's details, a row of notification
// icons at the bottom). Unlit pixels cost nothing on the phone's OLED panel, so everything else stays black.
import QtQuick 2.15
import Metro 1.0

Item {
    id: v
    property bool running: true                 // the clock ticks
    property date now: new Date()
    readonly property color fg: glance.color
    readonly property var s: glance.settings
    readonly property var note: glance.latest

    Rectangle {
        anchors.fill: parent
        color: "black"
    }
    Timer {
        interval: 5000
        repeat: true
        running: v.running
        triggeredOnStart: true
        onTriggered: v.now = new Date()
    }

    Column {
        id: block
        width: Math.min(v.width - 48, 312)
        x: Math.round((v.width - width) / 2) + glance.shiftX
        y: Math.round(v.height * (v.width > v.height ? 0.08 : 0.18)) + glance.shiftY
        spacing: 2

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 6
            Text {
                id: clock
                text: Qt.formatTime(v.now, glance.timeFormat)
                color: v.fg
                font.family: "Noto Sans"
                font.weight: Font.Light
                font.pixelSize: 88
            }
            Text {
                visible: glance.clock12
                anchors.baseline: clock.baseline
                text: v.now.getHours() < 12 ? Qt.locale().amText : Qt.locale().pmText
                color: v.fg
                opacity: 0.85
                font.family: "Noto Sans"
                font.weight: Font.Light
                font.pixelSize: 22
            }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: v.s.date
            text: v.now.toLocaleDateString(Qt.locale(), "dddd, MMMM d")
            color: v.fg
            opacity: 0.85
            font.family: "Noto Sans"
            font.pixelSize: 20
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: glance.battery.percent >= 0
            topPadding: 8
            spacing: 4
            Glyph {
                anchors.verticalCenter: parent.verticalCenter
                name: glance.battery.icon
                color: v.fg
                opacity: 0.85
                size: 16
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: glance.battery.percent + "%"
                color: v.fg
                opacity: 0.85
                font.family: "Noto Sans"
                font.pixelSize: 15
            }
        }
        Item {
            width: 1
            height: 28
        }
        Column {                                // Detailed app status: the newest notification
            width: parent.width
            visible: v.s.detail !== "off" && v.note.app !== undefined
            spacing: 3
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 6
                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    name: v.note.icon || "notifications"
                    color: v.fg
                    opacity: 0.85
                    size: 16
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: v.note.app || ""
                    color: v.fg
                    opacity: 0.85
                    font.family: "Noto Sans"
                    font.weight: Font.DemiBold
                    font.pixelSize: 14
                }
            }
            Text {
                width: parent.width
                text: v.note.summary || ""
                color: v.fg
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
                font.family: "Noto Sans"
                font.pixelSize: 18
            }
            Text {
                width: parent.width
                visible: v.s.detail === "detailed" && !!v.note.body
                text: v.note.body || ""
                color: v.fg
                opacity: 0.8
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
                font.family: "Noto Sans"
                font.pixelSize: 15
            }
        }
    }

    Row {                                       // Notification icons: one per app, with its count
        visible: v.s.icons && glance.groups.length > 0
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.horizontalCenterOffset: glance.shiftX
        y: Math.round(v.height * (v.width > v.height ? 0.78 : 0.8)) + Math.round(glance.shiftY / 2)
        spacing: 22
        Repeater {
            model: glance.groups
            Row {
                spacing: 5
                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    name: modelData.icon
                    color: v.fg
                    size: 26
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData.count
                    color: v.fg
                    font.family: "Noto Sans"
                    font.weight: Font.Light
                    font.pixelSize: 20
                }
            }
        }
    }
}
