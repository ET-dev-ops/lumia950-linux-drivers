// Search (SearchBox / the search results list): events whose title, location or notes hold the text; the next
// time each one happens, or its last time when it is over (greyed).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "search"
    property alias query: field.text
    property var results: cal.version >= 0 && query.trim() !== "" ? cal.search(query) : []

    Row {
        id: top
        width: parent.width
        height: 56
        Item {
            width: 44
            height: 56
            Glyph { anchors.centerIn: parent; size: 18; name: "go-previous,arrow-left" }
            TapArea { anchors.fill: parent; onTapped: win.back() }
        }
        TextField {
            id: field
            width: parent.width - 56
            anchors.verticalCenter: parent.verticalCenter
            placeholderText: "Search"
            inputMethodHints: Qt.ImhNoPredictiveText
            Component.onCompleted: forceActiveFocus()
        }
    }
    ListView {
        id: resultList
        y: top.height
        width: parent.width
        height: parent.height - y
        clip: true
        model: page.results
        boundsBehavior: Flickable.StopAtBounds
        ScrollIndicator.vertical: ScrollIndicator {}
        delegate: Item {
            width: ListView.view.width
            height: 60
            opacity: modelData.end * 1000 < Date.now() ? 0.55 : 1
            Rectangle { x: 12; y: 8; width: 4; height: parent.height - 16; color: modelData.color }
            Column {
                x: 26
                width: parent.width - 38
                anchors.verticalCenter: parent.verticalCenter
                Text {
                    width: parent.width
                    text: modelData.title
                    color: Universal.foreground
                    font.pixelSize: 15
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: win.dayLabel(win.sec(win.midnightOf(win.dateOf(modelData.start)))) +
                          (modelData.allDay ? "" : ", " + win.timeText(modelData.start)) +
                          (modelData.location ? " · " + modelData.location : "")
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
            }
            TapArea { anchors.fill: parent; onTapped: win.openEvent(modelData.key) }
        }
        EmptyText {
            y: 12
            visible: field.text.trim() !== "" && resultList.count === 0
            text: "No events found."
        }
    }
}
