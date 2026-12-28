// The time picker (Windows 10 Mobile's TimePickerFlyout): hour and minute wheels (five-minute steps), AM/PM when
// the locale uses a 12-hour clock, then Done and Cancel.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15

Popup {
    id: tp
    objectName: "timePicker"
    property var value: new Date()
    property var then
    parent: Overlay.overlay
    x: 12
    y: ((parent ? parent.height : 640) - height) / 2
    width: (parent ? parent.width : 360) - 24
    modal: true
    padding: 12
    background: Rectangle { color: Universal.chromeMediumLowColor; border.color: Universal.chromeHighColor }

    onAboutToShow: {
        var h = value.getHours()
        if (win.hours12) {
            hours.currentIndex = (h + 11) % 12          // 12, 1, ... 11
            ampm.currentIndex = h >= 12 ? 1 : 0
        } else {
            hours.currentIndex = h
        }
        minutes.currentIndex = Math.round(value.getMinutes() / 5) % 12
    }
    function result() {
        var h = win.hours12 ? (hours.currentIndex + 1) % 12 + (ampm.currentIndex === 1 ? 12 : 0) : hours.currentIndex
        return new Date(value.getFullYear(), value.getMonth(), value.getDate(), h, minutes.currentIndex * 5)
    }

    Column {
        width: tp.availableWidth
        spacing: 8
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 12
            Tumbler {
                id: hours
                width: 72
                height: 200
                model: win.hours12 ? 12 : 24
                visibleItemCount: 5
                delegate: Text {
                    text: win.hours12 ? (index + 1) : (index < 10 ? "0" + index : index)
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    color: Universal.foreground
                    opacity: 1.0 - Math.abs(Tumbler.displacement) / 3
                    font.pixelSize: 21
                }
            }
            Tumbler {
                id: minutes
                width: 72
                height: 200
                model: 12
                visibleItemCount: 5
                delegate: Text {
                    text: index * 5 < 10 ? "0" + index * 5 : index * 5
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    color: Universal.foreground
                    opacity: 1.0 - Math.abs(Tumbler.displacement) / 3
                    font.pixelSize: 21
                }
            }
            Tumbler {
                id: ampm
                visible: win.hours12
                width: visible ? 72 : 0
                height: 200
                model: [Qt.locale().amText || "AM", Qt.locale().pmText || "PM"]
                wrap: false
                visibleItemCount: 5
                delegate: Text {
                    text: modelData
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    color: Universal.foreground
                    opacity: 1.0 - Math.abs(Tumbler.displacement) / 3
                    font.pixelSize: 21
                }
            }
        }
        Row {
            anchors.right: parent.right
            spacing: 8
            Button {
                text: "Done"
                onClicked: {
                    var r = tp.result()
                    tp.close()
                    tp.then(r)
                }
            }
            Button {
                text: "Cancel"
                onClicked: tp.close()
            }
        }
    }
}
