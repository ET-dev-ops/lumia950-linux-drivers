// Settings (SettingsPage.xbf, ContactSettingsControl): Contact list display with Filter contact list, Sort contact
// list by and Display names by. The phone's Accounts and SIM sections are replaced by Import contacts (a .vcf
// file from Downloads) and where the contacts are kept.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: sp
    objectName: "settings"

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: "Settings"
        large: true
        back: true
        onBackClicked: win.back()
    }
    Flickable {
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        contentHeight: col.height + 24
        clip: true
        Column {
            id: col
            x: 12
            width: parent.width - 24
            spacing: 6

            SettingsHeading { text: "Contact list display" }
            Item {
                width: parent.width
                height: 54
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width
                    Text {
                        text: "Filter contact list"
                        color: Universal.foreground
                        font.pixelSize: 17
                    }
                    Text {
                        width: parent.width
                        text: people.options.hideNoPhone ? "Showing contacts with phone numbers"
                                                         : "Showing all contacts"
                        color: Universal.baseMediumColor
                        font.pixelSize: 13
                        elide: Text.ElideRight
                    }
                }
                TapArea { anchors.fill: parent; onTapped: win.openFilter() }
            }

            // One ButtonGroup per setting: radio buttons that are siblings in one Column would otherwise be one
            // exclusive set (the browser's settings showed that on the phone).
            ButtonGroup { id: sortGroup }
            ButtonGroup { id: displayGroup }
            Text {
                topPadding: 8
                text: "Sort contact list by"
                color: Universal.foreground
                font.pixelSize: 15
            }
            RadioButton {
                text: "First Name"
                ButtonGroup.group: sortGroup
                checked: people.options.sortBy !== "last"
                onToggled: if (checked) people.setOption("sortBy", "first")
            }
            RadioButton {
                text: "Last Name"
                ButtonGroup.group: sortGroup
                checked: people.options.sortBy === "last"
                onToggled: if (checked) people.setOption("sortBy", "last")
            }
            Text {
                topPadding: 8
                text: "Display names by"
                color: Universal.foreground
                font.pixelSize: 15
            }
            RadioButton {
                text: "First Last"
                ButtonGroup.group: displayGroup
                checked: people.options.displayBy !== "last_first"
                onToggled: if (checked) people.setOption("displayBy", "first_last")
            }
            RadioButton {
                text: "Last, First"
                ButtonGroup.group: displayGroup
                checked: people.options.displayBy === "last_first"
                onToggled: if (checked) people.setOption("displayBy", "last_first")
            }

            SettingsHeading { text: "Contacts" }
            Item {
                width: parent.width
                height: 54
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width
                    Text {
                        text: "Import contacts"
                        color: Universal.foreground
                        font.pixelSize: 17
                    }
                    Text {
                        width: parent.width
                        text: "Add the contacts in a vCard file (.vcf) from Downloads"
                        color: Universal.baseMediumColor
                        font.pixelSize: 13
                        elide: Text.ElideRight
                    }
                }
                TapArea { anchors.fill: parent; onTapped: importDialog.open() }
            }
            Text {
                width: parent.width
                text: "Your contacts are vCard files in " + people.folder + ", KDE's address book. Phone and " +
                      "Messaging use them too. Deleted contacts are moved to ~/.local/share/lumia-people/deleted."
                color: Universal.baseMediumColor
                font.pixelSize: 13
                wrapMode: Text.Wrap
            }

            SettingsHeading { text: "About this app" }
            Text {
                width: parent.width
                text: "People for Linux on the Lumia 950, laid out like Windows 10 Mobile's People. " +
                      "Our own app: no Microsoft code."
                color: Universal.baseMediumColor
                font.pixelSize: 13
                wrapMode: Text.Wrap
            }
        }
    }

    Dialog {
        id: importDialog
        property var files: []
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: "Import contacts"
        onAboutToShow: files = people.vcardFiles()
        Column {
            width: importDialog.availableWidth
            Text {
                width: parent.width
                visible: importDialog.files.length === 0
                text: "No .vcf files in Downloads."
                color: Universal.baseMediumColor
                font.pixelSize: 15
                wrapMode: Text.Wrap
            }
            Repeater {
                model: importDialog.files
                delegate: Item {
                    width: parent.width
                    height: 50
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width
                        Text {
                            width: parent.width
                            text: modelData.name
                            color: Universal.foreground
                            font.pixelSize: 16
                            elide: Text.ElideMiddle
                        }
                        Text {
                            text: modelData.count === 1 ? "1 contact" : modelData.count + " contacts"
                            color: Universal.baseMediumColor
                            font.pixelSize: 12
                        }
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            var n = people.importFile(modelData.path)
                            importDialog.close()
                            win.toast(n === 1 ? "Added 1 contact" : "Added " + n + " contacts")
                        }
                    }
                }
            }
        }
        footer: DialogButtonBox {
            Button { text: "Close"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
    }
}
