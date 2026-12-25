// lumia-people: the window, its pages and shared dialogs (see lumia-people for what was taken from Windows 10
// Mobile's People).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "People"
    width: 360
    height: 640
    visible: true
    color: Universal.background
    font.family: "Noto Sans"
    Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    function back() {
        var it = stack.currentItem
        if (it && typeof it.leave === "function" && !it.leave())
            return
        if (stack.depth > 1)
            stack.pop()
    }
    function openContact(key) { stack.push(contactPage, {key: key}) }
    function editContact(key) { stack.push(editPage, {key: key}) }
    function showSaved(key) { stack.replace(contactPage, {key: key}) }   // a new contact's card, in place of its edit page
    function openGroup(name) { stack.push(groupPage, {group: name}) }
    function editGroup(name) { stack.push(groupEditPage, {group: name}) }
    function openFilter() { filterDialog.open() }
    function toast(text) {
        toastBox.text = text
        toastBox.visible = true
        toastTimer.restart()
    }
    function open(uri) {
        if (!lumia.openExternally(uri))
            toast(uri.indexOf("mailto:") === 0 ? "No email app is set up." : "Couldn't open " + uri)
    }
    function showError(title, text) {
        errorDialog.title = title
        errorText.text = text
        errorDialog.open()
    }
    function askDelete(keys, who) {
        deleteAsk.keys = keys
        deleteAsk.who = who || ""
        deleteAsk.open()
    }
    function keyOf(name) {
        var all = people.search("")
        for (var i = 0; i < all.length; i++)
            if (all[i].name === name)
                return all[i].key
        return all.length ? all[0].key : ""
    }

    StackView {
        id: stack
        anchors.fill: parent
        initialItem: mainPage
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()
    }

    Rectangle {                          // a short note over the command bar ("Saved to Downloads: Ann Lee.vcf")
        id: toastBox
        property alias text: toastText.text
        visible: false
        z: 90
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 48
        width: parent.width
        height: toastText.implicitHeight + 20
        color: Universal.chromeMediumColor
        Text {
            id: toastText
            x: 12
            width: parent.width - 24
            anchors.verticalCenter: parent.verticalCenter
            color: Universal.foreground
            font.pixelSize: 14
            wrapMode: Text.Wrap
        }
        Timer {
            id: toastTimer
            interval: 3000
            onTriggered: toastBox.visible = false
        }
    }

    Dialog {                             // ContactListFilterDialog
        id: filterDialog
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: "Filter contacts"
        onAboutToShow: hideSwitch.checked = !!people.options.hideNoPhone
        onAccepted: people.setOption("hideNoPhone", hideSwitch.checked)
        Column {
            width: filterDialog.availableWidth
            spacing: 8
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                text: "Hide contacts without phone numbers"
            }
            Switch {
                id: hideSwitch
                text: checked ? "On" : "Off"
            }
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                text: "Shows only the contacts you can call or text. You can still find the rest by searching."
                color: Universal.baseMediumColor
                font.pixelSize: 13
            }
        }
        footer: DialogButtonBox {
            Button { text: "Done"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
    }

    Dialog {
        id: deleteAsk
        property var keys: []
        property string who: ""
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: keys.length > 1 ? "Delete these contacts?" : "Delete contact?"
        Label {
            width: deleteAsk.availableWidth
            wrapMode: Text.Wrap
            text: deleteAsk.keys.length > 1 ? "The %1 contacts you chose will be deleted.".arg(deleteAsk.keys.length)
                                            : (deleteAsk.who || "This contact") + " will be deleted."
        }
        footer: DialogButtonBox {
            Button { text: "Delete"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
        onAccepted: {
            var n = people.remove(keys)
            var main = stack.get(0)
            main.selecting = false
            main.clearSelection()
            if (stack.currentItem.objectName === "contact")
                stack.pop()
            if (n < keys.length)
                win.showError("Couldn't delete", "Some contacts were changed by another app. Try again.")
        }
    }

    Dialog {
        id: errorDialog
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        Label {
            id: errorText
            width: errorDialog.availableWidth
            wrapMode: Text.Wrap
        }
        footer: DialogButtonBox {
            Button { text: "Close"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
    }

    Component {
        id: mainPage
        MainPage {}
    }
    Component {
        id: contactPage
        ContactPage {}
    }
    Component {
        id: editPage
        EditPage {}
    }
    Component {
        id: groupPage
        GroupPage {}
    }
    Component {
        id: groupEditPage
        GroupEdit {}
    }
    Component {
        id: settingsPage
        SettingsPage {}
    }

    // test run (lumia_apps.TestRun): one page per step, on made-up contacts in a temporary folder
    function testStep(step) {
        var page = stack.get(0)
        var cur = stack.currentItem
        switch (step) {
        case "contacts": page.tab = 0; break
        case "jump": page.openJump(true); break
        case "search": page.openJump(false); page.searchText = "an"; break
        case "menu": page.searchText = ""; page.openMenu(true); break
        case "contact": page.openMenu(false); openContact(keyOf("Ann Lee")); break
        case "contact-history": cur.tab = 1; break
        case "contact-menu": cur.tab = 0; cur.openMenu(true); break
        case "edit": cur.openMenu(false); editContact(cur.key); break
        case "edit-name": cur.openName(); break
        case "add-field": cur.closeAll(); cur.openAddField(); break
        case "date": cur.closeAll(); cur.openDate("birthday"); break
        case "new": cur.closeAll(); stack.pop(null, StackView.Immediate); editContact("")
            stack.currentItem.fillTest(); break
        case "saved": cur.save(); break
        case "select": stack.pop(null); page.selecting = true
            page.toggle(page.rows[0].key); page.toggle(page.rows[1].key); break
        case "groups": page.selecting = false; page.clearSelection(); page.tab = 1; break
        case "group": openGroup("Family"); break
        case "group-edit": cur.edit(); break
        case "settings": stack.pop(null, StackView.Immediate); page.tab = 0; stack.push(settingsPage); break
        case "filter": openFilter(); break
        case "main": filterDialog.close(); stack.pop(null); break
        }
        return true
    }
}
