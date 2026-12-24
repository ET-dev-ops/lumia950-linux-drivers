// The dial pad (DialerPanel.xbf and Keypad.xbf): the number typed with Save and Backspace beside it, contacts that
// match it, the keypad (1 with voicemail, 2 ABC ... 9 WXYZ, *, 0 with + when held, #) and the wide Call button.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

FocusScope {
    id: dp
    objectName: "dialpad"
    property string number: ""
    readonly property bool tall: height > 600
    readonly property real keyH: tall ? 72 : 64
    readonly property var matches: phone.smartDial(number)
    focus: true

    function press(k) { number += k }
    function backspace() { number = number.slice(0, -1) }

    Keys.onPressed: function (event) {
        if (event.text && "0123456789*#+".indexOf(event.text) >= 0) {
            press(event.text)
            event.accepted = true
        } else if (event.key === Qt.Key_Backspace) {
            backspace()
            event.accepted = true
        } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            win.placeCall(number)
            event.accepted = true
        } else if (event.matches(StandardKey.Paste)) {
            number += lumia.clipboardText().replace(/[^0-9*#+]/g, "")
            event.accepted = true
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Universal.background
    }
    PageHeader {
        id: head
        width: parent.width
        text: "Dial pad"
        back: true
        onBackClicked: win.back()
    }
    Item {
        id: acc
        anchors.top: head.bottom
        width: parent.width
        height: 64
        Item {
            id: save
            width: 52
            height: parent.height
            visible: dp.number !== "" && phone.nameFor(dp.number) === ""
            Glyph { anchors.centerIn: parent; size: 20; name: "contact-new,list-add-user" }
            TapArea { anchors.fill: parent; onTapped: saveDialog.open() }
        }
        Text {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 52
            anchors.rightMargin: 52
            anchors.verticalCenter: parent.verticalCenter
            horizontalAlignment: Text.AlignHCenter
            text: dp.number
            color: Universal.foreground
            font.pixelSize: dp.number.length > 12 ? 26 : 34
            font.weight: Font.Light
            elide: Text.ElideLeft
        }
        Item {
            anchors.right: parent.right
            width: 52
            height: parent.height
            visible: dp.number !== ""
            Glyph { anchors.centerIn: parent; size: 22; name: "edit-clear-locationbar-rtl,edit-clear" }
            TapArea {
                anchors.fill: parent
                onTapped: dp.backspace()
                onHeld: dp.number = ""
            }
        }
    }
    ListView {
        id: list
        anchors.top: acc.bottom
        anchors.bottom: pad.top
        width: parent.width
        clip: true
        model: dp.matches
        delegate: Item {
            width: list.width
            height: 52
            Column {
                x: 12
                width: parent.width - 24
                anchors.verticalCenter: parent.verticalCenter
                Text {
                    text: modelData.name
                    color: Universal.foreground
                    font.pixelSize: 16
                    width: parent.width
                    elide: Text.ElideRight
                }
                Text {
                    text: modelData.kind + ", " + modelData.number
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                    width: parent.width
                    elide: Text.ElideRight
                }
            }
            TapArea { anchors.fill: parent; onTapped: dp.number = modelData.number }
        }
    }
    Column {
        id: pad
        anchors.bottom: callButton.top
        width: parent.width
        Grid {
            columns: 3
            width: parent.width
            Repeater {
                model: [["1", "voicemail"], ["2", "ABC"], ["3", "DEF"], ["4", "GHI"], ["5", "JKL"], ["6", "MNO"],
                        ["7", "PQRS"], ["8", "TUV"], ["9", "WXYZ"], ["*", ""], ["0", "+"], ["#", ""]]
                delegate: Item {
                    width: pad.width / 3
                    height: dp.keyH
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 1
                        color: key.pressed ? Universal.listMediumColor : Universal.chromeLowColor
                    }
                    Row {
                        anchors.centerIn: parent
                        spacing: 8
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData[0]
                            color: Universal.foreground
                            font.pixelSize: modelData[0] === "*" ? 36 : 30
                            font.weight: Font.Light
                        }
                        Glyph {
                            visible: modelData[1] === "voicemail"
                            anchors.verticalCenter: parent.verticalCenter
                            size: 16
                            name: "call-voicemail"
                            color: Universal.baseMediumColor
                        }
                        Text {
                            visible: modelData[1] !== "voicemail"
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData[1]
                            color: Universal.baseMediumColor
                            font.pixelSize: 12
                        }
                    }
                    TapArea {
                        id: key
                        anchors.fill: parent
                        wash: false
                        onTapped: dp.press(modelData[0])
                        onHeld: dp.press(modelData[0] === "0" ? "+" : modelData[0])
                    }
                }
            }
        }
    }
    Rectangle {
        id: callButton
        anchors.bottom: parent.bottom
        width: parent.width
        height: 56
        color: call.pressed ? Qt.darker(Universal.accent, 1.2) : Universal.accent
        opacity: dp.number ? 1 : 0.5
        Row {
            anchors.centerIn: parent
            spacing: 10
            Glyph {
                anchors.verticalCenter: parent.verticalCenter
                size: 20
                name: "call-start,phone"
                color: "#ffffff"
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: "Call"
                color: "#ffffff"
                font.pixelSize: 18
            }
        }
        TapArea {
            id: call
            anchors.fill: parent
            wash: false
            onTapped: win.placeCall(dp.number)
        }
    }

    Dialog {
        id: saveDialog
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: "Save contact"
        standardButtons: Dialog.Save | Dialog.Cancel
        Column {
            width: saveDialog.availableWidth
            spacing: 8
            Label { text: dp.number }
            TextField {
                id: nameField
                width: parent.width
                placeholderText: "Name"
            }
        }
        onOpened: { nameField.text = ""; nameField.forceActiveFocus() }
        onAccepted: phone.saveContact(nameField.text, dp.number)
    }
}
