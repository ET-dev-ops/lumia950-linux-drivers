// Signing in (EmailPasswordSignInPage; InternetEmailAdvancedSignInPage with OutgoingServerAuthOptionsUserControl;
// AllDonePage): the email address, the name to send with and the password, or every server setting; then All done!
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "signin"
    property string provider: "other"
    readonly property bool advanced: provider === "advanced"
    property var info: {
        var ps = mail.providers
        for (var i = 0; i < ps.length; i++)
            if (ps[i].id === page.provider)
                return ps[i]
        return {name: "", hint: ""}
    }
    property string error: ""
    property bool done: false
    property string doneAddress: ""

    function hostPort(text, defPort) {
        var t = text.trim()
        var i = t.lastIndexOf(":")
        if (i > 0 && /^\d+$/.test(t.slice(i + 1)))
            return {host: t.slice(0, i), port: parseInt(t.slice(i + 1))}
        return {host: t, port: defPort}
    }
    function signIn() {
        var f = {provider: provider, address: address.text.trim(), display: display.text, password: password.text}
        if (advanced) {
            var inc = hostPort(incoming.text, sslIn.checked ? 993 : 143)
            var out = hostPort(outgoing.text, sslOut.checked ? 587 : 25)
            f.provider = "other"
            f.user = user.text.trim() || f.address
            f.name = accountName.text.trim()
            f.imap_host = inc.host
            f.imap_port = inc.port
            f.imap_ssl = sslIn.checked ? (inc.port === 143 ? "starttls" : "ssl") : "none"
            f.smtp_host = out.host
            f.smtp_port = out.port
            f.smtp_ssl = sslOut.checked ? (out.port === 465 ? "ssl" : "starttls") : "none"
            f.smtp_auth = needsAuth.checked
            f.smtp_same = sameLogin.checked
            if (!sameLogin.checked) {
                f.smtp_user = outUser.text.trim()
                f.smtp_password = outPassword.text
            }
        }
        error = mail.addAccount(f)
    }

    Connections {
        target: mail
        function onSetupDone(ok, text) {
            if (ok) {
                page.done = true
                page.doneAddress = text
            } else
                page.error = "We couldn't sign in. " + text
        }
    }

    PageHeader {
        id: head
        width: parent.width
        large: true
        back: !page.done
        text: page.done ? "All done!" : page.advanced ? "Internet email account" : page.info.name
        onBackClicked: stack.pop()
    }
    ProgressBar {
        id: progress
        anchors.top: head.bottom
        width: parent.width
        indeterminate: true
        visible: mail.setupBusy
        height: visible ? implicitHeight : 0
    }

    Flickable {
        id: scroller
        anchors.top: progress.bottom
        anchors.bottom: buttons.top
        width: parent.width
        contentHeight: form.height + 24
        clip: true
        visible: !page.done
        Column {
            id: form
            x: 12
            width: scroller.width - 24
            spacing: 6

            Label { text: "Email address" }
            TextField {
                id: address
                width: parent.width
                placeholderText: "someone@example.com"
                inputMethodHints: Qt.ImhEmailCharactersOnly | Qt.ImhNoAutoUppercase
                onTextChanged: {
                    if (page.advanced && text.indexOf("@") > 0) {
                        var g = mail.serverGuess(text, "other")
                        incoming.placeholderText = g.imap_host
                        outgoing.placeholderText = g.smtp_host
                    }
                }
            }
            Label { text: "User name"; visible: page.advanced; topPadding: 10 }
            TextField {
                id: user
                visible: page.advanced
                width: parent.width
                placeholderText: address.text
                inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
            }
            Text {
                visible: page.advanced
                width: parent.width
                text: "Examples: kevinc, kevinc@contoso.com, domain\\kevinc"
                color: Universal.baseMediumColor
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }
            Label { text: "Password"; topPadding: 10 }
            TextField {
                id: password
                width: parent.width
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
            }
            Label { text: "Account name"; visible: page.advanced; topPadding: 10 }
            TextField {
                id: accountName
                visible: page.advanced
                width: parent.width
            }
            Label { text: "Send your messages using this name"; topPadding: 10 }
            TextField {
                id: display
                width: parent.width
            }
            Label { text: "Incoming email server"; visible: page.advanced; topPadding: 10 }
            TextField {
                id: incoming
                visible: page.advanced
                width: parent.width
                inputMethodHints: Qt.ImhUrlCharactersOnly | Qt.ImhNoAutoUppercase
            }
            Label { text: "Account type"; visible: page.advanced; topPadding: 10 }
            ComboBox {
                visible: page.advanced
                width: parent.width
                model: ["IMAP4"]
            }
            Label { text: "Outgoing (SMTP) email server"; visible: page.advanced; topPadding: 10 }
            TextField {
                id: outgoing
                visible: page.advanced
                width: parent.width
                inputMethodHints: Qt.ImhUrlCharactersOnly | Qt.ImhNoAutoUppercase
            }
            CheckBox { id: needsAuth; visible: page.advanced; checked: true
                       text: "Outgoing server requires authentication" }
            CheckBox { id: sameLogin; visible: page.advanced && needsAuth.checked; checked: true
                       text: "Use the same user name and password for sending email" }
            Label { text: "Outgoing user name"; visible: page.advanced && needsAuth.checked && !sameLogin.checked }
            TextField { id: outUser; visible: page.advanced && needsAuth.checked && !sameLogin.checked
                        width: parent.width; inputMethodHints: Qt.ImhNoAutoUppercase }
            Label { text: "Outgoing password"; visible: page.advanced && needsAuth.checked && !sameLogin.checked }
            TextField { id: outPassword; visible: page.advanced && needsAuth.checked && !sameLogin.checked
                        width: parent.width; echoMode: TextInput.Password }
            CheckBox { id: sslIn; visible: page.advanced; checked: true; text: "Require SSL for incoming email" }
            CheckBox { id: sslOut; visible: page.advanced; checked: true; text: "Require SSL for outgoing email" }

            Text {
                width: parent.width
                topPadding: 10
                text: "We'll save this information, so you don't have to sign in every time."
                color: Universal.baseMediumColor
                font.pixelSize: 13
                wrapMode: Text.Wrap
            }
            Text {
                width: parent.width
                visible: text !== ""
                text: page.info.hint || ""
                color: Universal.baseMediumColor
                font.pixelSize: 13
                wrapMode: Text.Wrap
            }
            Text {
                width: parent.width
                visible: page.error !== ""
                text: page.error
                color: "#e81123"
                font.pixelSize: 13
                wrapMode: Text.Wrap
            }
            Text {
                visible: page.error !== "" && page.provider === "other"
                text: "Advanced setup"
                color: Universal.accent
                font.pixelSize: 14
                TapArea { anchors.fill: parent; anchors.margins: -8; wash: false
                          onTapped: stack.replace(stack.currentItem, signInPage, {provider: "advanced"}) }
            }
        }
    }

    Column {                            // All done!
        anchors.top: progress.bottom
        x: 12
        width: parent.width - 24
        visible: page.done
        spacing: 12
        Text {
            width: parent.width
            text: "Your account was set up successfully."
            color: Universal.foreground
            font.pixelSize: 15
            wrapMode: Text.Wrap
        }
        Text {
            width: parent.width
            text: page.doneAddress
            color: Universal.baseMediumColor
            font.pixelSize: 15
        }
    }

    Rectangle {                         // the page's buttons (NavigationButtonsPanel)
        id: buttons
        anchors.bottom: parent.bottom
        width: parent.width
        height: 64
        color: Universal.chromeMediumColor
        Row {
            anchors.centerIn: parent
            spacing: 4
            Button {
                width: (buttons.width - 28) / 2
                visible: !page.done
                text: "Cancel"
                onClicked: stack.pop()
            }
            Button {
                width: page.done ? buttons.width - 24 : (buttons.width - 28) / 2
                text: page.done ? "Done" : "Sign in"
                highlighted: true
                enabled: page.done || !mail.setupBusy
                onClicked: page.done ? win.accountsReady() : page.signIn()
            }
        }
    }
}
