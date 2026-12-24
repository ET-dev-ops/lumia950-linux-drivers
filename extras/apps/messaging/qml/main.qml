// lumia-messaging: the window and its pages (see lumia-messaging for what was taken from Windows 10 Mobile).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "Messaging"
    width: 360
    height: 640
    visible: true
    color: Universal.background
    font.family: "Noto Sans"
    Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    function openChat(number) {
        if (!number) {
            stack.push(composePage)
            return
        }
        var key = messaging.keyFor(number)
        if (stack.currentItem && stack.currentItem.objectName === "chat" && stack.currentItem.key === key)
            return
        stack.pop(null)
        stack.push(chatPage, {number: number, key: key})
    }
    function back() {
        if (stack.depth > 1)
            stack.pop()
    }

    Connections {
        target: messaging
        function onOpenRequested(number) {
            win.raise()
            win.requestActivate()
            win.openChat(number)
        }
    }

    StackView {
        id: stack
        anchors.fill: parent
        initialItem: listPage
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()
    }

    Component {
        id: listPage
        ConversationsPage {}
    }
    Component {
        id: chatPage
        ChatPage {}
    }
    Component {
        id: composePage
        ComposePage {}
    }
    Component {
        id: searchPage
        SearchPage {}
    }

    // test run (lumia_apps.TestRun): one page per step
    function testStep(step) {
        switch (step) {
        case "list": break
        case "menu": stack.get(0).openMenu(true); break
        case "chat": stack.get(0).openMenu(false); openChat("+1 425 555 0100"); break
        case "typed": stack.currentItem.draft = "On my way, 5 minutes"; break
        case "sent": stack.currentItem.sendDraft(); break
        case "received": messaging.demoReceive("+1 425 555 0100"); break
        case "compose": stack.pop(null); stack.push(composePage); break
        case "search": stack.pop(null); stack.push(searchPage, {query: "lunch"}); break
        case "main": stack.pop(null); break
        }
        return true
    }
}
