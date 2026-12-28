// lumia-mail: the window and its pages (see lumia-mail for what was taken from Windows 10 Mobile's Outlook Mail).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "Mail"
    width: 360
    height: 640
    visible: true
    color: Universal.background
    font.family: "Noto Sans"
    Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    function back() {
        if (stack.depth > 1 && stack.currentItem && stack.currentItem.goBack)
            stack.currentItem.goBack()
        else if (stack.depth > 1)
            stack.pop()
    }
    function compose(mode, id, extra) {
        stack.push(composePage, {mode: mode, sourceId: id || 0, extra: extra || null})
    }
    function openMessage(id) {
        var m = mail.message(id)
        if (m.draft) {
            compose("draft", id)
            return
        }
        stack.push(messagePage, {mid: id})
    }
    function openSettings(kind, accountId) {
        if (kind)
            stack.push(detailPage, {kind: kind, accountId: accountId || ""})
        else
            stack.push(settingsPage)
    }
    function addAccount() {
        stack.push(setupPage, {canCancel: mail.accounts.length > 0})
    }
    function accountsReady() {          // an account was added: its inbox
        stack.clear()
        stack.push(listPage)
    }
    function chooseFolder(ids) {
        stack.push(folderPicker, {ids: ids})
    }
    function showNotice(text) {
        toast.text = text
        toastTimer.restart()
    }
    function openLink(url) {
        if (url.indexOf("mailto:") === 0)
            compose("new", 0, mail.mailtoFields(url))
        else
            lumia.openExternally(url)
    }

    Connections {
        target: mail
        function onComposeRequested(f) {
            win.raise()
            win.requestActivate()
            if (mail.accounts.length)
                win.compose("new", 0, f)
        }
        function onNotice(text) { win.showNotice(text) }
    }

    StackView {
        id: stack
        anchors.fill: parent
        initialItem: mail.accounts.length ? listPage : firstRun
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()
    }

    Rectangle {                         // a short notice under the top of the window
        id: toast
        property string text: ""
        width: parent.width
        height: label.implicitHeight + 16
        y: toastTimer.running ? 0 : -height
        z: 200
        color: Universal.chromeMediumColor
        Behavior on y { NumberAnimation { duration: 150 } }
        Text {
            id: label
            x: 12
            width: parent.width - 24
            anchors.verticalCenter: parent.verticalCenter
            text: toast.text
            color: Universal.foreground
            font.pixelSize: 13
            wrapMode: Text.Wrap
        }
        Timer { id: toastTimer; interval: 3500 }
        TapArea { anchors.fill: parent; wash: false; onTapped: toastTimer.stop() }
    }

    Component { id: listPage; MailListPage {} }
    Component { id: messagePage; MessagePage {} }
    Component { id: composePage; ComposePage {} }
    Component { id: firstRun; SetupPage { canCancel: false } }
    Component { id: setupPage; SetupPage {} }
    Component { id: signInPage; SignInPage {} }
    Component { id: settingsPage; SettingsPage {} }
    Component { id: detailPage; SettingsDetail {} }
    Component { id: folderPicker; FolderPicker {} }
    Component { id: attachPicker; AttachPicker {} }

    // test run (lumia_apps.TestRun): one page per step
    function firstId(subject) {
        var ms = mail.messages
        for (var i = 0; i < ms.length; i++)
            if (ms[i].subject === subject)
                return ms[i].id
        return ms.length ? ms[0].id : 0
    }
    function testStep(step) {
        var list = stack.get(0)
        switch (step) {
        case "setup": stack.push(setupPage, {canCancel: true}); break
        case "signin": stack.push(signInPage, {provider: "google"}); break
        case "advanced": stack.pop(); stack.push(signInPage, {provider: "advanced"}); break
        case "list": stack.pop(null); break
        case "menu": list.openMenu(true); break
        case "filter": list.openMenu(false); list.openFilter(); break
        case "pane": list.closeFilter(); list.openPane(true); break
        case "folder": list.openPane(false); mail.selectFolder(mail.rolePath("sent")); break
        case "message":
            mail.selectFolder(mail.rolePath("inbox"))
            openMessage(firstId("Lunch on Friday?"))
            break
        case "html": stack.pop(null); openMessage(firstId("Your trip to Seattle")); break
        case "images": stack.currentItem.loadImages(); break
        case "reply": compose("replyall", stack.currentItem.mid); break
        case "compose":
            stack.pop(null)
            compose("new", 0, {to: "Ann Lee <ann@example.com>", subject: "Pictures", body: "Here they are."})
            break
        case "attach": stack.push(attachPicker, {target: stack.currentItem}); break
        case "select": stack.pop(null); list.startSelect(); break
        case "search": list.stopSelect(); list.startSearch("lunch"); break
        case "settings": list.stopSearch(); openSettings(""); break
        case "listsettings": openSettings("list"); break
        case "readingsettings": stack.pop(); openSettings("reading"); break
        case "account": stack.pop(); openSettings("account", mail.currentAccount); break
        case "syncsettings": openSettings("sync", mail.currentAccount); break
        case "main": stack.pop(null); break
        }
        return true
    }
}
