// Start time / End time of Night mode: hours, minutes and, in a 12-hour locale, AM/PM. The wheels are positioned
// in onOpened (a wheel set before its dialog opened kept its first item on the phone, People test boot 5).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15

Dialog {
    id: d
    property string key: "nightStart"
    readonly property bool twelve: glance.clock12
    readonly property var hours: {
        var out = []
        for (var h = twelve ? 1 : 0; h <= (twelve ? 12 : 23); h++)
            out.push(twelve ? String(h) : two(h))
        return out
    }
    readonly property var mins: {
        var out = []
        for (var m = 0; m < 60; m++)
            out.push(two(m))
        return out
    }
    function two(n) { return (n < 10 ? "0" : "") + n }
    function openFor(k) {
        key = k
        var t = String(glance.settings[k] || "22:00").split(":")
        var h = parseInt(t[0], 10) || 0
        tHour.currentIndex = twelve ? (h % 12 || 12) - 1 : h
        tAmPm.currentIndex = h < 12 ? 0 : 1
        tMin.currentIndex = parseInt(t[1], 10) || 0
        open()
    }
    onOpened: {
        tHour.positionViewAtIndex(tHour.currentIndex, Tumbler.Center)
        tMin.positionViewAtIndex(tMin.currentIndex, Tumbler.Center)
        tAmPm.positionViewAtIndex(tAmPm.currentIndex, Tumbler.Center)
    }
    onAccepted: {
        var h = twelve ? (tHour.currentIndex + 1) % 12 + (tAmPm.currentIndex === 1 ? 12 : 0) : tHour.currentIndex
        glance.setOption(key, two(h) + ":" + two(tMin.currentIndex))
    }
    anchors.centerIn: parent
    width: parent.width - 24
    modal: true
    title: key === "nightStart" ? "Start time" : "End time"

    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: 4
        Tumbler {
            id: tHour
            width: 64
            height: 200
            visibleItemCount: 5
            model: d.hours
        }
        Tumbler {
            id: tMin
            width: 64
            height: 200
            visibleItemCount: 5
            model: d.mins
        }
        Tumbler {
            id: tAmPm
            visible: d.twelve
            width: 64
            height: 200
            visibleItemCount: 5
            model: [Qt.locale().amText, Qt.locale().pmText]
        }
    }
    footer: DialogButtonBox {
        Button { text: "Done"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
        Button { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
    }
}
