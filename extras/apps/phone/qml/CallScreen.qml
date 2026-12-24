// The call screen (ours: on Windows 10 Mobile it was a system screen, not part of the Phone app): who, the state or
// the time, Answer and Ignore for a call coming in, else the keypad for tones and End call.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: cs
    property bool keypad: false
    readonly property var c: phone.call
    readonly property bool ringing: c.state === "ringing-in" || c.state === "waiting"
    readonly property string stateText: {
        switch (c.state) {
        case "dialing": return "Calling..."
        case "ringing-out": return "Ringing..."
        case "ringing-in": return "Incoming call"
        case "waiting": return "Call waiting"
        case "held": return "On hold"
        case "active": return c.time || "0:00"
        default: return ""
        }
    }
    color: Universal.background
    onVisibleChanged: if (!visible) keypad = false

    MouseArea { anchors.fill: parent }          // nothing under it takes taps

    Column {
        id: who
        x: 12
        y: 24
        width: parent.width - 24
        spacing: 2
        Text {
            text: cs.stateText
            color: Universal.accent
            font.pixelSize: 15
            font.weight: Font.DemiBold
        }
        Text {
            width: parent.width
            text: cs.c.name || cs.c.number || "Unknown"
            color: Universal.foreground
            font.pixelSize: 34
            font.weight: Font.Light
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            visible: !!cs.c.name
            text: (cs.c.kind ? cs.c.kind + " " : "") + (cs.c.number || "")
            color: Universal.baseMediumColor
            font.pixelSize: 15
            elide: Text.ElideRight
        }
    }
    PersonPicture {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: who.bottom
        anchors.topMargin: 32
        visible: !cs.keypad
        size: Math.min(160, cs.height / 4)
        name: cs.c.name || ""
    }
    Text {
        anchors.bottom: buttons.top
        anchors.bottomMargin: 12
        x: 12
        width: parent.width - 24
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        visible: !lumia.demo && !cs.keypad
        text: "Call audio doesn't work on this phone yet."
        color: Universal.baseMediumColor
        font.pixelSize: 13
    }

    Grid {
        id: tones
        anchors.bottom: buttons.top
        width: parent.width
        columns: 3
        visible: cs.keypad
        Repeater {
            model: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
            delegate: Item {
                width: tones.width / 3
                height: 60
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    color: t.pressed ? Universal.listMediumColor : Universal.chromeLowColor
                }
                Text {
                    anchors.centerIn: parent
                    text: modelData
                    color: Universal.foreground
                    font.pixelSize: 28
                    font.weight: Font.Light
                }
                TapArea { id: t; anchors.fill: parent; wash: false; onTapped: phone.dtmf(modelData) }
            }
        }
    }

    Item {
        id: buttons
        anchors.bottom: parent.bottom
        width: parent.width
        height: cs.ringing ? 64 : 64 + 72
        Row {
            visible: !cs.ringing
            width: parent.width
            height: 72
            Repeater {
                model: [{icon: "microphone-sensitivity-muted", text: "Mute", on: false},
                        {icon: "audio-volume-high", text: "Speaker", on: false},
                        {icon: "input-dialpad", text: "Keypad", on: true}]
                delegate: Item {
                    width: buttons.width / 3
                    height: 72
                    opacity: modelData.on ? 1 : 0.35
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 6
                        width: 40
                        height: 40
                        radius: 20
                        color: index === 2 && cs.keypad ? Universal.accent : "transparent"
                        border.color: Universal.foreground
                        border.width: 1.5
                        Glyph { anchors.centerIn: parent; size: 20; name: modelData.icon }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 50
                        text: modelData.text
                        color: Universal.foreground
                        font.pixelSize: 12
                    }
                    TapArea {
                        anchors.fill: parent
                        wash: false
                        onTapped: if (index === 2) cs.keypad = !cs.keypad
                    }
                }
            }
        }
        Rectangle {
            visible: !cs.ringing
            anchors.bottom: parent.bottom
            width: parent.width
            height: 64
            color: end.pressed ? "#c50f1f" : "#e81123"
            Row {
                anchors.centerIn: parent
                spacing: 10
                Glyph { anchors.verticalCenter: parent.verticalCenter; size: 22; name: "call-stop"; color: "#ffffff" }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "End call"
                    color: "#ffffff"
                    font.pixelSize: 18
                }
            }
            TapArea { id: end; anchors.fill: parent; wash: false; onTapped: phone.hangup() }
        }
        Row {
            visible: cs.ringing
            anchors.bottom: parent.bottom
            width: parent.width
            height: 64
            Rectangle {
                width: parent.width / 2
                height: parent.height
                color: Universal.accent
                Text {
                    anchors.centerIn: parent
                    text: "Answer"
                    color: "#ffffff"
                    font.pixelSize: 18
                }
                TapArea { anchors.fill: parent; onTapped: phone.answer() }
            }
            Rectangle {
                width: parent.width / 2
                height: parent.height
                color: Universal.chromeHighColor
                Text {
                    anchors.centerIn: parent
                    text: "Ignore"
                    color: Universal.foreground
                    font.pixelSize: 18
                }
                TapArea { anchors.fill: parent; onTapped: phone.hangup() }
            }
        }
    }
}
