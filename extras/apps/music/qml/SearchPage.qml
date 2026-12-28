// Search (Groove 10.18 on the phone: the Search button in the top row): a box, then the songs whose title, artist or
// album has the words; none: "We couldn't find any results in your music." and "Try searching for something else."
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property string text
    readonly property string title: "Search"
    readonly property var found: page.text.trim() === "" ? [] : library.search(page.text)
    function back() { return false }

    TextField {
        id: box
        x: 12
        y: 4
        width: parent.width - 24
        placeholderText: "Search"
        text: page.text
        onTextEdited: page.text = text
        Component.onCompleted: if (page.text === "") forceActiveFocus()
    }
    ListView {
        id: lv
        anchors.fill: parent
        anchors.topMargin: box.y + box.height + 4
        clip: true
        model: page.found
        header: Text {
            visible: page.found.length > 0
            x: 12
            width: lv.width - 24
            height: visible ? 40 : 0
            verticalAlignment: Text.AlignVCenter
            text: "Songs"
            color: Universal.foreground
            font.pixelSize: 15
            font.weight: Font.DemiBold
        }
        delegate: SongRow {
            width: lv.width
            song: modelData
            onPlay: win.playSongs(page.found.map(function (s) { return s.path }), index)
            onMenu: win.songMenu(modelData)
        }
    }
    Column {
        visible: page.found.length === 0 && page.text.trim() !== ""
        y: box.y + box.height + 16
        x: 12
        width: parent.width - 24
        spacing: 4
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "We couldn't find any results in your music."
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Try searching for something else."
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 15
        }
    }
}
