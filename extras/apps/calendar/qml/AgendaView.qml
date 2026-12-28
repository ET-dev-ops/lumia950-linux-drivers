// Agenda (AgendaList / AgendaDay / AgendaAppointment): from the shown day on, each day with events under its
// label (15 px; today in the accent), each event as the time column (start, then its length), the calendar's
// colour bar and the subject with its location. Today shows even when it is empty. More days load at the end.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ListView {
    id: list
    objectName: "agenda"
    property int loaded: 0
    readonly property int chunk: 60
    model: ListModel { id: daysModel }
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollIndicator.vertical: ScrollIndicator {}

    function reload() {
        daysModel.clear()
        loaded = 0
        more()
        positionViewAtBeginning()
    }
    function more() {
        var t0 = win.sec(win.addDays(win.day, loaded))
        var days = cal.agenda(t0, chunk, win.sec(win.today))
        for (var i = 0; i < days.length; i++)
            daysModel.append({day: days[i].day, items: JSON.stringify(days[i].items)})
        loaded += chunk
    }
    Component.onCompleted: reload()
    Connections {
        target: win
        function onDayChanged() { list.reload() }
    }
    Connections {
        target: cal
        function onChanged() { list.reload() }
    }
    onAtYEndChanged: if (atYEnd && loaded < 730 && count > 0) more()

    footer: Item {
        width: list.width
        height: 64
        EmptyText {
            anchors.verticalCenter: parent.verticalCenter
            visible: list.count <= 1 && list.loaded >= list.chunk
            text: "Nothing else in the next %1 days.".arg(list.loaded)
        }
    }

    delegate: Column {
        id: dayBlock
        readonly property var events: JSON.parse(model.items)
        readonly property bool isToday: model.day === win.sec(win.today)
        readonly property real dayStart: model.day
        width: list.width
        Text {
            x: 12
            width: parent.width - 24
            topPadding: 14
            bottomPadding: 6
            text: win.dayLabel(model.day) + (dayBlock.isToday ? " · " + Qt.formatDate(win.today, "dddd, MMMM d") : "")
            color: dayBlock.isToday ? Universal.accent : Universal.foreground
            font.pixelSize: 15
            elide: Text.ElideRight
        }
        EmptyText {
            visible: dayBlock.events.length === 0
            text: "Nothing planned"
            font.pixelSize: 13
            bottomPadding: 8
        }
        Repeater {
            model: dayBlock.events
            delegate: Item {
                id: row
                width: list.width
                height: Math.max(48, textCol.height + 12)
                opacity: modelData.end * 1000 < Date.now() ? 0.55 : 1
                Column {
                    id: timeCol
                    x: 12
                    y: 6
                    width: 64
                    Text {
                        width: parent.width
                        text: modelData.allDay ? "All day" : (modelData.start < dayBlock.dayStart
                                                             ? "Continues" : win.timeText(modelData.start))
                        color: Universal.foreground
                        font.pixelSize: 13
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        visible: !modelData.allDay || modelData.end - modelData.start > 86400
                        text: win.durationText(modelData)
                        color: Universal.baseMediumColor
                        font.pixelSize: 13
                    }
                }
                Rectangle {                     // the free/busy bar in the calendar's colour
                    id: colourBar
                    x: timeCol.x + timeCol.width + 4
                    y: 6
                    width: 4
                    height: row.height - 12
                    color: modelData.color
                }
                Column {
                    id: textCol
                    x: colourBar.x + 12
                    y: 6
                    width: row.width - x - 24
                    Text {
                        width: parent.width
                        text: modelData.title
                        color: Universal.foreground
                        font.pixelSize: 15
                        elide: Text.ElideRight
                        maximumLineCount: 2
                        wrapMode: Text.Wrap
                    }
                    Text {
                        width: parent.width
                        visible: modelData.location !== ""
                        text: modelData.location
                        color: Universal.baseMediumColor
                        font.pixelSize: 13
                        elide: Text.ElideRight
                    }
                }
                Glyph {
                    visible: modelData.recurring
                    anchors.right: parent.right
                    anchors.rightMargin: 8
                    y: 10
                    size: 12
                    name: "appointment-recurring,view-refresh"
                    color: Universal.baseMediumColor
                }
                TapArea { anchors.fill: parent; onTapped: win.openEvent(modelData.key) }
            }
        }
    }
}
