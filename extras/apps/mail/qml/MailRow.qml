// One message in the list (MailItem, MailItemPanel, MailItemSwipeTriageBackground): an accent bar and the sender in
// bold while unread, the time, the subject with the attachment and flag marks, a line of preview; swiping right or
// left runs the swipe actions (Settings > Message list).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: row
    property var m: ({})
    property bool selecting: false
    property bool picked: false
    property string heading: ""         // the date group (MailListHeader) when this row starts one
    property bool showPicture: true
    property bool showPreview: true
    property bool swipeOn: true
    property string rightAction: "flag"
    property string leftAction: "delete"
    signal tapped()
    signal held()
    signal swiped(string action)
    width: 360
    height: head.height + body.height
    clip: true

    Item {                              // MailListHeader: margin 28,9,0,12, a line under it
        id: head
        width: row.width
        height: row.heading ? groupLabel.implicitHeight + 21 : 0
        visible: row.heading !== ""
        Text {
            id: groupLabel
            x: 28
            y: 9
            text: row.heading
            color: Universal.baseMediumColor
            font.pixelSize: 13
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Universal.baseLowColor }
    }

    function actionText(a) {
        return a === "flag" ? (row.m.flagged ? "Clear flag" : "Set flag")
             : a === "read" ? (row.m.unread ? "Mark as read" : "Mark as unread")
             : a === "archive" ? "Archive" : a === "delete" ? "Delete" : a === "move" ? "Move" : ""
    }
    function actionIcon(a) {
        return a === "flag" ? "flag,mail-mark-important" : a === "read" ? "mail-mark-read,mail-read"
             : a === "archive" ? "archive-insert,folder" : a === "delete" ? "edit-delete" : "go-next"
    }
    function actionColor(a) {
        return a === "flag" ? "#ca5010" : a === "read" ? Universal.accent : a === "archive" ? "#107c10"
             : a === "delete" ? "#e81123" : "#5c2d91"
    }
    readonly property string pending: body.x > 0 ? rightAction : body.x < 0 ? leftAction : ""

    Rectangle {                         // what a swipe will do, under the row
        y: body.y
        width: row.width
        height: body.height
        visible: body.x !== 0 && row.pending !== "none"
        color: row.actionColor(row.pending)
        opacity: Math.min(1, Math.abs(body.x) / (row.width * 0.3)) * 0.6 + 0.4
        Row {
            spacing: 8
            anchors.verticalCenter: parent.verticalCenter
            x: body.x > 0 ? 20 : parent.width - width - 20
            Glyph { size: 20; color: "#ffffff"; name: row.actionIcon(row.pending) }
            Text { text: row.actionText(row.pending); color: "#ffffff"; font.pixelSize: 14 }
        }
    }

    Item {
        id: body
        y: head.height
        width: row.width
        height: Math.max(68, texts.height + 20)
        Behavior on x { enabled: !swipeArea.drag.active; NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
        Rectangle {
            anchors.fill: parent
            color: row.picked ? Universal.listLowColor : Universal.background
        }
        Rectangle {                     // unread
            width: 4
            height: parent.height
            visible: !!row.m.unread
            color: Universal.accent
        }
        CheckBox {
            id: check
            visible: row.selecting
            x: 6
            anchors.verticalCenter: parent.verticalCenter
            checked: row.picked
        }
        PersonPicture {
            id: pic
            visible: row.showPicture
            x: row.selecting ? 50 : 16
            y: 12
            size: 36
            name: row.m.who || ""
            initials: row.m.initials || ""
        }
        Column {
            id: texts
            x: row.showPicture ? pic.x + pic.width + 12 : (row.selecting ? 50 : 28)
            y: 10
            width: row.width - x - 12
            spacing: 1
            Item {
                width: parent.width
                height: who.implicitHeight
                Text {
                    id: who
                    width: parent.width - when.implicitWidth - 8
                    text: (row.m.draft ? "<font color=\"#e81123\">[Draft]</font> " : "") + row.m.who
                    textFormat: Text.StyledText
                    color: Universal.foreground
                    font.pixelSize: 15
                    font.weight: row.m.unread ? Font.DemiBold : Font.Normal
                    elide: Text.ElideRight
                }
                Text {
                    id: when
                    anchors.right: parent.right
                    anchors.baseline: who.baseline
                    text: row.m.time || ""
                    color: row.m.unread ? Universal.accent : Universal.baseMediumColor
                    font.pixelSize: 12
                }
            }
            Item {
                width: parent.width
                height: subject.implicitHeight
                Text {
                    id: subject
                    width: parent.width - marks.width - (marks.width ? 6 : 0)
                    text: row.m.subject || ""
                    color: row.m.unread ? Universal.accent : Universal.foreground
                    font.pixelSize: 14
                    elide: Text.ElideRight
                }
                Row {
                    id: marks
                    anchors.right: parent.right
                    anchors.verticalCenter: subject.verticalCenter
                    spacing: 4
                    Glyph { visible: !!row.m.answered; size: 13; name: "mail-replied,mail-reply-sender"
                            color: Universal.baseMediumColor }
                    Glyph { visible: !!row.m.att; size: 13; name: "mail-attachment"; color: Universal.baseMediumColor }
                    Glyph { visible: !!row.m.flagged; size: 13; name: "flag,mail-mark-important"; color: "#ca5010" }
                }
            }
            Text {
                width: parent.width
                visible: row.showPreview && text !== ""
                text: row.m.folder ? row.m.folder + "  " + (row.m.preview || "") : (row.m.preview || "")
                color: Universal.baseMediumColor
                font.pixelSize: 13
                elide: Text.ElideRight
                maximumLineCount: 1
            }
        }
        Rectangle {
            anchors.fill: parent
            visible: swipeArea.pressed && !swipeArea.drag.active
            color: Universal.listMediumColor
            opacity: 0.5
        }
    }

    MouseArea {
        id: swipeArea
        anchors.fill: parent
        anchors.topMargin: head.height
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        drag.target: row.swipeOn && !row.selecting ? body : null
        drag.axis: Drag.XAxis
        drag.minimumX: -row.width
        drag.maximumX: row.width
        drag.threshold: 16
        onReleased: {
            var x = body.x
            body.x = 0
            if (x > row.width * 0.3 && row.rightAction !== "none")
                row.swiped(row.rightAction)
            else if (x < -row.width * 0.3 && row.leftAction !== "none")
                row.swiped(row.leftAction)
        }
        onClicked: function (ev) {
            if (ev.button === Qt.RightButton)
                row.held()
            else if (Math.abs(body.x) < 4)
                row.tapped()
        }
        onPressAndHold: row.held()
    }
}
