// The navigation pane (NavPane, FoldersPane, FolderListItem): the menu button, the accounts, New mail, the folders
// and More; at its foot the Calendar switch, People and Settings. It slides in from 150 px to the left over 0.37 s
// (NavPaneIn: opacity 0 to 1, easing 0,0,0,1) and out to -300 in 0.167 s (NavPaneOut).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: pane
    property bool open: false
    property bool more: false
    visible: panel.opacity > 0

    function folderIcon(role) {
        return role === "inbox" ? "mail-folder-inbox,folder-mail"
             : role === "drafts" ? "document-edit"
             : role === "sent" ? "mail-folder-sent,mail-send"
             : role === "archive" ? "archive-insert,folder"
             : role === "junk" ? "mail-mark-junk,dialog-cancel"
             : role === "trash" ? "user-trash,edit-delete"
             : "folder"
    }

    Rectangle {
        id: dim
        anchors.fill: parent
        color: "#000000"
        opacity: 0
        MouseArea { anchors.fill: parent; onClicked: pane.open = false }
    }

    Rectangle {
        id: panel
        width: Math.min(parent.width - 56, 304)
        height: parent.height
        x: -300
        opacity: 0
        color: Universal.chromeMediumLowColor
        MouseArea { anchors.fill: parent }      // taps on the pane stay in it

        Item {
            id: paneHead
            width: parent.width
            height: 48
            Item {
                width: 48
                height: 48
                Glyph { anchors.centerIn: parent; size: 20; name: "application-menu,open-menu" }
                TapArea { anchors.fill: parent; onTapped: pane.open = false }
            }
        }

        Flickable {
            id: scroller
            anchors.top: paneHead.bottom
            anchors.bottom: footBar.top
            width: parent.width
            contentHeight: content.height
            clip: true
            Column {
                id: content
                width: scroller.width

                Text {
                    x: 16
                    height: 32
                    verticalAlignment: Text.AlignVCenter
                    text: "Accounts"
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                }
                Repeater {
                    model: mail.accounts
                    delegate: Item {
                        width: content.width
                        height: 52
                        readonly property bool current: modelData.id === mail.currentAccount
                        Rectangle { anchors.fill: parent; visible: parent.current; color: Universal.listLowColor }
                        PersonPicture {
                            id: accountPic
                            x: 10
                            anchors.verticalCenter: parent.verticalCenter
                            size: 28
                            name: modelData.name
                        }
                        Column {
                            anchors.left: accountPic.right
                            anchors.leftMargin: 10
                            anchors.right: accountCount.left
                            anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            Text { width: parent.width; text: modelData.name; color: Universal.foreground
                                   font.pixelSize: 15; elide: Text.ElideRight }
                            Text { width: parent.width; text: modelData.address; color: Universal.baseMediumColor
                                   font.pixelSize: 12; elide: Text.ElideRight }
                        }
                        Text {
                            id: accountCount
                            anchors.right: parent.right
                            anchors.rightMargin: 16
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData.unread > 0 ? modelData.unread : ""
                            color: Universal.foreground
                            font.pixelSize: 13
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: { mail.selectAccount(modelData.id); pane.open = false }
                        }
                    }
                }
                Rectangle { x: 12; width: parent.width - 24; height: 1; color: Universal.baseLowColor }

                Item {                  // New mail (x_newMailButton)
                    width: content.width
                    height: 48
                    Glyph { x: 14; anchors.verticalCenter: parent.verticalCenter; size: 20
                            name: "mail-message-new,list-add" }
                    Text { x: 48; anchors.verticalCenter: parent.verticalCenter; text: "New mail"
                           color: Universal.foreground; font.pixelSize: 15 }
                    TapArea { anchors.fill: parent; onTapped: { pane.open = false; win.compose("new", 0) } }
                }
                Text {
                    x: 16
                    height: 32
                    verticalAlignment: Text.AlignVCenter
                    text: "Folders"
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                }
                Repeater {
                    model: mail.folders
                    delegate: Item {
                        id: folderRow
                        readonly property bool shown: modelData.favorite || pane.more
                        readonly property bool current: modelData.path === mail.currentFolder
                        width: content.width
                        height: shown ? 44 : 0
                        visible: shown
                        Rectangle { anchors.fill: parent; visible: folderRow.current; color: Universal.listLowColor }
                        Rectangle {             // x_selection: 4 px, 2 px in
                            x: 2
                            width: 4
                            height: parent.height
                            visible: folderRow.current
                            color: Universal.accent
                        }
                        Glyph {
                            x: 14 + (modelData.favorite ? 0 : modelData.depth * 16)
                            anchors.verticalCenter: parent.verticalCenter
                            size: 20
                            name: pane.folderIcon(modelData.role)
                            opacity: modelData.selectable ? 1 : 0.5
                        }
                        Text {
                            x: 48 + (modelData.favorite ? 0 : modelData.depth * 16)
                            width: parent.width - x - 48
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData.name
                            color: modelData.selectable ? Universal.foreground : Universal.baseMediumColor
                            font.pixelSize: 15
                            elide: Text.ElideRight
                        }
                        Text {
                            anchors.right: parent.right
                            anchors.rightMargin: 16
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData.count > 0 ? modelData.count : ""
                            color: modelData.role === "drafts" ? Universal.baseMediumColor : Universal.accent
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                        TapArea {
                            anchors.fill: parent
                            enabled: modelData.selectable
                            onTapped: { mail.selectFolder(modelData.path); pane.open = false }
                        }
                    }
                }
                Item {                  // More / Less: every folder
                    width: content.width
                    height: 44
                    Glyph { x: 14; anchors.verticalCenter: parent.verticalCenter; size: 20
                            name: pane.more ? "arrow-up,go-up" : "arrow-down,go-down" }
                    Text { x: 48; anchors.verticalCenter: parent.verticalCenter; text: pane.more ? "Less" : "More"
                           color: Universal.foreground; font.pixelSize: 15 }
                    TapArea { anchors.fill: parent; onTapped: pane.more = !pane.more }
                }
            }
        }

        Rectangle {                     // AwesomeBar: a line above, Calendar, People, Settings
            id: footBar
            anchors.bottom: parent.bottom
            width: parent.width
            height: 48
            color: panel.color
            Rectangle { width: parent.width; height: 1; color: Universal.baseLowColor }
            Row {
                anchors.fill: parent
                Repeater {
                    model: [{icon: "view-calendar,office-calendar", text: "Switch to Calendar", act: "calendar"},
                            {icon: "im-user,user-identity", text: "People", act: "people"},
                            {icon: "configure,settings-configure", text: "Settings", act: "settings"}]
                    delegate: Item {
                        width: 48
                        height: 48
                        Glyph { anchors.centerIn: parent; size: 20; name: modelData.icon }
                        TapArea {
                            anchors.fill: parent
                            onTapped: {
                                pane.open = false
                                if (modelData.act === "calendar")
                                    mail.launch(mail.calendarApp())
                                else if (modelData.act === "people")
                                    mail.launch("lumia-people")
                                else
                                    win.openSettings("")
                            }
                        }
                    }
                }
            }
        }
    }

    states: State {
        name: "open"
        when: pane.open
        PropertyChanges { target: panel; x: 0; opacity: 1 }
        PropertyChanges { target: dim; opacity: 0.4 }
    }
    transitions: [
        Transition {
            to: "open"
            SequentialAnimation {
                PropertyAction { target: panel; property: "x"; value: -150 }
                ParallelAnimation {
                    NumberAnimation { target: panel; property: "x"; duration: 370
                                      easing.type: Easing.Bezier; easing.bezierCurve: [0, 0, 0, 1, 1, 1] }
                    NumberAnimation { targets: [panel, dim]; property: "opacity"; duration: 370 }
                }
            }
        },
        Transition {
            from: "open"
            NumberAnimation { targets: [panel, dim]; properties: "x,opacity"; duration: 167 }
        }
    ]
}
