// Choose where we look for videos (ManageFoldersControl): "Right now, we're watching these folders:", each with a
// remove button, "Add folder" (the folder picker), and Done. The last folder can't go ("Your collection needs at
// least one folder to work.").
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Flickable {
    id: foldersPage
    readonly property string title: "Folders"
    property string note: ""
    contentHeight: col.height + 24
    clip: true

    Column {
        id: col
        x: 12
        width: parent.width - 24
        spacing: 6
        Text {
            topPadding: 12
            width: parent.width
            wrapMode: Text.Wrap
            text: "Build your collection from your local video files"
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Right now, we're watching these folders:"
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 15
        }
        Item {                                          // Add folder: a tile with the plus
            width: parent.width
            height: 64
            Rectangle {
                width: 64
                height: 64
                color: "transparent"
                border.width: 2
                border.color: Universal.baseMediumLowColor
                Glyph {
                    anchors.centerIn: parent
                    size: 24
                    name: "list-add,folder-add"
                    color: Universal.foreground
                }
            }
            Text {
                x: 76
                height: 64
                verticalAlignment: Text.AlignVCenter
                text: "Add folder"
                color: Universal.foreground
                font.pixelSize: 15
            }
            TapArea { anchors.fill: parent; onTapped: win.openPicker() }
        }
        Repeater {
            model: library.folders
            delegate: Item {
                width: col.width
                height: 64
                Rectangle {
                    width: parent.width
                    height: 60
                    color: Universal.chromeMediumLowColor
                    Glyph {
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        size: 20
                        name: "folder-videos,folder"
                        color: Universal.foreground
                    }
                    Text {
                        x: 44
                        width: parent.width - 44 - 48
                        anchors.verticalCenter: parent.verticalCenter
                        text: modelData.label
                        color: Universal.foreground
                        font.pixelSize: 15
                        elide: Text.ElideMiddle
                    }
                    Item {
                        anchors.right: parent.right
                        width: 48
                        height: 60
                        Glyph {
                            anchors.centerIn: parent
                            size: 16
                            name: "window-close,edit-delete-remove,list-remove"
                            color: Universal.foreground
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: foldersPage.note = library.removeFolder(modelData.path)
                        }
                    }
                }
            }
        }
        Text {
            visible: foldersPage.note !== ""
            width: parent.width
            wrapMode: Text.Wrap
            text: foldersPage.note
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 15
        }
        Button {
            text: "Done"
            onClicked: win.back()
        }
    }
}
