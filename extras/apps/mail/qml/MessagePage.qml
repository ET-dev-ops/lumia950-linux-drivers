// Reading a message (CompoundReadingPane, CompoundThreadHeader, CompoundMessageHeader, CompoundAttachmentsWell,
// DownloadFullMessageAndPictures): the subject, the sender's picture, name and time, the attachments, then the
// message. HTML is shown by Qt WebEngine with JavaScript off and nothing from the internet until "Download".
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import QtWebEngine 1.10
import Metro 1.0

Item {
    id: page
    objectName: "message"
    property int mid: 0
    property var msg: ({})
    function reload() {
        var had = bodyLoader.item       // a web view already showing it: load again only for its pictures
        var wasRemote = !!msg.remote
        msg = mail.message(mid)
        if (had && had.showHtml && msg.html && wasRemote !== !!msg.remote)
            had.showHtml()
    }
    function loadImages() { mail.allowRemote(mid) }
    function afterRemove(nextId) {
        if (nextId && mail.prefs.autoOpenNext)
            stack.replace(stack.currentItem, messagePage, {mid: nextId})
        else
            stack.pop()
    }
    function remove(how) {
        var nextId = mail.nextAfter(mid)
        if (how === "delete")
            mail.delete([mid])
        else if (how === "archive") {
            var err = mail.archive([mid])
            if (err) {
                win.showNotice(err)
                return
            }
        } else if (how === "junk")
            mail.junk([mid])
        afterRemove(nextId)
    }

    Component.onCompleted: {
        mail.openMessage(mid)
        reload()
    }
    Connections {
        target: mail
        function onMessageChanged(id) { if (id === page.mid) page.reload() }
    }

    Item {
        id: topRow
        width: parent.width
        height: Math.max(48, subject.implicitHeight + 20)
        Item {
            id: backButton
            width: 44
            height: 48
            Glyph { anchors.centerIn: parent; size: 18; name: "go-previous,arrow-left" }
            TapArea { anchors.fill: parent; onTapped: stack.pop() }
        }
        Text {
            id: subject
            anchors.left: backButton.right
            anchors.right: parent.right
            anchors.rightMargin: 16
            y: 10
            text: page.msg.subject || ""
            color: Universal.foreground
            font.pixelSize: 20
            font.weight: Font.Light
            wrapMode: Text.Wrap
            maximumLineCount: 3
            elide: Text.ElideRight
        }
    }

    Item {
        id: sender
        anchors.top: topRow.bottom
        width: parent.width
        height: Math.max(56, senderText.height + 12)
        PersonPicture {
            id: senderPic
            x: 16
            y: 6
            size: 40
            name: page.msg.sender || ""
        }
        Column {
            id: senderText
            anchors.left: senderPic.right
            anchors.leftMargin: 12
            anchors.right: flagMark.left
            anchors.rightMargin: 8
            y: 4
            Text {
                width: parent.width
                text: page.msg.sender || ""
                color: Universal.foreground
                font.pixelSize: 15
                font.weight: Font.DemiBold
                elide: Text.ElideRight
            }
            Text {
                width: parent.width
                text: page.msg.time || ""
                color: Universal.baseMediumColor
                font.pixelSize: 12
            }
            Text {
                width: parent.width
                text: "To: " + (page.msg.to || "") + (page.msg.cc ? "\nCc: " + page.msg.cc : "")
                color: Universal.baseMediumColor
                font.pixelSize: 12
                wrapMode: Text.Wrap
                maximumLineCount: 4
                elide: Text.ElideRight
            }
        }
        Glyph {
            id: flagMark
            anchors.right: parent.right
            anchors.rightMargin: 16
            y: 10
            size: 16
            visible: !!page.msg.flagged
            width: visible ? 16 : 0
            name: "flag,mail-mark-important"
            color: "#ca5010"
        }
        TapArea {
            anchors.fill: senderText
            wash: false
            onHeld: senderMenu.popup()
        }
        Menu {
            id: senderMenu
            MenuItem {
                text: "Copy address"
                onTriggered: {
                    clipHelper.text = page.msg.senderAddr || ""
                    clipHelper.selectAll()
                    clipHelper.copy()
                }
            }
            MenuItem { text: "New mail to " + (page.msg.sender || "")
                       onTriggered: win.compose("new", 0, {to: page.msg.senderAddr}) }
        }
    }

    TextEdit { id: clipHelper; visible: false }     // for Copy address

    Flow {
        id: attachments
        anchors.top: sender.bottom
        anchors.topMargin: (page.msg.attachments || []).length ? 4 : 0
        x: 16
        width: parent.width - 32
        spacing: 8
        Repeater {
            model: page.msg.attachments || []
            delegate: Rectangle {
                width: Math.min(attachments.width, attachRow.implicitWidth + 20)
                height: 40
                color: "transparent"
                border.color: Universal.baseLowColor
                border.width: 1
                Row {
                    id: attachRow
                    x: 10
                    spacing: 8
                    anchors.verticalCenter: parent.verticalCenter
                    Glyph { size: 16; name: "mail-attachment"; anchors.verticalCenter: parent.verticalCenter }
                    Column {
                        Text { text: modelData.name; color: Universal.foreground; font.pixelSize: 13
                               width: Math.min(implicitWidth, attachments.width - 60); elide: Text.ElideMiddle }
                        Text { text: modelData.size; color: Universal.baseMediumColor; font.pixelSize: 11 }
                    }
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: mail.openAttachment(page.mid, modelData.index)
                    onHeld: attachMenu.popup()
                }
                Menu {
                    id: attachMenu
                    MenuItem { text: "Open"; onTriggered: mail.openAttachment(page.mid, modelData.index) }
                    MenuItem { text: "Save"; onTriggered: mail.saveAttachment(page.mid, modelData.index) }
                }
            }
        }
    }

    Banner {
        id: banner
        anchors.top: attachments.bottom
        anchors.topMargin: 8
        text: !page.msg.loaded ? "Downloading the message..."
              : page.msg.remote ? "Pictures from the internet weren't downloaded, to keep your privacy." : ""
        actionText: page.msg.remote ? "Download" : ""
        onAction: page.loadImages()
    }
    ProgressBar {
        id: loading
        anchors.top: banner.bottom
        width: parent.width
        indeterminate: true
        visible: !page.msg.loaded
        height: visible ? implicitHeight : 0
    }

    Loader {
        id: bodyLoader
        anchors.top: loading.bottom
        anchors.topMargin: 4
        anchors.bottom: bar.top
        width: parent.width
        active: !!page.msg.loaded
        sourceComponent: page.msg.html ? webBody : textBody
    }

    WebEngineProfile {
        id: mailProfile
        offTheRecord: true
        httpCacheType: WebEngineProfile.MemoryHttpCache
    }
    Component {
        id: webBody
        WebEngineView {
            id: web
            profile: mailProfile
            backgroundColor: "#ffffff"
            settings.javascriptEnabled: false
            settings.javascriptCanOpenWindows: false
            settings.pluginsEnabled: false
            settings.localContentCanAccessRemoteUrls: false
            settings.localContentCanAccessFileUrls: false
            settings.errorPageEnabled: false
            settings.focusOnNavigationEnabled: false
            settings.dnsPrefetchEnabled: false
            function showHtml() {
                var v = mail.viewHtml(page.mid)
                if (v.url)
                    web.url = v.url
                else
                    web.loadHtml(v.html, "about:blank")
            }
            onNavigationRequested: function (request) {
                if (request.navigationType === WebEngineNavigationRequest.LinkClickedNavigation) {
                    request.action = WebEngineNavigationRequest.IgnoreRequest
                    win.openLink(request.url.toString())
                }
            }
            onNewViewRequested: function (request) { win.openLink(request.requestedUrl.toString()) }
            Component.onCompleted: showHtml()
        }
    }
    Component {
        id: textBody
        Flickable {
            contentHeight: plain.height + 24
            clip: true
            Text {
                id: plain
                x: 16
                width: parent.width - 32
                text: page.msg.text || ""
                textFormat: Text.StyledText
                color: Universal.foreground
                linkColor: Universal.accent
                font.pixelSize: 15
                wrapMode: Text.Wrap
                onLinkActivated: function (link) { win.openLink(link) }
            }
        }
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        menu: [
            {text: "Archive", act: function () { page.remove("archive") }},
            {text: "Move", act: function () { win.chooseFolder([page.mid]) }},
            {text: page.msg.flagged ? "Clear flag" : "Set flag",
             act: function () { mail.setFlag([page.mid], !page.msg.flagged) }},
            {text: "Mark as unread", act: function () { mail.setRead([page.mid], false); stack.pop() }},
            {text: page.msg.folderRole === "junk" ? "Not junk" : "Move to Junk",
             act: function () { page.remove("junk") }},
            {text: "Download pictures", enabled: !!page.msg.remote, act: function () { page.loadImages() }}
        ]
        AppBarButton {
            icon: "mail-reply-sender"
            text: "Reply"
            onClicked: win.compose("reply", page.mid)
        }
        AppBarButton {
            icon: "mail-reply-all"
            text: "Reply all"
            onClicked: win.compose("replyall", page.mid)
        }
        AppBarButton {
            icon: "mail-forward"
            text: "Forward"
            onClicked: win.compose("forward", page.mid)
        }
        AppBarButton {
            icon: "edit-delete"
            text: "Delete"
            onClicked: page.remove("delete")
        }
    }
}
