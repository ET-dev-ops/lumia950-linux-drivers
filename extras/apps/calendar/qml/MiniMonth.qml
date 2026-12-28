// A small month (MiniCalendar / MiniCalendarHeader / MiniCalendarDay): optional header with the month and the
// previous / next month buttons, the day-of-week letters (10 px), the days, today in the accent, the chosen day
// outlined, and with `dots` a dot under each day that has events (the density indicator row).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: mm
    property var month: new Date()          // any day in the month shown
    property var selected: null
    property var highlightFrom: null        // a range to shade (the week view's week)
    property var highlightTo: null
    property bool showHeader: false
    property bool dots: false
    property bool compact: false            // the year view: small, no header row of its own
    property bool showWeekNumbers: win.weekNumbers
    signal picked(var d)
    signal headerTapped()

    readonly property var first: new Date(month.getFullYear(), month.getMonth(), 1)
    readonly property var gridStart: win.addDays(first, -((first.getDay() - win.firstDay + 7) % 7))
    readonly property real cellW: (width - (showWeekNumbers ? weekCol : 0)) / 7
    readonly property real cellH: compact ? cellW : Math.min(34, cellW)
    readonly property real weekCol: compact ? 0 : 24
    readonly property int lead: (first.getDay() - win.firstDay + 7) % 7
    readonly property int monthDays: new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate()
    readonly property int rows: compact ? 6 : Math.ceil((lead + monthDays) / 7)
    property var busy: ({})
    height: (showHeader ? 40 : 0) + (compact ? 0 : 20) + rows * cellH + 4

    function refreshBusy() {
        if (!dots) { busy = []; return }
        var b = cal.busyDays(win.sec(gridStart), win.sec(win.addDays(gridStart, rows * 7)))
        var m = {}
        for (var i = 0; i < b.length; i++)
            m[b[i]] = true
        busy = m
    }
    onMonthChanged: refreshBusy()
    onDotsChanged: refreshBusy()
    Component.onCompleted: refreshBusy()
    Connections {
        target: cal
        function onChanged() { mm.refreshBusy() }
    }

    Item {
        id: head
        visible: mm.showHeader
        width: parent.width
        height: mm.showHeader ? 40 : 0
        Text {
            x: 4
            anchors.verticalCenter: parent.verticalCenter
            text: Qt.formatDate(mm.month, "MMMM yyyy")
            color: Universal.foreground
            font.pixelSize: 15
            font.weight: Font.DemiBold
            TapArea { anchors.fill: parent; wash: false; onTapped: mm.headerTapped() }
        }
        Row {
            anchors.right: parent.right
            height: parent.height
            Item {
                width: 40
                height: 40
                Glyph { anchors.centerIn: parent; size: 14; name: "go-up,arrow-up" }
                TapArea { anchors.fill: parent; onTapped: mm.month = win.addMonths(mm.first, -1) }
            }
            Item {
                width: 40
                height: 40
                Glyph { anchors.centerIn: parent; size: 14; name: "go-down,arrow-down" }
                TapArea { anchors.fill: parent; onTapped: mm.month = win.addMonths(mm.first, 1) }
            }
        }
    }
    Row {                                   // the day-of-week letters
        id: dow
        y: head.height
        x: mm.showWeekNumbers ? mm.weekCol : 0
        visible: !mm.compact
        Repeater {
            model: 7
            delegate: Text {
                width: mm.cellW
                height: 20
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                text: win.shortDay((win.firstDay + index) % 7).substring(0, 2)
                color: Universal.baseMediumColor
                font.pixelSize: 10
            }
        }
    }
    Repeater {                              // week numbers
        model: mm.showWeekNumbers ? mm.rows : 0
        delegate: Text {
            y: head.height + 20 + index * mm.cellH
            width: mm.weekCol
            height: mm.cellH
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            text: win.isoWeek(win.addDays(mm.gridStart, index * 7 + 3))
            color: Universal.baseMediumColor
            font.pixelSize: 10
        }
    }
    Grid {
        id: days
        y: head.height + (mm.compact ? 0 : 20)
        x: mm.showWeekNumbers ? mm.weekCol : 0
        columns: 7
        Repeater {
            model: mm.rows * 7
            delegate: Item {
                id: cell
                readonly property var date: win.addDays(mm.gridStart, index)
                readonly property bool inMonth: date.getMonth() === mm.first.getMonth()
                readonly property bool isToday: win.sameDay(date, win.today)
                readonly property bool isSel: mm.selected !== null && win.sameDay(date, mm.selected)
                readonly property bool shaded: mm.highlightFrom !== null && date >= mm.highlightFrom &&
                                               date <= mm.highlightTo
                width: mm.cellW
                height: mm.cellH
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    visible: cell.shaded && !cell.isToday
                    color: Universal.listLowColor
                }
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    visible: cell.isToday && (cell.inMonth || !mm.compact)
                    color: Universal.accent
                }
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    visible: cell.isSel && !cell.isToday
                    color: "transparent"
                    border.width: 2
                    border.color: Universal.accent
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.verticalCenterOffset: mm.dots ? -2 : 0
                    visible: cell.inMonth || !mm.compact
                    text: cell.date.getDate()
                    color: cell.isToday ? "#ffffff" : cell.inMonth ? Universal.foreground : Universal.baseLowColor
                    font.pixelSize: mm.compact ? 9 : mm.cellW < 26 ? 10 : 13
                }
                Rectangle {
                    visible: mm.dots && mm.busy[win.sec(cell.date)] === true
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 4
                    width: 4
                    height: 4
                    radius: 2
                    color: cell.isToday ? "#ffffff" : Universal.baseMediumColor
                }
                TapArea {
                    anchors.fill: parent
                    wash: !mm.compact
                    enabled: !mm.compact
                    onTapped: mm.picked(cell.date)
                }
            }
        }
    }
}
