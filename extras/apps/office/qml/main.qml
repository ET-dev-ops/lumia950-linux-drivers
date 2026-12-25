// lumia-office: one window for Documents, Spreadsheets and Presentations (lumia-word, lumia-excel, lumia-powerpoint;
// see lumia-office for what was taken from Windows 10 Mobile's Office apps). Light, as their App.xaml asks, with
// the app's own colour (its tile and splash colour) for the start page's band, the title bar and what is chosen.
// The start page; then the open file: its name and state in the title bar (a tap: Save as), the editor, the bar
// (Ribbon, the editor's own commands, Save; "...": Save as, Close). Back with unsaved changes asks
// "Want to save your changes to ...?".
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: office.title
    width: 360
    height: 640
    visible: true
    color: "#ffffff"
    font.family: "Noto Sans"
    Universal.theme: Universal.Light
    Universal.accent: office.brand

    property bool closeAfterSave: false
    readonly property var ed: editor.item

    function back() {
        if (show.visible) {
            show.stop()
            return
        }
        if (bar.open) {
            bar.open = false
            return
        }
        if (office.isOpen) {
            if (ed && ed.back())
                return
            leave()
            return
        }
        homePage.back()
    }
    function leave() {
        if (office.dirty)
            askSave.open()
        else
            office.close()
    }
    function save(thenClose) {
        closeAfterSave = thenClose
        if (office.saved) {
            if (office.save() && thenClose)
                office.close()
        } else {
            nameField.text = office.docName
            nameDialog.open()
        }
    }
    function saveAs() {
        closeAfterSave = false
        nameField.text = office.docName
        nameDialog.open()
    }
    function startShow(i) { show.start(i) }
    function toast(text) {
        toastText.text = text
        toastBox.visible = true
        toastTimer.restart()
    }

    Connections {
        target: office
        function onMessage(text) { win.toast(text) }
    }

    Item {
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()

        HomePage {
            id: homePage
            visible: !office.isOpen
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: bar.top
        }

        Rectangle {                                   // the open file's title bar
            id: titleBar
            visible: office.isOpen
            width: parent.width
            height: 40
            color: office.brand
            Text {
                x: 12
                width: parent.width - 24
                height: parent.height
                verticalAlignment: Text.AlignVCenter
                text: office.docName + (office.dirty ? "  (unsaved)" : "")
                color: "#ffffff"
                font.pixelSize: 15
                font.weight: Font.DemiBold
                elide: Text.ElideMiddle
            }
            TapArea { anchors.fill: parent; onTapped: win.saveAs() }
        }
        Loader {
            id: editor
            active: office.isOpen
            anchors.top: titleBar.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: bar.top
            source: office.kind === "excel" ? "ExcelEditor.qml"
                    : office.kind === "powerpoint" ? "SlidesEditor.qml" : "WordEditor.qml"
        }

        AppBar {
            id: bar
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            more: office.isOpen
            menu: [{"text": "Save as", "act": function () { win.saveAs() }},
                   {"text": "Close", "act": function () { win.leave() }}]
            AppBarButton {
                visible: !office.isOpen
                icon: "list-add,document-new"
                text: "New"
                onClicked: office.newFile()
            }
            AppBarButton {
                visible: !office.isOpen
                icon: "view-refresh"
                text: "Refresh"
                onClicked: office.refresh()
            }
            AppBarButton {
                visible: office.isOpen
                icon: "format-text-color,document-edit,format-text-bold"     // an A (Office Mobile: an A with a pen); not B, which reads as Bold
                text: "Ribbon"
                checked: win.ed !== null && win.ed.palette.shown
                onClicked: if (win.ed) win.ed.togglePalette()
            }
            Repeater {
                model: office.isOpen && win.ed ? win.ed.barButtons : []
                delegate: AppBarButton {
                    icon: modelData.icon
                    text: modelData.text
                    onClicked: win.ed.barButtons[index].act()
                }
            }
            AppBarButton {
                visible: office.isOpen
                icon: "document-save"
                text: "Save"
                onClicked: win.save(false)
            }
        }

        SlideShow {
            id: show
            anchors.fill: parent
            z: 100
        }
    }

    Dialog {                                          // Save as: the name, in Documents
        id: nameDialog
        modal: true
        x: 12
        y: 60
        width: win.width - 24
        title: "Save as"
        Column {
            width: parent.width
            spacing: 8
            Text {
                text: "Name"
                color: "#555555"
                font.pixelSize: 13
            }
            TextField {
                id: nameField
                width: parent.width
                placeholderText: "Enter file name"
                selectByMouse: true
            }
            Text {
                width: parent.width
                wrapMode: Text.Wrap
                text: "Location: Documents"
                color: "#555555"
                font.pixelSize: 13
            }
        }
        standardButtons: Dialog.Save | Dialog.Cancel
        onAccepted: {
            if (office.saveAs(nameField.text) && win.closeAfterSave)
                office.close()
        }
    }

    Dialog {                                          // Back with unsaved changes
        id: askSave
        modal: true
        x: 12
        y: (win.height - height) / 2
        width: win.width - 24
        title: "Want to save your changes to " + office.docName + "?"
        footer: DialogButtonBox {
            Button {
                text: "Save"
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
            Button {
                text: "Don't save"
                DialogButtonBox.buttonRole: DialogButtonBox.DestructiveRole
            }
            Button {
                text: "Cancel"
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            onClicked: function (button) {
                if (button.DialogButtonBox.buttonRole === DialogButtonBox.DestructiveRole) {
                    askSave.close()
                    office.close()
                }
            }
        }
        onAccepted: win.save(true)
    }

    Rectangle {
        id: toastBox
        visible: false
        z: 90
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 56
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(parent.width - 24, toastText.implicitWidth + 32)
        height: toastText.height + 16
        color: "#333333"
        Text {
            id: toastText
            anchors.centerIn: parent
            width: Math.min(implicitWidth, win.width - 56)
            wrapMode: Text.Wrap
            color: "#ffffff"
            font.pixelSize: 15
        }
        Timer {
            id: toastTimer
            interval: 2500
            onTriggered: toastBox.visible = false
        }
    }

    // test run (lumia_apps.TestRun): one page per step, on made-up files in a temporary folder
    function testStep(step) {
        var files = {"word": "Trip notes.docx", "excel": "Budget.xlsx", "powerpoint": "Lake weekend.pptx"}
        switch (step) {
        case "home": homePage.tab = 0; break
        case "open": office.open(demoDir + "/Documents/" + files[office.kind]); break
        case "saved":
            show.stop()
            if (ed)
                ed.palette.shown = false
            office.save()
            break
        case "new": office.close(); office.newFile(); break
        case "back": show.stop(); if (ed) ed.palette.shown = false; leave(); break
        case "show": startShow(0); break
        default:
            if (ed)
                ed.testStep(step)
        }
        return step
    }
}
