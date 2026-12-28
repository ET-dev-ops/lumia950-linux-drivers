// An .ics file opened with Calendar (IcsMultiEventDetails): its events, and the calendar to add them to.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "import"
    readonly property var local: cal.calendars.filter(function (c) { return c.kind === "local" })
    property int target: 0

    PageHeader {
        id: header
        width: parent.width
        text: "Add to calendar"
        subtitle: cal.importing.path === ":sample" ? "events.ics" : cal.importing.path.split("/").pop()
        large: true
        back: true
        onBackClicked: win.back()
    }
    ListView {
        id: list
        y: header.height
        width: parent.width
        height: parent.height - y - foot.height - bar.height
        clip: true
        model: cal.importing.events
        boundsBehavior: Flickable.StopAtBounds
        ScrollIndicator.vertical: ScrollIndicator {}
        delegate: Item {
            width: ListView.view.width
            height: col.height + 16
            Rectangle {
                x: 12
                y: 8
                width: 4
                height: parent.height - 16
                color: page.local.length ? page.local[page.target].color : Universal.accent
            }
            Column {
                id: col
                x: 26
                y: 8
                width: parent.width - 38
                Text {
                    width: parent.width
                    text: modelData.title
                    color: Universal.foreground
                    font.pixelSize: 15
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: win.rangeText(modelData)
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                    wrapMode: Text.Wrap
                }
                Text {
                    width: parent.width
                    visible: modelData.location !== "" || modelData.repeat !== ""
                    text: [modelData.location, modelData.repeat].filter(function (x) { return x }).join(" · ")
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
            }
        }
    }
    Column {
        id: foot
        anchors.bottom: bar.top
        x: 12
        width: parent.width - 24
        bottomPadding: 8
        Label { text: "Calendar"; color: Universal.baseMediumColor; font.pixelSize: 13 }
        ComboBox {
            width: parent.width
            model: page.local.map(function (c) { return c.name })
            currentIndex: page.target
            onActivated: function (i) { page.target = i }
        }
    }
    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        more: false
        AppBarButton {
            icon: "document-save,dialog-ok"
            text: "Add"
            enabled: cal.importing.events.length > 0 && page.local.length > 0
            onClicked: {
                var n = cal.importTo(page.local[page.target].id)
                if (n > 0) {
                    win.toast(n === 1 ? "1 event added." : n + " events added.")
                    win.back()
                }
            }
        }
    }
}
