// Search results: the songs whose title, artist or album has the words; none: "Sorry, we didn't find that in your
// music."
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property string text
    readonly property string title: "Search"
    readonly property var found: library.search(text)
    function back() { return false }

    ListView {
        id: lv
        anchors.fill: parent
        clip: true
        model: page.found
        header: Text {
            x: 12
            width: lv.width - 24
            height: 40
            verticalAlignment: Text.AlignVCenter
            text: "\u201c" + page.text + "\u201d"
            color: Universal.accent
            font.pixelSize: 15
            elide: Text.ElideRight
        }
        delegate: SongRow {
            width: lv.width
            song: modelData
            onPlay: player.playList(page.found.map(function (s) { return s.path }), index)
            onMenu: win.songMenu(modelData)
        }
    }
    EmptyText {
        visible: page.found.length === 0
        y: 48
        text: "Sorry, we didn't find that in your music."
    }
}
