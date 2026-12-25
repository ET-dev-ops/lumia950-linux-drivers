// Folders (FoldersControl): the folders that hold pictures and videos, with where they are in grey (its
// breadcrumb) and how many; a tap shows the folder's pictures.
import QtQuick 2.15
import QtQuick.Controls 2.15
import Metro 1.0

ListView {
    id: lv
    signal open(string path, string name)
    clip: true
    topMargin: 8
    bottomMargin: 24
    model: photos.folders
    boundsBehavior: Flickable.StopAtBounds

    delegate: Item {
        width: lv.width
        height: 64
        Glyph {
            x: 12
            anchors.verticalCenter: parent.verticalCenter
            size: 32
            name: "folder-pictures,folder"
            color: "#ffffff"
        }
        Column {
            x: 56
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - 68
            Text {
                width: parent.width
                text: modelData.name
                color: "#ffffff"
                font.pixelSize: 20
                elide: Text.ElideRight
            }
            Text {
                width: parent.width
                text: modelData.place + "  \u00b7  " + modelData.count
                color: "#99ffffff"
                font.pixelSize: 13
                elide: Text.ElideMiddle
            }
        }
        TapArea {
            anchors.fill: parent
            onTapped: lv.open(modelData.path, modelData.name)
        }
    }

    Text {
        visible: lv.count === 0
        x: 12
        y: 17
        width: parent.width - 24
        wrapMode: Text.Wrap
        text: "No readable photos, videos, or folders found."
        color: "#ffffff"
        font.pixelSize: 15
    }
}
