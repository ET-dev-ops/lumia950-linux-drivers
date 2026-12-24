// One message: a square bubble with a tail (received: grey, on the left, tail at the top; sent: the accent colour,
// on the right, tail at the bottom), and its time and state under it.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: b
    property var msg
    signal held()
    readonly property bool mine: !msg.incoming
    readonly property color fill: mine ? Universal.accent : Universal.chromeHighColor
    readonly property real maxW: width * 0.78
    height: box.height + 10 + meta.height + 2

    Item {                           // the tail: half of a square turned 45 degrees
        width: 10
        height: 10
        clip: true
        x: b.mine ? box.x + box.width - 10 : box.x
        y: b.mine ? box.y + box.height : box.y - 10
        opacity: box.opacity
        Rectangle {
            width: 14.14
            height: 14.14
            x: (b.mine ? 10 : 0) - width / 2
            y: (b.mine ? 0 : 10) - height / 2
            rotation: 45
            color: b.fill
        }
    }
    Rectangle {
        id: box
        x: b.mine ? b.width - width - 12 : 12
        y: b.mine ? 0 : 10
        width: Math.min(b.maxW, body.implicitWidth + 20)
        height: body.implicitHeight + 16
        color: b.fill
        opacity: b.msg.failed ? 0.6 : 1
        Text {
            id: body
            x: 10
            y: 8
            width: Math.min(b.maxW - 20, implicitWidth)
            text: b.msg.text
            color: b.mine ? "#ffffff" : Universal.foreground
            font.pixelSize: 15
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        TapArea {
            anchors.fill: parent
            wash: false
            onHeld: b.held()
        }
    }
    Text {
        id: meta
        anchors.top: box.bottom
        anchors.topMargin: b.mine ? 12 : 2
        x: b.mine ? b.width - width - 12 : 12
        text: b.msg.time + (b.msg.status ? "  " + b.msg.status : "")
        color: b.msg.failed ? "#e81123" : Universal.baseMediumColor
        font.pixelSize: 12
    }
}
