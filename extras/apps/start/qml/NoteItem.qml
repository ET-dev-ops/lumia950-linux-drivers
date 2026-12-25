// A notification in the Action Center (NocenterCm.dll: NOTIFICATIONLISTITEM, NOTIFICATIONCONTENT, DISMISSER): its title,
// text and time, and the app's actions. A tap opens it (the app's default action, or the app), a swipe to the right
// dismisses it (the Dismisser's threshold), as on the phone.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: row
    property var note: ({})
    property color fg: "#ffffff"
    property color dim: "#a6a6a6"
    height: col.height + 14

    MouseArea {
        id: drag
        anchors.fill: parent
        drag.target: content
        drag.axis: Drag.XAxis
        drag.minimumX: 0
        drag.maximumX: row.width
        onReleased: {
            if (content.x > row.width * 0.35)
                notes.dismiss(row.note.id)
            else
                content.x = 0
        }
        onClicked: {
            if (content.x < 4)
                notes.activate(row.note.id)
        }
    }

    Item {
        id: content
        width: row.width
        height: row.height
        opacity: 1 - Math.max(0, x) / Math.max(1, row.width)
        Behavior on x {
            enabled: !drag.drag.active
            NumberAnimation { duration: 150 }
        }
        Rectangle {
            anchors.fill: parent
            visible: drag.pressed && content.x < 4
            color: Universal.listMediumColor
        }
        Column {
            id: col
            x: 38
            y: 5
            width: parent.width - 38 - 12
            spacing: 2
            Item {
                width: parent.width
                height: title.height
                Text {
                    id: title
                    anchors.left: parent.left
                    anchors.right: when.left
                    anchors.rightMargin: 8
                    text: row.note.summary || ""
                    color: row.fg
                    font.pixelSize: 14
                    font.bold: true
                    elide: Text.ElideRight
                }
                Text {
                    id: when
                    anchors.right: parent.right
                    anchors.baseline: title.baseline
                    text: row.note.ago || ""
                    color: row.dim
                    font.pixelSize: 11
                }
            }
            Text {
                width: parent.width
                visible: text.length > 0
                text: row.note.body || ""
                color: row.dim
                font.pixelSize: 13
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
            }
            Row {
                visible: (row.note.actions || []).length > 0
                spacing: 18
                height: visible ? 30 : 0
                Repeater {
                    model: row.note.actions || []
                    Text {
                        height: 30
                        verticalAlignment: Text.AlignVCenter
                        text: modelData.label
                        color: Universal.accent
                        font.pixelSize: 13
                        TapArea {
                            anchors.fill: parent
                            anchors.margins: -6
                            onTapped: notes.invoke(row.note.id, modelData.key)
                        }
                    }
                }
            }
        }
    }
}
