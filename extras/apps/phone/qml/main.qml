// lumia-phone: the window and its pages (see lumia-phone for what was taken from Windows 10 Mobile's Phone).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "Phone"
    width: 360
    height: 640
    visible: true
    color: Universal.background
    font.family: "Noto Sans"
    Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    readonly property bool inCall: phone.call.state !== undefined

    function openDialPad(number) {
        if (stack.currentItem && stack.currentItem.objectName === "dialpad") {
            stack.currentItem.number = number || stack.currentItem.number
            return
        }
        stack.push(dialPadPage, {number: number || ""})
    }
    function placeCall(number) {
        if (!number)
            return
        if (!phone.ready) {
            noLine.text = phone.status
            noLine.open()
            return
        }
        phone.dial(number)
    }
    function back() {
        if (stack.depth > 1)
            stack.pop()
    }

    Connections {
        target: phone
        function onDialRequested(number) {
            win.raise()
            win.requestActivate()
            win.openDialPad(number)
        }
    }

    StackView {
        id: stack
        anchors.fill: parent
        initialItem: mainPage
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()
    }

    CallScreen {
        id: callScreen
        anchors.fill: parent
        visible: win.inCall
        z: 100
    }

    Dialog {
        id: noLine
        property alias text: noLineText.text
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: "Can't call"
        standardButtons: Dialog.Close
        Label {
            id: noLineText
            width: noLine.availableWidth
            wrapMode: Text.Wrap
        }
    }

    Component {
        id: mainPage
        MainPage {}
    }
    Component {
        id: dialPadPage
        DialPad {}
    }
    Component {
        id: phoneBookPage
        PhoneBook {}
    }
    Component {
        id: detailsPage
        CallDetails {}
    }

    // test run (lumia_apps.TestRun): one page per step
    function testStep(step) {
        var page = stack.get(0)
        switch (step) {
        case "history": page.tab = 0; break
        case "menu": page.openMenu(true); break
        case "speeddial": page.openMenu(false); page.tab = 1; break
        case "dialpad": page.tab = 0; openDialPad(""); break
        case "dialpad-typed": stack.currentItem.number = "4255550"; break
        case "call": placeCall("+1 425 555 0100"); break
        case "call-keypad": callScreen.keypad = true; break
        case "hangup": callScreen.keypad = false; phone.hangup(); stack.pop(); break
        case "incoming": phone.demoRing("+1 206 555 0199"); break
        case "answer": phone.answer(); break
        case "phonebook": phone.hangup(); stack.push(phoneBookPage, {title: "Call a contact"}); break
        case "search": stack.pop(); page.searching = true; page.filter = "an"; break
        case "details": page.searching = false; page.filter = ""
            stack.push(detailsPage, {row: phone.history[0]}); break
        case "main": stack.pop(null); break
        }
        return true
    }
}
