// Album art, or (none found) a grey square with the album glyph; round for an artist.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: art
    property string source: ""
    property bool round: false
    property string glyph: "media-album-cover,folder-sound,audio-x-generic"
    color: Universal.theme === Universal.Dark ? "#333333" : "#d9d9d9"
    radius: round ? width / 2 : 0
    clip: true
    Glyph {
        visible: img.status !== Image.Ready
        anchors.centerIn: parent
        size: Math.max(16, art.width * 0.4)
        name: art.glyph
        color: Universal.foreground
        opacity: 0.5
    }
    Image {
        id: img
        visible: !art.round
        anchors.fill: parent
        source: art.round ? "" : art.source
        sourceSize.width: Math.ceil(art.width * Screen.devicePixelRatio)
        sourceSize.height: Math.ceil(art.height * Screen.devicePixelRatio)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }
}
