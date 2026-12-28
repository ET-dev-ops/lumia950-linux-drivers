// Year (Year / YearMonth in a scroll viewer): the twelve months as small months, three to a row, the current
// month's name in the accent. A tap on a month opens it in Month.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Flickable {
    id: year
    objectName: "year"
    readonly property int y0: win.day.getFullYear()
    readonly property real cellW: (width - 16) / 3
    contentHeight: grid.height + 16
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollIndicator.vertical: ScrollIndicator {}

    Grid {
        id: grid
        x: 4
        y: 4
        columns: 3
        spacing: 4
        Repeater {
            model: 12
            delegate: Item {
                id: monthCell
                readonly property var first: new Date(year.y0, index, 1)
                readonly property bool current: year.y0 === win.today.getFullYear() && index === win.today.getMonth()
                width: year.cellW
                height: monthName.height + mm.height + 6
                Text {
                    id: monthName
                    x: 2
                    text: Qt.locale().monthName(index)
                    color: monthCell.current ? Universal.accent : Universal.foreground
                    font.pixelSize: 15
                }
                MiniMonth {
                    id: mm
                    y: monthName.height + 2
                    width: parent.width
                    month: monthCell.first
                    compact: true
                    showWeekNumbers: false
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: {
                        win.day = monthCell.first
                        win.setView("month")
                    }
                }
            }
        }
    }
}
