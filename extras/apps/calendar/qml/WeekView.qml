// Week in portrait (ClassicPortraitWeek / ClassicPortraitWeekAppointment): the seven days in two columns of four
// cells, each with its day and its events (a 10 px colour column, the time, the subject, 13 px), and a mini month
// in the eighth cell with the week shaded. A tap on a day opens it in Day; a sideways swipe changes the week.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: week
    objectName: "week"
    readonly property var start: win.weekStart(win.day)
    property var cols: cal.version >= 0 ? cal.dayColumns(win.sec(start), 7) : []
    readonly property real cellW: (width - 12) / 2
    readonly property real cellH: (height - 8) / 4

    Grid {
        x: 4
        y: 4
        columns: 2
        spacing: 4
        Repeater {
            model: 7
            delegate: Rectangle {
                id: cell
                readonly property var date: win.addDays(week.start, index)
                readonly property bool isToday: win.sameDay(date, win.today)
                readonly property var items: week.cols.length > index ? week.cols[index].allDay.concat(week.cols[index].timed)
                                                                      : []
                width: week.cellW
                height: week.cellH
                color: Universal.chromeLowColor
                border.width: isToday ? 2 : 0
                border.color: Universal.accent
                clip: true
                Text {
                    id: dayName
                    x: 6
                    y: 4
                    width: parent.width - 12
                    text: Qt.formatDate(cell.date, "dddd d")
                    color: cell.isToday ? Universal.accent : Universal.foreground
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
                Column {
                    x: 0
                    y: dayName.y + dayName.height + 4
                    width: parent.width
                    spacing: 2
                    Repeater {
                        model: cell.items
                        delegate: Row {
                            width: cell.width
                            height: 18
                            spacing: 4
                            Rectangle { width: 10; height: 16; color: modelData.color }
                            Text {
                                visible: !modelData.allDay
                                text: modelData.allDay ? "" : win.timeText(Math.max(modelData.start, win.sec(cell.date)))
                                color: Universal.baseMediumColor
                                font.pixelSize: 13
                            }
                            Text {
                                width: cell.width - x - 4
                                text: modelData.title
                                color: Universal.foreground
                                font.pixelSize: 13
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: { win.day = cell.date; win.setView("day") }
                }
            }
        }
        Item {                                  // the eighth cell: the mini month with this week shaded
            width: week.cellW
            height: week.cellH
            MiniMonth {
                anchors.centerIn: parent
                width: Math.min(parent.width, (parent.height - 26) * 7 / 6)
                month: week.start
                compact: false
                showWeekNumbers: false
                highlightFrom: week.start
                highlightTo: win.addDays(week.start, 6)
                onPicked: function (d) { win.day = d }
            }
        }
    }

    DragHandler {
        target: null
        yAxis.enabled: false
        onActiveChanged: if (!active && Math.abs(translation.x) > 60) win.step(translation.x < 0 ? 1 : -1)
    }
}
