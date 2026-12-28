// Day and 3 days (Day / DayHeader / Timebar / Appointment / CurrentTimeIndicator): the day's date (21 px) and a
// second line, the all-day row, then the hours with each event as a block in its calendar's colour (overlapping
// events side by side), the hours outside working hours shaded, and the current time as an accent line.
// A tap on an empty hour starts a new event there; a sideways swipe goes to the next or previous days.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: grid
    objectName: "timegrid"
    property int days: win.view === "threeday" ? 3 : 1
    readonly property real hourH: 48
    readonly property real gutter: 48
    readonly property real colW: (width - gutter) / days
    property var cols: cal.version >= 0 ? cal.dayColumns(win.sec(win.day), days) : []
    readonly property int allDayRows: {
        var n = 0
        for (var i = 0; i < cols.length; i++)
            n = Math.max(n, cols[i].allDay.length)
        return Math.min(n, 3)
    }
    property real nowMin: 0
    function tick() {
        var d = new Date()
        nowMin = d.getHours() * 60 + d.getMinutes()
    }
    Timer { interval: 60000; running: true; repeat: true; triggeredOnStart: true; onTriggered: grid.tick() }
    function scrollToStart() {
        var h = win.sameDay(win.day, win.today) ? Math.max(0, new Date().getHours() - 1) : Math.max(0, win.workStart - 1)
        flick.contentY = Math.min(h * hourH, Math.max(0, flick.contentHeight - flick.height))
    }
    Component.onCompleted: scrollToStart()
    function secondLine() {                 // DayHeader's secondary date: Today / Tomorrow / Yesterday, or the year
        var l = win.dayLabel(win.sec(win.day))
        if (l === "Today" || l === "Tomorrow" || l === "Yesterday")
            return l
        return win.day.getFullYear() !== win.today.getFullYear() ? "" + win.day.getFullYear() : ""
    }
    Connections {
        target: win
        function onDayChanged() { grid.scrollToStart() }
    }

    // ---- the day header (one day: the date and a second line; several days: one label per column)
    Item {
        id: dayHeader
        width: parent.width
        height: grid.days === 1 ? 44 : 40
        Row {
            visible: grid.days === 1
            x: 12
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            Text {
                id: bigDate
                text: Qt.formatDate(win.day, "dddd, MMMM d")
                color: win.sameDay(win.day, win.today) ? Universal.accent : Universal.foreground
                font.pixelSize: 21
                font.weight: Font.Light
            }
            Text {
                anchors.baseline: bigDate.baseline
                text: grid.secondLine()
                color: Universal.baseMediumColor
                font.pixelSize: 13
            }
        }
        Repeater {
            model: grid.days > 1 ? grid.days : 0
            delegate: Item {
                readonly property var date: win.addDays(win.day, index)
                x: grid.gutter + index * grid.colW
                width: grid.colW
                height: dayHeader.height
                Text {
                    x: 6
                    anchors.verticalCenter: parent.verticalCenter
                    text: Qt.formatDate(parent.date, "ddd d")
                    color: win.sameDay(parent.date, win.today) ? Universal.accent : Universal.foreground
                    font.pixelSize: 15
                }
                TapArea {
                    anchors.fill: parent
                    wash: false
                    onTapped: { win.day = parent.date; win.setView("day") }
                }
            }
        }
    }

    // ---- all-day events
    Item {
        id: allDayRow
        y: dayHeader.height
        width: parent.width
        height: grid.allDayRows * 24 + (grid.allDayRows ? 4 : 0)
        Repeater {
            model: grid.cols
            delegate: Item {
                id: adCol
                readonly property var items: modelData.allDay
                x: grid.gutter + index * grid.colW
                width: grid.colW
                height: allDayRow.height
                Repeater {
                    model: adCol.items.length > 3 ? 2 : adCol.items.length
                    delegate: Rectangle {
                        y: index * 24
                        x: 1
                        width: adCol.width - 2
                        height: 22
                        color: adCol.items[index].color
                        Text {
                            x: 4
                            width: parent.width - 8
                            anchors.verticalCenter: parent.verticalCenter
                            text: adCol.items[index].title
                            color: "#ffffff"
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                        TapArea { anchors.fill: parent; onTapped: win.openEvent(adCol.items[index].key) }
                    }
                }
                Text {
                    visible: adCol.items.length > 3
                    y: 48
                    x: 4
                    height: 22
                    verticalAlignment: Text.AlignVCenter
                    text: "+%1 more".arg(adCol.items.length - 2)
                    color: Universal.baseMediumColor
                    font.pixelSize: 12
                    TapArea { anchors.fill: parent; onTapped: { win.day = win.dateOf(modelData.day); win.setView("agenda") } }
                }
            }
        }
        Text {
            visible: grid.allDayRows > 0
            x: 4
            width: grid.gutter - 8
            y: 4
            text: "All day"
            color: Universal.baseMediumColor
            font.pixelSize: 10
            wrapMode: Text.Wrap
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Universal.baseLowColor }
    }

    // ---- the hours
    Flickable {
        id: flick
        y: allDayRow.y + allDayRow.height
        width: parent.width
        height: parent.height - y
        contentHeight: 24 * grid.hourH + 8
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollIndicator.vertical: ScrollIndicator {}

        Item {
            id: hours
            width: flick.width
            height: flick.contentHeight
            Repeater {                         // shading outside working hours, the hour lines and labels
                model: 24
                delegate: Item {
                    y: index * grid.hourH
                    width: hours.width
                    height: grid.hourH
                    Rectangle {
                        x: grid.gutter
                        width: parent.width - grid.gutter
                        height: parent.height
                        visible: index < win.workStart || index >= win.workEnd
                        color: Universal.baseLowColor
                        opacity: 0.35
                    }
                    Rectangle { x: grid.gutter; width: parent.width - grid.gutter; height: 1; color: Universal.baseLowColor }
                    Text {
                        x: 4
                        y: 2
                        width: grid.gutter - 8
                        text: index === 0 ? "" : win.hourText(index)
                        color: Universal.baseMediumColor
                        font.pixelSize: 11
                    }
                }
            }
            MouseArea {                        // a tap on an empty hour: a new event there
                x: grid.gutter
                width: parent.width - grid.gutter
                height: parent.height
                onClicked: function (mouse) {
                    var c = Math.floor(mouse.x / grid.colW)
                    var h = Math.floor(mouse.y / grid.hourH)
                    win.newEvent(win.sec(win.addDays(win.day, c)) + h * 3600, false)
                }
            }
            Repeater {
                model: grid.cols
                delegate: Item {
                    id: dayCol
                    readonly property var timed: modelData.timed
                    readonly property bool isToday: modelData.day === win.sec(win.today)
                    x: grid.gutter + index * grid.colW
                    width: grid.colW
                    height: hours.height
                    Rectangle {
                        visible: grid.days > 1 && index > 0
                        width: 1
                        height: parent.height
                        color: Universal.baseLowColor
                    }
                    Repeater {
                        model: dayCol.timed
                        delegate: Item {
                            id: block
                            readonly property real slotW: (dayCol.width - 4) / modelData.cols
                            x: 2 + modelData.col * slotW
                            y: modelData.top / 60 * grid.hourH + 1
                            width: slotW - 2
                            height: Math.max(18, (modelData.bottom - modelData.top) / 60 * grid.hourH - 2)
                            clip: true
                            Rectangle { anchors.fill: parent; color: modelData.color; opacity: 0.35 }
                            Rectangle { width: 4; height: parent.height; color: modelData.color }
                            Column {
                                x: 8
                                y: 2
                                width: parent.width - 10
                                Text {
                                    width: parent.width
                                    text: modelData.title
                                    color: Universal.foreground
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                    maximumLineCount: block.height > 40 ? 2 : 1
                                    wrapMode: Text.Wrap
                                }
                                Text {
                                    width: parent.width
                                    visible: modelData.location !== "" && block.height > 44
                                    text: modelData.location
                                    color: Universal.baseMediumColor
                                    font.pixelSize: 12
                                    elide: Text.ElideRight
                                }
                            }
                            TapArea { anchors.fill: parent; onTapped: win.openEvent(modelData.key) }
                        }
                    }
                    Rectangle {                    // the current time
                        visible: dayCol.isToday
                        y: grid.nowMin / 60 * grid.hourH - 1
                        width: parent.width
                        height: 2
                        color: Universal.accent
                        Rectangle {
                            x: -4
                            anchors.verticalCenter: parent.verticalCenter
                            width: 8
                            height: 8
                            radius: 4
                            color: Universal.accent
                        }
                    }
                }
            }
        }
    }

    DragHandler {                              // a sideways swipe: the next or previous days
        id: swipe
        target: null
        yAxis.enabled: false
        onActiveChanged: {
            if (!active && Math.abs(translation.x) > 60)
                win.step(translation.x < 0 ? 1 : -1)
        }
    }
}
