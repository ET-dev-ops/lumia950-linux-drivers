// Month (Month: a day-of-week header row, six week rows, a week number column when on, seven day columns): each
// day with its number and up to two events as small bars in their calendars' colours; today in the accent. A tap
// chooses a day, whose events show under the grid; a second tap opens it in Day. A sideways swipe changes month.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: month
    objectName: "month"
    property var chosen: win.day
    readonly property var cells: cal.version >= 0 ? cal.monthCells(win.day.getFullYear(), win.day.getMonth() + 1,
                                                                    win.firstDay) : []
    readonly property real weekCol: win.weekNumbers ? 22 : 0
    readonly property real cellW: (width - weekCol) / 7
    readonly property real cellH: Math.max(44, Math.min(64, (height * 0.62 - 20) / 6))
    readonly property var chosenItems: {
        var a = cal.version >= 0 ? cal.agenda(win.sec(chosen), 1, 0) : []
        return a.length ? a[0].items : []
    }
    Connections {
        target: win
        function onDayChanged() { month.chosen = win.day }
    }

    Row {
        id: dow
        x: month.weekCol
        Repeater {
            model: 7
            delegate: Text {
                width: month.cellW
                height: 20
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                text: win.shortDay((win.firstDay + index) % 7)
                color: Universal.baseMediumColor
                font.pixelSize: 10
            }
        }
    }
    Repeater {
        model: win.weekNumbers ? 6 : 0
        delegate: Text {
            y: 20 + index * month.cellH
            width: month.weekCol
            height: 16
            horizontalAlignment: Text.AlignHCenter
            text: month.cells.length ? win.isoWeek(win.dateOf(month.cells[index * 7 + 3].day)) : ""
            color: Universal.baseMediumColor
            font.pixelSize: 10
        }
    }
    Grid {
        id: gridBox
        x: month.weekCol
        y: 20
        columns: 7
        Repeater {
            model: month.cells
            delegate: Item {
                id: cell
                readonly property bool isToday: modelData.day === win.sec(win.today)
                readonly property bool isChosen: modelData.day === win.sec(month.chosen)
                width: month.cellW
                height: month.cellH
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 0.5
                    color: modelData.inMonth ? Universal.chromeLowColor : "transparent"
                    border.width: cell.isChosen ? 2 : 0
                    border.color: Universal.accent
                }
                Rectangle {
                    x: 3
                    y: 3
                    width: 20
                    height: 18
                    visible: cell.isToday
                    color: Universal.accent
                }
                Text {
                    x: 3
                    y: 3
                    width: 20
                    height: 18
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    text: modelData.num
                    color: cell.isToday ? "#ffffff" : modelData.inMonth ? Universal.foreground : Universal.baseLowColor
                    font.pixelSize: 13
                }
                Column {
                    x: 2
                    y: 23
                    width: parent.width - 4
                    spacing: 1
                    Repeater {
                        model: modelData.items.slice(0, cell.height > 56 ? 2 : 1)
                        delegate: Rectangle {
                            width: parent.width
                            height: 13
                            color: modelData.allDay ? modelData.color : "transparent"
                            Rectangle { visible: !modelData.allDay; width: 3; height: parent.height; color: modelData.color }
                            Text {
                                x: modelData.allDay ? 2 : 5
                                width: parent.width - x - 1
                                anchors.verticalCenter: parent.verticalCenter
                                text: modelData.title
                                color: modelData.allDay ? "#ffffff" : Universal.foreground
                                font.pixelSize: 10
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
                Text {
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: 2
                    visible: modelData.count > (cell.height > 56 ? 2 : 1)
                    text: "+" + (modelData.count - (cell.height > 56 ? 2 : 1))
                    color: Universal.baseMediumColor
                    font.pixelSize: 10
                }
                TapArea {
                    anchors.fill: parent
                    wash: false
                    onTapped: {
                        var d = win.dateOf(modelData.day)
                        if (cell.isChosen) {
                            win.day = d
                            win.setView("day")
                        } else if (!modelData.inMonth) {
                            win.day = d
                        } else {
                            month.chosen = d
                        }
                    }
                }
            }
        }
    }

    // the chosen day's events
    Rectangle {
        id: sep
        y: gridBox.y + gridBox.height + 4
        width: parent.width
        height: 1
        color: Universal.baseLowColor
    }
    Text {
        id: chosenLabel
        x: 12
        y: sep.y + 8
        text: win.dayLabel(win.sec(month.chosen))
        color: win.sameDay(month.chosen, win.today) ? Universal.accent : Universal.foreground
        font.pixelSize: 15
    }
    ListView {
        id: dayList
        y: chosenLabel.y + chosenLabel.height + 4
        width: parent.width
        height: parent.height - y
        clip: true
        model: month.chosenItems
        boundsBehavior: Flickable.StopAtBounds
        delegate: Item {
            width: ListView.view.width
            height: 40
            Text {
                x: 12
                width: 64
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.allDay ? "All day" : win.timeText(modelData.start)
                color: Universal.baseMediumColor
                font.pixelSize: 13
                elide: Text.ElideRight
            }
            Rectangle { x: 80; y: 6; width: 4; height: parent.height - 12; color: modelData.color }
            Text {
                x: 92
                width: parent.width - x - 12
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.title + (modelData.location ? "  ·  " + modelData.location : "")
                color: Universal.foreground
                font.pixelSize: 15
                elide: Text.ElideRight
            }
            TapArea { anchors.fill: parent; onTapped: win.openEvent(modelData.key) }
        }
        EmptyText {
            y: 4
            visible: dayList.count === 0
            text: "Nothing planned"
            font.pixelSize: 13
        }
    }

    DragHandler {
        target: null
        yAxis.enabled: false
        onActiveChanged: if (!active && Math.abs(translation.x) > 60) win.step(translation.x < 0 ? 1 : -1)
    }
}
