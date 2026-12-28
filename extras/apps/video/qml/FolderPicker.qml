// Add folder: a folder picker of our own (the phone's picker isn't here): where it is, its folders (a tap goes in,
// the arrow goes up), and "Add this folder".
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: picker
    readonly property string title: "Add folder"
    property string path: lumia.homeDir()
    readonly property var here: library.browse(path)
    function back() {
        if (here.parent !== "" && path !== lumia.homeDir()) {
            path = here.parent
            return true
        }
        return false
    }

    Item {
        id: where
        width: parent.width
        height: 48
        Item {
            width: 48
            height: 48
            visible: picker.here.parent !== ""
            Glyph {
                anchors.centerIn: parent
                size: 20
                name: "go-up,arrow-up"
                color: Universal.foreground
            }
            TapArea { anchors.fill: parent; onTapped: picker.path = picker.here.parent }
        }
        Text {
            x: 52
            width: parent.width - 64
            height: 48
            verticalAlignment: Text.AlignVCenter
            text: picker.here.label
            color: Universal.foreground
            font.pixelSize: 15
            elide: Text.ElideMiddle
        }
    }
    ListView {
        anchors.top: where.bottom
        anchors.bottom: addButton.top
        anchors.bottomMargin: 8
        width: parent.width
        clip: true
        model: picker.here.folders
        delegate: Item {
            width: ListView.view.width
            height: 48
            Glyph {
                x: 16
                anchors.verticalCenter: parent.verticalCenter
                size: 20
                name: "folder"
                color: Universal.foreground
            }
            Text {
                x: 52
                width: parent.width - 64
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.name
                color: Universal.foreground
                font.pixelSize: 15
                elide: Text.ElideRight
            }
            TapArea { anchors.fill: parent; onTapped: picker.path = modelData.path }
        }
    }
    Button {
        id: addButton
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 12
        x: 12
        text: "Add this folder"
        onClicked: {
            library.addFolder(picker.here.path)
            win.back()
        }
    }
}
