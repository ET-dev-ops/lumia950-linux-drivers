// A song of a list (Groove's song rows): the title (15, one line; the accent colour while it plays), "Artist · Album"
// under it (13, at 0.6), its length at the right; on an album's page, the track number first.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: r
    property var song: ({})
    property int number: 0
    property bool showAlbum: true
    signal play()
    signal menu()
    height: 60
    readonly property bool current: player.song.path !== undefined && player.song.path === song.path

    Text {
        visible: r.number > 0
        x: 12
        width: 26
        anchors.verticalCenter: parent.verticalCenter
        text: r.number
        color: Universal.foreground
        opacity: 0.6
        font.pixelSize: 15
    }
    Column {
        x: r.number > 0 ? 44 : 12
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width - x - 64
        Text {
            width: parent.width
            text: r.song.title || ""
            color: r.current ? Universal.accent : Universal.foreground
            font.pixelSize: 15
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            text: r.showAlbum ? (r.song.artist || "") + " \u00b7 " + (r.song.album || "") : (r.song.artist || "")
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 13
            elide: Text.ElideRight
        }
    }
    Text {
        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        text: r.song.duration || ""
        color: Universal.foreground
        opacity: 0.6
        font.pixelSize: 13
    }
    TapArea {
        anchors.fill: parent
        onTapped: r.play()
        onHeld: r.menu()
    }
}
