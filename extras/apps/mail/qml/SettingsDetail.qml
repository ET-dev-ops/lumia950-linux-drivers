// One page of Settings (ManageAccountsList, AccountSettingsPage, SyncSettingsPage with SyncFrequencyUserControl,
// InternetEmailAdvancedSignInPage's servers, MessageListSettings, QuickActionSettings, ReadingSettings,
// ExternalContentSettings, SignatureSettings, NotificationSettings).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "settings-" + kind
    property string kind: "list"
    property string accountId: ""
    property var acct: ({})
    readonly property var prefs: mail.prefs
    readonly property var swipeChoices: [{value: "flag", text: "Set flag/Clear flag"},
                                         {value: "read", text: "Mark as read/unread"},
                                         {value: "archive", text: "Archive"}, {value: "delete", text: "Delete"},
                                         {value: "move", text: "Move"}, {value: "none", text: "None"}]

    function indexOf(list, value) {
        for (var i = 0; i < list.length; i++)
            if (list[i].value === value)
                return i
        return 0
    }
    function hostPort(text, defPort) {
        var t = text.trim()
        var i = t.lastIndexOf(":")
        if (i > 0 && /^\d+$/.test(t.slice(i + 1)))
            return {host: t.slice(0, i), port: parseInt(t.slice(i + 1))}
        return {host: t, port: defPort}
    }
    function title() {
        switch (kind) {
        case "accounts": return "Manage accounts"
        case "account": return "Account settings"
        case "sync": return "Sync settings"
        case "servers": return "Advanced mailbox settings"
        case "list": return "Message list"
        case "reading": return "Reading pane"
        case "signature": return "Signature"
        case "notifications": return "Notifications"
        }
        return "About"
    }
    Component.onCompleted: if (accountId) acct = mail.accountSettings(accountId)

    PageHeader {
        id: head
        width: parent.width
        large: true
        back: true
        text: page.title()
        subtitle: page.acct.address || ""
        onBackClicked: stack.pop()
    }
    Flickable {
        id: scroller
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        contentHeight: content.height + 24
        clip: true
        Loader {
            id: content
            x: 12
            width: scroller.width - 24
            sourceComponent: page.kind === "accounts" ? accountsPart : page.kind === "account" ? accountPart
                           : page.kind === "sync" ? syncPart : page.kind === "servers" ? serversPart
                           : page.kind === "list" ? listPart : page.kind === "reading" ? readingPart
                           : page.kind === "signature" ? signaturePart : page.kind === "notifications"
                           ? notificationsPart : aboutPart
        }
    }

    Component {
        id: accountsPart
        Column {
            spacing: 0
            Note { text: "Select an account to change its settings." ; topPadding: 4; bottomPadding: 8 }
            Repeater {
                model: mail.accounts
                delegate: LinkRow {
                    text: modelData.name
                    detail: modelData.address
                    onTapped: win.openSettings("account", modelData.id)
                }
            }
            LinkRow {
                text: "+ Add account"
                detail: ""
                onTapped: win.addAccount()
            }
        }
    }

    Component {
        id: accountPart
        Column {
            spacing: 6
            Label { text: "Account name"; topPadding: 8 }
            TextField { id: nameField; width: parent.width; text: page.acct.name || "" }
            Label { text: "Send your messages using this name"; topPadding: 8 }
            TextField { id: displayField; width: parent.width; text: page.acct.display || "" }
            Label { text: "Password"; topPadding: 8 }
            TextField {
                id: passwordField
                width: parent.width
                echoMode: TextInput.Password
                placeholderText: "Type a new password to change it"
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
            }
            Note { text: "Your password is kept in " + (page.acct.secretPlace || "") + "." }
            Button {
                text: "Save"
                highlighted: true
                onClicked: {
                    var err = mail.updateAccount(page.accountId, {name: nameField.text, display: displayField.text,
                                                                  password: passwordField.text})
                    win.showNotice(err || "Saved")
                    passwordField.text = ""
                }
            }
            LinkRow {
                text: "Change mailbox sync settings"
                detail: "Options for syncing your content."
                onTapped: win.openSettings("sync", page.accountId)
            }
            LinkRow {
                text: "Advanced mailbox settings"
                detail: "Incoming and outgoing mail servers"
                onTapped: win.openSettings("servers", page.accountId)
            }
            LinkRow {
                text: "Delete account"
                detail: "Remove this account from your device"
                onTapped: confirmDelete.open()
            }
        }
    }

    Component {
        id: syncPart
        Column {
            spacing: 6
            Label { text: "Download new content"; topPadding: 8 }
            ComboBox {
                width: parent.width
                model: mail.syncEveryChoices
                textRole: "text"
                currentIndex: page.indexOf(mail.syncEveryChoices, page.acct.sync_every)
                onActivated: function (i) { mail.updateAccount(page.accountId, {sync_every: mail.syncEveryChoices[i].value}) }
            }
            Label { text: "Download email from"; topPadding: 8 }
            ComboBox {
                width: parent.width
                model: mail.syncDaysChoices
                textRole: "text"
                currentIndex: page.indexOf(mail.syncDaysChoices, page.acct.sync_days)
                onActivated: function (i) { mail.updateAccount(page.accountId, {sync_days: mail.syncDaysChoices[i].value}) }
            }
            Heading { text: "Sync options" }
            WrapSwitch { text: "Email"; checked: true; enabled: false }
            WrapSwitch {
                text: "Show notifications for this account"
                checked: page.acct.notify !== false
                onToggled: mail.updateAccount(page.accountId, {notify: checked})
            }
        }
    }

    Component {
        id: serversPart
        Column {
            spacing: 6
            Label { text: "User name"; topPadding: 8 }
            TextField { id: userField; width: parent.width; text: page.acct.user || ""
                        inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText }
            Label { text: "Incoming email server"; topPadding: 8 }
            TextField { id: inField; width: parent.width
                        text: (page.acct.imap_host || "") + ":" + (page.acct.imap_port || 993)
                        inputMethodHints: Qt.ImhUrlCharactersOnly | Qt.ImhNoAutoUppercase }
            Label { text: "Outgoing (SMTP) email server"; topPadding: 8 }
            TextField { id: outField; width: parent.width
                        text: (page.acct.smtp_host || "") + ":" + (page.acct.smtp_port || 587)
                        inputMethodHints: Qt.ImhUrlCharactersOnly | Qt.ImhNoAutoUppercase }
            CheckBox { id: authBox; text: "Outgoing server requires authentication"
                       checked: page.acct.smtp_auth !== false }
            CheckBox { id: sameBox; text: "Use the same user name and password for sending email"
                       checked: page.acct.smtp_same !== false; visible: authBox.checked }
            Label { text: "Outgoing user name"; visible: authBox.checked && !sameBox.checked }
            TextField { id: outUserField; width: parent.width; text: page.acct.smtp_user || ""
                        visible: authBox.checked && !sameBox.checked }
            Label { text: "Outgoing password"; visible: authBox.checked && !sameBox.checked }
            TextField { id: outPwField; width: parent.width; echoMode: TextInput.Password
                        visible: authBox.checked && !sameBox.checked }
            CheckBox { id: sslInBox; text: "Require SSL for incoming email"; checked: page.acct.imap_ssl !== "none" }
            CheckBox { id: sslOutBox; text: "Require SSL for outgoing email"; checked: page.acct.smtp_ssl !== "none" }
            Button {
                text: "Save"
                highlighted: true
                onClicked: {
                    var inc = page.hostPort(inField.text, sslInBox.checked ? 993 : 143)
                    var out = page.hostPort(outField.text, sslOutBox.checked ? 587 : 25)
                    var f = {user: userField.text, imap_host: inc.host, imap_port: inc.port,
                             imap_ssl: sslInBox.checked ? (inc.port === 143 ? "starttls" : "ssl") : "none",
                             smtp_host: out.host, smtp_port: out.port,
                             smtp_ssl: sslOutBox.checked ? (out.port === 465 ? "ssl" : "starttls") : "none",
                             smtp_auth: authBox.checked, smtp_same: sameBox.checked, smtp_user: outUserField.text,
                             smtp_password: outPwField.text}
                    var err = mail.updateAccount(page.accountId, f)
                    win.showNotice(err || "Saved")
                }
            }
        }
    }

    Component {
        id: listPart
        Column {
            spacing: 4
            Heading { text: "Swipe actions" }
            Note { text: "Swipe a message right or left to act on it without opening it." }
            WrapSwitch {
                text: "Enable swipe actions"
                checked: page.prefs.swipe
                onToggled: mail.setPref("swipe", checked)
            }
            Label { text: "Swipe right / hover"; topPadding: 8; visible: page.prefs.swipe }
            ComboBox {
                width: parent.width
                visible: page.prefs.swipe
                model: page.swipeChoices
                textRole: "text"
                currentIndex: page.indexOf(page.swipeChoices, page.prefs.swipeRight)
                onActivated: function (i) { mail.setPref("swipeRight", page.swipeChoices[i].value) }
            }
            Label { text: "Swipe left / hover"; topPadding: 8; visible: page.prefs.swipe }
            ComboBox {
                width: parent.width
                visible: page.prefs.swipe
                model: page.swipeChoices
                textRole: "text"
                currentIndex: page.indexOf(page.swipeChoices, page.prefs.swipeLeft)
                onActivated: function (i) { mail.setPref("swipeLeft", page.swipeChoices[i].value) }
            }
            Heading { text: "Preview text" }
            WrapSwitch {
                text: "Show preview text"
                checked: page.prefs.preview
                onToggled: mail.setPref("preview", checked)
            }
            Heading { text: "Sender picture" }
            WrapSwitch {
                text: "Show the sender picture"
                checked: page.prefs.pictures
                onToggled: mail.setPref("pictures", checked)
            }
        }
    }

    Component {
        id: readingPart
        Column {
            spacing: 4
            Heading { text: "Auto-open next item" }
            WrapSwitch {
                text: "Open the next item after a delete or move"
                checked: page.prefs.autoOpenNext
                onToggled: mail.setPref("autoOpenNext", checked)
            }
            Heading { text: "Mark item as read" }
            WrapSwitch {
                text: "Don't automatically mark item as read"
                checked: !page.prefs.markRead
                onToggled: mail.setPref("markRead", !checked)
            }
            Heading { text: "External content" }
            WrapSwitch {
                text: "Automatically download external images and style formats"
                checked: page.prefs.external
                onToggled: mail.setPref("external", checked)
            }
            Note { text: "Off: pictures from the internet wait for \"Download\" in each message, so senders can't " +
                         "see when you read it." }
        }
    }

    Component {
        id: signaturePart
        Column {
            spacing: 6
            WrapSwitch {
                text: "Use an email signature"
                checked: page.prefs.signatureOn
                onToggled: mail.setPref("signatureOn", checked)
            }
            TextArea {
                id: signatureField
                width: parent.width
                enabled: page.prefs.signatureOn
                text: page.prefs.signature
                wrapMode: TextEdit.Wrap
                onTextChanged: saveTimer.restart()
                Timer { id: saveTimer; interval: 600; onTriggered: mail.setPref("signature", signatureField.text) }
            }
        }
    }

    Component {
        id: notificationsPart
        Column {
            spacing: 4
            WrapSwitch {
                text: "Show notifications for new mail"
                checked: page.prefs.notifications
                onToggled: mail.setPref("notifications", checked)
            }
            Note { text: "While Mail is open in the background, new messages in your inboxes show in the " +
                         "notifications. Each account can be turned off in its sync settings." }
        }
    }

    Component {
        id: aboutPart
        Column {
            spacing: 8
            Text { text: "Mail"; color: Universal.foreground; font.pixelSize: 20; topPadding: 8 }
            Note { text: "lumia-mail: our own app, laid out like Windows 10 Mobile's Outlook Mail. It reads and " +
                         "sends email over IMAP and SMTP." }
        }
    }

    Dialog {
        id: confirmDelete
        anchors.centerIn: parent
        width: parent.width - 48
        modal: true
        title: "Delete this account?"
        Label {
            width: confirmDelete.availableWidth         // not parent.width: that made a binding loop
            wrapMode: Text.Wrap
            text: "Its messages are removed from this phone. They stay on the server."
        }
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: {
            mail.removeAccount(page.accountId)
            if (mail.accounts.length)
                stack.pop(null)
            else {
                stack.clear()
                stack.push(firstRun)
            }
        }
    }
}
