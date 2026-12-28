// Writing (CompoundAddressing, CompoundDraftCommands): From, To with "Cc & Bcc", the subject, the message; Attach,
// Discard and Send. Leaving with something written keeps it in Drafts.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "compose"
    property string mode: "new"
    property int sourceId: 0
    property var extra: null
    property var f: ({})
    property var attachments: []
    property bool showCc: false
    property bool sending: false
    property string error: ""
    property string startText: ""

    function fields() {
        return {account: f.account, to: toRow.text, cc: ccRow.text, bcc: bccRow.text,
                subject: subjectField.text, body: bodyField.text, inReplyTo: f.inReplyTo || "",
                references: f.references || "", forwardId: f.forwardId || 0, draftId: f.draftId || 0,
                attachments: attachments}
    }
    function snapshot() { return toRow.text + "\u0001" + ccRow.text + "\u0001" + bccRow.text + "\u0001" +
                                 subjectField.text + "\u0001" + bodyField.text + "\u0001" + attachments.length }
    function send() {
        var err = mail.send(fields())
        if (err) {
            error = err
            return
        }
        error = ""
        sending = true
    }
    function addAttachment(name, path, size) {
        var a = attachments.slice()
        a.push({name: name, path: path, size: size})
        attachments = a
    }
    function removeAttachment(i) {
        var a = attachments.slice()
        a.splice(i, 1)
        attachments = a
    }
    function goBack() {                 // the back arrow: anything written is kept as a draft
        if (snapshot() !== startText && (toRow.text || subjectField.text || bodyField.text.trim())) {
            var err = mail.saveDraft(fields())
            if (err)
                win.showNotice(err)
        }
        stack.pop()
    }

    Component.onCompleted: {
        f = mail.composeFields(mode, sourceId)
        var x = extra || {}
        toRow.text = x.to || f.to || ""
        ccRow.text = x.cc || f.cc || ""
        bccRow.text = x.bcc || f.bcc || ""
        subjectField.text = x.subject || f.subject || ""
        bodyField.text = (x.body ? x.body : "") + (f.body || "")
        attachments = f.attachments || []
        showCc = ccRow.text !== "" || bccRow.text !== ""
        startText = snapshot()
        if (mode === "new" && !toRow.text)
            toRow.focusField()
        else
            bodyField.cursorPosition = x.body ? x.body.length : 0
    }
    Connections {
        target: mail
        function onSendDone(ok, err) {
            if (!page.sending)
                return
            page.sending = false
            if (ok) {
                win.showNotice("Sent")
                stack.pop()
            } else
                page.error = err
        }
    }

    Item {
        id: topRow
        width: parent.width
        height: 48
        Item {
            id: backButton
            width: 44
            height: 48
            Glyph { anchors.centerIn: parent; size: 18; name: "go-previous,arrow-left" }
            TapArea { anchors.fill: parent; onTapped: page.goBack() }
        }
        Text {
            anchors.left: backButton.right
            anchors.right: parent.right
            anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            text: "From: " + (page.f.from || "")
            color: Universal.baseMediumColor
            font.pixelSize: 13
            elide: Text.ElideRight
            TapArea {
                anchors.fill: parent
                wash: false
                enabled: mail.accounts.length > 1
                onTapped: fromMenu.popup()
            }
        }
        Menu {
            id: fromMenu
            Repeater {
                model: mail.accounts
                MenuItem {
                    text: modelData.address
                    onTriggered: {
                        var g = Object.assign({}, page.f)
                        g.account = modelData.id
                        g.from = modelData.address
                        page.f = g
                    }
                }
            }
        }
    }
    ProgressBar {
        id: sendingBar
        anchors.top: topRow.bottom
        width: parent.width
        indeterminate: true
        visible: page.sending
        height: visible ? implicitHeight : 0
    }

    Flickable {
        id: scroller
        anchors.top: sendingBar.bottom
        anchors.bottom: bar.top
        width: parent.width
        contentHeight: form.height + 16
        clip: true
        Column {
            id: form
            width: scroller.width

            Item {
                width: form.width
                height: 44
                AddressRow {
                    id: toRow
                    label: "To:"
                    width: parent.width - (page.showCc ? 0 : ccButton.width + ccButton.anchors.rightMargin + 4)
                }
                Text {
                    id: ccButton
                    anchors.right: parent.right
                    anchors.rightMargin: 16
                    anchors.verticalCenter: parent.verticalCenter
                    visible: !page.showCc
                    width: visible ? implicitWidth + 8 : 0
                    text: "Cc & Bcc"
                    color: Universal.accent
                    font.pixelSize: 14
                    TapArea { anchors.fill: parent; anchors.margins: -8; wash: false; onTapped: page.showCc = true }
                }
            }
            Column {                    // addresses from the desktop's contacts, while typing
                width: form.width
                Repeater {
                    model: toRow.typing && toRow.text.length > 0 ? mail.suggestions(toRow.text) : []
                    delegate: Item {
                        width: form.width
                        height: 44
                        Text {
                            x: 48
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - 60
                            text: modelData.name + "  <" + modelData.address + ">"
                            color: Universal.foreground
                            font.pixelSize: 14
                            elide: Text.ElideRight
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: {
                                var parts = toRow.text.split(/[,;]/)
                                parts.pop()
                                parts.push((modelData.name ? modelData.name + " <" + modelData.address + ">"
                                                           : modelData.address))
                                toRow.text = parts.map(function (s) { return s.trim() }).join(", ") + ", "
                            }
                        }
                    }
                }
            }
            AddressRow { id: ccRow; label: "Cc:"; visible: page.showCc; height: visible ? 44 : 0 }
            AddressRow { id: bccRow; label: "Bcc:"; visible: page.showCc; height: visible ? 44 : 0 }
            Item {
                width: form.width
                height: 48
                TextField {
                    id: subjectField
                    x: 8
                    width: parent.width - 16
                    anchors.verticalCenter: parent.verticalCenter
                    placeholderText: "Subject"
                    background: Item {}
                    font.pixelSize: 17
                }
                Rectangle { anchors.bottom: parent.bottom; x: 12; width: parent.width - 24; height: 1
                            color: Universal.baseLowColor }
            }
            Flow {
                x: 16
                width: form.width - 32
                spacing: 8
                topPadding: page.attachments.length ? 8 : 0
                Repeater {
                    model: page.attachments
                    delegate: Rectangle {
                        width: Math.min(form.width - 32, chip.implicitWidth + 44)
                        height: 36
                        color: "transparent"
                        border.color: Universal.baseLowColor
                        Row {
                            id: chip
                            x: 10
                            spacing: 6
                            anchors.verticalCenter: parent.verticalCenter
                            Glyph { size: 14; name: "mail-attachment"; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: modelData.name + (modelData.size ? "  " + modelData.size : "")
                                   color: Universal.foreground; font.pixelSize: 13
                                   width: Math.min(implicitWidth, form.width - 110); elide: Text.ElideMiddle }
                        }
                        Glyph {
                            anchors.right: parent.right
                            anchors.rightMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            size: 12
                            name: "window-close"
                            TapArea { anchors.fill: parent; anchors.margins: -10; onTapped: page.removeAttachment(index) }
                        }
                    }
                }
            }
            TextArea {
                id: bodyField
                x: 8
                width: form.width - 16
                height: Math.max(implicitHeight, scroller.height - 200)
                wrapMode: TextEdit.Wrap
                background: Item {}
                font.pixelSize: 15
            }
            Text {
                x: 16
                width: form.width - 32
                visible: page.error !== ""
                text: page.error
                color: "#e81123"
                font.pixelSize: 13
                wrapMode: Text.Wrap
            }
        }
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        menu: [
            {text: "Save draft", act: function () {
                var err = mail.saveDraft(page.fields())
                if (err)
                    win.showNotice(err)
                else
                    stack.pop()
            }}
        ]
        AppBarButton {
            icon: "mail-attachment"
            text: "Attach"
            onClicked: stack.push(attachPicker, {target: page})
        }
        AppBarButton {
            icon: "edit-delete"
            text: "Discard"
            onClicked: discard.open()
        }
        AppBarButton {
            icon: "mail-send,document-send"
            text: "Send"
            enabled: !page.sending
            onClicked: page.send()
        }
    }

    Dialog {
        id: discard
        anchors.centerIn: parent
        width: parent.width - 48
        modal: true
        title: "Discard this message?"
        standardButtons: Dialog.Discard | Dialog.Cancel
        onDiscarded: { discard.close(); stack.pop() }
    }
}
